"""Git operations behind the repository's Make commands."""

import fcntl
import json
import os
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import asdict, dataclass
from pathlib import Path

from commitizen.exceptions import ExitCode

import workflow_git as git


CHANNELS = {"main": None, "quality": "rc", "development": "alpha"}
CZ = Path(".starter-tools/bin/cz").absolute()


def new_branch(name):
    if git.current_branch() not in CHANNELS:
        raise SystemExit("Select main, quality or development before creating a work branch.")
    if not name or name in CHANNELS or git.output("check-ref-format", "--branch", name) != name:
        raise SystemExit("Supply a valid, available work branch name.")
    ref = f"refs/heads/{name}"
    for existing in git.remote_refs("refs/heads/*"):
        if ref == existing or ref.startswith(existing + "/") or existing.startswith(ref + "/"):
            raise SystemExit(f"The name {name} is already in use on origin.")
    git.run("switch", "--no-track", "-c", name)


def commit_push():
    branch = git.current_branch()
    if git.output("ls-files", "--unmerged"):
        raise SystemExit("Resolve the conflicts and git add each resolved file before make commit-push.")
    merging = git.path("MERGE_HEAD").exists()
    if merging or git.dirty():
        git.require_hooks()
        git.run("add", "-A")
        message = os.environ.get("m")
        if message is not None:
            git.run("commit", "-m", message)
        else:
            # A resolved merge can have exactly the same tree as its first parent.
            extra = ["--", "--allow-empty"] if merging else []
            subprocess.run([CZ, "commit", *extra], check=True)
    ref = f"refs/heads/{branch}"
    tracking = [] if git.output("for-each-ref", "--format=%(upstream)", ref) else ["--set-upstream"]
    git.run("push", "--no-follow-tags", *tracking, "origin", f"{ref}:{ref}")


def require_clean():
    if git.dirty() or git.path("MERGE_HEAD").exists():
        raise SystemExit("Finish the local changes with make commit-push before integrating.")


def fetch_destination(target):
    ref = f"refs/remotes/origin/{target}"
    git.run("fetch", "--tags", "origin", f"+refs/heads/{target}:{ref}")
    return git.output("rev-parse", ref)


def merge_destination(source, target, base):
    if git.is_ancestor("HEAD", base):
        raise SystemExit(f"{source} has no new commits to integrate into {target}.")
    try:
        git.run("merge", "--ff", "--no-commit", "--no-autostash", "--no-overwrite-ignore", base)
    except subprocess.CalledProcessError:
        if git.output("ls-files", "--unmerged"):
            raise SystemExit(f"Resolve conflicts on {source}, git add each resolution, run "
                             f"make commit-push, then make integrate {target}.") from None
        raise
    if git.path("MERGE_HEAD").exists():
        git.run("commit", "-m", f"chore: merge {target} into {source}")
    tip = git.output("rev-parse", "HEAD")
    git.run("push", "--no-follow-tags", "origin", f"{tip}:refs/heads/{source}")
    return tip


def configured_version(tree):
    return tomllib.loads((tree / ".cz.toml").read_text())["tool"]["commitizen"]["version"]


def bump_release(tree, target):
    args = [CZ, "bump", "--yes", "--changelog", "--version-files-only"]
    if channel := CHANNELS[target]:
        args.extend(["--prerelease", channel])
    if channel == "alpha" and "-rc." in configured_version(tree):
        # SemVer cannot move an RC back to alpha on the same base version.
        args.extend(["--increment-mode", "exact", "--allow-no-commit"])
    result = subprocess.run(args, cwd=tree)
    if result.returncode in (ExitCode.NO_INCREMENT, ExitCode.NO_COMMITS_FOUND):
        subprocess.run([*args, "--increment", "PATCH"], cwd=tree, check=True)
    else:
        result.check_returncode()
    tag = f"v{configured_version(tree)}"
    # Format the generated file before the regular commit hooks review it.
    subprocess.run([tree / ".starter-tools/bin/qlty", "fmt", "--no-progress", "--", "CHANGELOG.md"],
                   cwd=tree, check=True)
    git.run("add", "--", ".cz.toml", "CHANGELOG.md", cwd=tree)
    git.run("commit", "-m", f"chore(release): {tag}", cwd=tree)
    return tag


@dataclass
class Release:
    source: str
    tip: str
    target: str
    commit: str
    tag: str


def publish(source, tip, target, base, journal):
    with tempfile.TemporaryDirectory() as directory:
        tree = Path(directory) / "release"
        git.run("worktree", "add", "--detach", tree, base)
        try:
            git.run("merge", "--no-ff", "--no-commit", tip, cwd=tree)
            (tree / ".starter-tools").symlink_to(Path(".starter-tools").resolve(), target_is_directory=True)
            git.require_hooks(tree)
            git.run("commit", "-m", f"chore: merge {source} into {target}", cwd=tree)
            tag = bump_release(tree, target)
            commit = git.output("rev-parse", "HEAD", cwd=tree)
            release = Release(source, tip, target, commit, tag)
            # Record the intended transaction before contacting origin. A lost
            # response or interrupted cleanup can then be reconciled against Git.
            draft = journal.with_suffix(".tmp")
            draft.write_text(json.dumps(asdict(release)))
            draft.replace(journal)
            ref = f"refs/heads/{target}"
            git.run(
                "push", "--atomic", "--no-follow-tags", f"--force-with-lease={ref}:{base}",
                f"--force-with-lease=refs/tags/{tag}:", "origin",
                f"{commit}:{ref}", f"{commit}:refs/tags/{tag}",
            )
            return release
        finally:
            git.run("worktree", "remove", "--force", tree)


def confirmed(release, destination):
    tag = f"refs/tags/{release.tag}"
    if git.remote_refs(tag).get(tag) == release.commit:
        if git.is_ancestor(release.commit, destination):
            return True
        raise SystemExit(f"Origin's {release.tag} is outside {release.target}. Inspect its history.")
    if git.is_ancestor(release.commit, destination):
        raise SystemExit(f"Origin's {release.target} contains the release but its tag differs.")
    return False


def finish(release, destination, journal):
    require_clean()
    try:
        git.select_destination(release.target, destination)
        git.delete_work_branch(release.source, release.tip)
    except (subprocess.CalledProcessError, OSError):
        print(f"Origin confirmed {release.tag}. Rerun make integrate {release.target} to finish cleanup.",
              file=sys.stderr)
        raise
    journal.unlink()
    print(f"Integrated {release.source} into {release.target} as {release.tag}.")


def integrate(target):
    if target not in CHANNELS:
        raise SystemExit("Choose main, quality or development as the integration destination.")
    destination = fetch_destination(target)
    require_clean()
    source = git.current_branch()
    journal = git.path("workflow-release.json")
    if journal.exists():
        pending = Release(**json.loads(journal.read_text()))
        if target != pending.target or source not in (pending.source, pending.target):
            raise SystemExit(f"Resume make integrate {pending.target} from {pending.source} or {pending.target}.")
        if confirmed(pending, destination):
            finish(pending, destination, journal)
            return
        journal.unlink()  # The atomic publication did not reach origin.
    if source in CHANNELS:
        raise SystemExit("Select a work branch before integrating.")
    git.require_hooks()
    tip = merge_destination(source, target, destination)
    release = publish(source, tip, target, destination, journal)
    destination = fetch_destination(target)
    if not confirmed(release, destination):
        raise SystemExit("Origin did not confirm the release. Rerun the same integration command.")
    finish(release, destination, journal)


def main():
    command, *args = sys.argv[1:]
    # Serialize Make commands sharing this checkout and its recovery journal.
    with git.path("workflow.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if command == "new_branch":
            new_branch(args[0])
        elif command == "commit-push":
            commit_push()
        elif command == "integrate":
            integrate(args[0] or "main")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
    except OSError as error:
        sys.exit(str(error))
