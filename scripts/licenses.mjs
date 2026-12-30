import { readFileSync, readdirSync, existsSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
const lock = JSON.parse(readFileSync("package-lock.json", "utf8"));
let notices =
  "THIRD-PARTY NODE LICENSE NOTICES\nGenerated from installed locked dependencies. Original packages retain their terms.\n";
let table =
  "| Node package | Version | Declared license |\n| --- | --- | --- |\n";
for (const [path, data] of Object.entries(lock.packages)) {
  if (!path.includes("node_modules") || data.link) continue;
  const full = resolve(path);
  if (!existsSync(full)) continue;
  const pkg = JSON.parse(readFileSync(resolve(full, "package.json"), "utf8"));
  table += `| ${pkg.name} | ${pkg.version} | ${typeof pkg.license === "string" ? pkg.license : JSON.stringify(pkg.license) || "See package notices"} |\n`;
  for (const name of readdirSync(full).filter((n) =>
    /^licen[cs]e(?:\.|$)|^copying(?:\.|$)|^copyright(?:\.|$)/i.test(n),
  )) {
    try {
      notices += `\n\n${"=".repeat(72)}\n${pkg.name}@${pkg.version} / ${name}\n${"=".repeat(72)}\n${readFileSync(resolve(full, name), "utf8")}\n`;
    } catch {}
  }
}
writeFileSync("docs/THIRD_PARTY_NODE_NOTICES.txt", notices);
writeFileSync(
  "THIRD_PARTY_LICENSES.md",
  "# Third-party licenses\n\nOriginal Delivery Memory code and synthetic fixtures are MIT licensed. Dependencies retain the following declared terms. Installed package license files are authoritative. Full collected notices are in `docs/THIRD_PARTY_NODE_NOTICES.txt` and `docs/THIRD_PARTY_PYTHON_NOTICES.txt`.\n\n" +
    table +
    "\n" +
    readFileSync("docs/python-license-table.md", "utf8"),
);
console.log("Collected locked Node dependency notices.");
