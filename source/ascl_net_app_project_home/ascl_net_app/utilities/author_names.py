"""Author names in the ASCL credit format, 'Family, Given M.'"""

from nameparser import parse


def _initials(names):
	"""Middle names as initials; tokens already ending in '.' are kept."""
	return " ".join(
		m[0] + "." if len(m) > 1 and not m.endswith(".") else m
		for m in names.split()
	)


def _render(family, given, middle):
	given_parts = [p for p in (given, _initials(middle)) if p]
	if family and given_parts:
		return f"{family}, {' '.join(given_parts)}"
	return family or " ".join(given_parts)


def normalize_author_name(name_input):
	"""Parse an author name and render it as 'Family Suffix, Given M.'

	Returns (normalized, parsed), where parsed is nameparser's ParsedName.
	A name with no parsed parts is returned as given.
	"""
	name = parse(name_input)
	family = name.family
	if name.suffix:
		family = f"{family} {name.suffix}"
	normalized = _render(family, name.given, name.middle) or name_input
	return normalized, name


def format_author_name(given_names, family_name):
	"""Render names that arrive already split (as ORCID gives them).

	The family name is used as given, so a compound surname such as
	'García López' is not re-parsed. The given names are parsed in the
	'Family, Given' form, which drops nicknames ('William (Bill)') and splits
	joined initials ('B.A.'), as normalize_author_name() does.
	"""
	family = family_name.strip()
	if not given_names.strip():
		return family
	name = parse(f"{family}, {given_names}")
	return _render(family, name.given, name.middle)
