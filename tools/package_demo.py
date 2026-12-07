"""Build a small Windows demo ZIP from an explicit source allowlist.

The archive intentionally excludes runtime data, local credentials, model caches,
datasets, databases, test artifacts, and large checkpoints.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import zipfile


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_ROOT = "BoneScope-Chatbot-Demo"
ROOT_FILES = (
    ".env.example", ".gitignore", "README_DEMO_VI.md",
    "requirements_api.txt", "requirements_rag.txt",
)
REQUIRED_RAG_DATA = (
    "corpus.jsonl", "source_lock.json", "sources.json",
    "retrieval_config.json", "evidence_config.json",
)
TOOLS = ("chatbot_doctor.py", "run_chatbot.py", "package_demo.py")
SCRIPTS = (
    "08_start_chatbot.bat", "09_check_chatbot.bat", "10_setup_chatbot.bat",
    "11_setup_demo.bat",
)
REFERENCES = ("PROMPT_INJECTION_MITIGATIONS_VI.md",)
STATIC_SUFFIXES = {".html", ".js", ".css", ".svg"}
OMITTED = [
    ".env and API keys", "SQLite databases and journals", "uploaded/user images and datasets",
    "logs and test/evaluation artifacts", "rag/index and downloaded embedding assets",
    "model checkpoints and BTXRD source images", ".git, .venv, and node_modules",
]


def digest(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def included_files() -> list[Path]:
    selected: set[Path] = set()

    def add(relative: str) -> None:
        path = ROOT / relative
        if not path.is_file():
            raise FileNotFoundError(f"Required package file is missing: {relative}")
        selected.add(path)

    for relative in ROOT_FILES:
        add(relative)
    for relative in TOOLS:
        add(f"tools/{relative}")
    for relative in SCRIPTS:
        add(f"scripts/{relative}")
    for relative in REFERENCES:
        add(f"docs/reference/{relative}")
    for relative in REQUIRED_RAG_DATA:
        add(f"rag/data/{relative}")

    excluded_directories = {"tests", "__pycache__", ".pytest_cache", "source_cache", "index", "models"}
    for base in (ROOT / "bonescope", ROOT / "rag"):
        for path in base.rglob("*.py"):
            relative_parts = path.relative_to(ROOT).parts
            if any(part in excluded_directories for part in relative_parts):
                continue
            selected.add(path)
    for path in (ROOT / "rag/demo_web").iterdir():
        if path.is_file() and path.suffix.lower() in STATIC_SUFFIXES:
            selected.add(path)

    safe = []
    for path in selected:
        relative = path.relative_to(ROOT)
        parts = {part.lower() for part in relative.parts}
        name = path.name.lower()
        if (name == ".env" or name.startswith(".env.") and name != ".env.example"
                or any(part in {".git", ".venv", "node_modules", "__pycache__", "tests",
                               "source_cache", "index", "models"} for part in parts)
                or path.suffix.lower() in {".db", ".sqlite", ".sqlite3", ".log", ".pyc", ".pt", ".pth"}
                or name.endswith(("-wal", "-shm", "-journal"))):
            raise ValueError(f"Unsafe path entered package allowlist: {relative}")
        safe.append(path)
    return sorted(safe, key=lambda item: item.relative_to(ROOT).as_posix().casefold())


def build_archive(output: Path, *, force: bool = False) -> dict:
    output = output.expanduser().resolve()
    if output.exists() and not force:
        raise FileExistsError(f"Output exists; pass --force to overwrite: {output}")
    files = included_files()
    manifest = {
        "package": ARCHIVE_ROOT,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "chatbot and local RAG demo source; medical answer readiness remains false",
        "omitted": OMITTED,
        "files": [{"path": path.relative_to(ROOT).as_posix(), "sha256": digest(path),
                   "size_bytes": path.stat().st_size} for path in files],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    temp_output = output.with_name(output.name + ".tmp")
    try:
        with zipfile.ZipFile(temp_output, "w", compression=zipfile.ZIP_DEFLATED,
                             compresslevel=6) as archive:
            for path in files:
                relative = path.relative_to(ROOT).as_posix()
                archive.write(path, f"{ARCHIVE_ROOT}/{relative}")
            archive.writestr(
                f"{ARCHIVE_ROOT}/PACKAGE_MANIFEST.json",
                json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            )
        with zipfile.ZipFile(temp_output, "r") as archive:
            names = archive.namelist()
            if archive.testzip() is not None:
                raise ValueError("ZIP integrity check failed")
            if any(name == f"{ARCHIVE_ROOT}/.env" or "/data/external_datasets/" in name
                   or "/rag/index/" in name or "/rag/models/" in name
                   or name.endswith((".db", ".sqlite", ".sqlite3", ".pt", ".pth"))
                   for name in names):
                raise ValueError("Refusing to emit an archive containing local runtime or model data")
        temp_output.replace(output)
    finally:
        temp_output.unlink(missing_ok=True)
    return {"output": str(output), "file_count": len(files) + 1,
            "archive_bytes": output.stat().st_size, "sha256": digest(output)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=ROOT / "dist" / "BoneScope-Chatbot-Demo.zip")
    parser.add_argument("--force", action="store_true", help="overwrite an existing output archive")
    args = parser.parse_args(argv)
    result = build_archive(args.output, force=args.force)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
