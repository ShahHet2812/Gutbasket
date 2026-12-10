from typing import Any

from fastapi import APIRouter

from app.api.deps import SettingsDep
from app.core.errors import ForbiddenError, NotFoundError
from app.services.ai.evaluation import read_comparison, run_evaluation

router = APIRouter(prefix="/evaluation", tags=["evaluation"])


@router.post("/run")
def run(settings: SettingsDep) -> dict[str, Any]:
    """Development only: runs all 15 questions through both versions (30 LLM calls max)."""
    if settings.app_env == "production" or not settings.enable_eval_api:
        raise ForbiddenError("Evaluation API is disabled. Set ENABLE_EVAL_API=true in development.")
    return run_evaluation(settings)


@router.get("/results")
def results(settings: SettingsDep) -> dict[str, Any]:
    comparison = read_comparison(settings.results_dir)
    if comparison is None:
        raise NotFoundError("No evaluation results yet. Run eval/evaluation.py first.")
    return comparison
