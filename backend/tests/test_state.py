"""Offline migration, transaction and tenant tests with SQLite FK enforcement."""
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from memory.memory_service import MemoryService
from services.memory_router import MemoryScope
from state.models import (Activity, Analysis, Authority, Bank, Base, Experiment, Issue,
                          Measurement, Outbox, Profile, Recommendation)
from state.outbox import claim, finish
from state.service import Application, Conflict
from tests.support import sample


class StateTests(unittest.TestCase):
    def setUp(self):
        self.db = create_engine("sqlite://")
        self.addCleanup(self.db.dispose)
        event.listen(self.db, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
        self.cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
        with self.db.begin() as connection:
            self.cfg.attributes["connection"] = connection
            command.upgrade(self.cfg, "head")
        self.a, self.b = (Application(self.db, uuid4()) for _ in range(2))
        self.a.resolve()
        self.b.resolve()
        self.w = self.a.create_workspace("A")
        self.v = self.b.create_workspace("B")
        self.site = self.a.register(self.w, "https://ACMECLOUD.io./")
        self.other = self.b.register(self.v, "https://acmecloud.io")
        self.now = datetime.now(UTC) + timedelta(seconds=2)

    def test_migrations(self):
        from sqlalchemy import inspect
        self.assertEqual(set(inspect(self.db).get_table_names()) - {"alembic_version"}, set(Base.metadata.tables))
        with self.db.begin() as connection:
            self.cfg.attributes["connection"] = connection
            command.downgrade(self.cfg, "base")
            self.assertEqual(inspect(connection).get_table_names(), ["alembic_version"])

    def test_profile_disabled(self):
        self.assertEqual(self.a.resolve(), self.a.actor)
        with Session(self.db) as db, db.begin():
            db.get(Profile, self.a.actor).active = False
        for operation in (self.a.resolve, lambda: self.a.sites(self.w)):
            with self.assertRaises(PermissionError):
                operation()

    def test_permissions(self):
        self.assertEqual(self.b.workspaces(), [(self.v, "B")])
        with self.assertRaises(PermissionError):
            self.b.sites(self.w)
        self.a.set_member(self.w, self.b.actor, "viewer")
        self.assertEqual(self.b.workspaces(), [(self.w, "A"), (self.v, "B")])
        self.assertEqual(self.b.sites(self.w), [(self.site, "acmecloud.io")])
        with self.assertRaises(PermissionError):
            self.b.ingest(self.w, self.site, sample())
        self.a.set_member(self.w, self.b.actor, "analyst")
        self.b.ingest(self.w, self.site, sample())
        with self.assertRaises(PermissionError):
            self.b.register(self.w, "https://example.com")
        self.a.set_member(self.w, self.b.actor, "admin")
        self.b.register(self.w, "https://example.com")
        for target in (self.a.actor, self.b.actor, uuid4()):
            with self.assertRaises(PermissionError):
                self.b.set_member(self.w, target, "admin")
        with self.assertRaises(PermissionError):
            self.a.set_member(self.w, self.b.actor, "owner")
        self.a.set_member(self.w, self.b.actor, None)
        with self.assertRaises(PermissionError):
            self.b.sites(self.w)

    def test_unique_site(self):
        with self.assertRaises(Conflict):
            self.a.register(self.w, "http://acmecloud.io/pricing")
        self.assertEqual(len(self.a.sites(self.w)), 1)

    def test_authority(self):
        check = lambda: self.a.require_modification_access(self.w, self.site)
        with self.assertRaises(PermissionError):
            check()
        for status, expiry, allowed in (("verified", 20, False), ("authorized", 20, True),
                                         ("authorized", -10, False), ("revoked", 20, False)):
            with Session(self.db) as db, db.begin():
                auth = db.scalar(select(Authority).filter_by(website_id=self.site))
                auth.status = status
                auth.proof_ref = "offline"
                auth.granted_by = self.a.actor
                auth.verified_at = self.now - timedelta(days=1)
                auth.expires_at = self.now + timedelta(seconds=expiry)
            if allowed:
                check()
            else:
                with self.assertRaises(PermissionError):
                    check()

    def test_banks(self):
        banks = [a.memory_scope(w, site, test=mode) for a, w, site in (
            (self.a, self.w, self.site), (self.b, self.v, self.other)) for mode in (True, False)]
        self.assertEqual(len({s.bank_id for s in banks}), 4)
        self.assertNotIn(MemoryScope("acmecloud.io").bank_id, {s.bank_id for s in banks})
        sdk = Mock()
        sdk.create_bank.return_value.bank_id = banks[0].bank_id
        service = MemoryService(banks[0], client=sdk)
        self.assertEqual(service.create_bank("acmecloud.io", True), banks[0].bank_id)
        with self.assertRaises(PermissionError):
            service.recall(banks[2].bank_id, "query")
        with self.assertRaises(PermissionError):
            self.a.memory_scope(self.w, self.other)
        with self.assertRaises(ValueError):
            MemoryScope("acmecloud.io", legacy_domain="acmecloud.io", workspace_id=self.w, website_id=self.site)

    def test_immutable_snapshot(self):
        report = sample()
        key = self.a.ingest(self.w, self.site, report)
        self.assertEqual(key, self.a.ingest(self.w, self.site, report))
        report["on_page_seo"]["seo_score"] = 55
        with self.assertRaises(Conflict):
            self.a.ingest(self.w, self.site, report)
        snapshot = self.a.analysis(self.w, self.site, key)
        self.assertEqual(snapshot["report"], sample())
        self.assertEqual(snapshot["environment"], "test")
        with self.assertRaises(PermissionError):
            self.b.analysis(self.v, self.other, key)
        with Session(self.db) as db:
            self.assertEqual(db.scalar(select(func.count()).select_from(Issue)), 5)
            self.assertEqual(db.scalar(select(func.count()).select_from(Outbox)), 1)
            self.assertEqual(db.scalar(select(Analysis)).sources, sample()["data_sources"])
            self.assertEqual(db.scalar(select(func.count()).select_from(Activity).filter_by(event="analysis.ingested")), 1)

    def test_wrong_site_and_provenance(self):
        second = self.a.register(self.w, "https://other.org")
        with self.assertRaises(PermissionError):
            self.a.ingest(self.w, second, sample())
        with self.assertRaises(ValueError):
            self.a.ingest(self.w, self.site, sample(), trusted_live=True)
        report = sample()
        report.update(data_mode="live", ai_citation_analysis=None, data_sources=report["data_sources"][:-1])
        test = self.a.ingest(self.w, self.site, report)
        live = self.a.ingest(self.w, self.site, report, trusted_live=True)
        self.assertNotEqual(test, live)
        self.assertIsNone(self.a.analysis(self.w, self.site, live)["report"]["ai_citation_analysis"])
        report["data_sources"][0]["status"] = "fallback"
        with self.assertRaises(ValueError):
            self.a.ingest(self.w, self.site, report, trusted_live=True)

    def test_outbox_atomicity(self):
        with Session(self.db) as db, db.begin():
            db.delete(db.scalar(select(Bank).filter_by(website_id=self.site, environment="test")))
        with self.assertRaises(Conflict):
            self.a.ingest(self.w, self.site, sample())
        with Session(self.db) as db:
            for model in (Analysis, Issue, Outbox):
                self.assertIsNone(db.scalar(select(model)))

    def test_retry_and_expired_lease(self):
        self.a.ingest(self.w, self.site, sample())
        with Session(self.db) as db, db.begin():
            self.assertIsNone(claim(db, self.v, self.now))
            row = claim(db, self.w, self.now)
            old = row.lease
            self.assertIsNone(claim(db, self.w, self.now))
            later = self.now + timedelta(minutes=6)
            claim(db, self.w, later)
            with self.assertRaises(PermissionError):
                finish(db, self.w, row.id, old, later)
            finish(db, self.w, row.id, row.lease, later, "timeout")
            self.assertIsNone(claim(db, self.w, later))
            later += timedelta(seconds=10)
            row = claim(db, self.w, later)
            finish(db, self.w, row.id, row.lease, later)
            self.assertEqual(row.status, "sent")
            self.assertIsNone(claim(db, self.w, later + timedelta(days=1)))

    def test_dead_letter(self):
        self.a.ingest(self.w, self.site, sample())
        with Session(self.db) as db, db.begin():
            for i in range(5):
                now = self.now + timedelta(minutes=i)
                row = claim(db, self.w, now)
                finish(db, self.w, row.id, row.lease, now, "network")
            self.assertEqual(row.status, "dead")

    def test_composite_relationships_and_verification(self):
        key = self.a.ingest(self.w, self.site, sample())
        with self.assertRaises(IntegrityError), Session(self.db) as db, db.begin():
            db.add(Issue(workspace_id=self.v, website_id=self.other, analysis_id=key, code="bad", page="x", detail={}))
        identity = dict(workspace_id=self.w, website_id=self.site)
        with Session(self.db) as db, db.begin():
            rec = Recommendation(**identity, issue_id=db.scalar(select(Issue.id)), proposal={})
            db.add(rec)
            db.flush()
            exp = Experiment(**identity, recommendation_id=rec.id)
            db.add(exp)
            db.flush()
            exp_id = exp.id
        for origin, metric, value in (("synthetic", "organic_clicks", 1), ("unavailable", "citation_rate", None),
                                      ("live", "seo_score", 70), ("live", "citation_rate", 1.1)):
            with self.assertRaises(IntegrityError), Session(self.db) as db, db.begin():
                db.add(Measurement(**identity, experiment_id=exp_id, metric=metric, source="test",
                                   origin=origin, value=value, verified=True, observed_at=self.now))
