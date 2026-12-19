"""
Checks, WITHOUT Jenkins or Docker, that each failure mode really produces the expected failure.
Needs: node + npm, python + pytest.   Run:  python selftest.py            (about 1-3 minutes)
Modes that need Docker/Jenkins (marked local=false in modes.json) are skipped here.
"""
import json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
MODES = json.load(open(os.path.join(HERE, "modes.json")))
SKIP = {"node_modules", "dist", ".git", "logs", "__pycache__", ".pytest_cache"}
# Run Jest straight from this folder's node_modules (no symlink needed, works on Windows without admin).
# Paths are quoted because folders like "New folder" contain spaces.
JEST = f'node "{os.path.join(HERE, "node_modules", "jest", "bin", "jest.js")}"'
PY = f'"{sys.executable}"'


def run(cmd, cwd, timeout=180):
    p = subprocess.run(cmd, cwd=cwd, shell=True, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def fresh(mode):
    d = tempfile.mkdtemp(prefix="lab_")
    for n in os.listdir(HERE):
        if n in SKIP: continue
        s = os.path.join(HERE, n)
        (shutil.copytree if os.path.isdir(s) else shutil.copy)(s, os.path.join(d, n))
    r = run(f'node inject.js {mode}', d)
    assert r[0] == 0, r
    return d


def check(mode):
    """returns (ok, note)"""
    info = MODES[mode]; exp = info["expect"]; d = fresh(mode)
    try:
        if mode.startswith("dc_npm"):
            rc, out = run("npm install --package-lock-only --ignore-scripts --no-audit --no-fund", d)
            return (rc != 0 and exp in out), out
        if mode.startswith("dc_pip"):
            rc, out = run(f"{PY} -m pip install --dry-run --ignore-installed --break-system-packages -r py/requirements.txt", d)
            return (rc != 0 and exp in out), out
        if mode.startswith("ft_"):                       # flaky: must both pass and fail across runs
            res = []
            for _ in range(10):
                if "_js_" in mode: rc, out = run(f"{JEST} 2>&1", d)
                else: rc, out = run(f"{PY} -m pytest -q py 2>&1", d)
                res.append(rc == 0)
                if not res[-1] and exp not in out: return False, out
                if any(res) and not all(res): break
            return (any(res) and not all(res)), f"pass/fail pattern over runs: {res}"
        if mode.startswith("inf_"):
            if mode == "inf_dns": rc, out = run("curl --fail --max-time 8 https://this-site-does-not-exist.invalid", d)
            elif mode == "inf_conn_refused": rc, out = run("curl --fail --max-time 8 http://localhost:9", d)
            elif mode == "inf_tool_missing": rc, out = run("vercell --version", d)
            low = out.lower()
            ok = exp.lower() in low or (mode == "inf_tool_missing" and "is not recognized" in low)   # Windows wording
            return (rc != 0 and ok), out
        # test / build / module modes: run node tests, node build, python tests in order
        for cmd in (f"{JEST} 2>&1", "node build.js 2>&1", f"{PY} -m pytest -q py 2>&1"):
            rc, out = run(cmd, d)
            if rc != 0: return (exp in out), out
        return False, "no step failed"
    finally:
        shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    if not os.path.exists(os.path.join(HERE, "node_modules", "jest", "bin", "jest.js")):
        sys.exit("Jest is not installed here. Run  npm install  in this folder first.")
    only = sys.argv[1:] or [m for m, i in MODES.items() if i["local"]]
    bad = []
    for m in only:
        ok, out = check(m)
        print(f"{'OK  ' if ok else 'FAIL'} {m:20s} {MODES[m]['label']:22s} expect: {MODES[m]['expect']}")
        if not ok: bad.append(m); print("     ", out.strip().replace("\n", " | ")[:300])
    print("\nskipped (need Docker/Jenkins):", ", ".join(m for m, i in MODES.items() if not i["local"]))
    print("ALL GOOD" if not bad else f"PROBLEMS: {bad}"); sys.exit(1 if bad else 0)

