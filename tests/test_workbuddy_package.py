from pathlib import Path
import re
from zipfile import ZipFile

from scripts.build_workbuddy_package import build_workbuddy_package


REPO_ROOT = Path(__file__).resolve().parents[1]
PACKAGE_ROOT = "brand-business-context-compiler"
EXPECTED_FILES = [
    f"{PACKAGE_ROOT}/SKILL.md",
    f"{PACKAGE_ROOT}/references/agent_neutral_wiki.schema.md",
    f"{PACKAGE_ROOT}/references/compile_agent_neutral_wiki.md",
    f"{PACKAGE_ROOT}/references/compile_once.md",
    f"{PACKAGE_ROOT}/references/reading.md",
    f"{PACKAGE_ROOT}/scripts/check_binding.py",
    f"{PACKAGE_ROOT}/scripts/check_native.py",
]
FORBIDDEN_PATH_PARTS = (
    "examples",
    "docs",
    "src",
    "tests",
    "_private_test_runs",
    ".git",
)
FORBIDDEN_CONTENT = (
    "PRIVATE_TEST_BRAND",
    "WORKBUDDY_PRIVATE_TOKEN",
    "PRIVATE_TEST_ENV_VAR",
    "/Users/",
    "/Volumes/",
    "/home/",
    "file://",
)


def test_workbuddy_package_contains_only_public_files(tmp_path: Path) -> None:
    archive = build_workbuddy_package(REPO_ROOT, tmp_path)

    with ZipFile(archive) as package:
        names = sorted(package.namelist())
        assert package.testzip() is None
        assert all(package.read(name).strip() for name in names)

    assert names == EXPECTED_FILES
    assert all(
        forbidden_part not in name
        for name in names
        for forbidden_part in FORBIDDEN_PATH_PARTS
    )


def test_workbuddy_package_is_reproducible(tmp_path: Path) -> None:
    first = build_workbuddy_package(REPO_ROOT, tmp_path / "first")
    second = build_workbuddy_package(REPO_ROOT, tmp_path / "second")
    assert first.read_bytes() == second.read_bytes()
    with ZipFile(first) as package:
        assert all(info.date_time == (1980, 1, 1, 0, 0, 0) for info in package.infolist())


def test_all_packaged_resources_are_reachable_from_entrypoint(tmp_path: Path) -> None:
    archive = build_workbuddy_package(REPO_ROOT, tmp_path)
    with ZipFile(archive) as package:
        package.extractall(tmp_path)
    root = tmp_path / PACKAGE_ROOT
    pending = [root / "SKILL.md"]
    seen = set()
    while pending:
        path = pending.pop()
        assert path.is_relative_to(root) and path.is_file()
        if path in seen:
            continue
        seen.add(path)
        if path.suffix == ".md":
            # Inline code includes examples of links in user-generated indexes.
            text = re.sub(r"`[^`\n]*`", "", path.read_text(encoding="utf-8"))
            for target in re.findall(r"\]\(([^)]+)\)", text):
                pending.append((path.parent / target).resolve())
    assert sorted(path.relative_to(tmp_path).as_posix() for path in seen) == EXPECTED_FILES


def test_workbuddy_package_preserves_wiki_contract_and_helpers(tmp_path: Path) -> None:
    archive = build_workbuddy_package(REPO_ROOT, tmp_path)
    with ZipFile(archive) as package:
        for source, target in (
            ("schemas/agent_neutral_wiki.schema.md", "references/agent_neutral_wiki.schema.md"),
            ("prompts/compile_once.md", "references/compile_once.md"),
            ("prompts/reading.md", "references/reading.md"),
            ("scripts/check_binding.py", "scripts/check_binding.py"),
            ("scripts/check_native.py", "scripts/check_native.py"),
        ):
            assert package.read(f"{PACKAGE_ROOT}/{target}").decode("utf-8") == (
                REPO_ROOT / source
            ).read_text(encoding="utf-8")


def test_workbuddy_prompt_escalates_only_compilation_blockers(tmp_path: Path) -> None:
    archive = build_workbuddy_package(REPO_ROOT, tmp_path)
    with ZipFile(archive) as package:
        guide = package.read(f"{PACKAGE_ROOT}/references/compile_agent_neutral_wiki.md").decode("utf-8")
        schema = package.read(f"{PACKAGE_ROOT}/references/agent_neutral_wiki.schema.md").decode("utf-8")
    assert "](agent_neutral_wiki.schema.md)" in guide
    assert "一般缺项留在知识页" in guide
    assert "Do not add generic caveats" in schema


def test_workbuddy_package_excludes_sensitive_content_and_absolute_paths(tmp_path: Path) -> None:
    archive = build_workbuddy_package(REPO_ROOT, tmp_path)

    with ZipFile(archive) as package:
        content = "\n".join(package.read(name).decode("utf-8") for name in package.namelist())

    assert all(forbidden_text not in content for forbidden_text in FORBIDDEN_CONTENT)
