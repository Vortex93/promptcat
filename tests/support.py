"""Run the native executable in an isolated fixture, never the installed copy."""
import atexit
import os
from pathlib import Path
import subprocess
import tempfile

if "PROMPTCAT_BIN" in os.environ:
    BINARY = Path(os.environ["PROMPTCAT_BIN"]).resolve()
else:
    build = tempfile.TemporaryDirectory()
    atexit.register(build.cleanup)
    BINARY = Path(build.name, "promptcat.exe" if os.name == "nt" else "promptcat")
    subprocess.run(["blood", "build", "--dev", "-o", BINARY], check=True, cwd=Path(__file__).resolve().parents[1])


def promptcat(root, *args, success=True, **kwargs):
    result = subprocess.run([BINARY, *args], cwd=root, capture_output=True, timeout=10, **kwargs)
    if result.returncode != (0 if success else 1):
        raise AssertionError(f"{args} returned {result.returncode}: {result.stderr!r}")
    return result
