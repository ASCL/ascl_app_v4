# ASCL.net v4 (Flask rebuild)

This repo rebuilds the **ascl.net** (Astrophysics Source Code Library) website in Flask + SQLAlchemy, replacing the legacy PHP/CodeIgniter front end. Read `README.md` for setup, testing, the `ascl` CLI and cPanel deployment; this file says what to know before changing code.

## What runs where

- **Front end**: this Flask app, against the v4 normalized MySQL schema (`ascl_db_v4` in production, `devascl_db_v4` on dev.ascl.net). Production also serves the legacy v3 PHP/CodeIgniter site at `/v3/`, indefinitely.
- **WordPress is the active CMS, not legacy.** About/Submissions/Resources/Explain pages and news are authored in WordPress; Flask reads its database read-only (`WP_DB_*` config keys; `ascl_wordpress` in production, `devascl_wordpress` on dev) and renders them. WordPress lives under the `/wordpress/` path.
- **Production host**: ascl.net and dev.ascl.net are two cPanel accounts (`ascl`, `devascl`) on one host, each running the app under Phusion Passenger. `source/ascl_net_app_project_home/deployments/passenger/passenger_wsgi.py` picks `ascl_net.cfg` or `devascl_net.cfg` by account name and reads secrets from `secrets.cfg` in the app directory.
- **VPS target** (Nginx + Uvicorn + systemd) is also supported; artifacts are in `source/ascl_net_app_project_home/deployments/` (see its `README.md`).
- **Search**: Typesense, optional; controllers fall back to MySQL fulltext when it is unreachable. There is one Typesense server and every config uses the collection `codes`, but `ascl typesense` indexes from `ascl_db_v4` (via `Trillian2DBConnection`), so codes that exist only in `devascl_db_v4` are not searchable on dev.
- **Icecave** (code archive service, `source/icecave/`, `bin/icecave_*.py`): see `ICECAVE.md`.

**Deploying to dev.ascl.net** (only when asked): follow `AI/deploy_dev.md`. **Refreshing the dev.ascl.net database from production** (only when asked): follow `AI/dev_db_refresh.md`. It runs on the cPanel host over a reverse SSH tunnel that the user opens per session; if the tunnel is down, give the user the directions in that file.

## Code layout

- `source/ascl_net_app_project_home/` — the Flask project. App factory: `source/ascl_net_app_project_home/ascl_net_app/__init__.py`. Blueprints: `source/ascl_net_app_project_home/ascl_net_app/controllers/` (registered in `register_blueprints`). Templates: `source/ascl_net_app_project_home/ascl_net_app/templates/`. Services (Typesense client, abuse blocker): `source/ascl_net_app_project_home/ascl_net_app/services/`. Entry points: `run_ascl_net_app.py` (dev server; `--rules` lists every route), `asgi.py` (Uvicorn), and the Passenger file above.
- `source/ascl_net_app_project_home/ascl_net_app/model/database.py` — the Flask-side `Database` singleton: builds the engine from Flask config and keeps a request-scoped session on `flask.g`.
- **Sibling repos** (not under `source/`): `../ascl_core` holds the ORM models (`../ascl_core/source/ascl_core/database/ascldb/ASCLModelClasses.py`, tables reflected from the live database) and the connection modules (`../ascl_core/source/ascl_core/database/connections/`). `../dm-dbcore` holds `DatabaseConnection` and `session_scope` (`../dm-dbcore/dm_dbcore/DatabaseConnection.py`). Changes there affect every consumer.
- Reflected metadata is cached as pickles in `~/.sqlalchemy_cache/`, with a schema hash to detect staleness. After a schema change, if models look wrong, delete the cache file.
- `bin/ascl` — management CLI (`restart`, `redeploy`, `status`, `config`, `dumpdb`, `test`, `typesense`, `linkcheck`, …; run `bin/ascl -h`). Its config is `~/.config/ascl/config.toml` (`bin/ascl init` writes a default). `bin/ascl_link_checker.py` writes the `link_check` table; `bin/ascl_typesense.py` manages the collection.
- `v3_to_v4_migration/migrate_v3_to_v4.sh <backup_file> [target_db]` — restores a v3 dump and migrates it to the v4 schema. Dated v3 dumps are in `../db_backups/`.
- `scripts_maintenance/` — maintenance scripts and cron wrappers (`crontab.example`); `v4/` holds the v4 ones.
- Schema changes to the app's own tables: `source/ascl_net_app_project_home/migrations/`.
- Endpoint status, v3 → v4: `ENDPOINT_MAPPING.md` (summary table at its end).

## Configuration

Config files are in `source/ascl_net_app_project_home/ascl_net_app/configuration_files/`. `default.cfg` always loads first. In production mode (Uvicorn/Passenger) the file named by `FLASK_CONFIG` is overlaid, defaulting to `ascl_net.cfg`; in debug mode (`--debug`) only `default.cfg` is used. Host files: `ascl_net.cfg` (production), `devascl_net.cfg` (dev.ascl.net), `ascl_dev.cfg`, `trillian2.cfg` (Docker MySQL on port 3307).

- **Secrets** (`SECRET_KEY`, `ADS_API_TOKEN`, `TYPESENSE_API_KEY`, optional `SENTRY_DSN`) are never committed. They load from `/etc/ascl/secrets.cfg`, or the path in `ASCL_SECRETS_FILE`; in debug mode `configuration_files/secrets.cfg` (gitignored) is the fallback. Template: `secrets.cfg.example`. Outside debug/testing the app refuses to start if any of the three is missing or still a `dev-` placeholder.
- **Database credentials** come from `~/.my.cnf` (`[client_ascl]` for the app, `[client_ascl_root]` for admin work; template in `source/ascl_net_app_project_home/deployments/my.cnf.template`), never from config files. Do not read `~/.my.cnf` directly. `ASCLDB_USER`, `ASCLDB_PASSWORD`, `ASCLDB_MYCNF_SECTION` and the other `ASCLDB_*` variables override.
- Environment overrides also exist for `TYPESENSE_URL`, `TYPESENSE_API_KEY` and the `ABUSE_*` keys.
- On cPanel the MySQL driver is PyMySQL, installed as the `MySQLdb` shim, because it needs no compilation. PostgreSQL support is scaffolded in `dm-dbcore` and `ascl_core` but unused.

## Development and testing

Local MySQL runs in Docker on port 3307: `Docker/README_DEV_SETUP.md`. Query it with `mysql --defaults-group-suffix=_ascl_root -h 127.0.0.1 -P 3307 ascl_db_v4 -e "SQL"`.

- `tests/test_smoke.py` — HTTP smoke tests against a live site; `--base-url` is required (`pytest tests/test_smoke.py --base-url http://localhost:5000`), `--admin-user`/`--admin-pass` add the admin pages. `bin/ascl test <URL>` runs them too.
- `source/ascl_net_app_project_home/ascl_net_app/tests/` — app tests using the Flask test client against the Docker database (`create_app(debug=True)`, with `ASCL_SECRETS_FILE` set to `/dev/null`).

## Conventions and rulings

- **One app, no separate API service** (2026-03-09): the REST API and data exports are Flask blueprints in this app, because production is shared cPanel hosting where Passenger runs one Python app per domain and Uvicorn/Nginx/systemd are unavailable. A separate `api.ascl.net` remains an option, since both apps would share `ascl_core`.
- Admin passwords are bcrypt (`bcrypt.gensalt()` default cost); legacy SHA-1 hashes still verify and are rehashed to bcrypt on login (`source/ascl_net_app_project_home/ascl_net_app/controllers/admin.py`, `source/ascl_net_app_project_home/PASSWORD_HASHING_UPGRADE.md`). Accounts lock after repeated failed logins (`users.login_attempts`; threshold in the login view).
- Public listings show only `published=1` codes. Matching v3, `/code/all` and `/code/all_by_id` include archived codes and the keyword and alias listings exclude them (`source/ascl_net_app_project_home/ascl_net_app/controllers/browse.py`).

## Open work

The punch list is `docs/next-steps.md` (security hardening: CSRF, login rate limiting, roles; verifying `/code/ads/<date>` against v3; the REST API; link-checker follow-up). Also proposed and not on that list: ADS citation sync, Zenodo integration, BibTeX/RIS/EndNote export.
