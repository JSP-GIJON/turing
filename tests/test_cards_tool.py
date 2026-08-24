from __future__ import annotations

from contextlib import nullcontext
import socket
from types import SimpleNamespace

import pytest

def test_search_cards_rejects_cmc_and_cmc_lt():
	from tools.search_cards import search_cards

	with pytest.raises(ValueError):
		search_cards(cmc=1, cmc_lt=2)


def test_search_cards_uses_multiple_queries_for_cmc_lt(monkeypatch):
	from tools import search_cards as sc

	captured = []

	def fake_query_cards_page(**kwargs):
		captured.append(kwargs)
		return []

	monkeypatch.setattr(sc, "_query_cards_page", fake_query_cards_page)

	sc.search_cards(colors="W", subtypes="Warrior", cmc_lt=2)

	assert len(captured) == 2
	assert captured[0]["cmc"] == "0"
	assert captured[1]["cmc"] == "1"


def test_search_cards_supports_cmc_lte(monkeypatch):
	from tools import search_cards as sc

	captured = []

	def fake_query_cards_page(**kwargs):
		captured.append(kwargs)
		return []

	monkeypatch.setattr(sc, "_query_cards_page", fake_query_cards_page)

	sc.search_cards(cmc_lte=2)

	assert [call["cmc"] for call in captured] == ["0", "1", "2"]


def test_search_cards_deduplicates_results(monkeypatch):
	from tools import search_cards as sc

	c1 = SimpleNamespace(id="abc", multiverse_id=1, name="Card One", cmc=1)
	c2 = SimpleNamespace(id="abc", multiverse_id=1, name="Card One", cmc=1)

	monkeypatch.setattr(sc, "_query_cards_page", lambda **_: [c1, c2])

	results = sc.search_cards(cmc=1)
	assert len(results) == 1


def test_search_cards_allows_queries_without_cmc(monkeypatch):
	from tools import search_cards as sc

	captured = []

	def fake_query_cards_page(**kwargs):
		captured.append(kwargs)
		return []

	monkeypatch.setattr(sc, "_query_cards_page", fake_query_cards_page)

	sc.search_cards(colors="U", types="Creature")

	assert len(captured) == 1
	assert "cmc" not in captured[0]
	assert captured[0]["colors"] == "U"


def test_search_cards_filters_keywords_locally(monkeypatch):
	from tools import search_cards as sc

	flyer = SimpleNamespace(id="1", name="Wind Drake", text="Flying", cmc=2)
	non_flyer = SimpleNamespace(id="2", name="Bear Cub", text="", cmc=2)

	monkeypatch.setattr(sc, "_query_cards_page", lambda **_: [flyer, non_flyer])

	payload = sc.search_cards(types="Creature", keywords="Flying", include_metadata=True)

	assert [card["name"] for card in payload["results"]] == ["Wind Drake"]
	assert payload["applied_filters"]["local_verification"]["keywords"] == ["flying"]


def test_search_cards_filters_cmc_gte_locally(monkeypatch):
	from tools import search_cards as sc

	cheap = SimpleNamespace(id="1", name="Savannah Lions", cmc=1)
	expensive = SimpleNamespace(id="2", name="Serra Angel", cmc=5)

	monkeypatch.setattr(sc, "_query_cards_page", lambda **_: [cheap, expensive])

	payload = sc.search_cards(colors="W", cmc_gte=4, include_metadata=True)

	assert [card["name"] for card in payload["results"]] == ["Serra Angel"]
	assert payload["applied_filters"]["local_verification"]["cmc_gte"] == 4


def test_search_cards_rejects_page_with_synthetic_filters():
	from tools.search_cards import search_cards

	with pytest.raises(ValueError, match="page solo es compatible"):
		search_cards(cmc_lte=2, page=2)


def test_search_cards_passes_extended_backend_filters(monkeypatch):
	from tools import search_cards as sc

	captured = []

	def fake_query_cards_page(**kwargs):
		captured.append(kwargs)
		return []

	monkeypatch.setattr(sc, "_query_cards_page", fake_query_cards_page)

	payload = sc.search_cards(
		colors="W",
		supertypes="Legendary",
		types="Creature",
		subtypes="Warrior",
		set_code="KTK",
		rarity="Rare",
		game_format="Commander",
		legality="Legal",
		text="Flying",
		include_metadata=True,
	)

	assert captured[0]["supertypes"] == "Legendary"
	assert captured[0]["set"] == "KTK"
	assert captured[0]["gameFormat"] == "Commander"
	assert payload["applied_filters"]["backend"]["text"] == "Flying"


def test_get_card_details_by_name(monkeypatch):
	from tools import search_cards as sc

	card = SimpleNamespace(id="x", name="Ninja of the Deep Hours", text="Ninjutsu {1}{U}")
	monkeypatch.setattr(sc, "_query_cards_page", lambda **_: [card])

	result = sc.get_card_details(name="Ninja of the Deep Hours")
	assert result is not None
	assert result["name"] == "Ninja of the Deep Hours"


def test_get_card_details_by_multiverse_id_uses_sdk_find(monkeypatch):
	from tools import search_cards as sc

	card = SimpleNamespace(id="x", name="Lightning Bolt", multiverse_id=123)
	monkeypatch.setattr(sc, "_execute_sdk_call", lambda operation: card)

	result = sc.get_card_details(multiverse_id=123)
	assert result is not None
	assert result["name"] == "Lightning Bolt"
	assert result["multiverse_id"] == 123


def test_execute_sdk_call_raises_timeout_error(monkeypatch):
	from tools import search_cards as sc

	monkeypatch.setattr(sc, "_restclient_timeout", lambda _timeout: nullcontext())

	def raise_timeout():
		raise socket.timeout("timed out")

	with pytest.raises(TimeoutError, match="did not respond within"):
		sc._execute_sdk_call(raise_timeout)


def test_execute_sdk_call_formats_mtg_exception(monkeypatch):
	from tools import search_cards as sc
	from mtgsdk.restclient import MtgException

	monkeypatch.setattr(sc, "_restclient_timeout", lambda _timeout: nullcontext())

	def raise_mtg_exception():
		raise MtgException(b'{"status":403,"error":"Rate Limit Exceeded"}')

	with pytest.raises(RuntimeError, match="Rate Limit Exceeded"):
		sc._execute_sdk_call(raise_mtg_exception)


def test_get_card_details_requires_identifier():
	from tools.search_cards import get_card_details

	with pytest.raises(ValueError):
		get_card_details()


def test_query_cards_caps_auto_pagination(monkeypatch):
	from tools import search_cards as sc

	captured_pages = []

	def fake_query_cards_page(**kwargs):
		captured_pages.append(kwargs["page"])
		return [SimpleNamespace(id="x", name="Card")] 

	monkeypatch.setattr(sc, "_query_cards_page", fake_query_cards_page)
	monkeypatch.setenv("MTG_CARD_API_MAX_AUTO_PAGES", "2")

	results = sc._query_cards(colors="W")

	assert captured_pages == [1, 2]
	assert len(results) == 2


def test_query_cards_no_cap_when_page_is_explicit(monkeypatch):
	from tools import search_cards as sc

	captured_pages = []

	def fake_query_cards_page(**kwargs):
		captured_pages.append(kwargs["page"])
		return [SimpleNamespace(id="only", name="One")]

	monkeypatch.setattr(sc, "_query_cards_page", fake_query_cards_page)
	monkeypatch.setenv("MTG_CARD_API_MAX_AUTO_PAGES", "1")

	results = sc._query_cards(page=4, colors="W")

	assert captured_pages == [4]
	assert len(results) == 1


def test_restclient_timeout_injects_timeout(monkeypatch):
	from tools import search_cards as sc

	captured = {}

	def fake_urlopen(*args, **kwargs):
		captured["timeout"] = kwargs.get("timeout")
		return object()

	monkeypatch.setattr(sc.mtg_restclient, "urlopen", fake_urlopen)

	with sc._restclient_timeout(2.5):
		sc.mtg_restclient.urlopen("https://example.test")

	assert captured["timeout"] == 2.5
