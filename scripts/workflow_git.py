"""Git queries and guarded branch updates used by the Make workflow."""

import os
import subprocess
from pathlib import Path


def run(*args, cwd=None):
    subprocess.run(["git", *args], cwd=cwd, check=True)


def output(*args, cwd=None):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).rstrip("\n")


def path(name, cwd=None):
    return Path(output("rev-parse", "--path-format=absolute", "--git-path", name, cwd=cwd))


def current_branch():
    branch = output("branch", "--show-current")
    if not branch:
        raise SystemExit("Select a branch before running this command.")
    return branch


def remote_refs(*refs):
    lines = output("ls-remote", "--refs", "origin", *refs).splitlines()
    return {ref: oid for oid, ref in (line.split("\t") for line in lines)}


def local_tip(branch):
    return output("branch", "--list", "--format=%(objectname)", branch)


def is_ancestor(older, newer):
    result = subprocess.run(["git", "merge-base", "--is-ancestor", older, newer])
    if result.returncode != 1:
        result.check_returncode()
    return result.returncode == 0


def require_hooks(cwd=None):
    for stage in ("pre-commit", "commit-msg"):
        if not os.access(path("hooks/" + stage, cwd), os.X_OK):
            raise SystemExit("Install the project hooks with make setup.")


def dirty():
    return output("status", "--porcelain", "--untracked-files=all", "--ignore-submodules=none")


def select_destination(target, destination):
    tip = local_tip(target)
    if tip and not is_ancestor(tip, destination):
        raise SystemExit(f"Reconcile local {target} with origin/{target}, then rerun make integrate {target}.")
    if tip:
        run("switch", "--no-overwrite-ignore", target)
    else:
        run("switch", "--no-overwrite-ignore", "--track", "-c", target, f"origin/{target}")
    run("merge", "--ff-only", "--no-overwrite-ignore", destination)


def delete_work_branch(branch, expected_tip):
    ref = f"refs/heads/{branch}"
    remote = remote_refs(ref).get(ref)
    if remote and remote != expected_tip:
        print(f"Preserved {branch}: origin has additional work.")
        return
    if remote:
        run("push", "--no-follow-tags", f"--force-with-lease={ref}:{expected_tip}", "origin", f":{ref}")
    local = local_tip(branch)
    if not local:
        return
    if local != expected_tip or f"branch {ref}" in output("worktree", "list", "--porcelain").splitlines():
        print(f"Preserved local {branch}: its tip changed or it is checked out.")
        return
    # Compare and delete in a single ref transaction.
    run("update-ref", "--no-deref", "-d", ref, expected_tip)
    section = f"branch.{branch}"
    keys = output("config", "--local", "--name-only", "--list").splitlines()
    if any(key.rsplit(".", 1)[0] == section for key in keys):
        run("config", "--local", "--remove-section", section)
