# Project Handoff: RankMemory — Independent SEO & AI Citation Agent

> Archived proposal. The instructions and draft contract below are historical. See the [integration review](rankmemory-pre-phase4-architecture-review.md) and [implemented analyzer](phase-4b-implementation-report.md) for the decisions that followed.

## Instructions for ChatGPT (How to Work With Me)
- I am **Member 2** on a two-person hackathon team.
- I am **non-technical / still learning the technical stack**: whenever you give me technical explanations, code, or architecture decisions, **explain the concept in plain English (or ELI5) first**, then go into the technical details.
- Continue from the exact state documented below without redefining the project from scratch. Flag any assumptions where Member 1's raw repository files aren't attached yet.

---

## 1. Project Overview
- **Project Name:** **RankMemory**
- **Hackathon:** **Hack with Hyderabad 4.0**
  - Judging weights: **Innovation (30%)**, **Hindsight Memory (25%)**, **Technical Execution (20%)**, **UX (15%)**, **Real-World Impact (10%)**.
- **Core Idea:** Build an independent **SEO & AI Citation (GEO — Generative Engine Optimization) Agent** usable by any company for its website.
  - **SEO:** Visibility and rankings on search engines like Google.
  - **AI Citations / GEO:** How often a website is mentioned or cited as a source by AI platforms like ChatGPT and Perplexity.
- **Core Thesis:** Demonstrate how a **memory-based AI agent (using Hindsight Memory)** outperforms a conventional stateless AI agent by remembering previous website-specific optimizations, successes, and failures over time—and avoiding tactics that already failed.
- **Mandatory Platform Requirement:** Must integrate with **Band AI Desktop** (via an MCP server).

---

## 2. Team Split & Current Progress

### Analogy
- **Member 2 (Me — Website Intelligence Module):** The *Diagnostic Lab Technician*. Takes a website URL, crawls it, audits SEO/content/AI citations/competitors, and outputs structured, evidence-backed JSON.
- **Member 1 (Teammate — Hindsight Agent):** The *Specialist Doctor with a Photographic Memory*. Consumes the JSON, queries Hindsight Memory per domain, reasons via an LLM, proposes actions, handles human approval, executes/verifies fixes, and writes outcomes back to memory.

### Current Status
- **Completed by Member 1 (Backend Brain — reported from Member 1's uploaded progress; raw repo files are NOT included in this handoff):**
  - JSON Schema validator against `backend/schemas/analysis_schema.json` (`v1.1.0`).
  - Per-domain isolated Hindsight memory banks (e.g., `rankmemory-test-a60ab45331189582`, `rankmemory-live-...`).
  - LLM connectors: **Groq** (`openai/gpt-oss-120b`, ~1.8s inference) and **NVIDIA** (`NVIDIA Ultra`).
  - Memory functions referenced: `recall_structured()` and `retain_outcome()`.
  - Automated decision benchmark and `synthetic_experiments.json` seeded with sample history:
    - `exp-001` (`positive` / worked): Rewriting/descriptive titles improved rankings from position **28 → 18**.
    - `exp-002` (`negative` / failed): Keyword stuffing/overuse caused rankings to drop from **18 → 25**.
    - `exp-003` (`neutral` / inconclusive).
  - Supported LLM decision/action labels: `add_description`, `test_descriptive_title`, `reject_repetition`, `collect_evidence` (abstains when live citation data is missing or contradictory).
- **Still To Build / Wire Together:**
  - **Member 2's Website Intelligence Module** (complete runnable crawler + analyzer + FastAPI `/api/audit` endpoint outputting valid `v1.1.0` JSON).
  - **FastAPI web endpoints** connecting Member 1's backend to the frontend.
  - **Band AI Desktop MCP server** integration.
  - **Visual frontend dashboard (`frontend/`, React + FastAPI)**.
  - End-to-end live integration, real-site testing, and demo rehearsal.

---

## 3. Product Architecture, UX & Demo Flow

### What Type of App Is It?
- **NOT** a browser extension and **NOT** a ChatGPT/Gemini plugin.
- It is an **independent AI Agent platform** with **two user-facing interfaces** backed by one shared Python backend:
  1. **Band AI Desktop (via MCP Server — Mandatory for Hackathon):** Conversational interface displaying live tool calls, memory bank lookups, issue IDs, and confirmation prompts.
  2. **Standalone Web Dashboard (React + FastAPI):** Visual command center with:
     - Top bar: URL input + **Hindsight Memory ON / OFF** toggle + analysis ID badge.
     - Panel 1: Health Scorecard (SEO Score 0–100 + AI Citation Rate).
     - Panel 2: Hindsight Memory Timeline (green = worked, red = failed, gray = inconclusive).
     - Panel 3: Strategy & Diff Previewer (Before vs. After HTML/JSON-LD diffs + **Approve & Apply** / **Rollback** buttons).

### Execution Modes (Both Text Advice & Actions)
- **Mode 1 — Advisory & Copy-Paste Diff Mode (Public URLs, no auth):** Works on any public site immediately. Outputs prioritized strategies plus ready-to-paste HTML/JSON-LD snippets.
- **Mode 2 — Autonomous Execution with Human Approval Gate (Connected Sites via CMS/GitHub/HTML connector):** Preview diff → **Human approves** (by design, the LLM can never self-approve edits) → Apply & auto re-crawl to verify → Store verified outcome in Hindsight → One-click Rollback if needed.

### Target 4-Act Live Hackathon Demo
1. **Act 1 — Live Scan (New Site):** Enter a brand-new public URL → live crawl, SEO score, issues, and AI citation visibility.
2. **Act 2 — Hindsight Memory in Action (Band AI Desktop):** Audit `acmecloud.io` → agent recalls `exp-001` (recommends retesting descriptive titles) and **blocks keyword repetition** citing `exp-002` (rank drop 18 → 25).
3. **Act 3 — Preview, Human Approval & Verification:** Preview fix for missing meta description or `FAQPage` JSON-LD → click **Approve** → apply to test page → re-crawl live → SEO score increases.
4. **Act 4 — Learning Loop & Memory ON vs. OFF:** Log outcome to Hindsight, then toggle **Memory OFF** to show a stateless AI repeating failed advice (`exp-002`).

---

## 4. Member 2's Roadmap, Stack & Scope Rules

### 10-Step Website Intelligence Roadmap (Agreed with Member 1)
1. Website crawler (discover and fetch pages)
2. HTML metadata extraction (titles, descriptions, headings, canonical tags)
3. Technical SEO analysis (broken links, indexing directives, sitemap, performance)
4. On-page SEO analysis (missing metadata, duplicate titles, content issues)
5. Content analysis (main text, FAQs, references, structured data)
6. Keyword analysis (relevant keywords, search intent, optional rankings)
7. AI citation analysis (tested queries, citations, brand mentions)
8. Competitor analysis (strengths and content gaps)
9. Standardized JSON generation (`v1.1.0`)
10. FastAPI endpoint (`GET /api/audit?url=...`)

### Recommended Technologies
- Crawling/Parsing: `requests` + `BeautifulSoup4` (`bs4`)
- JS-rendered sites (optional fallback): `Playwright`
- Performance (optional/nullable): Google PageSpeed Insights API v5
- Keywords/Rankings (optional — **do NOT make paid APIs mandatory**): Google Search Console / DataForSEO (`current_rank` may be `null`)
- AI Citations: Perplexity Sonar API (or citation-enabled search API; Gemini Search Grounding / Tavily were also noted as options)
- Content Understanding: Groq / Gemini
- Validation: Pydantic v2
- API: FastAPI (+ Uvicorn)

### Scope Constraint
- Do **not** make paid ranking APIs or comprehensive competitor analysis mandatory initially.
- **First milestone:** Working URL-to-`v1.1.0`-JSON pipeline, allowing `performance`, `current_rank`, `competitor_analysis`, and unavailable citation metrics to be `null`.

### Earlier 8-Hour Hackathon Workflow (Pre-Member-1 Update)
- Pre-hackathon: Research SEO/GEO gaps, verify API keys & Band AI Desktop.
- Hr 0–1: Setup & lock JSON contract (contract `v1.1.0` is now locked).
- Hr 1–2: Website crawler.
- Hr 2–3.5: SEO, AI Citation, and Competitor analyzers.
- Hr 3.5–5: Historical dataset (`synthetic_experiments.json` format) & integration with Member 1.
- Hr 5–6.5: Validation on 3–5 real websites (add `try/except` fallbacks).
- Hr 6.5–8: Docs (`README.md`), Band AI Desktop check, 3-step/4-act demo rehearsal.

---

## 5. Locked JSON Schema (`WebsiteIntelligenceReport` `v1.1.0`)

### 6 Changes Requested by Member 1 (All Incorporated in `v1.1.0`)
1. Page-wise metadata and content in a `pages[]` array.
2. `affected_url` and stable deterministic `issue_id` codes on each SEO issue.
3. Both `content_summary` and verbatim `content_excerpt` in each page's `content` object.
4. Unique `analysis_id` and explicit live vs. synthetic distinction (`data_mode` + `data_sources[].origin`).
5. Nullable unavailable citation and performance metrics (do NOT default unavailable metrics to `0`).
6. `on_page_seo.score_methodology` explaining how `seo_score` is calculated (base score, weighting formula, deduction rules, per-page breakdown).

### Integration Rules for Member 1
- **Composite Hindsight Memory Keying:** Index by `(domain, issue_id, affected_url)` (with `domain` as the primary memory bank entity).
- **Null Handling:** If `technical_seo.performance` is `null` or `ai_citation_analysis.status == "unavailable"` (`citation_rate: null`), explicitly report telemetry as unavailable rather than treating `null` as `0`.
- **Provenance Guardrails:** Check `data_mode` (`"live" | "hybrid" | "synthetic"`) and `data_sources[].origin` (`"live" | "synthetic"`) so synthetic baselines stay separated from live audits.

### Full JSON Schema (`v1.1.0`, Draft 2020-12)
```json
{
  "$schema": "[https://json-schema.org/draft/2020-12/schema](https://json-schema.org/draft/2020-12/schema)",
  "title": "WebsiteIntelligenceReport",
  "type": "object",
  "required": [
    "schema_version",
    "analysis_id",
    "data_mode",
    "target_url",
    "domain",
    "analyzed_at",
    "crawl_summary",
    "pages",
    "technical_seo",
    "on_page_seo",
    "keyword_analysis",
    "ai_citation_analysis",
    "data_sources"
  ],
  "properties": {
    "schema_version": { "type": "string", "const": "1.1.0" },
    "analysis_id": { "type": "string", "minLength": 8 },
    "data_mode": { "type": "string", "enum": ["live", "hybrid", "synthetic"] },
    "target_url": { "type": "string", "format": "uri" },
    "domain": { "type": "string" },
    "analyzed_at": { "type": "string", "format": "date-time" },
    "crawl_summary": {
      "type": "object",
      "required": ["fetch_engine", "pages_discovered", "pages_crawled"],
      "properties": {
        "fetch_engine": { "type": "string", "enum": ["requests+bs4", "playwright"] },
        "pages_discovered": { "type": "integer", "minimum": 0 },
        "pages_crawled": { "type": "integer", "minimum": 0 }
      }
    },
    "pages": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["url", "is_homepage", "status_code", "response_time_ms", "html_metadata", "content"],
        "properties": {
          "url": { "type": "string", "format": "uri" },
          "is_homepage": { "type": "boolean" },
          "status_code": { "type": "integer" },
          "response_time_ms": { "type": "integer" },
          "html_metadata": {
            "type": "object",
            "required": [
              "title", "title_length", "meta_description", "meta_description_length",
              "canonical_url", "language", "meta_robots", "open_graph", "headings"
            ],
            "properties": {
              "title": { "type": ["string", "null"] },
              "title_length": { "type": "integer" },
              "meta_description": { "type": ["string", "null"] },
              "meta_description_length": { "type": "integer" },
              "canonical_url": { "type": ["string", "null"] },
              "language": { "type": ["string", "null"] },
              "meta_robots": { "type": ["string", "null"] },
              "open_graph": {
                "type": "object",
                "properties": {
                  "og_title": { "type": ["string", "null"] },
                  "og_description": { "type": ["string", "null"] },
                  "og_image": { "type": ["string", "null"] }
                }
              },
              "headings": {
                "type": "object",
                "required": ["h1", "h2", "h3"],
                "properties": {
                  "h1": { "type": "array", "items": { "type": "string" } },
                  "h2": { "type": "array", "items": { "type": "string" } },
                  "h3": { "type": "array", "items": { "type": "string" } }
                }
              }
            }
          },
          "content": {
            "type": "object",
            "required": [
              "word_count", "content_summary", "content_excerpt",
              "has_faq_section", "faq_questions_detected", "total_images",
              "images_missing_alt", "internal_links_count", "external_links_count",
              "structured_data"
            ],
            "properties": {
              "word_count": { "type": "integer", "minimum": 0 },
              "content_summary": { "type": "string" },
              "content_excerpt": { "type": "string" },
              "has_faq_section": { "type": "boolean" },
              "faq_questions_detected": { "type": "array", "items": { "type": "string" } },
              "total_images": { "type": "integer", "minimum": 0 },
              "images_missing_alt": { "type": "integer", "minimum": 0 },
              "internal_links_count": { "type": "integer", "minimum": 0 },
              "external_links_count": { "type": "integer", "minimum": 0 },
              "structured_data": {
                "type": "object",
                "required": ["has_json_ld", "schema_types", "evidence"],
                "properties": {
                  "has_json_ld": { "type": "boolean" },
                  "schema_types": { "type": "array", "items": { "type": "string" } },
                  "evidence": { "type": "string" }
                }
              }
            }
          }
        }
      }
    },
    "technical_seo": {
      "type": "object",
      "required": ["https_enabled", "mobile_viewport_present", "robots_txt", "sitemap_xml", "broken_links", "performance"],
      "properties": {
        "https_enabled": { "type": "boolean" },
        "mobile_viewport_present": { "type": "boolean" },
        "robots_txt": {
          "type": "object",
          "required": ["exists", "allows_indexing", "evidence"],
          "properties": {
            "exists": { "type": "boolean" },
            "allows_indexing": { "type": "boolean" },
            "evidence": { "type": "string" }
          }
        },
        "sitemap_xml": {
          "type": "object",
          "required": ["exists", "url", "url_count"],
          "properties": {
            "exists": { "type": "boolean" },
            "url": { "type": ["string", "null"] },
            "url_count": { "type": ["integer", "null"] }
          }
        },
        "broken_links": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["source_page", "broken_url", "status_code"],
            "properties": {
              "source_page": { "type": "string" },
              "broken_url": { "type": "string" },
              "status_code": { "type": "integer" }
            }
          }
        },
        "performance": {
          "type": ["object", "null"],
          "properties": {
            "performance_score": { "type": ["integer", "null"], "minimum": 0, "maximum": 100 },
            "seo_audit_score": { "type": ["integer", "null"], "minimum": 0, "maximum": 100 },
            "lcp_ms": { "type": ["number", "null"] },
            "inp_ms": { "type": ["number", "null"] },
            "cls_score": { "type": ["number", "null"] },
            "source": { "type": ["string", "null"] }
          }
        }
      }
    },
    "on_page_seo": {
      "type": "object",
      "required": ["seo_score", "score_methodology", "site_metrics", "issues"],
      "properties": {
        "seo_score": { "type": "integer", "minimum": 0, "maximum": 100 },
        "score_methodology": {
          "type": "object",
          "required": ["methodology_version", "base_score", "weighting_formula", "deduction_rules", "page_scores"],
          "properties": {
            "methodology_version": { "type": "string" },
            "base_score": { "type": "integer" },
            "weighting_formula": { "type": "string" },
            "deduction_rules": {
              "type": "array",
              "items": {
                "type": "object",
                "required": ["issue_id", "description", "penalty_points"],
                "properties": {
                  "issue_id": { "type": "string" },
                  "description": { "type": "string" },
                  "penalty_points": { "type": "integer" }
                }
              }
            },
            "page_scores": {
              "type": "array",
              "items": {
                "type": "object",
                "required": ["url", "weight", "page_score", "applied_issue_ids"],
                "properties": {
                  "url": { "type": "string" },
                  "weight": { "type": "number" },
                  "page_score": { "type": "integer" },
                  "applied_issue_ids": { "type": "array", "items": { "type": "string" } }
                }
              }
            }
          }
        },
        "site_metrics": {
          "type": "object",
          "required": [
            "total_word_count", "total_images", "images_missing_alt",
            "internal_links_count", "external_links_count", "duplicate_titles_found"
          ],
          "properties": {
            "total_word_count": { "type": "integer" },
            "total_images": { "type": "integer" },
            "images_missing_alt": { "type": "integer" },
            "internal_links_count": { "type": "integer" },
            "external_links_count": { "type": "integer" },
            "duplicate_titles_found": { "type": "integer" }
          }
        },
        "issues": {
          "type": "array",
          "items": {
            "type": "object",
            "required": [
              "issue_id", "affected_url", "category", "severity",
              "title", "extracted_value", "evidence", "source"
            ],
            "properties": {
              "issue_id": { "type": "string" },
              "affected_url": { "type": "string" },
              "category": { "type": "string", "enum": ["technical", "on_page", "content", "geo_citation"] },
              "severity": { "type": "string", "enum": ["high", "medium", "low"] },
              "title": { "type": "string" },
              "extracted_value": { "type": ["string", "number", "boolean", "null"] },
              "evidence": { "type": "string" },
              "source": { "type": "string" }
            }
          }
        }
      }
    },
    "keyword_analysis": {
      "type": "object",
      "required": ["primary_keywords", "content_gap_keywords"],
      "properties": {
        "primary_keywords": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["keyword", "search_intent", "in_title", "in_h1", "frequency", "current_rank"],
            "properties": {
              "keyword": { "type": "string" },
              "search_intent": { "type": "string", "enum": ["informational", "commercial", "transactional", "navigational"] },
              "in_title": { "type": "boolean" },
              "in_h1": { "type": "boolean" },
              "frequency": { "type": "integer" },
              "current_rank": { "type": ["integer", "null"] }
            }
          }
        },
        "content_gap_keywords": { "type": "array", "items": { "type": "string" } }
      }
    },
    "ai_citation_analysis": {
      "type": ["object", "null"],
      "required": [
        "status", "engine_used", "queries_tested_count",
        "brand_mentioned_count", "domain_cited_count", "citation_rate", "query_results"
      ],
      "properties": {
        "status": { "type": "string", "enum": ["available", "unavailable"] },
        "engine_used": { "type": ["string", "null"] },
        "queries_tested_count": { "type": ["integer", "null"] },
        "brand_mentioned_count": { "type": ["integer", "null"] },
        "domain_cited_count": { "type": ["integer", "null"] },
        "citation_rate": { "type": ["number", "null"], "minimum": 0, "maximum": 1 },
        "query_results": {
          "type": ["array", "null"],
          "items": {
            "type": "object",
            "required": [
              "query", "brand_mentioned", "domain_cited", "cited_urls",
              "top_competing_domains", "evidence_snippet", "source"
            ],
            "properties": {
              "query": { "type": "string" },
              "brand_mentioned": { "type": "boolean" },
              "domain_cited": { "type": "boolean" },
              "cited_urls": { "type": "array", "items": { "type": "string" } },
              "top_competing_domains": { "type": "array", "items": { "type": "string" } },
              "evidence_snippet": { "type": "string" },
              "source": { "type": "string" }
            }
          }
        }
      }
    },
    "competitor_analysis": {
      "type": ["array", "null"],
      "items": {
        "type": "object",
        "required": ["competitor_url", "seo_score", "citation_rate", "strengths", "content_gaps_vs_target", "source"],
        "properties": {
          "competitor_url": { "type": "string" },
          "seo_score": { "type": ["integer", "null"] },
          "citation_rate": { "type": ["number", "null"] },
          "strengths": { "type": "array", "items": { "type": "string" } },
          "content_gaps_vs_target": { "type": "array", "items": { "type": "string" } },
          "source": { "type": "string" }
        }
      }
    },
    "data_sources": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["module", "provider", "origin", "status", "notes"],
        "properties": {
          "module": { "type": "string" },
          "provider": { "type": "string" },
          "origin": { "type": "string", "enum": ["live", "synthetic"] },
          "status": { "type": "string", "enum": ["success", "unavailable", "fallback"] },
          "notes": { "type": "string" }
        }
      }
    }
  }
}
```

### Canonical Sample Metrics & Issue Codes (from `acmecloud.io` fixture)
- Sample `analysis_id`: `anl_20261216_8f4c2e19` (`data_mode: "hybrid"`)
- Sample scores: `seo_score: 71` (homepage `/` = 67 with weight `2.0`; `/pricing` = 90 with weight `1.0`; minus 5 for 1 broken link `/docs/legacy-cli` HTTP 404); `total_word_count: 730` (410 + 320); `total_images: 9`, `images_missing_alt: 3`; `performance: null`; `citation_rate: 0.5` (synthetic fixture).
- Deduction rules (`methodology_version: "rule-based-v1.1"`, `base_score: 100`):
  - `SEO-META-MISSING-DESC`: `-15` (missing/empty `<meta name="description">`)
  - `SEO-IMG-MISSING-ALT`: `-8` (>20% of `<img>` tags missing `alt`)
  - `GEO-SCHEMA-MISSING-LD`: `-10` (missing JSON-LD structured data such as `SoftwareApplication` / `FAQPage`)
  - `TECH-LINK-BROKEN-404`: `-5` site-wide per internal 4xx/5xx link (note: draft code capped this at `-15`, whereas the sample schema text did not state a cap—align both)

---

## 6. Status of Draft Code (`seo_citation_engine.py`) & Known Gaps

A starter FastAPI script (`seo_citation_engine.py`, `GET /api/audit?url=...`, Uvicorn on port `8000`) was drafted in the previous chat, **but it is incomplete and has bugs that must be fixed before running**:

1. **Truncated Top Half:** The transcript starts mid-line at `generate_analysis_id()`, missing imports, FastAPI `app = FastAPI(...)` initialization, helpers (`generate_analysis_id`, `normalize_domain`, `get_text_excerpt`), and `class WebsiteIntelligenceEngine:__init__`.
2. **Broken Markdown-Formatted URLs in Python Strings:**
   - Perplexity call URL was written as `"[https://api.perplexity.ai/chat/completions](https://api.perplexity.ai/chat/completions)"` — must be plain `"https://api.perplexity.ai/chat/completions"`.
   - Hardcoded competitor URL was written as `"[https://render.com](https://render.com)"` — must be plain `"https://render.com"`.
3. **Provenance / Fallback Bugs:**
   - `data_mode` and `data_sources[].origin` check `os.getenv("PERPLEXITY_API_KEY")`, which falsely marks synthetic fallback data as `"live"`/`"hybrid"` if the API key is set but the HTTP call fails.
   - `competitor_analysis` returns a hardcoded mock (`render.com`) without tagging it synthetic in `data_sources` (should be `null` or flagged accurately).
   - `mobile_viewport_present: True` and `duplicate_titles_found: 0` are hardcoded stubs rather than actually parsed from the DOM.
   - `analyze_ai_citations()` mentions `"AcmeCloud"` inside the generic fallback snippet even for non-AcmeCloud URLs.
   - `broken_links` only spot-checks the first 3 internal links per page via `HEAD` (some servers return `405` to `HEAD`, or block non-browser `User-Agent`).
   - `weighting_formula` string should match the `-15` cap in code (or remove the cap).
4. **Missing Images From Prior Turn:** The user previously requested generated workflow diagrams and web dashboard UI mockups; the prior response referenced "both visual assets," but **no actual images appeared in the chat transcript**. Those visuals still need to be generated if the user still wants them.
5. **Missing Member 1 Repo Context:** Exact file paths/interfaces inside Member 1's repository (other than `backend/schemas/analysis_schema.json`, `synthetic_experiments.json`, `recall_structured()`, and `retain_outcome()`) were not pasted into this chat. Upload Member 1's repo files here if tight wiring is needed.

---

## 7. Immediate Next Steps (Ask ChatGPT to Do These)
1. Produce a **complete, bug-free, runnable `seo_citation_engine.py`** + `requirements.txt` that passes Draft 2020-12 validation against the `v1.1.0` schema above (fixing all bugs listed in Section 6, adding proper `try/except`, `User-Agent` header, real viewport & duplicate-title checks, and honest `live`/`hybrid`/`synthetic` tracking).
2. Add a quick **Pydantic v2 / JSON Schema validator script** to verify outputs on 3–5 real URLs before plugging into Member 1's backend.
3. Generate the **two missing visuals**: (a) end-to-end connected workflow diagram (URL input → crawler/analyzers → Hindsight Memory → LLM reasoner → Human approval → Apply/Re-verify/Learn), and (b) RankMemory web dashboard UI mockup.
4. Guide me step-by-step (in plain English first) on running the FastAPI endpoint locally, connecting it to Member 1's backend & Band AI Desktop MCP server, and rehearsing the 4-act demo.
