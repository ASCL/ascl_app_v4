# Next Steps

Active punch list. For the full v3 → v4 endpoint map see [`ENDPOINT_MAPPING.md`](../ENDPOINT_MAPPING.md); for architecture see [`CLAUDE.md`](../CLAUDE.md).

## High priority

### Security hardening
- CSRF protection on admin forms
- Rate limiting on `/admin/login`
- Role-based access control (admin / curator / user) — currently a single admin role
- HTTPS on all deployment targets; set `SESSION_COOKIE_SECURE = True`

### Exports & API
- Verify `/code/ads/<date>` plain-text export matches v3 output byte-for-byte
- REST API as a Flask blueprint (not a separate service) — see `CLAUDE.md` architectural decision
  - `/api/search` with authentication as the first endpoint

### dev.ascl.net reads production WordPress
- Point dev.ascl.net at production's WordPress instead of its own copy (`devascl_wordpress`). Ruling (the user, 2026-12-20, issue #11): "we decided to point dev.ascl.net to production wordpress. A second copy was is too much effort for no real gain." Needs a read-only MySQL login on `ascl_wordpress` for the devascl account (as `ascl_dump` is for `ascl_db`) and `WP_DB_*` in `devascl_net.cfg`; it also fixes dev's missing blog images.

### ADS citation sync for v4
- Port `scripts_maintenance/v3/ascl_citations.py` to the v4 schema and schedule it. It pulls citation data from NASA ADS into `citations` and `ads_entries_new`; nothing writes those tables in v4, so the dashboard's citation figures are only as fresh as the last database refresh, and production v4 would have none.

### Link checker follow-up
- Schedule the v4 checker for production v4 when it goes live; dev.ascl.net runs it from the devascl crontab, Tue & Fri 02:00 (cron line and memory setting: `scripts_maintenance/v4/README.md`)
- Admin review UI on top of the `link_check` table (domain changes, pattern-matched notes)
- Log rotation plan for `~/ascl_app_v4/logs/app.log` (noted in README TODO)

## Medium priority

- Port remaining v3 admin utilities flagged in `ENDPOINT_MAPPING.md`
- Typesense: verify re-index cadence and add a health check endpoint the dashboard can surface
- Monitoring / alerting (Sentry hook is already scaffolded; just needs DSN)

## Future enhancements

- Faceted search UI
- Activity log surfaced in the admin UI
