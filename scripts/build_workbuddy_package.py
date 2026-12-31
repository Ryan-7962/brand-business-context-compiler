from __future__ import annotations

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


PACKAGE_DIRECTORY = "brand-business-context-compiler"
ARCHIVE_FILENAME = "brand-business-context-compiler-workbuddy.zip"
# Explicit allowlist, in archive order. Never copy whole source directories.
PACKAGE_FILES = {
    "SKILL.md": "SKILL.md",
    "schemas/agent_neutral_wiki.schema.md": "references/agent_neutral_wiki.schema.md",
    "prompts/10_compile_agent_neutral_wiki.md": "references/compile_agent_neutral_wiki.md",
    "prompts/compile_once.md": "references/compile_once.md",
    "prompts/reading.md": "references/reading.md",
    "scripts/check_binding.py": "scripts/check_binding.py",
    "scripts/check_native.py": "scripts/check_native.py",
}


def build_workbuddy_package(repo_root: Path, output_dir: Path) -> Path:
    """Build the standalone Skill from the repository's prompts and schema."""
    root = repo_root.resolve()
    files = {}
    for source, target in PACKAGE_FILES.items():
        path = root / source
        if not path.is_file() or path.resolve() != path:
            raise ValueError(f"Expected a regular Skill source: {source}")
        text = path.read_text(encoding="utf-8")
        if not text.strip():
            raise ValueError(f"Empty Skill source: {source}")
        if source == "SKILL.md":
            for local, packaged in PACKAGE_FILES.items():
                text = text.replace(f"]({local})", f"]({packaged})")
        elif source == "prompts/10_compile_agent_neutral_wiki.md":
            text = text.replace("](../schemas/agent_neutral_wiki.schema.md)", "](agent_neutral_wiki.schema.md)")
        files[target] = text.encode("utf-8")

    output_dir.mkdir(parents=True, exist_ok=True)
    archive = output_dir / ARCHIVE_FILENAME
    with ZipFile(archive, "w") as package:
        for target, data in files.items():
            # Fixed timestamp and file mode keep identical builds reproducible.
            entry = ZipInfo(f"{PACKAGE_DIRECTORY}/{target}")
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            package.writestr(entry, data, compress_type=ZIP_DEFLATED)
    return archive


def main() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    archive = build_workbuddy_package(repo_root, repo_root / "dist")
    print(archive)


if __name__ == "__main__":
    main()
