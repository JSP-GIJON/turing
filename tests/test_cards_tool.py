from __future__ import annotations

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

	def fake_query_cards(**kwargs):
		captured.append(kwargs)
		return []

	monkeypatch.setattr(sc, "_query_cards", fake_query_cards)

	sc.search_cards(colors="W", subtypes="Warrior", cmc_lt=2)

	assert len(captured) == 2
	assert captured[0]["cmc"] == "0"
	assert captured[1]["cmc"] == "1"


def test_search_cards_supports_cmc_lte(monkeypatch):
	from tools import search_cards as sc

	captured = []

	def fake_query_cards(**kwargs):
		captured.append(kwargs)
		return []

	monkeypatch.setattr(sc, "_query_cards", fake_query_cards)

	sc.search_cards(cmc_lte=2)

	assert [call["cmc"] for call in captured] == ["0", "1", "2"]


def test_search_cards_deduplicates_results(monkeypatch):
	from tools import search_cards as sc

	c1 = SimpleNamespace(id="abc", multiverse_id=1, name="Card One", cmc=1)
	c2 = SimpleNamespace(id="abc", multiverse_id=1, name="Card One", cmc=1)

	monkeypatch.setattr(sc, "_query_cards", lambda **_: [c1, c2])

	results = sc.search_cards(cmc=1)
	assert len(results) == 1


def test_search_cards_allows_queries_without_cmc(monkeypatch):
	from tools import search_cards as sc

	captured = []

	def fake_query_cards(**kwargs):
		captured.append(kwargs)
		return []

	monkeypatch.setattr(sc, "_query_cards", fake_query_cards)

	sc.search_cards(colors="U", types="Creature")

	assert len(captured) == 1
	assert "cmc" not in captured[0]
	assert captured[0]["colors"] == "U"


def test_search_cards_filters_keywords_locally(monkeypatch):
	from tools import search_cards as sc

	flyer = SimpleNamespace(id="1", name="Wind Drake", text="Flying", cmc=2)
	non_flyer = SimpleNamespace(id="2", name="Bear Cub", text="", cmc=2)

	monkeypatch.setattr(sc, "_query_cards", lambda **_: [flyer, non_flyer])

	payload = sc.search_cards(types="Creature", keywords="Flying", include_metadata=True)

	assert [card["name"] for card in payload["results"]] == ["Wind Drake"]
	assert payload["applied_filters"]["local_verification"]["keywords"] == ["flying"]


def test_search_cards_filters_cmc_gte_locally(monkeypatch):
	from tools import search_cards as sc

	cheap = SimpleNamespace(id="1", name="Savannah Lions", cmc=1)
	expensive = SimpleNamespace(id="2", name="Serra Angel", cmc=5)

	monkeypatch.setattr(sc, "_query_cards", lambda **_: [cheap, expensive])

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

	def fake_query_cards(**kwargs):
		captured.append(kwargs)
		return []

	monkeypatch.setattr(sc, "_query_cards", fake_query_cards)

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
	monkeypatch.setattr(sc, "_query_cards", lambda **_: [card])

	result = sc.get_card_details(name="Ninja of the Deep Hours")
	assert result is not None
	assert result["name"] == "Ninja of the Deep Hours"


def test_get_card_details_by_multiverse_id_uses_http_wrapper(monkeypatch):
	from tools import search_cards as sc

	monkeypatch.setattr(
		sc,
		"_request_json",
		lambda *_, **__: {"card": {"id": "x", "name": "Lightning Bolt", "multiverseid": 123}},
	)

	result = sc.get_card_details(multiverse_id=123)
	assert result is not None
	assert result["name"] == "Lightning Bolt"
	assert result["multiverse_id"] == 123


def test_request_json_raises_timeout_error(monkeypatch):
	from tools import search_cards as sc

	def raise_timeout(*_, **__):
		raise socket.timeout("timed out")

	monkeypatch.setattr(sc, "urlopen", raise_timeout)

	with pytest.raises(TimeoutError, match="did not respond within"):
		sc._request_json("https://example.test/cards")


def test_request_json_passes_timeout_to_urlopen(monkeypatch):
	from tools import search_cards as sc

	class FakeResponse:
		def __enter__(self):
			return self

		def __exit__(self, exc_type, exc, tb):
			return False

		def read(self):
			return b'{"cards": []}'

	captured = {}

	def fake_urlopen(request, timeout=None):
		captured["full_url"] = request.full_url
		captured["timeout"] = timeout
		return FakeResponse()

	monkeypatch.setattr(sc, "urlopen", fake_urlopen)
	monkeypatch.setenv("MTG_CARD_API_TIMEOUT_SECONDS", "2.5")

	sc._request_json("https://example.test/cards", {"name": "Bolt"})

	assert captured["full_url"] == "https://example.test/cards?name=Bolt"
	assert captured["timeout"] == 2.5


def test_request_json_uses_default_timeout_for_invalid_env(monkeypatch):
	from tools import search_cards as sc

	class FakeResponse:
		def __enter__(self):
			return self

		def __exit__(self, exc_type, exc, tb):
			return False

		def read(self):
			return b'{"cards": []}'

	captured = {}

	def fake_urlopen(_request, timeout=None):
		captured["timeout"] = timeout
		return FakeResponse()

	monkeypatch.setattr(sc, "urlopen", fake_urlopen)
	monkeypatch.setenv("MTG_CARD_API_TIMEOUT_SECONDS", "invalid")

	sc._request_json("https://example.test/cards")

	assert captured["timeout"] == sc.DEFAULT_HTTP_TIMEOUT_SECONDS


def test_get_card_details_requires_identifier():
	from tools.search_cards import get_card_details

	with pytest.raises(ValueError):
		get_card_details()
