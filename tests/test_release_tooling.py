"""The release's shell tools parse, and agree on the archive they build and document."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = [
    "tools/release/apt_publish.sh",
    "tools/release/fetch_release_deb.sh",
    "tools/release/make_apt_signing_key.sh",
    "tests/package/test_apt_archive.sh",
]
POOL = "pool/main/s/samba-sysvol-pull"
PUBLIC_KEY = "hardensamba-samba-sysvol-pull.gpg"
REPOSITORY = "HardenSamba/Harden-Box-For-Samba-AD-Sysvol-Replication"
ADDRESS = "https://hardensamba.github.io/Harden-Box-For-Samba-AD-Sysvol-Replication/apt"
SOURCE_LINE = f"deb [signed-by=/usr/share/keyrings/{PUBLIC_KEY}] {ADDRESS} trixie main"


# The text of one file of the repository.
def text(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


# Every release script is valid POSIX sh: only CI or the owner runs most of them.
@pytest.mark.parametrize("script", SCRIPTS)
def test_the_release_scripts_parse(script: str) -> None:
    result = subprocess.run(["sh", "-n", str(ROOT / script)],
                            capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr


# The workflow, the publisher and the CI test put the package in the same pool.
@pytest.mark.parametrize("path", [".github/workflows/apt.yml",
                                  "tools/release/apt_publish.sh",
                                  "tests/package/test_apt_archive.sh"])
def test_the_pool_is_the_same_everywhere(path: str) -> None:
    assert POOL in text(path)


# The archive lives in apt/ beside the project page, and the key the workflow
# publishes there is the one the installation steps fetch, from that address,
# for the one suite the archive serves.
def test_the_documented_source_is_the_published_one() -> None:
    workflow = text(".github/workflows/apt.yml")
    assert 'apt_publish.sh "$PWD/pages/apt"' in workflow
    assert f'gpg --export "$key" > pages/apt/{PUBLIC_KEY}' in workflow
    assert "git add -A apt .nojekyll" in workflow
    assert "SUITES='trixie'\n" in text("tools/release/apt_publish.sh")
    for path in ("README.md", "docs/deployment.md"):
        assert f"{ADDRESS}/{PUBLIC_KEY}" in text(path)
        assert SOURCE_LINE in text(path)
    assert f"`{ADDRESS}`" in text("docs/release.md")


# Every release CI makes is published once approved: the release job's own token
# starts no other workflow, so ci.yml calls the archive's, and passes it the
# environment's secret, which a called workflow gets only from its caller.
def test_ci_calls_the_archive_workflow() -> None:
    ci = text(".github/workflows/ci.yml")
    assert "uses: ./.github/workflows/apt.yml" in ci
    assert "secrets: inherit" in ci
    assert "needs: [contract, test, package, archive, manual]" in ci
    assert "environment: release" in text(".github/workflows/apt.yml")
    assert "\npermissions:" not in text(".github/workflows/apt.yml")
    assert "uses: ./.github/workflows/apt.yml" in text(".github/workflows/apt-dispatch.yml")
    assert "secrets: inherit" in text(".github/workflows/apt-dispatch.yml")
    assert "'draft=false prerelease=false'" in text("tools/release/fetch_release_deb.sh")


# The setup script refuses a private repository, where the plan offers neither
# Pages nor an approved environment, never reads a failed lookup as "no
# release", and never replaces the project page.
def test_the_setup_checks_what_it_needs() -> None:
    setup = text("tools/release/make_apt_signing_key.sh")
    assert '[ "$VISIBILITY" = public ]' in setup
    assert 'absent "repos/$REPOSITORY/releases/latest"' in setup
    assert 'cp "$HERE/archive-index.html" "$START/apt/index.html"' in setup
    assert f"REPOSITORY={REPOSITORY}\n" in setup
    assert f"REPOSITORY=${{GITHUB_REPOSITORY:-{REPOSITORY}}}\n" in text(
        "tools/release/fetch_release_deb.sh")


# The README gives the fingerprint of the archive's key, so a controller can
# check the key it fetched before trusting it.
def test_the_fingerprint_is_published() -> None:
    assert "\n891FBB474EB13BDC7A70FEE631A7864558F010CC\n" in text("README.md")
    assert "not created yet" not in text("README.md")
    assert "not available yet" not in text("README.md")
