"""Tests for admin page access control and authenticated page rendering."""

import pytest


# ---------------------------------------------------------------------------
# Helper to simulate a logged-in admin session
# ---------------------------------------------------------------------------

@pytest.fixture()
def admin_client(client):
	"""Flask test client with admin session pre-set."""
	with client.session_transaction() as sess:
		sess["user_id"] = 1
	return client


# ---------------------------------------------------------------------------
# Unauthenticated access should redirect
# ---------------------------------------------------------------------------

PROTECTED_ROUTES = [
	"/admin/dashboard",
	"/admin/unpublished",
	"/admin/archived",
	"/admin/insert_code",
	"/admin/corrections",
	"/admin/emac",
]


@pytest.mark.parametrize("path", PROTECTED_ROUTES)
def test_admin_routes_redirect_when_not_logged_in(client, path):
	"""Admin routes should redirect unauthenticated users, not 500."""
	resp = client.get(path, follow_redirects=False)
	assert resp.status_code in (301, 302), \
		f"{path} returned {resp.status_code} for unauthenticated user"


# ---------------------------------------------------------------------------
# Authenticated admin pages
# ---------------------------------------------------------------------------

def test_admin_home_renders_when_logged_in(admin_client):
	resp = admin_client.get("/admin/")
	assert resp.status_code == 200


def test_admin_insert_code_form_renders(admin_client):
	resp = admin_client.get("/admin/insert_code")
	assert resp.status_code == 200
	html = resp.get_data(as_text=True)
	assert "title" in html.lower()


def test_admin_typesense_status_endpoint(client, monkeypatch):
	from ascl_net_app.services import typesense_client

	class FakeTypesenseClient:
		enabled = True
		base_url = "http://127.0.0.1:8108"
		collection = "codes"
		fallback_to_mysql = True

		def is_healthy(self, force_check=False):
			return True

		def get_stats(self):
			return {"num_documents": 1234}

	with client.session_transaction() as sess:
		sess["user_id"] = 1

	monkeypatch.setattr(typesense_client, "get_typesense_client", lambda: FakeTypesenseClient())

	resp = client.get("/admin/api/typesense_status")
	assert resp.status_code == 200
	payload = resp.get_json()
	assert payload["enabled"] is True
	assert payload["healthy"] is True
	assert payload["authenticated"] is True
	assert payload["num_documents"] == 1234


# ---------------------------------------------------------------------------
# EMAC links overview
# ---------------------------------------------------------------------------

def test_admin_emac_page_renders(admin_client):
	resp = admin_client.get("/admin/emac")
	assert resp.status_code == 200
	html = resp.get_data(as_text=True)
	assert "EMAC Links" in html
	assert "emac.gsfc.nasa.gov" in html


def test_admin_emac_csv_export(admin_client):
	resp = admin_client.get("/admin/emac?format=csv")
	assert resp.status_code == 200
	assert "text/csv" in resp.headers["Content-Type"]
	assert "ascl_emac_links.csv" in resp.headers["Content-Disposition"]

	lines = resp.get_data(as_text=True).splitlines()
	assert lines[0].startswith("ascl_id,title,emac_url,cid,in_link_table,in_notes")
	assert len(lines) > 1


def test_emac_cid_parsing():
	from ascl_net_app.controllers.admin import _emac_cid

	assert _emac_cid("https://emac.gsfc.nasa.gov?cid=2503-002") == "2503-002"
	assert _emac_cid("https://emac.gsfc.nasa.gov/?cid=2207-136") == "2207-136"
	assert _emac_cid("https://emac.gsfc.nasa.gov/?foo=1&cid=2207-136#x") == "2207-136"
	assert _emac_cid("https://emac.gsfc.nasa.gov/") is None


def test_emac_note_line_parsing():
	from ascl_net_app.controllers.admin import _emac_note_lines

	lines = _emac_note_lines(
		"20141117: Added email address\n"
		"20250613 aa: Adding EMAC link\n"
		"https://emac.gsfc.nasa.gov?cid=2503-002"
	)
	assert len(lines) == 2
	assert lines[0]["date"] == "2025-06-13"
	assert lines[0]["initials"] == "aa"
	assert lines[0]["text"] == "Adding EMAC link"
	# A bare URL line carries no date of its own.
	assert lines[1]["date"] is None

	# Initials may be separated by a slash rather than a colon.
	slashed = _emac_note_lines("20250304 aa/EMAC")
	assert slashed[0]["date"] == "2025-03-04"
	assert slashed[0]["initials"] == "aa"

	# "emacss" is a code name, not an EMAC mention.
	assert _emac_note_lines(
		"20231006 kd: Changed url to https://github.com/emacss/emacss"
	) == []


# ---------------------------------------------------------------------------
# Unpublished page sorting (issue #22)
# ---------------------------------------------------------------------------

def _unpublished_rows(admin_client, order, direction):
	"""(pk, added-date) for each table row, in page order."""
	import re
	resp = admin_client.get(f"/admin/unpublished?per_page=0&order={order}&dir={direction}")
	assert resp.status_code == 200
	html = resp.get_data(as_text=True)
	table = html[html.index('<table class="admin-table">'):html.index("</table>")]
	return re.findall(r"<tr>\s*<td>(\d+)</td>.*?<td style=\"white-space:nowrap\">([^<]*)</td>", table, re.S)


@pytest.mark.parametrize("order", ["date", "title"])
def test_unpublished_sort_asc_reverses_desc(admin_client, order):
	"""pk breaks ties in the sort direction, so asc is exactly desc reversed."""
	desc = [pk for pk, _ in _unpublished_rows(admin_client, order, "desc")]
	asc = [pk for pk, _ in _unpublished_rows(admin_client, order, "asc")]
	assert len(desc) > 1
	assert asc == desc[::-1]


def test_unpublished_sort_by_date_orders_added_dates(admin_client):
	dates = [d for _, d in _unpublished_rows(admin_client, "date", "desc") if d != "N/A"]
	assert len(dates) > 1
	assert dates == sorted(dates, reverse=True)


@pytest.mark.parametrize("query", ["order=size", "dir=up"])
def test_unpublished_sort_rejects_unknown_values(admin_client, query):
	assert admin_client.get(f"/admin/unpublished?{query}").status_code == 400


# ---------------------------------------------------------------------------
# Codes Not Updated Since (issue #1): a compact list, one link per code
# ---------------------------------------------------------------------------

def test_not_updated_since_lists_one_edit_link_per_code(admin_client):
	import re
	html = admin_client.get("/admin/not-updated-since?date=21000101").get_data(as_text=True)
	match_count = int(re.search(r"(\d+) of \d+ published codes", html).group(1))
	items = re.findall(r'<li title="([^"]*)"><a href="/admin/update_code/\d+">[^<]+</a> '
					   r'<span class="code-name">([^<]*)</span></li>', html)
	assert match_count > 0
	assert len(items) == match_count
	# The name shown is the part of the title before its colon.
	assert all(title.startswith(name) for title, name in items)
