"""Install this clone's development tools and Git hooks."""

import fcntl
import hashlib
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from urllib.request import urlopen

if sys.version_info < (3, 11):
    sys.exit("Setup requires Python 3.11 or newer.")

import tomllib

TOOLS = Path(".starter-tools")
BIN = TOOLS / "bin"


def check_host():
    if platform.system() != "Linux":
        sys.exit("This installer supports Linux.")
    for program in ("git", "make"):
        if not shutil.which(program):
            sys.exit(f"Install {program} with your distribution's package manager, then rerun setup.")
    root = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip())
    if root.resolve() != Path.cwd() or Path.cwd() != Path(__file__).resolve().parents[1]:
        sys.exit("Run setup from the root of the starter's destination clone.")
    hooks_path = subprocess.run(["git", "config", "--show-origin", "--get", "core.hooksPath"],
                                capture_output=True, text=True)
    if hooks_path.returncode == 0:
        sys.exit(f"Existing core.hooksPath must be reconciled before installing hooks: {hooks_path.stdout.strip()}")
    if hooks_path.returncode != 1:
        hooks_path.check_returncode()


def install_python_tools():
    requirements = ["-r", "scripts/requirements.txt"]
    python = BIN / "python"
    if shutil.which("uv"):
        if not python.is_file():
            subprocess.run(["uv", "venv", "--python", sys.executable, TOOLS], check=True)
        subprocess.run(["uv", "pip", "install", "--python", python, *requirements], check=True)
    else:
        if not (BIN / "pip").is_file():
            subprocess.run([sys.executable, "-m", "venv", TOOLS], check=True)
        subprocess.run([python, "-m", "pip", "install", *requirements], check=True)


def qlty_target():
    machine = platform.machine()
    arch = {"x86_64": "x86_64", "aarch64": "aarch64", "arm64": "aarch64"}.get(machine)
    if not arch:
        sys.exit(f"Qlty has no supported Linux binary for {machine}.")
    libc, version = platform.libc_ver()
    use_glibc = libc == "glibc" and tuple(map(int, version.split(".")[:2])) >= (2, 38)
    return f"qlty-{arch}-unknown-linux-{'gnu' if use_glibc else 'musl'}"


def reports_version(binary, version):
    try:
        result = subprocess.run([binary, "--version"], capture_output=True, text=True)
    except OSError:
        return False
    return result.returncode == 0 and version in result.stdout.split()


def install_qlty(version):
    binary = BIN / "qlty"
    if reports_version(binary, version):
        return
    target = qlty_target()
    url = f"https://github.com/qltysh/qlty/releases/download/v{version}/{target}.tar.xz"
    # Keep a working installation in place until the replacement verifies and runs.
    with tempfile.TemporaryDirectory(dir=TOOLS) as temp:
        archive = Path(temp, "release.tar.xz")
        with urlopen(url + ".sha256", timeout=60) as response:
            expected = response.read().decode("ascii").split()[0]
        with urlopen(url, timeout=60) as response, archive.open("wb") as output:
            shutil.copyfileobj(response, output)
        with archive.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                sys.exit("Qlty release checksum mismatch. Rerun setup to download it again.")
        candidate = Path(temp, "qlty")
        with tarfile.open(archive, "r:xz") as bundle:
            with bundle.extractfile(target + "/qlty") as source, candidate.open("wb") as output:
                shutil.copyfileobj(source, output)
        candidate.chmod(0o755)
        if not reports_version(candidate, version):
            sys.exit(f"The downloaded Qlty binary could not report version {version} on this host.")
        candidate.replace(binary)


def main():
    check_host()
    lock = subprocess.check_output(["git", "rev-parse", "--git-path", "workflow.lock"], text=True).strip()
    with Path(lock).open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        install_python_tools()
        version = tomllib.loads(Path(".qlty/qlty.toml").read_text())["cli_version"]
        install_qlty(version)
        for program, args in (
            ("pre-commit", ["--version"]), ("cz", ["version"]), ("qlty", ["--version"]),
            ("pre-commit", ["validate-config"]), ("qlty", ["config", "validate"]),
            ("qlty", ["install"]), ("pre-commit", ["install-hooks"]), ("pre-commit", ["install"]),
        ):
            subprocess.run([BIN / program, *args], check=True)
    print("Setup complete. Git will run the pre-commit and commit-msg hooks.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
    except (OSError, tarfile.TarError) as error:
        sys.exit(str(error))
