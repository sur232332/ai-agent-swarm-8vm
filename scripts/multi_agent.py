"""Architect -> (coder | tester in parallel git worktrees) -> merge -> pytest -> fixer.
Prompt may contain repo:owner/name to work on a public GitHub repository.
Usage: multi_agent.py work_dir output_prefix"""
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import gemini

WORK, OUT = Path(sys.argv[1]), sys.argv[2]
VM, PROMPT = int(os.environ["VM_ID"]), os.environ["PROMPT_TASK"]
STYLES = ["the simplest design that works", "performance", "robust input validation and errors", "a clean reusable API",
          "a functional style with small pure functions", "easy extension", "minimal memory use", "readability for beginners"]
SAFE = {k: v for k, v in os.environ.items() if k not in ("GEMINI_API_KEY", "HF_TOKEN", "GITHUB_TOKEN")}
stats = {"raw_chars": 0, "sent_chars": 0}


def sh(*cmd, cwd, check=True, **kw):
    r = subprocess.run(cmd, cwd=cwd, env=SAFE, text=True, capture_output=True, **kw)
    if check and r.returncode:
        sys.exit(f"{' '.join(map(str, cmd))} failed:\n{r.stdout}{r.stderr}")
    return r


def commit(cwd, message):
    sh("git", "add", "-A", cwd=cwd)
    sh("git", "commit", "-q", "--allow-empty", "-m", message, cwd=cwd)


def tzero(name, text):
    """Signatures instead of bodies for files an agent only needs to know about."""
    stats["raw_chars"] += len(text)
    small = text
    if name.endswith((".py", ".js", ".ts", ".tsx", ".cs")):
        try:
            r = subprocess.run(["tzero", "--pipe", name], input=text, env=SAFE, text=True, capture_output=True, timeout=60)
            if r.returncode == 0 and 0 < len(r.stdout.strip()) < len(text):
                small = r.stdout
        except (OSError, subprocess.TimeoutExpired):
            pass
    stats["sent_chars"] += len(small)
    return small


def write_files(root, files, allowed=None):
    done = []
    for name, text in files.items():
        path = (root / name).resolve()
        if not path.is_relative_to(root.resolve()) or ".git" in Path(name).parts:
            print("rejected path:", name)
            continue
        if allowed and not allowed(name):
            print("outside this agent's files:", name)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(text))
        done.append(name)
    if not done:
        sys.exit("an agent returned no usable files")
    return done


def is_test(name):
    return Path(name).name.startswith("test_") or Path(name).name == "conftest.py"


def tracked(root):
    names = sh("git", "ls-files", cwd=root).stdout.split("\n")
    return [n for n in names if n and (root / n).is_file() and (root / n).stat().st_size < 60000]


def context(root, limit=60000):
    text = ""
    for n in tracked(root):
        try:
            text += f"\n### {n}\n{tzero(n, (root / n).read_text())}\n"
        except UnicodeDecodeError:
            continue
        if len(text) > limit:
            break
    return text[:limit]


shutil.rmtree(WORK, ignore_errors=True)
repo = WORK / "main"
WORK.mkdir(parents=True)
m = re.search(r"\brepo:([\w.-]+/[\w.-]+)", PROMPT)
if m:
    sh("git", "clone", "-q", "--depth", "1", f"https://github.com/{m[1]}.git", str(repo), cwd=WORK)
else:
    repo.mkdir()
    sh("git", "init", "-q", "-b", "main", cwd=repo)
sh("git", "config", "user.name", f"swarm-vm-{VM}", cwd=repo)
sh("git", "config", "user.email", "swarm@users.noreply.github.com", cwd=repo)
if not m:
    (repo / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n")
    commit(repo, "base")
base = sh("git", "rev-parse", "HEAD", cwd=repo).stdout.strip()

existing = context(repo) if m else ""
plan = gemini.ask(
    f"Task: {PROMPT}\nTeam {VM} of 8; design priority: {STYLES[VM - 1]}.\n" + (f"Existing repository (compressed):\n{existing}\n" if existing else "") +
    "You are the architect. Use Python 3.12 and the standard library only"
    + (" unless the repository already uses another language" if m else "") + ". Return "
    '{"files": [paths to create or change], "interface": "exact modules, functions, signatures, behaviour and edge cases that both a coder and an independent tester need"}.', as_json=True)
contract = json.dumps(plan, ensure_ascii=False)
print("plan:", contract[:1500], flush=True)


def agent(role):
    tree = WORK / role
    sh("git", "worktree", "add", "-q", "-b", f"agent/{role}", str(tree), base, cwd=repo)
    job = {"coder": "Write the implementation files (no tests).",
           "tester": "Write pytest files named test_*.py in the repository root that check the contract. Do not write the implementation."}[role]
    files = gemini.ask(f"Task: {PROMPT}\nContract:\n{contract}\n{existing}\n{job}\nReturn a JSON object mapping each file path to its complete content.", as_json=True)
    done = write_files(tree, files, (lambda n: not is_test(n)) if role == "coder" else is_test)
    commit(tree, f"{role}: {', '.join(done)}"[:200])
    print(role, "wrote", done, flush=True)


with ThreadPoolExecutor(2) as pool:
    list(pool.map(agent, ("coder", "tester")))
for role in ("coder", "tester"):
    sh("git", "merge", "-q", "--no-edit", f"agent/{role}", cwd=repo)


def run_tests():
    try:
        r = sh(sys.executable, "-m", "pytest", "-q", "--maxfail=10", cwd=repo, check=False, timeout=300)
        return r.returncode == 0, (r.stdout + r.stderr)[-6000:]
    except subprocess.TimeoutExpired:
        return False, "tests did not finish within 300 s"


ok, log = run_tests()
rounds = 0
while not ok and rounds < 3:
    rounds += 1
    print(f"tests failed, fix round {rounds}\n{log[-1500:]}", flush=True)
    changed = [n for n in sh("git", "diff", "--name-only", base, "HEAD", cwd=repo).stdout.split("\n") if n and n != ".gitignore"]
    full = "".join(f"\n### {n}\n{(repo / n).read_text()}\n" for n in changed)
    files = gemini.ask(f"Task: {PROMPT}\nContract:\n{contract}\nFiles:\n{full}\npytest output:\n{log}\n"
                       "Fix the cause. Change a test only if it contradicts the contract; never delete or weaken tests to pass. "
                       "Return a JSON object mapping each changed file path to its complete new content.", as_json=True)
    commit_files = write_files(repo, files)
    commit(repo, f"fixer round {rounds}: {', '.join(commit_files)}"[:200])
    ok, log = run_tests()

Path(OUT + "_changes.patch").write_text(sh("git", "diff", base, "HEAD", cwd=repo).stdout)
sh("git", "archive", "--format=zip", "-o", str(Path(OUT + "_project.zip").resolve()), "HEAD", cwd=repo)
report = {"vm": VM, "priority": STYLES[VM - 1], "tests_passed": ok, "fix_rounds": rounds, "tzero": stats,
          "history": sh("git", "log", "--format=%h %an %s", f"{base}..HEAD", cwd=repo).stdout.splitlines(), "test_output": log[-2000:]}
Path(OUT + "_report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False))
print(json.dumps(report, indent=1, ensure_ascii=False))
sys.exit(0 if ok else 1)
