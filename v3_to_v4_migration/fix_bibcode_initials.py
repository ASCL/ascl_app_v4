#!/usr/bin/env python
"""
Repair bibcodes whose final letter v3 got wrong.

The v3 PHP admin took the first byte of the credit as the bibcode's final
letter, so a first author whose surname starts with a diacritic (Šteinbergs)
got a bibcode missing that letter: 2025ascl.soft12020 instead of
2025ascl.soft12020S. This step rebuilds the final letter of any bibcode that
lacks a valid one, with the same rule the v4 app uses
(ascl_net_app/utilities/bibcode.py).

A bibcode that already ends in A-Z is left alone even if it no longer
matches the credit: ADS has published it. Any bibcode this step cannot
repair stops the migration with a list.

Usage:
    python fix_bibcode_initials.py DATABASE [--dry-run]
"""

import os
import re
import sys

APP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "..", "source", "ascl_net_app_project_home")
sys.path.insert(0, APP_DIR)
from ascl_net_app.utilities.bibcode import BIBCODE_RE, bibcode_author_initial  # noqa: E402

try:
    import MySQLdb
except ImportError:
    # PyMySQL stands in for mysqlclient where it can't be built (cPanel).
    try:
        import pymysql
    except ImportError:
        print("ERROR: neither MySQLdb nor pymysql found. Install with: pip install mysqlclient (or pymysql)")
        sys.exit(1)
    pymysql.install_as_MySQLdb()
    import MySQLdb

# The 18 characters before the final letter.
STEM_RE = re.compile(r'^\d{4}ascl\.soft\d{5}')


def get_mysql_connection(database):
    """Create MySQL connection using credentials from ~/.my.cnf [client_ascl_root]."""
    my_cnf = os.path.expanduser("~/.my.cnf")
    creds = {}
    in_section = False
    with open(my_cnf, 'r') as f:
        for line in f:
            line = line.strip()
            if line == '[client_ascl_root]':
                in_section = True
                continue
            if line.startswith('[') and in_section:
                break
            if in_section and '=' in line:
                key, value = line.split('=', 1)
                creds[key.strip()] = value.strip()
    return MySQLdb.connect(
        host=creds.get('host', '127.0.0.1'),
        port=int(creds.get('port', 3307)),
        user=creds.get('user', 'root'),
        passwd=creds.get('password', ''),
        db=database,
        charset='utf8mb4'
    )


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    database = sys.argv[1]
    dry_run = "--dry-run" in sys.argv

    conn = get_mysql_connection(database)
    cursor = conn.cursor()
    cursor.execute("SELECT pk, ascl_id, bibcode, credit FROM codes "
                   "WHERE bibcode IS NOT NULL AND bibcode != ''")

    fixes, unfixable = [], []
    for pk, ascl_id, bibcode, credit in cursor.fetchall():
        if BIBCODE_RE.match(bibcode):
            continue
        stem = STEM_RE.match(bibcode)
        initial = bibcode_author_initial(credit)
        # Repairable: a valid stem followed by nothing or by one non-A-Z character.
        if stem and len(bibcode) <= 19 and initial:
            fixes.append((pk, ascl_id, bibcode, stem.group(0) + initial))
        else:
            unfixable.append((pk, ascl_id, bibcode, (credit or '')[:40]))

    for pk, ascl_id, old, new in fixes:
        print(f"  pk={pk} {ascl_id}: {old!r} -> {new}")
        if not dry_run:
            cursor.execute("UPDATE codes SET bibcode = %s WHERE pk = %s", (new, pk))

    if unfixable:
        print(f"ERROR: {len(unfixable)} bibcode(s) cannot be repaired automatically:")
        for pk, ascl_id, bibcode, credit in unfixable:
            print(f"  pk={pk} {ascl_id}: bibcode {bibcode!r}, credit {credit!r}")
        conn.rollback()
        sys.exit(1)

    if dry_run:
        print(f"Dry run: {len(fixes)} bibcode(s) would be repaired.")
        conn.rollback()
    else:
        conn.commit()
        print(f"Repaired {len(fixes)} bibcode(s).")


if __name__ == "__main__":
    main()
