"""Author name normalization to the ASCL credit format, 'Family, Given M.'"""

import pytest

from ascl_net_app.utilities.author_names import format_author_name, normalize_author_name


# Expected values are the ASCL credit format: family name (with suffix),
# comma, given name, middle names as initials.
@pytest.mark.parametrize("raw, normalized", [
	("John Quincy Smith Jr.", "Smith Jr., John Q."),
	("Smith, John Q.", "Smith, John Q."),
	("van der Berg, Anna Maria", "van der Berg, Anna M."),
	# Joined initials are given + middle, not a degree suffix like "B.A."
	("Bassett, B.A.", "Bassett, B. A."),
	("Madonna", "Madonna"),
])
def test_normalize_author_name(raw, normalized):
	assert normalize_author_name(raw)[0] == normalized


# ORCID gives given and family names separately; a compound family name
# stays whole instead of being re-parsed into middle + family.
@pytest.mark.parametrize("given, family, formatted", [
	("María", "García López", "García López, María"),
	("John Quincy", "Smith", "Smith, John Q."),
	("", "Smith", "Smith"),
])
def test_format_author_name(given, family, formatted):
	assert format_author_name(given, family) == formatted


def test_public_normalize_name_endpoint(client):
	response = client.post("/api/normalize_name", json={"name": "John Quincy Smith"})
	assert response.status_code == 200
	assert response.get_json()["normalized"] == "Smith, John Q."
