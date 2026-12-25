# Vogon — Multi-Agent ADR Evaluator

A self-hosted web app that reviews Markdown Architecture Decision Records with Google ADK agents backed by a local Ollama model. The holistic evaluator runs first, followed by Context, Decision, and Consequences critics. Each rubric is a `SKILL.md` loaded when the application starts a review.

## Architecture

```text
=====================================================================================
 BROWSER (User)
 [ Self-contained HTML / CSS / Vanilla JS ]
   1. Submits Markdown URL ─────► POST /api/evaluate { "url": "..." }
   4. Renders scorecard ◄──────── One structured JSON response
=====================================================================================
                                      │  ▲
                                      ▼  │
 DOCKER CONTAINER 1: "app" (CPU — Python managed with uv)
 [ FastAPI ]
   ├─► Document fetcher / pluggable Markdown parser
   │      └─► { full_text, sections, subsections }
   └─► Google ADK (new in-memory Session per request)
          ├─► Phase 1: Holistic Structure Evaluator
          │      └─► session.state["holistic"]
          ├─► Phase 2: Semaphore-controlled section evaluators
          │      ├─► Context ───────► session.state["eval_context"]
          │      ├─► Decision ──────► session.state["eval_decision"]
          │      └─► Consequences ──► session.state["eval_consequences"]
          └─► Phase 3: Deterministic Pydantic response assembly
                 ▲
                 └── skills/{holistic,context,decision,consequences}/SKILL.md
                                      │   ▲
                           LiteLLM / HTTP │ JSON schema output
                                      ▼   │
 DOCKER CONTAINER 2: "llm" (GPU)
 [ Ollama ]  OLLAMA_NUM_PARALLEL follows MAX_CONCURRENCY
   └─► PoC: qwen2.5:3b (4 GB VRAM) | Production: qwen2.5:32b, concurrency 6
=====================================================================================
```

The parser keeps `##` headings as the primary `sections` entries and preserves nested `###` headings in their parent section text. It also indexes each `###` heading and its body separately in `subsections` for evaluator routing. Remote documents are fetched by the application; model inference is sent only to the configured Ollama service.

## Quick start with Docker

Requirements: Docker Compose, an NVIDIA driver, and NVIDIA Container Toolkit for GPU passthrough. For CPU-only development, remove `gpus: all` from the `llm` service.

```sh
cp .env.example .env
docker compose up --build -d
docker compose exec llm ollama pull qwen2.5:3b
```

Open <http://localhost:8000> and click **Test with Sample ADR**. Ollama model downloads happen once and are kept in the `ollama` volume. The app container depends on Ollama being started; if inference is not ready yet, wait for the model pull to finish and submit again.

## Local development

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```sh
cp .env.example .env
uv sync
ollama serve
ollama pull qwen2.5:3b
uv run uvicorn app.main:app --reload
```

For host-based local development, set `OLLAMA_BASE_URL=http://localhost:11434` in `.env`. Visit <http://localhost:8000>.

## Configuration and GPU scaling

All runtime model and concurrency choices come from environment variables:

| Setting | Laptop PoC | Example cloud profile |
| --- | --- | --- |
| `MODEL_NAME` | `ollama_chat/qwen2.5:3b` | `ollama_chat/qwen2.5:32b` |
| `MAX_CONCURRENCY` | `1` | `6` |
| `OLLAMA_NUM_PARALLEL` | `1` | `6` |
| `OLLAMA_CONTEXT_LENGTH` | `4096` | `8192` (adjust for GPU memory) |

The example cloud values are commented in `.env.example`. Set the matching values in `.env` and provision Ollama with enough GPU memory for the selected model and parallel requests. No application code changes are needed. The configured semaphore gates section reviews; the holistic pass always finishes first. Use a matching `OLLAMA_NUM_PARALLEL` so Ollama can serve the configured amount of work.

## Add an evaluator

1. Add `skills/<name>/SKILL.md` with review criteria and output guidance.
2. Register its section label in `REQUIRED_SECTIONS` in `app/evaluator.py` if it is a required ADR section. Existing rubric directories are selected by normalized section name; unmapped document sections use `skills/general_section/SKILL.md`.
3. Ensure its Markdown heading is split by the parser and update the sample ADR if useful.

When a required top-level section is absent, routing checks indexed `###` headings: `Background` and `Issue` can supply Context, while `Implications` can supply Consequences. If no matching top-level or nested heading has non-empty content, the evaluator returns a deterministic 0/100 fail without calling the model. Section prompts receive only the document title and target section; they do not include holistic findings.

Each evaluator uses the strict `Evaluation` schema: integer score from 0 to 100, status (`pass`, `needs_work`, or `fail`), and lists of strengths, issues, and suggestions. Keep grading criteria specific and evidence-based in `skills/` Markdown. Python handles heading parsing and rubric routing, while evaluator guidance stays in Markdown.

## API

`POST /api/evaluate` accepts `{ "url": "https://host/path/document.md" }`. The built-in sample is selected with `{ "url": "sample://adr" }` (the UI button uses this value). The response contains the document title/source, one holistic evaluation, and one result for each required section. Remote URLs must use HTTP or HTTPS and resolve to public addresses; fetches are size-limited by `MAX_DOCUMENT_BYTES`.

Markdown ingestion lives in `app/markdown.py`, separate from fetching and evaluation so another parser can later supply the same `{ full_text, sections, subsections }` shape.
