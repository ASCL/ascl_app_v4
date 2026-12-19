"""ADS bibcodes for ASCL entries.

An ASCL bibcode is 19 ASCII characters, e.g. ``2025ascl.soft12020S``:
the four-digit year (century + the ASCL ID's YY), ``ascl.soft``, the ASCL
ID's MM and NNN, and the initial of the first author's surname as a letter
A-Z. ADS rejects a bibcode whose last character is anything else, so a
surname starting with a diacritic (Š, Å, Ø) takes its base letter.

Standard library only: the v3 -> v4 migration imports this module too.
"""

import re
import unicodedata

BIBCODE_RE = re.compile(r'^\d{4}ascl\.soft\d{5}[A-Z]$')

# Letters with no Unicode decomposition to a base letter.
_NO_DECOMPOSITION = {
	'Ø': 'O', 'ø': 'O',
	'Ł': 'L', 'ł': 'L',
	'Đ': 'D', 'đ': 'D', 'Ð': 'D', 'ð': 'D',
	'Æ': 'A', 'æ': 'A',
	'Œ': 'O', 'œ': 'O',
	'Þ': 'T', 'þ': 'T',
	'Ħ': 'H', 'ħ': 'H',
	'ß': 'S',
	'ı': 'I',
}


def bibcode_author_initial(credit):
	"""The bibcode's final letter for a credit string, or None if there is none.

	`credit` is the codes.credit value, "Surname, Given; Surname, Given; ...".
	Returns an uppercase A-Z letter, or None when the first character does
	not map to one (punctuation, a digit, a non-Latin script).
	"""
	first = (credit or '').strip()[:1]
	if not first:
		return None
	base = _NO_DECOMPOSITION.get(first)
	if base is None:
		base = unicodedata.normalize('NFKD', first)[0]
	base = base.upper()
	return base if 'A' <= base <= 'Z' else None


def bibcode_is_current(bibcode, ascl_id):
	"""True if a stored bibcode is well formed and belongs to `ascl_id`.

	Such a bibcode is kept when an entry is re-saved: ADS has published it,
	so a later change to the credit must not change it. A missing or
	malformed bibcode, or one left from an earlier ASCL ID, is regenerated.
	"""
	if not bibcode or not BIBCODE_RE.match(bibcode):
		return False
	return bibcode[2:4] == ascl_id[:2] and bibcode[13:18] == ascl_id[2:4] + ascl_id[5:8]


def make_bibcode(century, ascl_id, credit):
	"""The bibcode for a published entry.

	Raises ValueError when no initial can be derived from `credit`; callers
	check `bibcode_author_initial` first and show the editor an error.
	"""
	initial = bibcode_author_initial(credit)
	if initial is None:
		raise ValueError(f"No bibcode initial in credit {credit!r}")
	bibcode = f"{century}{ascl_id[:2]}ascl.soft{ascl_id[2:4]}{ascl_id[5:8]}{initial}"
	if not BIBCODE_RE.match(bibcode):
		raise ValueError(f"Malformed bibcode {bibcode!r} from century {century!r}, ASCL ID {ascl_id!r}")
	return bibcode
