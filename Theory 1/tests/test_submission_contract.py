from __future__ import annotations

import hashlib
import importlib.util
import re
import subprocess
import sys
import zipfile
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = PROJECT_DIR.parent


def test_report_matches_the_implemented_agent_and_has_no_local_links() -> None:
    report = (PROJECT_DIR / "report.md").read_text(encoding="utf-8")

    assert "file:///" not in report
    assert "alice.j@example.com" not in report
    assert "FILL BEFORE SUBMISSION" in report
    for tool_name in (
        "query_inventory",
        "get_customer_history",
        "calculate_quote",
        "fetch_customer_memories",
        "remember_customer_fact",
        "create_support_ticket",
    ):
        assert f"`{tool_name}`" in report
    for status in (
        "completed",
        "failed",
        "blocked",
        "incomplete",
        "confirmation_required",
    ):
        assert f"`{status}`" in report


def test_report_cites_primary_research_and_official_engineering_sources() -> None:
    report = (PROJECT_DIR / "report.md").read_text(encoding="utf-8")

    for source in (
        "https://openreview.net/forum?id=WE_vluYUL-X",
        "https://api-docs.deepseek.com/guides/tool_calls/",
        "https://docs.pydantic.dev/latest/concepts/models/",
        "https://fastapi.tiangolo.com/tutorial/testing/",
        "https://genai.owasp.org/resource/securing-agentic-applications-guide-1-0/",
        "https://github.com/ethz-spylab/agentdojo",
    ):
        assert source in report


def test_readme_has_one_click_and_manual_paths_for_both_runtime_modes() -> None:
    readme = (PROJECT_DIR / "README.md").read_text(encoding="utf-8")

    assert "Start.cmd" in readme
    assert "Run Tests.cmd" in readme
    assert "AGENT_MODE=demo" in readme
    assert "AGENT_MODE=llm" in readme
    assert "RUN_LIVE_TESTS=1" in readme
    assert "package_submission.py" in readme
    assert "Enable for this page" in readme
    assert "X-DeepSeek-API-Key" in readme
    assert "not stored" in readme.lower()
    assert "page refresh" in readme.lower()
    assert "Start.cmd does not override" in readme


def test_local_secrets_runtime_files_and_packages_are_ignored() -> None:
    gitignore = (REPO_DIR / ".gitignore").read_text(encoding="utf-8")

    assert ".env" in gitignore
    assert "!.env.example" in gitignore
    assert "dist/" in gitignore
    assert "**/runtime/" in gitignore


def load_packager():
    path = PROJECT_DIR / "package_submission.py"
    spec = importlib.util.spec_from_file_location("assignment_packager", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_submission_zip_is_deterministic_and_allowlisted(tmp_path: Path) -> None:
    packager = load_packager()
    first = packager.build_submission(tmp_path / "first.zip")
    second = packager.build_submission(tmp_path / "second.zip")

    assert hashlib.sha256(first.read_bytes()).digest() == hashlib.sha256(
        second.read_bytes()
    ).digest()
    with zipfile.ZipFile(first) as archive:
        names = set(archive.namelist())
        assert {
            ".gitignore",
            "Theory 1/README.md",
            "Theory 1/report.md",
            "Theory 1/requirements.txt",
            "Theory 1/.env.example",
            "Theory 1/package_submission.py",
            "Theory 1/agent-backend/agent.py",
            "Theory 1/agent-frontend/index.html",
            "Theory 1/tests/test_llm_client_protocol.py",
            "Theory 1/tests/test_demo_scenarios.py",
            ".github/workflows/assignment1-tests.yml",
        }.issubset(names)

        forbidden_fragments = (
            "__pycache__",
            ".pytest_cache",
            ".venv",
            "runtime/",
            "slides_extracted",
            ".pptx",
            ".log",
            "test_react_agent.py",
            "test_memory_features.py",
            "test_edge_cases.py",
        )
        assert not any(
            fragment in name.lower()
            for name in names
            for fragment in forbidden_fragments
        )
        assert not any(
            name.endswith(".env") and not name.endswith(".env.example")
            for name in names
        )

        secret_pattern = re.compile(rb"sk-[A-Za-z0-9_-]{20,}")
        for name in names:
            assert not secret_pattern.search(archive.read(name)), name


def test_extracted_submission_satisfies_packaged_gitignore_contract(
    tmp_path: Path,
) -> None:
    packager = load_packager()
    archive_path = packager.build_submission(tmp_path / "submission.zip")
    extracted = tmp_path / "extracted"
    with zipfile.ZipFile(archive_path) as archive:
        archive.extractall(extracted)

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "tests/test_submission_contract.py::test_local_secrets_runtime_files_and_packages_are_ignored",
        ],
        cwd=extracted / "Theory 1",
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stdout + result.stderr
