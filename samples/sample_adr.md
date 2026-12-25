# Use a Local Ollama Model for ADR Evaluation

**Status:** Accepted  
**Date:** 2026-12-25

## Context

We need a repeatable way to review Architecture Decision Records before they are shared with the engineering group. Today, feedback depends on who happens to review a document, and reviewers often discover missing trade-offs late in a design discussion.

The service must keep submitted design documents inside our infrastructure. The first deployment runs on a laptop with an NVIDIA Quadro P2000 and 4 GB of VRAM. It should remain useful when Ollama is unavailable, although automated scoring will require the model service. Documents are Markdown and use Context, Decision, and Consequences headings. A single review may take longer than a human expects, so the interface must show progress rather than appear frozen.

We prefer a small number of dependencies and want to adjust model size and evaluator concurrency through deployment configuration. The initial prototype does not need accounts, stored history, or collaborative editing.

## Decision

We will build a FastAPI application that fetches a Markdown document, splits it at level-two headings, and runs an overall ADR evaluator followed by one evaluator for each required section. Evaluator instructions live in separate Markdown rubric files loaded at runtime. Each evaluator returns a validated score, status, strengths, issues, and suggestions.

The prototype will use Google ADK with LiteLLM connected to Ollama. On the laptop, requests will run one evaluator at a time using `qwen2.5:3b`. The concurrency limit and model name will be environment settings so a larger GPU host can use a larger model and more concurrent section reviews. The browser will receive one assembled JSON report and display it without saving document contents.

## Consequences

The team gets consistent, rubric-based feedback and can revise evaluation guidance without changing application code. Running inference locally keeps document contents off a hosted model API. The sample ADR makes the flow usable without locating a remote Markdown document.

The small laptop model may miss subtle architectural risks or produce uneven scores. Running evaluators sequentially also makes a full review slower. We will treat results as review prompts, not as approval gates, and tune rubrics against real ADRs before relying on scores for process decisions.

Ollama adds a model download and GPU runtime requirement, and the laptop's VRAM limits model size and throughput. Fetching remote documents introduces network availability and untrusted input concerns; the service will limit response size and reject local or private network destinations. The prototype will not retain reports, so users must save any feedback they want to keep.
