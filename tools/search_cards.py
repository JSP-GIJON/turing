"""
search_cards.py
---------------
Tooling para consultar cartas de MTG usando mtgsdk.

Objetivos:
- Soportar filtros estructurados para el caso de uso de busqueda.
- Proveer lookup por nombre/id para interacciones entre cartas.
"""

from __future__ import annotations

from typing import Iterable

from mtgsdk import Card

VALID_COLORS = {"W", "U", "B", "R", "G"}


def _normalize_csv(value: str | list[str] | None) -> str | None:
	if value is None:
		return None
	if isinstance(value, str):
		return value.strip() or None
	clean = [v.strip() for v in value if v and v.strip()]
	return ",".join(clean) if clean else None


def _normalize_colors(value: str | list[str] | None) -> str | None:
	csv = _normalize_csv(value)
	if not csv:
		return None
	normalized = []
	for token in csv.split(","):
		color = token.strip().upper()
		if color in VALID_COLORS:
			normalized.append(color)
	return ",".join(normalized) if normalized else None


def _query_cards(**kwargs):
	query = Card.where()
	for key, value in kwargs.items():
		if value is None:
			continue
		query = query.where(**{key: value})
	return query.all()


def _card_to_dict(card) -> dict:
	return {
		"id": getattr(card, "id", None),
		"name": getattr(card, "name", None),
		"mana_cost": getattr(card, "mana_cost", None),
		"cmc": getattr(card, "cmc", None),
		"colors": getattr(card, "colors", None),
		"type": getattr(card, "type", None),
		"subtypes": getattr(card, "subtypes", None),
		"text": getattr(card, "text", None),
		"set": getattr(card, "set", None),
		"set_name": getattr(card, "set_name", None),
		"multiverse_id": getattr(card, "multiverse_id", None),
		"image_url": getattr(card, "image_url", None),
	}


def _dedupe_cards(cards: Iterable[dict]) -> list[dict]:
	deduped = []
	seen = set()
	for card in cards:
		key = card.get("id") or card.get("multiverse_id") or card.get("name")
		if key in seen:
			continue
		seen.add(key)
		deduped.append(card)
	return deduped


def search_cards(
	*,
	name: str | None = None,
	colors: str | list[str] | None = None,
	types: str | list[str] | None = None,
	subtypes: str | list[str] | None = None,
	cmc: int | None = None,
	cmc_lt: int | None = None,
	page_size: int = 50,
) -> list[dict]:
	"""
	Busca cartas usando filtros compatibles con mtgsdk.

	Nota:
	- mtgsdk no soporta operador "<" directo en cmc. Para cmc_lt se ejecutan
	  varias consultas exactas: cmc=0..(cmc_lt-1).
	"""
	if cmc is not None and cmc_lt is not None:
		raise ValueError("Use cmc o cmc_lt, pero no ambos")

	colors_value = _normalize_colors(colors)
	types_value = _normalize_csv(types)
	subtypes_value = _normalize_csv(subtypes)

	common = {
		"name": name,
		"colors": colors_value,
		"types": types_value,
		"subtypes": subtypes_value,
		"pageSize": page_size,
	}

	results: list[dict] = []

	if cmc_lt is not None:
		if cmc_lt <= 0:
			return []
		for cmc_value in range(cmc_lt):
			cards = _query_cards(cmc=str(cmc_value), **common)
			results.extend(_card_to_dict(card) for card in cards)
	else:
		cmc_value = str(cmc) if cmc is not None else None
		cards = _query_cards(cmc=cmc_value, **common)
		results.extend(_card_to_dict(card) for card in cards)

	deduped = _dedupe_cards(results)
	return sorted(deduped, key=lambda c: (c.get("cmc") or 0, c.get("name") or ""))


def get_card_details(*, name: str | None = None, multiverse_id: int | None = None) -> dict | None:
	"""Obtiene detalle de una carta por nombre o multiverse_id."""
	if not name and multiverse_id is None:
		raise ValueError("Debes indicar name o multiverse_id")

	if multiverse_id is not None:
		card = Card.find(multiverse_id)
		return _card_to_dict(card) if card else None

	cards = _query_cards(name=name, pageSize=1)
	if not cards:
		return None
	return _card_to_dict(cards[0])
