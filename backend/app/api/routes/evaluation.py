from typing import Any

from fastapi import APIRouter

from app.api.deps import AdminStaff, SettingsDep
from app.core.errors import ForbiddenError, NotFoundError
from app.services.ai.evaluation import read_comparison, run_evaluation
from app.services.ai.providers import MockProvider

router = APIRouter(prefix="/evaluation", tags=["evaluation"])


@router.post("/run")
def run(settings: SettingsDep, _: AdminStaff) -> dict[str, Any]:
    """Demo only: an offline mock rehearsal. Paid live runs are CLI-only (eval/evaluation.py)."""
    if settings.is_production or not settings.enable_eval_api:
        raise ForbiddenError("Evaluation API is disabled. Set ENABLE_EVAL_API=true in the demo.")
    return run_evaluation(settings, provider=MockProvider(settings.llm_model))


@router.get("/results")
def results(settings: SettingsDep, _: AdminStaff) -> dict[str, Any]:
    comparison = read_comparison(settings.results_dir)
    if comparison is None:
        raise NotFoundError("No evaluation results yet. Run eval/evaluation.py first.")
    return comparison
