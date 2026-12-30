import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { resolve } from "node:path";
export default function setup() {
  const fallback = resolve(
    process.platform === "win32"
      ? ".venv/Scripts/python.exe"
      : ".venv/bin/python",
  );
  const python =
    process.env.PYTHON_BIN ||
    (existsSync(fallback)
      ? fallback
      : process.platform === "win32"
        ? "py"
        : "python3");
  const result = spawnSync(python, ["-m", "delivery.cli", "reset"], {
    stdio: "inherit",
    env: { ...process.env, PYTHONPATH: resolve("apps/api") },
  });
  if (result.status !== 0)
    throw new Error(
      "E2E demo reset failed. Use the isolated fixture database and configure PYTHON_BIN.",
    );
}
