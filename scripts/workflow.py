"""Git operations behind the repository's Make commands."""

from contextlib import ExitStack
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
import workflow_worktree as worktree


CHANNELS = {"main": None, "quality": "rc", "development": "alpha"}
CZ = Path(".starter-tools/bin/cz").absolute()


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
            if git.path(worktree.MARKER).exists():
                worktree.destination_checkout(target, base)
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


def finish(release, destination, journal):
    require_clean()
    try:
        if git.path(worktree.MARKER).exists():
            worktree.finish(release, destination)
        else:
            git.select_destination(release.target, destination)
            if git.delete_remote_branch(release.source, release.tip):
                git.delete_local_branch(release.source, release.tip)
    except (subprocess.CalledProcessError, OSError):
        print(f"Origin confirmed {release.tag}. Rerun make integrate {release.target} to finish cleanup.",
              file=sys.stderr)
        raise
    journal.unlink(missing_ok=True)
    print(f"Integrated {release.source} into {release.target} as {release.tag}.")


def integration_target(target, pending, source):
    if not target:
        target = pending.target if pending else git.recorded_base(source)
    if target not in CHANNELS:
        raise SystemExit("Choose main, quality or development as the integration destination.")
    return target


def integrate(target):
    journal = git.path("workflow-release.json")
    pending = Release(**json.loads(journal.read_text())) if journal.exists() else None
    marker = git.path(worktree.MARKER)
    managed = marker.read_text() if marker.is_file() else None
    source = worktree.integration_source(managed, pending)
    target = integration_target(target, pending, source)
    destination = git.fetch_destination(target)
    require_clean()
    if pending:
        if target != pending.target or source not in (pending.source, pending.target):
            raise SystemExit(f"Resume make integrate {pending.target} from {pending.source} or {pending.target}.")
        if git.release_confirmed(pending, destination):
            finish(pending, destination, journal)
            return
        journal.unlink()  # The atomic publication did not reach origin.
    if source in CHANNELS:
        raise SystemExit("Select a work branch before integrating.")
    if managed:
        worktree.destination_checkout(target, destination)
    git.require_hooks()
    tip = git.merge_destination(source, target, destination)
    release = publish(source, tip, target, destination, journal)
    destination = git.fetch_destination(target)
    if not git.release_confirmed(release, destination):
        raise SystemExit("Origin did not confirm the release. Rerun the same integration command.")
    finish(release, destination, journal)


def main():
    command, *args = sys.argv[1:]
    # Serialize branch changes across linked checkouts. Commits in independent
    # worktrees can still run concurrently, including interactive prompts.
    with ExitStack() as locks:
        if command != "commit-push":
            common = Path(git.output("rev-parse", "--path-format=absolute", "--git-common-dir"))
            locks.enter_context(git.locked(common / "workflow-branches.lock"))
        locks.enter_context(git.locked(git.path("workflow.lock")))
        if command == "new_branch":
            git.create_branch(args[0], git.starting_branch(args[0], CHANNELS))
        elif command == "new_worktree":
            worktree.create(args[0], git.starting_branch(args[0], CHANNELS))
        elif command == "commit-push":
            commit_push()
        elif command == "integrate":
            integrate(args[0])


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
    except OSError as error:
        sys.exit(str(error))
