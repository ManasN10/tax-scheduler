"""Proves that a stranger could use this repo: clones it fresh, then sets up, verifies and runs it.

Also checks the README's numbers and last line, and looks for secrets and personal paths.
"""

import os
import re
import subprocess
import sys
import tempfile
import time

import httpx

from app.config import ROOT
from scripts.server import new_database

PORT = "22130"
SECRETS = re.compile(
    r"AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{30,}"
    r"|sk-[A-Za-z0-9-]{20,}|xox[abp]-|/Users/[a-z]|/home/[a-z]"
)


def step(name: str) -> None:
    print(f"\n== {name}", flush=True)


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True, errors="replace"
    ).stdout


def main() -> int:
    step("Everything is committed")
    if git("status", "--porcelain"):
        print("Commit or remove your changes first.")
        return 1

    step("README")
    subprocess.run([sys.executable, "-m", "scripts.readme", "--check"], cwd=ROOT, check=True)
    last = (ROOT / "README.md").read_text().rstrip().splitlines()
    if last[-3] != "## AI assistance":
        print("The AI assistance note must be the last thing in README.md.")
        return 1

    step("Secrets and personal paths, in every commit")
    own = "scripts/release_check.py"
    history = git("log", "-p", "--all", "--format=", "--", ".", f":!{own}", ":!*lock*")
    added = [line for line in history.splitlines() if line.startswith("+")]
    leaks = [line[:120] for line in added if SECRETS.search(line)]
    if leaks:
        print("\n".join(leaks[:5]))
        return 1
    print("None found.")

    # Settings from this folder's .env must not reach the copy.
    skip = {
        "DATABASE_URL",
        "SESSION_SECRET",
        "VITE_API_URL",
        "MAKEFLAGS",
        "MAKELEVEL",
        "MFLAGS",
        "VIRTUAL_ENV",
    }
    env = {k: v for k, v in os.environ.items() if k not in skip}
    with tempfile.TemporaryDirectory(prefix="tax-scheduler-") as folder:
        step("Fresh clone")
        subprocess.run(["git", "clone", "-q", str(ROOT), folder], check=True)
        for target in ("setup", "verify"):
            step(f"make {target}")
            subprocess.run(["make", target], cwd=folder, env=env, check=True)
        step("make demo")
        database = new_database("release")
        demo = subprocess.Popen(
            ["make", "demo", f"API_PORT={PORT}", f"DATABASE_URL={database}"],
            cwd=folder,
            env=env,
            start_new_session=True,
        )
        try:
            for _ in range(120):
                time.sleep(0.5)
                try:
                    clinic = httpx.get(f"http://localhost:{PORT}/clinic").json()
                    page = httpx.get(f"http://localhost:{PORT}/").text
                    break
                except httpx.HTTPError:
                    continue
            else:
                print("The demo never answered.")
                return 1
        finally:
            os.killpg(demo.pid, 15)
            demo.wait(20)
        if not clinic["loaded"] or "Tax Site Scheduler" not in page:
            print("The demo started without its sample clinic or its page.")
            return 1
    step("Release check passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
