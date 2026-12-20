# Deploying the latest v4 to dev.ascl.net

When the user asks to deploy to dev, deploy what is committed and pushed on
`main` of `ascl_app_v4`, `ascl_core` and `dm-dbcore` to the **devascl** cPanel
account, over the reverse SSH tunnel. Host facts and the tunnel are in
`AI/dev_db_refresh.md` (section 1 checks the tunnel and gives the directions
to hand the user when it is down).

## What deploys where

- Checkouts on the host: `~/repositories/ascl_app_v4`, `~/repositories/ascl_core`,
  `~/repositories/dm-dbcore`.
- The app Passenger runs: `~/ascl_app_v4` (not a git checkout). `bin/ascl
  redeploy cpanel` mirrors `source/ascl_net_app_project_home/` into it, leaving
  `secrets.cfg`, `passenger_wsgi.py`, `tmp/`, `logs/` and `debug_startup.log`
  alone (`RSYNC_EXCLUDES` in `bin/ascl`; the host has no rsync, so it uses
  `_mirror_tree`), installs `ascl_core`, `dm-dbcore` and `requirements.txt`
  into `~/virtualenv/ascl_app_v4/3.13`, and touches `tmp/restart.txt`.
- Its settings are the `[cpanel]` section of devascl's `~/.config/ascl/config.toml`.

## Steps

1. **On trillian2, check everything is pushed.** For each of the three repos,
   `git status --short` and `git log --oneline origin/main..main` must be empty
   for what is to be deployed. Uncommitted work is never deployed; if the user
   wants it, it is committed first.
2. **Check the tunnel** (`AI/dev_db_refresh.md` §1).
3. **Update the host checkouts.** `ascl_app_v4` and `dm-dbcore` are public:
   `git -C ~/repositories/<repo> pull --ff-only`. `ASCL/ascl_core` is private
   and the host has no GitHub credentials, so carry it as a bundle:
   ```
   H=$(ssh -i ~/.ssh/ascl_host -p 2222 devascl@localhost git -C repositories/ascl_core rev-parse HEAD)
   git -C ../ascl_core bundle create /tmp/ascl_core.bundle $H..main
   scp -i ~/.ssh/ascl_host -P 2222 /tmp/ascl_core.bundle devascl@localhost:db_refresh/
   ssh ... 'cd ~/repositories/ascl_core && git pull --ff-only ~/db_refresh/ascl_core.bundle main && rm ~/db_refresh/ascl_core.bundle'
   ```
   (`git bundle` refuses an empty range: skip this when `$H` is already `main`.)
4. **Preview, then deploy**, in devascl:
   ```
   cd ~/repositories/ascl_app_v4
   ~/virtualenv/ascl_app_v4/3.13/bin/python bin/ascl redeploy cpanel
   ```
   To preview first, call `_mirror_tree(..., dry_run=True)` on the same source
   and `~/ascl_app_v4`; it lists every copy and delete. Expect only the files
   changed since the last deploy, and no deletes of host-only files.
5. **Verify.** `curl -sk -o /dev/null -w '%{http_code}' https://dev.ascl.net/`
   and a code page return 200 (`-k` because dev.ascl.net's certificate chain is
   incomplete, issue #27), and `tail ~/ascl_app_v4/logs/app.log` shows no
   traceback after the restart. Passenger restarts on the first request.
6. **Report** the commits deployed (`git log --oneline -1` in each checkout) and
   tell the user the tunnel can be closed.
