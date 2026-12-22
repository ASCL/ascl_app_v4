"""Author name normalization to the ASCL credit format, 'Family, Given M.'"""

from nameparser import parse


def normalize_author_name(name_input):
	"""Parse an author name and render it as 'Family Suffix, Given M.'

	Returns (normalized, parsed), where parsed is nameparser's ParsedName.
	Middle names become initials; a name with no parsed parts is returned
	as given.
	"""
	name = parse(name_input)

	parts = []
	family = name.family
	if name.suffix:
		family = f"{family} {name.suffix}"
	if family:
		parts.append(family)

	given_parts = []
	if name.given:
		given_parts.append(name.given)
	if name.middle:
		given_parts.append(" ".join(
			m[0] + "." if len(m) > 1 and not m.endswith(".") else m
			for m in name.middle.split()
		))

	if given_parts:
		if parts:
			parts[0] += ","
		parts.extend(given_parts)

	normalized = " ".join(parts) if parts else name_input
	return normalized, name
