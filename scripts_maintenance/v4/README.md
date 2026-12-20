# v4 maintenance scripts

> **Target: the v4 site, database `ascl_db_v4`.**
> Nothing in this directory may read or write `ascl_db` (v3). See `../README.md`
> for why the two are not interchangeable.

v4 maintenance jobs live here so they are never confused with their v3
counterparts in `../v3/`. Scripts:

- `refresh_dev_db.sh` — refreshes dev.ascl.net's `devascl_db_v4` from
  production; run by hand in the devascl account (`AI/dev_db_refresh.md`).

## Existing v4 maintenance code lives in `bin/`

The v4 link checker was written as a subcommand of the `ascl` management CLI
rather than a standalone cron script:

```bash
ascl linkcheck                    # database ascl_db_v4, link_type=code-site
ascl linkcheck --link-type all
ascl linkcheck -q                 # quiet — the mode intended for cron
```

Implementation: `bin/ascl_link_checker.py`. It writes the `link_check` table and
mirrors `is_working` / `last_working` back onto `link`. It runs Tue & Fri at
02:00 (owlice, #14: "2 or 3 AM on Tuesdays and Fridays"; 02:00 keeps it clear of
the v3 checker at 03:00). On dev.ascl.net the devascl crontab has:

```
0 2 * * 2,5 MALLOC_ARENA_MAX=2 $PYTHON $APP/bin/ascl_link_checker.py devascl_db_v4 --concurrency 20 -q
```

It is not scheduled for production v4 yet.

`MALLOC_ARENA_MAX=2` is required on cPanel, where a process is killed by its
virtual size. Without it glibc reserves a malloc arena for each DNS-resolver
thread, and a run peaks near 800 MB virtual for about 55 MB resident; with it,
about 200 MB virtual. glibc reads the variable only at process start, so it
belongs in the cron line, not the script. To re-measure, run
`--dry-run --limit 300` (it reaches the peak in under a minute) and read
`VmPeak` and `VmHWM` from `/proc/<pid>/status` before it exits.

The checker reads the first of `[client_ascl_root]`, `[client_ascl]`, `[client]`
in `~/.my.cnf` that exists, so on a host whose root section is stale it fails to
connect even when `[client_ascl]` works.

Leave it in `bin/`; moving it would break the `ascl` subcommand wiring. Add a
pointer here instead when a v4 job is set up.

## Still to port from v3

| Job | v3 script | Notes |
|---|---|---|
| Citations from ADS | `../v3/ascl_citations.py` | writes `citations`, `ads_entries_new`; needs v4 table equivalents |
| codemeta / CITATION.cff detection | `../v3/citefile_metadata.py` | reads `codes.site_list`, which v4 dropped — must read the `link` table instead |

Both rewrites need the same schema translation: `codes.site_list`
(PHP-serialized) becomes a join against `link`, and `id` becomes `pk`.

## Conventions for scripts added here

- Default to `ascl_db_v4`, and accept a database name argument — dev deployments
  read `devascl_db_v4`, not `ascl_db_v4`.
- Take credentials from `~/.my.cnf`; never hardcode them.
- Quiet on success, so cron only mails on failure.
- Schedule through `../cron_wrap.sh` so runs land in the rolling log.
