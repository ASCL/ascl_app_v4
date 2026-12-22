"""Author names in the ASCL credit format, 'Family, Given M.'

The app (typed, ADS and ORCID names) and the v3 -> v4 migration
(codes.credit -> the author table) both split names here, so they agree on
given, middle and family. The author table has no suffix column (issue #36),
so a suffix ("Jr.", "III") is kept only in author.name.
"""

import re
from dataclasses import dataclass

import nameparser
from nameparser import parse

# 2.8 also has parse() but splits names differently; before 2.8 there is none.
if nameparser.__version__.split(".")[0] != "3":
	raise ImportError(f'nameparser {nameparser.__version__} found; needs "nameparser>=3,<4"')

# A nickname in parentheses (ASCII or full-width), double quotes, or single
# quotes around a whole word (so the apostrophe in "D'Arcy" stays).
_NICKNAME = re.compile(r'''\s*(?:[(（][^)）]*[)）]|["“][^"”]*["”]|(?<!\S)['‘][^'’]*['’](?!\S))''')
# Between joined initials: "B.A." -> "B." "A."; "J.-P." stays whole.
_AFTER_INITIAL = re.compile(r"(?<=\.)(?=[^\s.\-])")
# Generational suffixes, as written after a second comma ("Gott, J. Richard,
# III") or at the end of the family name ("Allam Jr, Tarek").
_SUFFIX = re.compile(r"^(?:Jr\.?|Sr\.?|II|III|IV)$", re.IGNORECASE)
# Academic and courtesy titles written before the given names ("Smith, Dr.
# John"). Only these, not the parser's long list, which takes given names
# such as "Lady" for titles.
_TITLES = {"dr", "dr.", "prof", "prof.", "mr", "mr.", "mrs", "mrs.", "ms", "ms."}
# Family-name particles that some credits put after the given names
# ("Lalla, Niccolò Di"); moved to the front of the family name. "San" is not
# here as such: in "Chu, Chung San" it is a given name, so it counts as a
# particle only after an initial ("Juan, J. San"). Known limit: some of these are
# also Vietnamese or Chinese given-name syllables ("Tran, Minh Van" becomes
# "Van Tran, Minh"); the current credits it changes are all particles.
_PARTICLES = {"al", "da", "das", "de", "del", "della", "den", "der", "di", "do",
	"dos", "du", "el", "la", "le", "ten", "ter", "van", "von"}
# Zero-width characters pasted in with some names.
_ZERO_WIDTH = re.compile("[\u200b\u200c\u200d\u2060\ufeff]")
# Words that mark an organization rather than a person ("LIGO Scientific
# Collaboration", "SunPy Development Team"); such a name is kept as written.
# A word that is also a common surname (Branch, as in "Branch, David") is
# left out, since a keyword anywhere in the name decides.
_ORGANIZATION = re.compile(
	r"\b(?:collaboration|consortium|team|group|community|developers|contributors"
	r"|cent(?:er|re)|universi[a-zà-ÿ]*|institut[a-z]*|observ(?:ator|atoire)[a-z]*"
	r"|labor(?:ator|atoire)[a-z]*|division|department|project|initiative"
	r"|facility|archive|inc|corporation|nasa)\b",
	re.IGNORECASE,
)


@dataclass
class AuthorName:
	given: str = ""
	middle: str = ""
	family: str = ""
	suffix: str = ""
	title: str = ""
	organization: bool = False


def _given_tokens(given_names):
	"""Given names as tokens: nicknames removed, joined initials split."""
	return [
		part
		for token in _NICKNAME.sub("", given_names).split()
		for part in _AFTER_INITIAL.split(token)
	]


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


def _comma_form(family, given_names, suffix):
	"""'Family, Given' from free text, where a credit may put a suffix or a
	family-name particle after the given names ("Westin, Paul III", "Lalla,
	Niccolò Di"); they join the family name, but the first given name always
	stays (a given name such as "De")."""
	tokens = _given_tokens(given_names)
	titles = []
	while len(tokens) > 1 and tokens[0].lower() in _TITLES:
		titles.append(tokens.pop(0))
	if not suffix and len(tokens) > 1 and _SUFFIX.match(tokens[-1]):
		suffix = tokens.pop()
	particles = []
	while len(tokens) > 1 and (
		tokens[-1].lower() in _PARTICLES
		or (tokens[-1].lower() == "san" and tokens[-2].endswith("."))
	):
		particles.insert(0, tokens.pop())
	return AuthorName(
		given=tokens[0] if tokens else "",
		middle=" ".join(tokens[1:]),
		family=" ".join(particles + [family]),
		suffix=suffix,
		title=" ".join(titles),
	)


def is_organization(name):
	"""An organization keyword anywhere outside a nickname ("Smith, John
	(NASA)" is a person).

	Known limits of a keyword list: a surname that is a keyword ("Center,
	David") is read as an organization (no current credit), and an
	organization named only by words not in the list, or whose only keyword
	is in parentheses, as a person. A person typed with an affiliation
	("Smith, John, University of X") is kept whole, as an organization. Current credits of that second kind
	("U.S. Navy", "N-Body Shop", "Science Software Branch at STScI", bare
	acronyms such as "JPL") are split as people, as they were before.
	"""
	return bool(_ORGANIZATION.search(_NICKNAME.sub("", name)))


def split_author_name(name_input):
	"""Split one author name into given, middle, family and suffix.

	- An organization keeps its whole name as the family name.
	- 'Family, Given' (the ASCL and ADS form): everything before the first
	  comma is the family name, as written, so the parser's title and
	  particle guesses cannot override the comma; a generational suffix after
	  a second comma or at the end of the family name is the suffix.
	  Particles written after the given names ("Lalla, Niccolò Di") join the
	  front of the family name; a "Dr." or "Prof." before either part is
	  dropped.
	- Anything else, including a comma form with more parts than that or
	  with "and", "&" or "et al." (several people in one entry), is left to
	  nameparser.
	"""
	name = " ".join(_ZERO_WIDTH.sub("", name_input).split())
	if is_organization(name):
		return AuthorName(family=name, organization=True)

	parts = [p.strip() for p in name.split(",")]
	several_people = re.search(r"\band\b|&|\bet al\b", name, re.IGNORECASE)
	if len(parts) in (2, 3) and parts[0] and parts[1] and not several_people:
		suffix = parts[2] if len(parts) == 3 else ""
		# A stray comma before a middle initial ("Lightfoot, John, L."); with
		# more than one given word ("Pavlov, A. Quirrenbach, A.") it is more
		# likely a second person, left to the parser.
		if suffix and len(parts[1].split()) == 1 and re.fullmatch(r"(?:\w\.\s*)+", suffix):
			parts[1], suffix = f"{parts[1]} {suffix}", ""
		if not suffix or _SUFFIX.match(suffix):
			family_words = _NICKNAME.sub("", parts[0]).split()
			family_titles = []
			while len(family_words) > 1 and family_words[0].lower() in _TITLES:
				family_titles.append(family_words.pop(0))
			if not suffix and len(family_words) > 1 and _SUFFIX.match(family_words[-1]):
				suffix = family_words.pop()
			name = _comma_form(" ".join(family_words), parts[1], suffix)
			name.title = " ".join(family_titles + ([name.title] if name.title else []))
			return name

	parsed = parse(name)
	return AuthorName(parsed.given, parsed.middle, parsed.family, parsed.suffix, parsed.title)


def normalize_author_name(name_input):
	"""Render an author name as 'Family Suffix, Given M.'

	Returns (normalized, AuthorName). An organization, or a name with no
	parsed parts, is returned as written.
	"""
	name = split_author_name(name_input)
	if name.organization:
		return name.family, name
	family = f"{name.family} {name.suffix}" if name.suffix else name.family
	return _render(family, name.given, name.middle) or name_input, name


def format_author_name(given_names, family_name):
	"""Render names that arrive already split (as ORCID gives them).

	Both fields are taken as what they say they are: the family name is used
	as given, so 'García López' stays whole, and the given names are not run
	through the full parser, whose title, particle and suffix guesses would
	drop a given name such as 'De'. Nicknames are removed, joined initials
	split, the first given name kept and the rest initialed.
	"""
	tokens = _given_tokens(given_names)
	return _render(family_name.strip(), tokens[0] if tokens else "", " ".join(tokens[1:]))
