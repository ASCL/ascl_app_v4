"""Tests for ASCL bibcode generation (utilities/bibcode.py)."""

import pytest

from ascl_net_app.utilities.bibcode import bibcode_author_initial, make_bibcode


@pytest.mark.parametrize("credit, initial", [
	("Smith, Alice; Jones, Bob", "S"),
	("van Dokkum, Pieter", "V"),
	# Issue #18: pk 4570, 2512.020; ADS has 2025ascl.soft12020S
	("Šteinbergs, Jānis; Šķirmante, Kristīne", "S"),
	("  Østergaard, Peter", "O"),  # no Unicode decomposition; leading space
	# No A-Z letter: the editor must correct the credit
	("Иванов, Иван", None),
	("'t Hooft, Gerard", None),
	("", None),
])
def test_bibcode_author_initial(credit, initial):
	assert bibcode_author_initial(credit) == initial


def test_make_bibcode_uses_base_letter():
	assert make_bibcode("20", "2512.020", "Šteinbergs, Jānis") == "2025ascl.soft12020S"


def test_make_bibcode_refuses_credit_without_initial():
	with pytest.raises(ValueError):
		make_bibcode("20", "2512.020", "Иванов, Иван")
