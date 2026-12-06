"""Git queries and guarded branch updates used by the Make workflow."""

from contextlib import contextmanager
import fcntl
import os
import shlex
import subprocess
from pathlib import Path


def run(*args, cwd=None):
    subprocess.run(["git", *args], cwd=cwd, check=True)


def output(*args, cwd=None):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).rstrip("\n")


def path(name, cwd=None):
    return Path(output("rev-parse", "--path-format=absolute", "--git-path", name, cwd=cwd))


@contextmanager
def locked(lock_path):
    with lock_path.open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        yield


def current_branch():
    branch = output("branch", "--show-current")
    if not branch:
        raise SystemExit("Select a branch before running this command.")
    return branch


def remote_refs(*refs):
    lines = output("ls-remote", "--refs", "origin", *refs).splitlines()
    return {ref: oid for oid, ref in (line.split("\t") for line in lines)}


def starting_branch(name, channels):
    base = current_branch()
    if base not in channels:
        raise SystemExit("Select main, quality or development before creating a work branch.")
    if not name or name in channels or output("check-ref-format", "--branch", name) != name:
        raise SystemExit("Supply a valid, available work branch name.")
    ref = f"refs/heads/{name}"
    local_refs = output("for-each-ref", "--format=%(refname)", "refs/heads").splitlines()
    for existing in [*local_refs, *remote_refs("refs/heads/*")]:
        if ref == existing or ref.startswith(existing + "/") or existing.startswith(ref + "/"):
            raise SystemExit(f"The name {name} conflicts with the existing branch {existing}.")
    return base


def create_branch(name, base, cwd=None):
    run("switch", "--no-track", "-c", name, cwd=cwd)
    args = ["config", "--local", f"branch.{name}.workflowBase", base]
    try:
        run(*args, cwd=cwd)
    except subprocess.CalledProcessError:
        retry = shlex.join(["git", *args])
        raise SystemExit(f"Created {name} in {cwd or Path.cwd()}. Record its base with {retry}.") from None


def recorded_base(branch):
    return output("config", "--local", "--default", "main", "--get", f"branch.{branch}.workflowBase")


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


def dirty(cwd=None):
    return output("status", "--porcelain", "--untracked-files=all", "--ignore-submodules=none", cwd=cwd)


def worktrees():
    """Map checkout paths to their full branch refs, in Git's main-worktree-first order."""
    records = subprocess.check_output(["git", "worktree", "list", "--porcelain", "-z"])
    result = {}
    for record in os.fsdecode(records).rstrip("\0").split("\0\0"):
        location, *attributes = record.split("\0")
        branch = next((field.removeprefix("branch ") for field in attributes if field.startswith("branch ")), None)
        result[Path(location.removeprefix("worktree "))] = branch
    return result


def fetch_destination(target):
    ref = f"refs/remotes/origin/{target}"
    run("fetch", "--tags", "origin", f"+refs/heads/{target}:{ref}")
    return output("rev-parse", ref)


def merge_destination(source, target, base):
    if is_ancestor("HEAD", base):
        raise SystemExit(f"{source} has no new commits to integrate into {target}.")
    try:
        run("merge", "--ff", "--no-commit", "--no-autostash", "--no-overwrite-ignore", base)
    except subprocess.CalledProcessError:
        if output("ls-files", "--unmerged"):
            raise SystemExit(f"Resolve conflicts on {source}, git add each resolution, run "
                             f"make commit-push, then make integrate {target}.") from None
        raise
    if path("MERGE_HEAD").exists():
        run("commit", "-m", f"chore: merge {target} into {source}")
    tip = output("rev-parse", "HEAD")
    run("push", "--no-follow-tags", "origin", f"{tip}:refs/heads/{source}")
    return tip


def release_confirmed(release, destination):
    tag = f"refs/tags/{release.tag}"
    if remote_refs(tag).get(tag) == release.commit:
        if is_ancestor(release.commit, destination):
            return True
        raise SystemExit(f"Origin's {release.tag} is outside {release.target}. Inspect its history.")
    if is_ancestor(release.commit, destination):
        raise SystemExit(f"Origin's {release.target} contains the release but its tag differs.")
    return False


def select_destination(target, destination):
    tip = local_tip(target)
    if tip and not is_ancestor(tip, destination):
        raise SystemExit(f"Reconcile local {target} with origin/{target}, then rerun make integrate {target}.")
    if tip:
        run("switch", "--no-overwrite-ignore", target)
    else:
        run("switch", "--no-overwrite-ignore", "--track", "-c", target, f"origin/{target}")
    run("merge", "--ff-only", "--no-overwrite-ignore", destination)


def delete_remote_branch(branch, expected_tip):
    ref = f"refs/heads/{branch}"
    remote = remote_refs(ref).get(ref)
    if remote and remote != expected_tip:
        print(f"Preserved {branch}: origin has additional work.")
        return False
    if remote:
        run("push", "--no-follow-tags", f"--force-with-lease={ref}:{expected_tip}", "origin", f":{ref}")
    return True


def delete_local_branch(branch, expected_tip):
    ref = f"refs/heads/{branch}"
    local = local_tip(branch)
    if local:
        if local != expected_tip or ref in worktrees().values():
            print(f"Preserved local {branch}: its tip changed or it is checked out.")
            return False
        # Compare and delete in a single ref transaction.
        run("update-ref", "--no-deref", "-d", ref, expected_tip)
    section = f"branch.{branch}"
    keys = output("config", "--local", "--name-only", "--list").splitlines()
    if any(key.rsplit(".", 1)[0] == section for key in keys):
        run("config", "--local", "--remove-section", section)
    return True
