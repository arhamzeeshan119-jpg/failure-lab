const fs = require("fs");
const { add, multiply } = require("./src/calc");

const html = fs
  .readFileSync("public/index.html", "utf8")
  .replace("{{SUM}}", add(2, 3))
  .replace("{{PRODUCT}}", multiply(4, 5));

fs.rmSync("dist", { recursive: true, force: true });
fs.mkdirSync("dist");
fs.writeFileSync("dist/index.html", html);
console.log("Build complete");
