"""Every repo file a configuration file points to must exist.

Gate over the whole class: any relative path containing '/' in a .cfg file
(e.g. "v3_to_v4_migration/create_abuse_blocker_tables.sql") is read as a path
from the repository root and must exist there.

Blind spots: bare file names (they are usually placeholders such as
my_config.cfg, or the file's own name), absolute paths (host paths such as
/etc/ascl/secrets.cfg), and paths without one of the extensions below.
"""

import pathlib
import re

import pytest

CONFIG_DIR = pathlib.Path(__file__).resolve().parents[1] / "configuration_files"
REPO_ROOT = pathlib.Path(__file__).resolve().parents[4]
PATH_RE = re.compile(r"(?<![\w/.~-])(\w[\w.-]*(?:/[\w.-]+)+\.(?:sql|py|cfg|toml|md|sh))\b")


def _references():
	for cfg in sorted(CONFIG_DIR.glob("*.cfg")):
		for lineno, line in enumerate(cfg.read_text().splitlines(), 1):
			for match in PATH_RE.finditer(line):
				yield cfg.name, lineno, match.group(1)


@pytest.mark.parametrize("cfg, lineno, ref", list(_references()))
def test_config_reference_exists(cfg, lineno, ref):
	assert (REPO_ROOT / ref).exists(), f"{cfg}:{lineno} points to {ref}, which does not exist"
