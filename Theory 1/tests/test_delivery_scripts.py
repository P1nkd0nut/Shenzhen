from __future__ import annotations

from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = PROJECT_DIR.parent


def test_windows_test_script_works_from_a_path_with_spaces() -> None:
    script = (PROJECT_DIR / "Run Tests.cmd").read_text(encoding="utf-8")

    assert 'cd /d "%~dp0"' in script
    assert "requirements.txt" in script
    assert "-m pytest -q" in script
    assert "exit /b" in script


def test_windows_start_script_leaves_runtime_mode_to_python_configuration() -> None:
    script = (PROJECT_DIR / "Start.cmd").read_text(encoding="utf-8")

    assert 'cd /d "%~dp0"' in script
    assert "set AGENT_MODE=" not in script
    assert "if not defined AGENT_MODE" not in script
    assert "Runtime mode is loaded from environment or .env" in script
    assert "-m uvicorn agent-backend.main:app" in script
    assert "--host 127.0.0.1 --port 8000" in script


def test_github_actions_runs_the_same_reproducible_suite() -> None:
    workflow = (
        REPO_DIR / ".github" / "workflows" / "assignment1-tests.yml"
    ).read_text(encoding="utf-8")

    assert "python-version: '3.11'" in workflow
    assert "working-directory: Theory 1" in workflow
    assert "pip install -r requirements.txt" in workflow
    assert "python -m pytest -q" in workflow
    assert "DEEPSEEK_API_KEY" not in workflow
