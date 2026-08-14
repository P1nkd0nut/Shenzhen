from __future__ import annotations

import argparse
import re
import zipfile
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent
REPO_DIR = PROJECT_DIR.parent
FIXED_ZIP_TIME = (2026, 8, 14, 0, 0, 0)
SECRET_PATTERN = re.compile(rb"sk-[A-Za-z0-9_-]{20,}")

REPO_ROOT_FILES = {".gitignore"}
PROJECT_ROOT_FILES = {
    ".env.example",
    "README.md",
    "report.md",
    "requirements.txt",
    "pytest.ini",
    "Run Tests.cmd",
    "Start.cmd",
    "package_submission.py",
}
BACKEND_FILES = {
    "__init__.py",
    "agent.py",
    "llm_client.py",
    "main.py",
    "models.py",
    "storage.py",
    "tool_executor.py",
    "tools.py",
    "customer_memories.json",
}
FRONTEND_FILES = {"index.html", "style.css"}
WORKFLOW_FILES = {"assignment1-tests.yml"}


def allowed_sources() -> list[Path]:
    sources = [REPO_DIR / name for name in REPO_ROOT_FILES]
    sources.extend(PROJECT_DIR / name for name in PROJECT_ROOT_FILES)
    sources.extend(PROJECT_DIR / "agent-backend" / name for name in BACKEND_FILES)
    sources.extend(PROJECT_DIR / "agent-frontend" / name for name in FRONTEND_FILES)
    sources.extend(
        path
        for path in (PROJECT_DIR / "tests").glob("*.py")
        if path.name == "conftest.py" or path.name.startswith("test_")
    )
    sources.extend(
        REPO_DIR / ".github" / "workflows" / name for name in WORKFLOW_FILES
    )
    return sorted(sources, key=lambda path: path.relative_to(REPO_DIR).as_posix())


def _validate_source(path: Path) -> bytes:
    if not path.is_file():
        raise FileNotFoundError(f"Required submission file is missing: {path}")
    if path.is_symlink():
        raise ValueError(f"Symbolic links are not allowed in the submission: {path}")
    resolved = path.resolve()
    if not resolved.is_relative_to(REPO_DIR.resolve()):
        raise ValueError(f"Submission file escapes the repository: {path}")
    data = path.read_bytes()
    if SECRET_PATTERN.search(data):
        raise ValueError(f"Possible API key found in allowlisted file: {path}")
    return data


def build_submission(output: str | Path | None = None) -> Path:
    output_path = Path(output) if output is not None else (
        PROJECT_DIR / "dist" / "assignment1_submission.zip"
    )
    if not output_path.is_absolute():
        output_path = PROJECT_DIR / output_path
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(
        output_path,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=9,
    ) as archive:
        for source in allowed_sources():
            data = _validate_source(source)
            archive_name = source.relative_to(REPO_DIR).as_posix()
            info = zipfile.ZipInfo(archive_name, date_time=FIXED_ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            info.create_system = 3
            archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)

    return output_path.resolve()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build the clean, deterministic Assignment 1 submission ZIP."
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional output path (default: dist/assignment1_submission.zip)",
    )
    args = parser.parse_args()
    result = build_submission(args.output)
    print(f"Created {result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
