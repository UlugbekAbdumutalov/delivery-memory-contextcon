# Deployment and native operations

Native development was exercised on Windows with Node 24.15, Python 3.12, PostgreSQL 16.14, an isolated virtual environment and a dedicated cluster under the Codex task's `work/postgres` directory. No global package or database configuration was changed. The API and web bind to loopback.

Use `scripts/setup.ps1` or `scripts/setup.sh` for a clean installation. Set the database URL and random session secret in ignored `.env`, run migrations/seed, then `npm run dev`. To run a production build locally, run `npm run build`, start the API/worker independently, then `npm run start -w apps/web` (web binds all interfaces, so use a local firewall or change the host for a workstation).

The sibling output launcher is specific to the current workstation's verified Python/Postgres paths. It checks the isolated cluster, starts it hidden if stopped, then runs the app foreground. It does not reset data. Ctrl+C stops the app services; PostgreSQL remains persistent.

Docker Compose is provided for PostgreSQL, migrations/seed, API, worker and web. It uses local persistent volumes and publishes only 127.0.0.1 ports 55437 and 3000. Set `POSTGRES_PASSWORD` to a URL-safe random value and `SESSION_SECRET` in `.env`; credentials are never baked into images. The web build bakes the Docker API hostname. Docker was unavailable here, so image builds, Linux dependency resolution and startup have not been executed. The POSIX setup script is provided but has not been exercised on this Windows host.

Do not deploy the demo role selector to an internet host. Production identity, real workspace memberships, secure cookies, object storage, resource-isolated parsing, aggregate spend controls and retention operations must be completed first. Hosting and public publication require direct user authorization. No host, domain, cloud resources, email, registration or contest submission was created.

Recovery: the database is authoritative. Re-run the worker to resume leased parse/publication jobs. An `external_inflight` interruption produces `needs_review`, preserving the candidate/publication checkpoint. Inspect the dedicated datapack before retrying that operation; do not clear it blindly. A live outage must not switch `CONTEXT_MODE` automatically.
