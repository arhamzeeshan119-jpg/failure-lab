// Applies ONE failure mode to the files in the Jenkins workspace (nothing is committed).
// Usage: node inject.js <mode>      Add your own modes by adding an entry to MODES and modes.json.
const fs = require("fs");
const mode = process.argv[2] || "none";
const rd = (f) => fs.readFileSync(f, "utf8");
const wr = (f, s) => fs.writeFileSync(f, s);
function sub(file, from, to) {
  const s = rd(file);
  if (!s.includes(from)) throw new Error(`inject: pattern not found in ${file}: ${from}`);
  wr(file, s.replace(from, to));
}
const append = (file, text) => wr(file, rd(file) + text);
const prepend = (file, text) => wr(file, text + rd(file));
function pkg(fn) { const p = JSON.parse(rd("package.json")); fn(p); wr("package.json", JSON.stringify(p, null, 2) + "\n"); }

const MODES = {
  none: () => {},
  // ---- test failures ----
  tf_js_add: () => sub("src/calc.js", "return a + b;", "return a - b;"),
  tf_js_multiply: () => sub("src/calc.js", "return a * b;", "return a + b;"),
  tf_js_even: () => sub("src/calc.js", "return n % 2 === 0;", "return n % 2 === 1;"),
  tf_js_evens: () => sub("src/calc.js", "list.filter((x) => x % 2 === 0)", "list.filter((x) => x % 2 === 1)"),
  tf_js_throws: () => sub("src/calc.js", '  if (b === 0) throw new Error("Division by zero");\n', ""),
  tf_py_assert: () => sub("py/app.py", "return a + b", "return a - b"),
  tf_py_exception: () => sub("py/app.py", '    if b == 0:\n        raise ValueError("Division by zero")\n', ""),
  // ---- build / compilation errors ----
  be_js_paren: () => sub("build.js", 'console.log("Build complete");', 'console.log("Build complete";'),
  be_js_end: () => append("build.js", "\nif (true) {\n  console.log('unfinished');\n"),
  be_js_token: () => append("build.js", "\nconst = 5;\n"),
  be_js_ref: () => append("build.js", "\nrenderPage(html);\n"),
  be_py_paren: () => sub("py/app.py", "return a + b", "return (a + b"),
  be_py_indent: () => sub("py/app.py", "def multiply(a, b):\n    return a * b", "def multiply(a, b):\nreturn a * b"),
  be_docker_typo: () => sub("Dockerfile", "RUN npm run build", "RUNN npm run build"),
  // ---- dependency problems ----
  dc_npm_etarget: () => pkg((p) => { p.dependencies = { "left-pad": "99.9.9" }; }),
  dc_npm_404: () => pkg((p) => { p.dependencies = { "not-a-real-package-xyz-123": "1.0.0" }; }),
  dc_npm_eresolve: () => pkg((p) => { p.dependencies = { react: "18.2.0", "react-test-renderer": "16.14.0" }; }),
  dc_pip_nodist: () => append("py/requirements.txt", "not-a-real-package-xyz-123==1.0.0\n"),
  dc_pip_badver: () => append("py/requirements.txt", "requests==99.0.0\n"),
  dc_pip_conflict: () => append("py/requirements.txt", "requests==2.31.0\nidna==2.0\n"),
  dc_py_module: () => prepend("py/app.py", "import sqlalchemy_utils\n\n\n"),
  dc_node_module: () => prepend("src/calc.js", 'const _ = require("lodash-not-installed");\n'),
  // ---- flaky tests (pass or fail at random on the same code) ----
  ft_js_random: () => append("test/calc.test.js", '\ntest("random value is large", () => {\n  expect(Math.random()).toBeGreaterThan(0.5);\n});\n'),
  ft_js_timing: () => append("test/calc.test.js", '\ntest("finishes within 50 ms", async () => {\n  const t = Date.now();\n  await new Promise((r) => setTimeout(r, Math.random() * 100));\n  expect(Date.now() - t).toBeLessThan(50);\n});\n'),
  ft_js_clock: () => append("test/calc.test.js", '\ntest("second is even", () => {\n  expect(new Date().getSeconds() % 2).toBe(0);\n});\n'),
  ft_py_random: () => append("py/test_app.py", "\n\ndef test_random_value():\n    import random\n    assert random.random() > 0.5\n"),
  ft_py_timing: () => append("py/test_app.py", "\n\ndef test_finishes_quickly():\n    import random, time\n    t = time.time()\n    time.sleep(random.uniform(0, 0.1))\n    assert time.time() - t < 0.05\n"),
  // ---- infrastructure (most are triggered by the Jenkinsfile stage "Check External Services") ----
  inf_dns: () => {}, inf_conn_timeout: () => {}, inf_conn_refused: () => {}, inf_tool_missing: () => {},
  inf_credentials: () => {}, inf_stage_timeout: () => {}, inf_node_heap: () => {}, inf_container_oom: () => {},
  inf_registry: () => sub("Dockerfile", "RUN npm install", "RUN npm install --registry=http://127.0.0.1:9 --fetch-retries=0 --fetch-timeout=3000"),
  inf_bad_image: () => sub("Dockerfile", "FROM node:20-alpine AS node-deps", "FROM node:99-alpine AS node-deps"),
};

if (process.argv[2] === "--list") { console.log(Object.keys(MODES).join("\n")); process.exit(0); }
if (!(mode in MODES)) { console.error("Unknown FAILURE_MODE: " + mode); process.exit(2); }
MODES[mode]();
