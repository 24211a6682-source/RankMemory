# Phase 3 hosted verification

17 December 2026 · Staging · **Phase 3 formally closed** · Phase 4 remains on hold

The revised automated verification passed authentication, tenant isolation and cleanup. The full command exited 1 because the privileged revision check could not authenticate.

## Environment and privileged connection

PowerShell inherited nonempty SUPABASE_PUBLISHABLE_KEY, SUPABASE_SECRET_KEY and MIGRATION_DATABASE_URL variables. The staging fingerprint and URL structure checks passed. The runtime connection passed its role and row security checks with verify-full TLS.

Both the read-only run and the full run reported OperationalError at privileged connection and session initialization, categorized as password_rejected with no SQLSTATE supplied. The owner identity and version queries never ran. The CLI did not reach the revision query. Local checks found no surrounding password whitespace, placeholder brackets or obvious double encoding. These checks cannot establish credential correctness.

## Clock

Windows Time initially reported leap indicator 3, stratum 0, local CMOS time and no successful sync. The PC lagged time.windows.com by about 578 ms. Four staging database samples were consistent with this offset. The tightest bounds were 503–668 ms ahead of the PC.

The first resync was denied. An approved elevated resync logged valid time data and stratum 5, but the manual-start service stopped and the offset persisted. An approved one-time forward adjustment used the mean of three fresh samples. Follow-up offsets were 3.6–4.1 ms. The service was still stopped after testing. Ongoing synchronization remains unverified. No persistent time configuration changed. This run cannot prove why the earlier token failed.

## Hosted results

| Check | Observed result |
| --- | --- |
| Auth | Both password grants passed. Both ES256 tokens used the same key ID. The application verified distinct subjects matching the created accounts and login responses. |
| Isolation | Both owners registered the same domain in separate workspaces. Four distinct memory bank mappings, public modification guard, outsider denials and direct row security checks passed. |
| Roles | Viewer read and write restrictions, blocked self-promotion, analyst ingestion and registration restrictions, admin registration and permission limits, authority protection and revocation passed. |
| Database cleanup | The outer transaction rolled back. A subsequent connection checked both actor contexts and confirmed both profiles absent. All test writes were inside that transaction. |
| Auth cleanup | Admin lookups confirmed both disposable identities absent. No unresolved cleanup remained. |

No migrations, Hindsight calls, security relaxations or Phase 4 work occurred.

## Follow-up owner login

A dedicated PowerShell session rebuilt the session-pooler URL from masked input with SQLAlchemy URL.create and ran only the read-only check. The pooler again rejected the password before the revision query. The temporary session closed. This rules out manual URL construction as the sole explanation for this attempt. The Auth and tenant tests were not repeated.

## Closure evidence

On 17 December 2026, the project owner manually verified the hosted migration revision in Supabase SQL Editor. The query returned exactly one row containing `0002_security`. This owner-provided result satisfies the remaining Phase 3 requirement. Automated CLI verification failed at authentication. The earlier hosted test results stand without a rerun.

## Outstanding operational issues

1. Resolve privileged migration CLI authentication before future migrations. Confirm the owner identity and revision through a read-only CLI check before applying changes.
2. Persistent Windows time synchronization remains unverified. The one-time correction established only the offset at measurement time.

At closure, Phase 4 was awaiting approval. For subsequent work see the [Phase 12 verification report](phase-12-verification.md).
