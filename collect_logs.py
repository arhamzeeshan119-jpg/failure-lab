"""
Triggers the failure-lab Jenkins job once per failure mode, waits for it to finish and saves the
console log of every failed build into  <out>/<label>/<mode>__b<build>.txt  (ready for the analyzer).

Needs only Python 3 (no extra packages).

Example (PowerShell):
  python collect_logs.py --token YOUR_JENKINS_API_TOKEN --repeat 3 --out ..\\analyzer-starter\\data\\real

Get the token in Jenkins: click your user name (top right) > Security > API Token > Add new token.
First run the job once with "Build Now" so Jenkins creates the FAILURE_MODE parameter.
"""
import argparse, base64, csv, json, os, sys, time, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
MODES = json.load(open(os.path.join(HERE, "modes.json")))


def call(url, auth, method="GET", timeout=60):
    req = urllib.request.Request(url, method=method, data=b"" if method == "POST" else None)
    req.add_header("Authorization", "Basic " + base64.b64encode(auth.encode()).decode())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, dict(r.headers), r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode("utf-8", errors="replace")


def run_build(a, mode):
    base, job = a.url.rstrip("/"), a.job
    st, hdr, body = call(f"{base}/job/{job}/buildWithParameters?FAILURE_MODE={urllib.parse.quote(mode)}", a.auth, "POST")
    if st not in (200, 201):
        hint = {401: "Wrong user or API token.", 403: "Not allowed: check the user/token.", 404: "Job name not found (use --job).",
                400: "The job has no FAILURE_MODE parameter yet: click Build Now once, then refresh the job page."}.get(st, "")
        sys.exit(f"Could not start build (HTTP {st}). {hint}\n{body[:200]}")
    queue = hdr.get("Location") or hdr.get("location")
    t0 = time.time()
    number = None
    while number is None:                                        # waiting in the queue
        if time.time() - t0 > a.timeout: raise TimeoutError("queue timeout")
        st, _, body = call(queue.rstrip("/") + "/api/json", a.auth)
        if st == 200:
            d = json.loads(body)
            if d.get("cancelled"): return None, "CANCELLED", ""
            if d.get("executable"): number = d["executable"]["number"]; break
        time.sleep(a.poll)
    while True:                                                  # waiting for the build to finish
        if time.time() - t0 > a.timeout: raise TimeoutError(f"build #{number} timeout")
        st, _, body = call(f"{base}/job/{job}/{number}/api/json?tree=building,result", a.auth)
        if st == 200:
            d = json.loads(body)
            if not d.get("building") and d.get("result"): result = d["result"]; break
        time.sleep(a.poll)
    st, _, log = call(f"{base}/job/{job}/{number}/consoleText", a.auth)
    return number, result, log


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://localhost:9090")
    ap.add_argument("--job", default="failure-lab")
    ap.add_argument("--user", default="admin")
    ap.add_argument("--token", required=True, help="Jenkins API token")
    ap.add_argument("--repeat", type=int, default=2, help="runs per mode (default 2)")
    ap.add_argument("--flaky-repeat", type=int, default=6, help="runs per flaky mode, because only some runs fail (default 6)")
    ap.add_argument("--modes", default="", help="comma list of modes (default all)")
    ap.add_argument("--labels", default="", help="comma list of labels to collect (default all)")
    ap.add_argument("--out", default=os.path.join(HERE, "logs"), help="output folder (use ..\\analyzer-starter\\data\\real)")
    ap.add_argument("--poll", type=float, default=3.0)
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--no-hint", action="store_true", help="do not add the same-commit history hint to flaky logs")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(); a.auth = f"{a.user}:{a.token}"

    modes = [m for m in (a.modes.split(",") if a.modes else MODES) if m in MODES]
    if a.labels: modes = [m for m in modes if MODES[m]["label"] in a.labels.split(",")]
    reps = {m: (a.flaky_repeat if MODES[m]["label"] == "flaky_test" else a.repeat) for m in modes}
    plan = [m for r in range(max(reps.values(), default=0)) for m in modes if r < reps[m]]     # round-robin
    print(f"{len(plan)} builds planned for {len(modes)} modes (about {len(plan)*1.5:.0f}-{len(plan)*3:.0f} minutes)")
    if a.dry_run: return
    os.makedirs(a.out, exist_ok=True)
    meta_path = os.path.join(a.out, "collection_meta.csv"); new = not os.path.exists(meta_path)
    meta = open(meta_path, "a", newline="", encoding="utf-8"); w = csv.writer(meta)
    if new: w.writerow(["time", "mode", "label", "build", "result", "file"])

    results = {}      # mode -> list of (result, path)
    print("baseline passing build (mode none)...")
    n, res, _ = run_build(a, "none"); print(f"  build #{n}: {res}")
    if res != "SUCCESS":
        sys.exit("The passing baseline build did not pass. Fix the job first (open its Console Output), otherwise every log would be wrong.")
    saved = {}
    try:
        collect(a, plan, results, saved, w, meta)
    except KeyboardInterrupt:
        print("\nStopped by Ctrl+C. Logs saved so far are kept.")
    except SystemExit as e:
        print(e)
    finally:
        finish(a, results, saved, meta)


def collect(a, plan, results, saved, w, meta):
    bad_in_a_row = [0]
    for i, mode in enumerate(plan, 1):
        label = MODES[mode]["label"]
        n, res, log = run_build(a, mode)
        path = ""
        if log and ("inject: pattern not found" in log or "Unknown FAILURE_MODE" in log):
            res = "BAD_INJECT"        # the failure was not applied correctly: never save it under a label
        elif log and ("GitException" in log or "[Pipeline] Start of Pipeline" not in log):
            res = "BAD_SCM"           # Jenkins could not even fetch the repo (network down): not a real example of this mode
        if res in ("BAD_INJECT", "BAD_SCM"):
            bad_in_a_row[0] += 1
            if bad_in_a_row[0] >= 3:
                raise SystemExit("\n3 broken builds in a row (network or GitHub problem?). Stopping. Check: docker exec jenkins curl -sI https://github.com")
        else:
            bad_in_a_row[0] = 0
        if res not in ("SUCCESS", "BAD_INJECT", "BAD_SCM") and log:
            os.makedirs(os.path.join(a.out, label), exist_ok=True)
            path = os.path.join(a.out, label, f"{mode}__b{n}.txt")
            open(path, "w", encoding="utf-8").write(log)
            saved[label] = saved.get(label, 0) + 1
        results.setdefault(mode, []).append((res, path))
        w.writerow([time.strftime("%Y-%m-%d %H:%M:%S"), mode, label, n, res, path]); meta.flush()
        print(f"[{i}/{len(plan)}] {mode:20s} build #{n}: {res:10s} {'saved' if path else 'not saved'}")


def finish(a, results, saved, meta):
    if not a.no_hint:        # what the analyzer's history database would add: this test passed on the same commit
        for mode, rs in results.items():
            if MODES[mode]["label"] == "flaky_test" and any(r == "SUCCESS" for r, _ in rs):
                for r, p in rs:
                    if p: open(p, "a", encoding="utf-8").write("\nNOTE: same test passed on another run of this same commit\n")
    meta.close()
    print("\nSaved failed logs per category:", saved)
    flaky_never = [m for m, rs in results.items() if MODES[m]["label"] == "flaky_test" and not any(p for _, p in rs)]
    if flaky_never: print("Flaky modes that never failed (run again with --modes", ",".join(flaky_never) + "):")
    print("Next: python src/train.py   (in analyzer-starter)")


if __name__ == "__main__":
    main()
