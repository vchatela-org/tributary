"""scripts/privacy-scan.sh on a small repository of its own: "clean" must mean
that every file was read, with every pattern."""
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "privacy-scan.sh"


@pytest.fixture()
def repo(tmp_path):
    def git(*args):
        subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "user.name=t", "-c", "user.email=t@example.com",
                        *args], cwd=tmp_path, check=True, capture_output=True)

    def scan(*args):
        return subprocess.run(["bash", "scripts/privacy-scan.sh", *args], cwd=tmp_path, capture_output=True, text=True)
    (tmp_path / "scripts").mkdir()
    shutil.copy(SCRIPT, tmp_path / "scripts")
    (tmp_path / ".github").mkdir()
    (tmp_path / ".github" / "privacy-denylist.txt").write_text("# invented\nhush-[0-9]+\n")
    (tmp_path / "notes.txt").write_text("".join(f"line {i}\n" for i in range(40)))
    git("init", "-q")
    git("add", "-A")
    git("commit", "-qm", "start")
    return tmp_path, git, scan


def test_a_clean_tree_is_clean(repo):
    _root, _git, scan = repo
    for mode in ("--worktree", "--staged", "--history"):
        assert scan(mode).returncode == 0, mode


@pytest.mark.parametrize("name", ["plain.txt", "café.txt", "with space.txt"])
def test_a_match_is_found_whatever_the_file_is_called(repo, name):
    root, git, scan = repo
    (root / name).write_text("HUSH-12\n")
    git("add", "-A")
    for mode in ("--worktree", "--staged"):
        assert scan(mode).returncode == 1, mode
    git("commit", "-qm", "it")
    assert scan("--history").returncode == 1


def test_a_file_renamed_and_edited_is_scanned_before_the_commit(repo):
    root, git, scan = repo
    git("mv", "notes.txt", "renamed.txt")
    with open(root / "renamed.txt", "a") as handle:
        handle.write("hush-12\n")
    git("add", "-A")
    assert scan("--staged").returncode == 1


def test_a_deleted_file_is_not_an_error(repo):
    _root, git, scan = repo
    git("rm", "-q", "notes.txt")
    assert scan("--staged").returncode == 0


def test_an_unreadable_pattern_fails_the_scan(repo):
    root, _git, scan = repo
    with open(root / ".github" / "privacy-denylist.txt", "a") as handle:
        handle.write("oops(\n")
    done = scan()
    assert done.returncode == 2 and "clean" not in done.stdout and "oops" not in done.stdout + done.stderr
