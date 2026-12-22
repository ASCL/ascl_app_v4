# Refreshing the dev.ascl.net database from production

When the user asks to update or refresh the dev database, run
`scripts_maintenance/v4/refresh_dev_db.sh` in the **devascl** cPanel account,
over the reverse SSH tunnel. It dumps production `ascl_db` (v3) through a
read-only login and runs the v3 -> v4 migration into `devascl_db_v4`. Run it
only when asked; it is deliberately not scheduled.

## The host

Both sites are cPanel accounts on one MTU host (`groups-2027.it.mtu.edu`,
141.219.70.24): **ascl** (production, ascl.net, database `ascl_db`) and
**devascl** (dev.ascl.net, databases `devascl_db_v4`, `devascl_wordpress`).

- The accounts cannot read each other's files (CloudLinux CageFS; each has a
  private `/tmp`). The dump crosses through MySQL instead: the production MySQL
  user `ascl_dump` has only SELECT, LOCK TABLES, SHOW VIEW, TRIGGER and EVENT on
  `ascl_db`. Its password is in trillian2's `~/.ssh/ascl_dump_mysql.pw` (never
  print it) and in devascl's `~/.my.cnf` as `[client_ascl_dump]`.
- devascl's `~/.my.cnf` also has `[client_ascl_root]` (the `devascl_user`
  login, `host=127.0.0.1`, `port=3306`), which the migration uses. Its
  `[mysql]` section sets a default database, so name the database explicitly
  (`-D ascl_db`) when using another login.
- MySQL is reachable at `127.0.0.1:3306` over TCP.
- Python for the migration: `~/virtualenv/ascl_app_v4/3.13/bin/python` in
  devascl, with the app's `requirements.txt` installed (the migration's
  Python steps import the app package and need nameparser 3.x; the wrapper
  checks this before dropping anything). System `python3` has none of it.
- The host's `crontab` command prints `Backup of <user>'s previous crontab
  saved to ...` on **stdout**, so `crontab -l` output contains that line. Strip
  it before feeding a listing back to `crontab`, and install a new crontab only
  with `&&` after checking the file is non-empty: `crontab <empty file>` wipes
  the crontab. Backups: `~/crontab.bak-YYYYMMDD`.

## 1. Check the tunnel

The user opens the tunnel only for a session and closes it afterwards. On
trillian2:

```
ss -ltn | grep -q '127.0.0.1:2222' && ssh -i ~/.ssh/ascl_host -p 2222 -o BatchMode=yes -o ConnectTimeout=10 devascl@localhost whoami
```

If that prints `devascl`, go to step 2. Otherwise give the user these
directions and wait.

### Directions to open the tunnel (give these to the user)

> In the **ascl.net cPanel → Terminal**, run:
>
> ```
> nohup ssh -N -o ServerAliveInterval=30 -o ExitOnForwardFailure=yes \
>   -i ~/.ssh/tunnel_trillian2 -R 2222:localhost:22 demitri@38.49.210.20 \
>   > ~/tunnel.log 2>&1 &
> ```
>
> Use the IP address, not `trillian2.scicoder.org`: the host's DNS lookup of
> that name failed. If `~/tunnel.log` shows an error, run the same command
> without `nohup` and the trailing `&` to see it (the first connection asks to
> accept trillian2's host key; answer `yes`).

If the setup itself is gone, it is:

- **trillian2 `~/.ssh/authorized_keys`**: the host's `tunnel_trillian2.pub`
  (RSA) behind `restrict,port-forwarding,permitlisten="localhost:2222",command="/bin/false"`,
  so that key can only hold the tunnel open.
- **host, ascl and devascl accounts**: trillian2's `~/.ssh/ascl_host.pub`
  (RSA 4096, `SHA256:RTnKQ0Ovykcqo9l10LpYcxbK2w9idtBh+KJNojiWetQ`) authorized
  under cPanel → SSH Access → Manage SSH Keys (Import, then Manage → Authorize).
  cPanel's import page may accept only RSA keys.

One tunnel serves both accounts: it leads to the host's sshd, which logs in
whichever account the key is authorized for.

## 2. Run the refresh

Detach it on the host so a dropped tunnel cannot stop it halfway. The
migration asks for `yesiknow` before it drops `devascl_db_v4`; the user's
request to refresh is that confirmation.

```
ssh -i ~/.ssh/ascl_host -p 2222 -o BatchMode=yes devascl@localhost \
  'L=~/db_refresh/refresh_$(date +%Y-%m-%d_%H%M).log; echo $L;
   setsid bash -c "echo yesiknow | ~/repositories/ascl_app_v4/scripts_maintenance/v4/refresh_dev_db.sh; echo EXIT \$?" > $L 2>&1 < /dev/null &'
```

Before running, `git -C ~/repositories/ascl_app_v4 pull --ff-only` in devascl
if `main` has migration changes. That checkout is not the deployed app
(`~/ascl_app_v4`), so pulling does not change the running site.

A run takes a few minutes; dev.ascl.net's database is unavailable meanwhile.
Follow it with `tail ~/db_refresh/refresh_*.log` (newest). It ends with
`EXIT 0` and a table of row counts. Dumps are kept in `~/db_refresh/`
(newest five).

## 3. Afterwards

Report the result, then tell the user the tunnel can be closed: in the ascl
cPanel terminal, `pkill -f tunnel_trillian2`.
