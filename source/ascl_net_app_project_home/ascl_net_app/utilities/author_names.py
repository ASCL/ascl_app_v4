"""Author names in the ASCL credit format, 'Family, Given M.'"""

import re

from nameparser import parse

# A nickname in parentheses (ASCII or full-width), double quotes, or single
# quotes around a whole word (so the apostrophe in "D'Arcy" stays).
_NICKNAME = re.compile(r'''\s*(?:[(（][^)）]*[)）]|["“][^"”]*["”]|(?<!\S)['‘][^'’]*['’](?!\S))''')
# Between joined initials: "B.A." -> "B." "A."; "J.-P." stays whole.
_AFTER_INITIAL = re.compile(r"(?<=\.)(?=[^\s.\-])")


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

	Both fields are taken as what they say they are: the family name is used
	as given, so 'García López' stays whole, and the given names are not run
	through the full parser, whose title, particle and suffix guesses would
	drop a given name such as 'De'. Nicknames are removed, joined initials
	split, the first given name kept and the rest initialed.
	"""
	family = family_name.strip()
	tokens = [
		part
		for token in _NICKNAME.sub("", given_names).split()
		for part in _AFTER_INITIAL.split(token)
	]
	if not tokens:
		return family
	return _render(family, tokens[0], " ".join(tokens[1:]))
