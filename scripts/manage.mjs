import { spawn, spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { resolve } from "node:path";
const root = process.cwd();
const fallback = resolve(
  root,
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
const env = {
  ...process.env,
  PYTHONPATH: resolve(root, "apps/api"),
  PYTHONIOENCODING: "utf-8",
};
const args = process.argv.slice(2);
const cmd = args.shift();
function run(a) {
  const r = spawnSync(python, a, { stdio: "inherit", env });
  if (r.error) {
    console.error(r.error.message);
    process.exit(1);
  }
  process.exit(r.status ?? 1);
}
if (cmd === "dev") {
  const children = [
    spawn(
      python,
      [
        "-m",
        "uvicorn",
        "delivery.api:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8000",
      ],
      { stdio: "inherit", env },
    ),
    spawn(python, ["-m", "delivery.worker"], { stdio: "inherit", env }),
    spawn(
      process.execPath,
      [
        resolve(root, "node_modules/next/dist/bin/next"),
        "dev",
        resolve(root, "apps/web"),
        "--hostname",
        "127.0.0.1",
      ],
      { stdio: "inherit", env },
    ),
  ];
  let stopping = false;
  const stop = () => {
    if (stopping) return;
    stopping = true;
    for (const p of children) {
      if (process.platform === "win32" && p.pid)
        spawnSync("taskkill.exe", ["/PID", String(p.pid), "/T", "/F"], {
          stdio: "ignore",
          windowsHide: true,
        });
      else p.kill();
    }
  };
  process.on("SIGINT", () => {
    stop();
    process.exit();
  });
  process.on("SIGTERM", () => {
    stop();
    process.exit();
  });
  for (const p of children) {
    p.on("error", (e) => {
      console.error(e.message);
      stop();
      process.exitCode = 1;
    });
    p.on("exit", (code) => {
      if (!stopping) {
        stop();
        process.exitCode = code || 1;
      }
    });
  }
} else if (cmd === "worker") run(["-m", "delivery.worker"]);
else if (cmd === "migrate") run(["-m", "alembic", "upgrade", "head"]);
else if (cmd === "seed" || cmd === "reset") run(["-m", "delivery.cli", cmd]);
else if (cmd === "test") run(["-m", "pytest", "apps/api/tests", "-q"]);
else if (cmd === "unit")
  run([
    "-m",
    "pytest",
    "apps/api/tests/test_engine.py",
    "apps/api/tests/test_parser.py",
    "-q",
  ]);
else if (cmd === "integration")
  run(["-m", "pytest", "apps/api/tests/test_integration.py", "apps/api/tests/test_hosted_demo.py", "-q"]);
else if (cmd === "contracts") {
  const r = spawnSync(python, ["-m", "delivery.cli", "contracts"], {
    stdio: "inherit",
    env,
  });
  if (r.status) process.exit(r.status);
  const gen = spawnSync(
    process.execPath,
    [
      resolve(root, "node_modules/openapi-typescript/bin/cli.js"),
      "packages/contracts/openapi.json",
      "-o",
      "packages/contracts/schema.d.ts",
    ],
    { stdio: "inherit", env },
  );
  process.exit(gen.status ?? 1);
} else run(["-m", "delivery.cli", cmd, ...args]);
