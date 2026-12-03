"""Apply the local commit policy to Qlty's staged-path SARIF report."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote


SEVERITY = {
    "qlty:function-complexity": "error",
    "qlty:file-complexity": "warning",
    "qlty:identical-code": "error",
    "qlty:similar-code": "warning",
}


def analyze(paths, directory="."):
    report = subprocess.check_output(
        [Path(".starter-tools/bin/qlty").absolute(), "smells", "--quiet", "--sarif", "--", *paths],
        cwd=directory,
    )
    return json.loads(report)["runs"]


def git_paths(*options):
    listing = subprocess.check_output(["git", "ls-files", "-z", *options])
    return set(os.fsdecode(listing).split("\0")[:-1])


def staged_report(paths):
    if not git_paths("--others", "--exclude-standard").difference(paths):
        return analyze(paths)

    # Qlty searches the whole working directory for duplicate counterparts.
    # Keep untracked drafts out of that search without touching the author's files.
    with tempfile.TemporaryDirectory() as snapshot:
        subprocess.run(["git", "init", "--quiet", snapshot], check=True)
        # pre-commit has already isolated unstaged edits. Include explicit --files targets too.
        for name in git_paths("--cached").union(paths):
            source = Path(name)
            if source.is_symlink() or not source.is_file():
                continue
            target = Path(snapshot, name)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        return analyze(paths, snapshot)


def main(paths):
    blocked = False
    for run in staged_report(paths):
        for result in run["results"]:
            rule = result["ruleId"]
            if rule not in SEVERITY:
                continue
            severity = SEVERITY[rule]
            location = result["locations"][0]["physicalLocation"]
            path = unquote(location["artifactLocation"]["uri"])
            line = location["region"]["startLine"]
            print(f"{severity}: {path}:{line}: {rule}: {result['message']['text']}")
            blocked |= severity == "error"
    return blocked


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
