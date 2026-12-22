"""Author name normalization to the ASCL credit format, 'Family, Given M.'"""

import pytest
import requests

from ascl_net_app.utilities.author_names import normalize_author_name, split_author_name


# Expected values are the ASCL credit format: family name (with suffix),
# comma, given name, middle names as initials.
@pytest.mark.parametrize("raw, normalized", [
	("John Quincy Smith Jr.", "Smith Jr., John Q."),
	("Smith, John Q.", "Smith, John Q."),
	("van der Berg, Anna Maria", "van der Berg, Anna M."),
	# Joined initials are given + middle, not a degree suffix like "B.A."
	("Bassett, B.A.", "Bassett, B. A."),
	("Madonna", "Madonna"),
	# "Family, Given" trusts the comma: no title guess ("Lady"), no particle
	# guess ("San" is a given name here)
	("Henao, Lady", "Henao, Lady"),
	("Chu, Chung San", "Chu, Chung S."),
	# after an initial, "San" is the family-name particle
	("Juan, J. San", "San Juan, J."),
	# a stray comma before a middle initial
	("Lightfoot, John, L.", "Lightfoot, John L."),
	# a particle written after the given names joins the family name
	("Lalla, Niccolò Di", "Di Lalla, Niccolò"),
	("Westin, Paul III", "Westin III, Paul"),
	("Smith, John jr", "Smith jr, John"),
	# a leading title is dropped; a nickname in the family part too
	("Smith, Dr. John", "Smith, John"),
	("Dr. Smith, John", "Smith, John"),
	("Smith (Bill), William", "Smith, William"),
	# "et al." marks several people: left to the parser, not initialed
	("Doe, J. et al.", "Doe, J. et al."),
	# organizations are kept as written
	("LIGO Scientific Collaboration", "LIGO Scientific Collaboration"),
	("Laboratoire d'Aérologie", "Laboratoire d'Aérologie"),
	# classified once, on the cleaned name, so rendering keeps the given name
	("Center\u200bman, David", "Centerman, David"),
])
def test_normalize_author_name(raw, normalized):
	assert normalize_author_name(raw)[0] == normalized


# The fields the migration stores in author.given/middle/family. An
# organization keeps its whole name as the family name; a keyword inside a
# nickname, or a surname, does not make an organization.
@pytest.mark.parametrize("raw, given, middle, family, title", [
	("SDSS Collaboration, the", "", "", "SDSS Collaboration, the", ""),
	("Associated Universities, Inc.", "", "", "Associated Universities, Inc.", ""),
	("Smith, John (NASA)", "John", "", "Smith", ""),
	("Van Branch, David", "David", "", "Van Branch", ""),
	# a dropped title is still reported (the admin endpoint returns it)
	("Smith, Dr. John", "John", "", "Smith", "Dr."),
])
def test_split_author_name(raw, given, middle, family, title):
	name = split_author_name(raw)
	assert (name.given, name.middle, name.family, name.title) == (given, middle, family, title)


def _orcid_name(given, family):
	return {"given-names": {"value": given}, "family-name": {"value": family}}


# ORCID gives given and family names separately, a missing one as null and a
# private name as a null "name"; a compound family name stays whole instead of
# being re-parsed. None for the expected name means found: false.
@pytest.mark.parametrize("orcid_name, name", [
	(_orcid_name("María", "García López"), "García López, María"),
	(_orcid_name("John Quincy", "Smith"), "Smith, John Q."),
	(_orcid_name(None, "Smith"), "Smith"),
	(_orcid_name("William (Bill)", "Smith"), "Smith, William"),
	(_orcid_name("William 'Bill'", "Smith"), "Smith, William"),
	(_orcid_name("D'Arcy", "Smith"), "Smith, D'Arcy"),
	(_orcid_name("B.A.", "Bassett"), "Bassett, B. A."),
	# a given name the full parser would read as a family-name particle
	(_orcid_name("De Hua", "Wang"), "Wang, De H."),
	# ORCID's fields are trusted: no particle moved out of the given names
	(_orcid_name("Maria De", "García López"), "García López, Maria D."),
	(None, None),
])
def test_orcid_lookup_name(client, monkeypatch, orcid_name, name):
	record = {"person": {"name": orcid_name}}

	class Response:
		status_code = 200
		def json(self):
			return record

	monkeypatch.setattr(requests, "get", lambda *args, **kwargs: Response())
	data = client.get("/api/orcid_lookup/0000-0002-1825-0097").get_json()
	assert data["found"] is (name is not None)
	assert data.get("name") == name
	if name is None:
		assert data["error"] == "No name found for this ORCID"


def test_public_normalize_name_endpoint(client):
	response = client.post("/api/normalize_name", json={"name": "John Quincy Smith"})
	assert response.status_code == 200
	assert response.get_json()["normalized"] == "Smith, John Q."
