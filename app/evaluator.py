import asyncio
import re
import uuid
from pathlib import Path

from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from app.config import Settings
from app.markdown import MarkdownDocument
from app.models import Evaluation, EvaluateResponse, SectionResult

APP_NAME = "vogon_document_evaluator"
USER_ID = "web-user"
RUBRICS = Path(__file__).resolve().parents[1] / "skills"
REQUIRED_SECTIONS = ("Context", "Decision", "Consequences")


def _rubric(name: str) -> str:
    return (RUBRICS / name / "SKILL.md").read_text(encoding="utf-8")


def _agent(name: str, rubric_name: str, model: LiteLlm, section: str | None = None,
           section_text: str | None = None, document_title: str = "",
           full_text: str | None = None) -> LlmAgent:
    target = (f"Evaluate the complete ADR.\nFULL MARKDOWN:\n{full_text or ''}" if section is None else (
        f"Document title: {document_title}\nEvaluate only the {section!r} section."
        f"\nSECTION TEXT:\n{section_text or '(missing section)'}"
    ))
    return LlmAgent(
        name=name,
        model=model,
        description=f"Evaluates {name.replace('_', ' ')} using its Markdown rubric.",
        instruction=(
            "You are a careful Architecture Decision Record evaluator. Follow this rubric:\n"
            f"{_rubric(rubric_name)}\n\n"
            f"DOCUMENT INPUT:\n{target}\n\n"
            "Return only a result that satisfies the supplied JSON schema. Scores range from 0 to 100. "
            "Use pass for 80–100, needs_work for 50–79, and fail for 0–49. "
            "Ground every issue and suggestion in the supplied text."
        ),
        output_schema=Evaluation,
        output_key=f"eval_{section.lower().replace(' ', '_')}" if section else "holistic",
        include_contents="none",
    )


async def _run_agent(session_service: InMemorySessionService, session_id: str,
                     agent: LlmAgent, prompt: str) -> Evaluation:
    runner = Runner(agent=agent, app_name=APP_NAME, session_service=session_service)
    content = types.Content(role="user", parts=[types.Part(text=prompt)])
    async for _ in runner.run_async(user_id=USER_ID, session_id=session_id, new_message=content):
        pass
    session = await runner.session_service.get_session(
        app_name=APP_NAME, user_id=USER_ID, session_id=session_id
    )
    raw = session.state.get(agent.output_key) if session else None
    if isinstance(raw, Evaluation):
        return raw
    if isinstance(raw, dict):
        return Evaluation.model_validate(raw)
    if isinstance(raw, str):
        return Evaluation.model_validate_json(raw)
    raise ValueError(f"Evaluator {agent.name} did not return a valid structured result")


async def evaluate_document(document: MarkdownDocument, source: str, settings: Settings) -> EvaluateResponse:
    session_service = InMemorySessionService()
    session_id = str(uuid.uuid4())
    await session_service.create_session(app_name=APP_NAME, user_id=USER_ID, session_id=session_id)
    model = LiteLlm(model=settings.model_name, api_base=settings.ollama_base_url)
    holistic_agent = _agent("holistic_evaluator", "holistic", model, full_text=document.full_text)
    holistic = await _run_agent(session_service, session_id, holistic_agent, "Evaluate the complete ADR.")

    # Match headings case-insensitively while preserving canonical card labels.
    normalize = lambda value: re.sub(r"\s+", " ", value.strip()).casefold()
    actual = {normalize(key): value for key, value in document.sections.items()}
    synonym_targets = {
        "background": "context", "issue": "context", "implications": "consequences",
    }
    nested = {normalize(key): value for key, value in document.subsections.items()}
    semaphore = asyncio.Semaphore(settings.max_concurrency)

    async def evaluate_section(section: str) -> SectionResult:
        async with semaphore:
            key = section.casefold()
            text = actual.get(key, "")
            if not text:
                aliases = [alias for alias, target in synonym_targets.items() if target == key]
                text = next((nested[alias] for alias in aliases if nested.get(alias)), "")
            if not text and key in nested:
                text = nested[key]
            if not text:
                return SectionResult(
                    section=section, score=0, status="fail", strengths=[],
                    issues=[f"The {section} section is missing or empty."],
                    suggestions=[f"Add a non-empty {section} section to the ADR."],
                )
            rubric_name = key if (RUBRICS / key / "SKILL.md").is_file() else "general_section"
            agent_name = re.sub(r"[^a-z0-9_]+", "_", key).strip("_") or "section"
            agent = _agent(
                f"{agent_name}_evaluator", rubric_name, model, section, text,
                document_title=document.title,
            )
            result = await _run_agent(session_service, session_id, agent, "Evaluate the supplied section.")
            return SectionResult(section=section, **result.model_dump())

    labels = list(REQUIRED_SECTIONS)
    for heading in document.sections:
        if heading.casefold() not in {label.casefold() for label in labels}:
            labels.append(heading)
    section_results = await asyncio.gather(*(evaluate_section(name) for name in labels))
    return EvaluateResponse(
        title=document.title,
        source=source,
        holistic=holistic,
        sections=section_results,
    )
