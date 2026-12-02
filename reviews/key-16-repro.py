"""Run the KEY-16 fixture suites and publish only their exit status."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: key-16-repro.py <keydrop>")
    script = Path(os.path.abspath(sys.argv[1]))
    if not script.is_file():
        raise SystemExit("fixture tool is unavailable")
    here = Path(os.path.abspath(__file__)).parent
    tree = here.parent
    deny = ["/usr/bin/sandbox-exec", "-f", str(here / "key-16-deny.sb"),
            "-D", f"REAL_HOME={Path.home()}", "-D", f"TREE={tree}",
            "-D", f"TOOL={script}"]
    failed = False
    with tempfile.TemporaryDirectory(prefix="key-16-repro-") as scratch:
        home = Path(scratch).resolve() / "home"
        home.mkdir()
        env = {"PATH": f"{Path(sys.executable).parent}:/usr/bin:/bin", "HOME": str(home),
               "TMPDIR": str(home.parent), "PYTHONDONTWRITEBYTECODE": "1",
               "KEYDROP_UNDER_TEST": str(script)}
        for suite in ("keydrop-management-test", "keydrop-review-test"):
            try:
                proc = subprocess.run(deny + [sys.executable, str(tree / "tests" / suite)],
                                      env=env, stdin=subprocess.DEVNULL,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                      timeout=300)
                print(f"{suite}: exit {proc.returncode}")
                failed |= proc.returncode != 0
            except subprocess.TimeoutExpired:
                print(f"{suite}: timed out")
                failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
