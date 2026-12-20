#!/bin/bash
#
# Refresh the dev.ascl.net database from production. Run by hand in the
# devascl cPanel account:
#
#     ~/repositories/ascl_app_v4/scripts_maintenance/v4/refresh_dev_db.sh
#
# 1. Dumps the production v3 database (ascl_db) through the read-only MySQL
#    login ascl_dump ([client_ascl_dump] in ~/.my.cnf; it can SELECT but not
#    write) into ~/db_refresh/, which only this account can read.
# 2. Runs the v3 -> v4 migration on that dump into devascl_db_v4. The
#    migration asks you to type "yesiknow" before it drops the dev database;
#    dev.ascl.net is down for the few minutes it takes.
#
# Settings below can be overridden from the environment.

set -euo pipefail

SOURCE_DB=${SOURCE_DB:-ascl_db}
TARGET_DB=${TARGET_DB:-devascl_db_v4}
DUMP_DIR=${DUMP_DIR:-$HOME/db_refresh}
KEEP_DUMPS=${KEEP_DUMPS:-5}
export PYTHON=${PYTHON:-$HOME/virtualenv/ascl_app_v4/3.13/bin/python}
export MYSQL_HOST=${MYSQL_HOST:-127.0.0.1}
export MYSQL_PORT=${MYSQL_PORT:-3306}

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
MIGRATE="$REPO/v3_to_v4_migration/migrate_v3_to_v4.sh"

[[ -x $PYTHON ]] || { echo "ERROR: Python not found at $PYTHON (set PYTHON=...)"; exit 1; }
grep -q '^\[client_ascl_dump\]' ~/.my.cnf \
    || { echo "ERROR: no [client_ascl_dump] section in ~/.my.cnf"; exit 1; }
grep -q '^\[client_ascl_root\]' ~/.my.cnf \
    || { echo "ERROR: no [client_ascl_root] section in ~/.my.cnf (the migration's login for $TARGET_DB)"; exit 1; }

mkdir -p "$DUMP_DIR"
chmod 700 "$DUMP_DIR"
dump="$DUMP_DIR/${SOURCE_DB}_$(date +%Y-%m-%d_%H%M).sql.gz"

echo "Dumping $SOURCE_DB to $dump ..."
# Write to a temporary name so a failed dump never looks like a finished one.
mysqldump --defaults-group-suffix=_ascl_dump --single-transaction --no-tablespaces \
    --routines --triggers "$SOURCE_DB" | gzip > "$dump.partial"
zcat "$dump.partial" | tail -n 1 | grep -q '^-- Dump completed' \
    || { echo "ERROR: dump is incomplete: $dump.partial"; exit 1; }
mv "$dump.partial" "$dump"
echo "Dump OK: $(du -h "$dump" | cut -f1)"

# Keep the newest $KEEP_DUMPS dumps.
ls -1t "$DUMP_DIR"/"${SOURCE_DB}"_*.sql.gz | tail -n +$((KEEP_DUMPS + 1)) | xargs -r rm -v

"$MIGRATE" "$dump" "$TARGET_DB"
