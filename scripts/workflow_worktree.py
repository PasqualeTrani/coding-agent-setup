"""Create and finish the linked checkouts owned by the developer workflow."""

import os
from pathlib import Path
import shlex
import shutil
import subprocess

import workflow_git as git


MARKER = "workflow-worktree"


def open_terminal(tree):
    print(f"Worktree ready. To enter it manually: cd {shlex.quote(str(tree))}", flush=True)
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return
    launcher = shutil.which("xdg-terminal-exec")
    if launcher:
        command = [launcher, "--"]
    elif launcher := shutil.which("x-terminal-emulator"):
        command = [launcher, "-e"]
    else:
        return
    # Pass the path as an argument so terminal servers also receive it.
    command += ["env", f"WORKFLOW_SESSION_TREE={tree}", "bash", "--rcfile",
                str(tree / "scripts/worktree.bash"), "-i"]
    terminal = subprocess.Popen(command, cwd=tree, start_new_session=True, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        if terminal.wait(timeout=0.3):
            print("The terminal launcher failed. Use the directory printed above.")
    except subprocess.TimeoutExpired:
        pass  # Some emulators stay in the foreground for the entire session.


def create(name, base):
    # The new checkout will run the committed workflow, including its Bash startup file.
    if not git.output("ls-tree", "--name-only", "HEAD", "--", "scripts/worktree.bash"):
        raise SystemExit(f"Commit the worktree workflow on {base} before creating a linked checkout.")
    main = next(iter(git.worktrees()))
    root = main.parent / "worktrees"
    tree = root / name
    containers = (root / part for part in Path(name).parents)
    if tree.resolve() != tree or any((parent / ".git").exists() for parent in containers):
        raise SystemExit(f"Choose a worktree path outside existing checkouts: {tree}")
    # Reserve the leaf even when two neighboring repositories share this directory.
    tree.mkdir(parents=True)
    try:
        git.run("worktree", "add", "--detach", tree, "HEAD")
    except subprocess.CalledProcessError:
        if tree.is_dir() and not any(tree.iterdir()):
            tree.rmdir()
        raise
    try:
        (tree / ".starter-tools").symlink_to(Path(".starter-tools").resolve(), target_is_directory=True)
        git.path(MARKER, tree).write_text(name)
        git.create_branch(name, base, tree)
    except (OSError, subprocess.CalledProcessError):
        if not git.output("branch", "--show-current", cwd=tree):
            git.run("worktree", "remove", tree)
        raise
    open_terminal(tree)


def require_clean_destination(target, tree):
    if git.dirty(tree) or git.path("MERGE_HEAD", tree).exists():
        raise SystemExit(f"Finish the changes on {target} in {tree}, then rerun make integrate.")


def destination_checkout(target, destination):
    """Check that the local branch can advance and return its checkout and tip."""
    tip = git.local_tip(target)
    if tip and not git.is_ancestor(tip, destination):
        raise SystemExit(f"Reconcile local {target} with origin/{target}, then rerun make integrate.")
    for tree, ref in git.worktrees().items():
        if ref == f"refs/heads/{target}":
            require_clean_destination(target, tree)
            return tree, tip
    return None, tip


def update_destination(target, destination):
    tree, tip = destination_checkout(target, destination)
    if tree is not None:
        with git.locked(git.path("workflow.lock", tree)):
            if git.output("branch", "--show-current", cwd=tree) != target:
                raise SystemExit(f"The checkout for {target} changed. Rerun make integrate.")
            require_clean_destination(target, tree)
            git.run("merge", "--ff-only", "--no-autostash", "--no-overwrite-ignore", destination, cwd=tree)
    elif tip:
        # A local fetch enforces fast-forward and Git's checked-out branch guard.
        git.run("fetch", "--no-tags", "--no-write-fetch-head", ".", f"{destination}:refs/heads/{target}")
    else:
        git.run("branch", "--track", target, f"origin/{target}")


def finish(release, destination):
    tree = Path.cwd()
    main = next(iter(git.worktrees()))
    if tree == main or not git.path(MARKER).is_file():
        raise SystemExit("Select the linked worktree created for this branch.")
    update_destination(release.target, destination)
    if git.output("rev-parse", "HEAD") != release.tip:
        print(f"Preserved {tree}: its HEAD has additional work.")
        return
    if not git.delete_remote_branch(release.source, release.tip):
        return
    git.run("switch", "--detach", "--no-overwrite-ignore", release.tip)
    if git.delete_local_branch(release.source, release.tip):
        # Git removes the checkout-specific recovery journal along with the checkout.
        git.run("-c", "status.showUntrackedFiles=all", "worktree", "remove", tree, cwd=main)


def integration_source(managed, pending):
    source = git.output("branch", "--show-current")
    # Cleanup can be retried after detaching HEAD to delete the published branch.
    if not source and pending and managed == pending.source and git.output("rev-parse", "HEAD") == pending.tip:
        source = pending.source
    if not source or (managed and source != managed):
        raise SystemExit(f"Select {managed or 'a work branch'} before integrating.")
    return source
