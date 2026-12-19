# failure-lab: a project that produces real CI failure logs on demand

You need many REAL failed-build logs, in five categories, to evaluate the analyzer. This project has a
Jenkins pipeline with a build parameter **FAILURE_MODE**. Pick a mode, click build, and Jenkins fails in a
specific, realistic way. A script can do it hundreds of times for you and save every log in the right folder.

```
Build with Parameters (FAILURE_MODE = dc_npm_etarget)
   -> Checkout -> Prepare Workspace (applies the failure to the workspace copy) -> Check External Services
   -> Node Install -> Node Test -> Node Build -> Python Install -> Python Test -> Build Docker Image
```
Nothing is committed: the failure is applied only inside the Jenkins workspace, and the log never mentions
the mode name, so the analyzer cannot "cheat".

## 1. What gets generated (37 failure modes)
| Category | Modes | What they are |
|---|---|---|
| test_failure (7) | tf_js_add, tf_js_multiply, tf_js_even, tf_js_evens, tf_js_throws, tf_py_assert, tf_py_exception | wrong results in JavaScript (Jest) and Python (pytest) |
| build_error (7) | be_js_paren, be_js_end, be_js_token, be_js_ref, be_py_paren, be_py_indent, be_docker_typo | syntax errors, undefined names, bad indentation, Dockerfile typo |
| dependency_conflict (8) | dc_npm_etarget, dc_npm_404, dc_npm_eresolve, dc_pip_nodist, dc_pip_badver, dc_pip_conflict, dc_py_module, dc_node_module | missing/non-existent/conflicting packages and modules |
| flaky_test (5) | ft_js_random, ft_js_timing, ft_js_clock, ft_py_random, ft_py_timing | tests that pass or fail at random on identical code |
| infrastructure_issue (10) | inf_dns, inf_conn_timeout, inf_conn_refused, inf_tool_missing, inf_credentials, inf_stage_timeout, inf_node_heap, inf_container_oom, inf_registry, inf_bad_image | network, missing tools/credentials, timeouts, out-of-memory, registry/image problems |
To see each one verified on your PC (needs Node and Python with pytest): run `npm install`, then `python selftest.py`.

## 2. Set up (once)
1. Make sure Jenkins and Docker Desktop are running (`docker exec jenkins docker --version` prints a version).
2. Unzip, then create a NEW public GitHub repo `failure-lab` and push:
       git init
       git add .
       git commit -m "failure lab"
       git branch -M main
       git remote add origin https://github.com/YOUR-USERNAME/failure-lab.git
       git push -u origin main
3. Jenkins: New Item > `failure-lab` > Pipeline > Pipeline script from SCM > Git > your repo URL (ends with .git),
   Branch `*/main`, Script Path `Jenkinsfile` > Save.
4. Click **Build Now** ONCE. This passing run (mode none) also makes Jenkins create the parameter.
   Expect all stages green (first run is slow while Docker downloads images).
5. Refresh the job page: the button now says **Build with Parameters**.

## 3. Try one by hand
Build with Parameters > FAILURE_MODE = `tf_js_add` > Build. The "Node Test" stage turns red.
Open Console Output to see the log. Try `dc_npm_etarget` (Node Install red) and `inf_dns` (Check External Services red).

## 4. Collect logs automatically
1. Jenkins: click your user name (top right) > Security > API Token > Add new token > copy it.
2. In PowerShell, in this folder:
       python collect_logs.py --token YOUR_TOKEN --repeat 3 --out ..\analyzer-starter\data\real
3. Check the plan first with `--dry-run`. Useful options:
       --modes tf_js_add,inf_dns     only some modes
       --labels flaky_test           only one category
       --flaky-repeat 8              flaky modes fail only some of the time, so they need more runs
4. Time: each build takes about 1-3 minutes. All 37 modes x 3 runs (flaky x 6) is roughly 2-4 hours.
   Start with `--repeat 1` (about an hour) and run it while you do other work. You can stop with Ctrl+C
   at any time; logs already saved are kept. Round-robin order means a partial run still covers every mode.
5. Result: files like `data\real\test_failure\tf_js_add__b7.txt`, and `collection_meta.csv` with build numbers.
   Only FAILED builds are saved. For flaky modes, if the same mode also passed at least once, the script adds
   the line "NOTE: same test passed on another run of this same commit" to the failed logs. That imitates the
   history information the full analyzer would take from its database. Use --no-hint to disable it.

## 5. Evaluate the analyzer on your real logs
       cd ..\analyzer-starter
       python src/train.py
It prints accuracy on the real logs (model trained on generated logs only), lists the wrongly classified
files, then trains the final model on generated + real logs.

IMPORTANT for an honest report: logs of the same mode are almost identical. To test generalization, hold out
whole modes: for example train on a few modes per category and test on the others. More modes = more variety;
adding a mode is easy (one line in inject.js and one entry in modes.json).

## 6. Housekeeping
- Docker fills your disk: run `docker builder prune -f` and `docker image prune -f` every 30-40 builds.
- Jenkins keeps every build: Configure > Discard old builds > keep last 50, or old builds pile up.
- Eight modes could not be tested outside Jenkins/Docker: be_docker_typo, inf_conn_timeout, inf_credentials,
  inf_stage_timeout, inf_node_heap, inf_container_oom, inf_registry, inf_bad_image. If one behaves differently
  on your PC (for example the log is empty or the build passes), skip it with --modes and tell your supervisor.
- inf_conn_timeout may fail instantly with "Network is unreachable" on some networks instead of timing out; both are valid logs.
- A build marked ABORTED (inf_stage_timeout) is saved like a failure.

## 7. Your own modes
In inject.js add a line to MODES that edits a file with sub(file, from, to), append(...) or prepend(...), add the
same name to modes.json with its label, and add it to the choices list of Jenkinsfile (copy the style of the others).
Real developer mistakes make the best modes: typos in imports, wrong config values, missing env variables, bad YAML.
