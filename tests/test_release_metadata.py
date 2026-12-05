from pathlib import Path
import re
import tomllib


ROOT = Path(__file__).resolve().parents[1]


def test_release_version_metadata_is_consistent():
    with (ROOT / "pyproject.toml").open("rb") as stream:
        project = tomllib.load(stream)

    version = project["project"]["version"]
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)rc(\d+)\.post(\d+)", version)
    assert match, f"Unexpected release version format: {version}"
    major, minor, patch, rc, post = match.groups()
    release = f"{major}.{minor}.{patch} RC{rc}.{int(post)}"

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    workflow = (ROOT / ".github/workflows/bootstrap-rc44.yml").read_text(encoding="utf-8")
    builder = (ROOT / "crear_ejecutable_windows.bat").read_text(encoding="utf-8")

    assert readme.startswith(f"# MediaRename {release}\n")
    assert re.search(
        rf"^## {re.escape(version)} — RC{rc}.{int(post)}(?:\s|\()",
        changelog,
        flags=re.MULTILINE,
    )
    assert f"name: MediaRename RC{rc}.{int(post)} CI y empaquetado Windows" in workflow
    assert f"MediaRename {release} - Compilador para Windows x64" in builder
