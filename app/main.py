from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.evaluator import evaluate_document
from app.fetcher import SAMPLE_URL, fetch_markdown
from app.markdown import parse_markdown
from app.models import EvaluateRequest, EvaluateResponse

ROOT = Path(__file__).resolve().parents[1]
app = FastAPI(title="Vogon ADR Evaluator", version="0.1.0")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@app.get("/", include_in_schema=False)
async def index() -> FileResponse:
    return FileResponse(ROOT / "static" / "index.html")


@app.post("/api/evaluate", response_model=EvaluateResponse)
async def evaluate(request: EvaluateRequest) -> EvaluateResponse:
    settings = get_settings()
    markdown, source = await fetch_markdown(request.url.strip(), settings)
    if not markdown.strip():
        raise HTTPException(422, "The Markdown document is empty.")
    document = parse_markdown(markdown, fallback_title="Untitled ADR" if request.url == SAMPLE_URL else "Remote ADR")
    try:
        return await evaluate_document(document, source, settings)
    except Exception as exc:
        raise HTTPException(502, f"Evaluation failed. Check that Ollama is running and the model is available. {exc}") from exc
