"""Exercise the real terminal workflow against isolated offline artifacts."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from app.core.config import REPO_ROOT
from app.services.ai.evaluation import GRADES_FILE, RUNS_DIR, run_evaluation
from tests.conftest import make_settings


@pytest.fixture
def rehearsal(tmp_path: Path):
    run = run_evaluation(make_settings(results_dir=tmp_path, llm_provider="mock"))
    return tmp_path / RUNS_DIR / run["run_id"]


def grade(run_dir: Path, answers: str, *flags: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "eval" / "evaluation.py"),
            "grade",
            "--results-dir",
            str(run_dir.parent.parent),
            *flags,
        ],
        text=True,
        input=answers,
        capture_output=True,
        timeout=15,
    )


def test_blind_grading_hides_metadata_shows_rubric_and_resumes(rehearsal: Path) -> None:
    result = grade(rehearsal, "g\n", "--blind")  # stdin closes before the second answer
    assert result.returncode == 0, result.stderr
    assert "route=" not in result.stdout and "sources=" not in result.stdout
    assert "[A]" in result.stdout and "[B]" in result.stdout
    assert "1 part coarse-ground coffee" in result.stdout
    assert "A different ratio" in result.stdout
    assert "Offline rehearsal" in result.stdout
    path = rehearsal / GRADES_FILE
    first = json.loads(path.read_text())["grades"]
    assert sum(map(len, first.values())) == 1

    resumed = grade(rehearsal, "b\nmissed the ratio\nq\n", "--blind")
    assert resumed.returncode == 0, resumed.stderr
    assert "A good/bad?" not in resumed.stdout.split("--- Q2")[0]
    assert "B good/bad?" in resumed.stdout
    scores = json.loads(path.read_text())["grades"]
    assert sorted(s["1"]["grade"] for s in scores.values()) == ["bad", "good"]
    assert "Quality status: pending" in resumed.stdout


def test_unblinded_grading_keeps_diagnostics_and_quit_creates_no_grade(rehearsal: Path) -> None:
    result = grade(rehearsal, "q\n")
    assert result.returncode == 0, result.stderr
    assert "[baseline] route=" in result.stdout and "sources=" in result.stdout
    assert not (rehearsal / GRADES_FILE).exists()


def test_resume_never_overwrites_grades_from_a_different_run(rehearsal: Path) -> None:
    path = rehearsal / GRADES_FILE
    previous = json.dumps({"run_id": "other", "grades": {}})
    path.write_text(previous)
    result = grade(rehearsal, "g\nq\n", "--blind")
    assert result.returncode != 0 and "different run" in result.stderr
    assert path.read_text() == previous
