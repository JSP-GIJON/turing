from __future__ import annotations

import socket
from types import SimpleNamespace

import pytest


class FakeQuery:
	def __init__(self, where_calls=None):
		self.where_calls = where_calls or []

	def where(self, **kwargs):
		return FakeQuery(self.where_calls + [kwargs])

	def all(self):
		return []


def test_search_cards_rejects_cmc_and_cmc_lt():
	from tools.search_cards import search_cards

	with pytest.raises(ValueError):
		search_cards(cmc=1, cmc_lt=2)


def test_search_cards_uses_multiple_queries_for_cmc_lt(mocker):
	from tools import search_cards as sc

	captured = []

	def fake_query_cards(**kwargs):
		captured.append(kwargs)
		return []

	mocker.patch.object(sc, "_query_cards", side_effect=fake_query_cards)

	sc.search_cards(colors="W", subtypes="Warrior", cmc_lt=2)

	assert len(captured) == 2
	assert captured[0]["cmc"] == "0"
	assert captured[1]["cmc"] == "1"


def test_search_cards_deduplicates_results(mocker):
	from tools import search_cards as sc

	c1 = SimpleNamespace(id="abc", multiverse_id=1, name="Card One", cmc=1)
	c2 = SimpleNamespace(id="abc", multiverse_id=1, name="Card One", cmc=1)

	mocker.patch.object(sc, "_query_cards", return_value=[c1, c2])

	results = sc.search_cards(cmc=1)
	assert len(results) == 1


def test_get_card_details_by_name(mocker):
	from tools import search_cards as sc

	card = SimpleNamespace(id="x", name="Ninja of the Deep Hours", text="Ninjutsu {1}{U}")
	mocker.patch.object(sc, "_query_cards", return_value=[card])

	result = sc.get_card_details(name="Ninja of the Deep Hours")
	assert result is not None
	assert result["name"] == "Ninja of the Deep Hours"


def test_get_card_details_by_multiverse_id_uses_http_wrapper(mocker):
	from tools import search_cards as sc

	mocker.patch.object(
		sc,
		"_request_json",
		return_value={"card": {"id": "x", "name": "Lightning Bolt", "multiverseid": 123}},
	)

	result = sc.get_card_details(multiverse_id=123)
	assert result is not None
	assert result["name"] == "Lightning Bolt"
	assert result["multiverse_id"] == 123


def test_request_json_raises_timeout_error(mocker):
	from tools import search_cards as sc

	mocker.patch.object(sc, "urlopen", side_effect=socket.timeout("timed out"))

	with pytest.raises(TimeoutError, match="did not respond within"):
		sc._request_json("https://example.test/cards")


def test_get_card_details_requires_identifier():
	from tools.search_cards import get_card_details

	with pytest.raises(ValueError):
		get_card_details()
