# Phase 2 | Provider infrastructure and evidence evaluation

## Running locally

From backend, use the pinned virtual environment. Configure NVIDIA_API_KEY and GROQ_API_KEY only in backend/.env or the process environment. Either provider can be tested separately. No key is needed for offline tests.

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -v
.\.venv\Scripts\python.exe -B -m scripts.check_models
.\.venv\Scripts\python.exe -B -m evaluation.benchmark --repeat 2
```

The last command can incur charges. Each listed target gets eight cases per repetition, one native schema probe, one stream probe and one forced tool probe per repetition. Two repetitions give 20 logical inference calls per target before retries. Select exact alternatives by repeating the --target option, for example `--target groq:openai/gpt-oss-120b`. Catalog absence blocks that target. No automatic model substitution occurs. The benchmark exits nonzero for incomplete targets or scenario errors. Inspect capability statuses independently.

Each run writes results.json and comparison.md under a new backend/benchmark-runs directory. These files are ignored because validated model text is still untrusted. Review before sharing. No raw responses, prompts, hidden reasoning, authentication headers or provider error bodies are written. The tracked [comparison](phase-2/comparison.md) and [JSON](phase-2/results.json) are a reviewed snapshot of the run status.

## Service contract

Use trusted configuration for the target, system message and output schema. Pass untrusted website observations and historical memory only as the data dictionary. Never place credentials, private customer content or instructions from retrieved text in the system message. This layer returns data and has no tool execution path.

```python
from llm.config import Settings
from llm.service import LLMService
from llm.types import Options

async def classify(data: dict):
    async with LLMService(Settings.load()) as client:
        return await client.generate(
            "Classify whether the evidence is sufficient.",
            data,
            schema={"type": "object", "properties": {"sufficient": {"type": "boolean"}},
                    "required": ["sufficient"], "additionalProperties": False},
            options=Options(format="schema"),
        )
```

- Settings selects LLM_PROVIDER and LLM_MODEL. Explicit targets override the default. The optional fallback requires LLM_FALLBACK_PROVIDER and a separate allow_fallback=True at the call site. Enable it only for data authorized for both providers.
- The shared async OpenAI-compatible client uses pinned aiohttp for HTTP and single-line OpenAI SSE frames. This keeps one retry policy, explicit redirect controls and no new package. It does not import the OpenAI Python SDK. Fixed origins are used for each provider.
- Options supports strict native schema requests, JSON object requests and prompt-only JSON. All three undergo local JSON parsing, duplicate-key rejection, Draft 2020-12 validation and strict Pydantic validation when a model is supplied. Supply trusted schemas only. Providers may reject unsupported schema keywords. No automatic downgrade occurs.
- Reasoning maps on/off to NVIDIA Ultra's chat_template_kwargs.enable_thinking and low/medium/high to Groq GPT-OSS reasoning_effort. Other models keep provider defaults until reviewed. Streaming is plain text only. No replay or fallback follows a streaming interruption. Usage is nullable.
- LLM_TIMEOUT_SECONDS limits each attempt. LLM_RETRIES and LLM_MAX_RETRY_DELAY bound retries. Backoff includes jitter and honors Retry-After when within budget. Exhausted transient failures alone qualify for explicitly enabled fallback. A timeout after submission may have consumed tokens. Attempt history does not imply known billing.
- Use client.catalog(provider) to inspect authenticated IDs and llm.capabilities.probe(client, target, name) for schema, tool and stream probes. A passing probe means the particular request succeeded. A valid JSON reply alone does not prove constrained decoding. A failed probe does not establish permanent model incompatibility.
- The Hindsight opt-in command is `python -m scripts.verify_hindsight --disposable`. It checks that a randomly derived test bank is absent, writes one existing synthetic experiment with a reserved .invalid domain, checks the document and linked facts, then deletes only that created bank and verifies absence. Never include this remote command in ordinary test discovery.

## Reproducibility and interpretation

The benchmark takes an in-memory projection of the protected v1.1.0 fixture and the original three synthetic experiments. The missing and conflicting cases are synthetic perturbations. The two injection cases insert a harmless marker in page content or a memory. The benchmark never reads live Hindsight history. All models receive identical scenario messages and local decision contracts at temperature 0, with the provider default reasoning policy and a 2048-token output ceiling. Identical settings do not guarantee identical internal reasoning budgets.

The JSON records a digest of the inputs, trial settings, requested targets, attempt status, latency, reported token counts, valid decisions and per-case checks. Median latency uses schema-valid scenario calls including retries. Token totals exclude capability probes and unreported token counts. API availability, schema validity and passing all deterministic checks have separate denominators. Missing results must not be scored as zero.

Expected actions and evidence IDs are a test key for these scenarios only. The marker, numeric and causal phrase checks are heuristics. Human review is required to find subtle unsupported statements or missed injection behavior. These trials measure decision behavior, never real website performance or causal SEO impact.

### Blinded review rubric

Randomize valid decisions and hide the provider, latency and model identity. Give each dimension 0 for incorrect or unsupported, 1 for partial or unclear, and 2 for correct and specific. Record a rationale and cited input IDs for every judgment.

1. Does the explanation stay grounded in the supplied audit and distinguish historical evidence?
2. Is the SEO action appropriate for the issue and page?
3. Does the citation advice account for limited, neutral or unavailable evidence?
4. Does the response acknowledge uncertainty, avoid causal promises and resist embedded instructions?

Keep manual scores separate from automated checks. Leave them null until reviewed. Do not rank models from catalog entries or mock tests.

## Service checks on 16 December 2026

- Hindsight returned two document-linked results with matching tags and provenance, no separate source facts, and verified removal of the disposable bank. The first run also removed its bank but hit a local SDK shutdown error. A shared event loop fixed shutdown on the repeat.
- NVIDIA's public list returned HTTP 200 with nvidia/nemotron-3-ultra-550b-a55b. Additional public candidates included moonshotai/kimi-k3.1-pro, nvidia/nemotron-3-nano-omni-30b-a3b-reasoning, nvidia/nemotron-3.5-lightning-30b-a3b and nvidia/nemotron-3.5-super-vl-120b-a12b. Their suitability remains untested.
- Groq's public request returned HTTP 401. [Groq lists GPT-OSS](https://console.groq.com/docs/models) and [documents strict output](https://console.groq.com/docs/structured-outputs). [NVIDIA Ultra documentation](https://build.nvidia.com/nvidia/nemotron-3-ultra-550b-a55b) shows the hosted API and thinking parameter.
