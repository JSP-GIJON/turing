"""
search_cards.py
---------------
Tooling para consultar cartas de MTG usando mtgsdk.

Objetivos:
- Soportar filtros estructurados para el caso de uso de busqueda.
- Proveer lookup por nombre/id para interacciones entre cartas.
"""

from __future__ import annotations

import os
import socket
import time
from contextlib import contextmanager
from typing import Callable, Iterable, TypeVar
from urllib.error import URLError

from mtgsdk import Card
from mtgsdk.restclient import MtgException
import mtgsdk.restclient as mtg_restclient

from logging_utils import setup_logging

VALID_COLORS = {"W", "U", "B", "R", "G"}
DEFAULT_HTTP_TIMEOUT_SECONDS = 100.0
DEFAULT_MAX_AUTO_PAGES = 3
KEYWORD_TEXT_MAP = {
	"deathtouch": "deathtouch",
	"double strike": "double strike",
	"first strike": "first strike",
	"flying": "flying",
	"haste": "haste",
	"hexproof": "hexproof",
	"indestructible": "indestructible",
	"lifelink": "lifelink",
	"menace": "menace",
	"reach": "reach",
	"trample": "trample",
	"vigilance": "vigilance",
}

logger = setup_logging(name="mtg_helper.tools.search_cards", category="cards")
T = TypeVar("T")


def _get_http_timeout_seconds() -> float:
	configured = os.getenv("MTG_CARD_API_TIMEOUT_SECONDS")
	if configured is None:
		return DEFAULT_HTTP_TIMEOUT_SECONDS
	try:
		timeout = float(configured)
	except ValueError:
		return DEFAULT_HTTP_TIMEOUT_SECONDS
	return timeout if timeout > 0 else DEFAULT_HTTP_TIMEOUT_SECONDS


def _get_max_auto_pages() -> int:
	configured = os.getenv("MTG_CARD_API_MAX_AUTO_PAGES")
	if configured is None:
		return DEFAULT_MAX_AUTO_PAGES
	try:
		value = int(configured)
	except ValueError:
		return DEFAULT_MAX_AUTO_PAGES
	return value if value > 0 else DEFAULT_MAX_AUTO_PAGES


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


def _normalize_keywords(value: str | list[str] | None) -> list[str]:
	csv = _normalize_csv(value)
	if not csv:
		return []
	keywords = []
	for token in csv.split(","):
		normalized = " ".join(token.strip().lower().split())
		if normalized:
			keywords.append(normalized)
	return keywords


@contextmanager
def _restclient_timeout(timeout_seconds: float):
	"""Temporarily enforce a timeout for mtgsdk RestClient urlopen calls."""
	original_urlopen = mtg_restclient.urlopen

	def _urlopen_with_timeout(*args, **kwargs):
		kwargs.setdefault("timeout", timeout_seconds)
		return original_urlopen(*args, **kwargs)

	mtg_restclient.urlopen = _urlopen_with_timeout
	try:
		yield
	finally:
		mtg_restclient.urlopen = original_urlopen


def _format_mtg_exception_message(exc: MtgException) -> str:
	description = exc.description
	if isinstance(description, bytes):
		return description.decode("utf-8", errors="replace")
	return str(description)


def _execute_sdk_call(operation: Callable[[], T]) -> T:
	timeout_seconds = _get_http_timeout_seconds()
	with _restclient_timeout(timeout_seconds):
		try:
			return operation()
		except MtgException as exc:
			raise RuntimeError(f"MTG card API error: {_format_mtg_exception_message(exc)}") from exc
		except (URLError, socket.timeout, TimeoutError) as exc:
			raise TimeoutError(
				f"MTG card API did not respond within {timeout_seconds:g}s"
			) from exc


def _build_params(**kwargs) -> dict:
	return {key: value for key, value in kwargs.items() if value is not None}


def _query_cards_page(**kwargs) -> list[Card]:
	return _execute_sdk_call(lambda: Card.where(**kwargs).all())


def _query_cards(**kwargs):
	params = _build_params(**kwargs)
	page = int(params.get("page", 1))
	fetch_all = "page" not in params
	max_auto_pages = _get_max_auto_pages() if fetch_all else 1
	results = []
	pages_fetched = 0

	while True:
		params["page"] = page
		page_results = _query_cards_page(**params)
		if not page_results:
			break
		results.extend(page_results)
		pages_fetched += 1
		if not fetch_all:
			break
		if pages_fetched >= max_auto_pages:
			logger.info(
				"cards_search_auto_pagination_capped",
				extra={
					"event": "cards_search_auto_pagination_capped",
					"component": "cards_search_tool",
					"max_auto_pages": max_auto_pages,
					"last_page": page,
				},
			)
			break
		page += 1

	return results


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


def _card_matches_keywords(card: dict, keywords: list[str]) -> bool:
	if not keywords:
		return True
	text = (card.get("text") or "").lower()
	return all(KEYWORD_TEXT_MAP.get(keyword, keyword) in text for keyword in keywords)


def _card_matches_cmc_bounds(
	card: dict,
	*,
	cmc_gt: int | None = None,
	cmc_gte: int | None = None,
	cmc_lt: int | None = None,
	cmc_lte: int | None = None,
) -> bool:
	cmc_value = card.get("cmc")
	if cmc_value is None:
		return False
	if cmc_gt is not None and not cmc_value > cmc_gt:
		return False
	if cmc_gte is not None and not cmc_value >= cmc_gte:
		return False
	if cmc_lt is not None and not cmc_value < cmc_lt:
		return False
	if cmc_lte is not None and not cmc_value <= cmc_lte:
		return False
	return True


def _range_from_filters(
	*,
	cmc: int | None,
	cmc_lt: int | None,
	cmc_lte: int | None,
	cmc_gt: int | None,
	cmc_gte: int | None,
) -> tuple[range | None, dict[str, int | str | None]]:
	if cmc is not None:
		return range(cmc, cmc + 1), {"strategy": "exact", "lower": cmc, "upper": cmc}

	lower = 0
	upper: int | None = None
	strategy = "unbounded"

	if cmc_gt is not None:
		lower = max(lower, cmc_gt + 1)
	if cmc_gte is not None:
		lower = max(lower, cmc_gte)
	if cmc_lt is not None:
		upper = cmc_lt - 1
	if cmc_lte is not None:
		upper = cmc_lte if upper is None else min(upper, cmc_lte)

	if upper is None:
		return None, {"strategy": strategy, "lower": lower, "upper": None}
	if upper < lower:
		return range(0), {"strategy": "empty", "lower": lower, "upper": upper}
	return range(lower, upper + 1), {"strategy": "bounded", "lower": lower, "upper": upper}


def _validate_cmc_filters(
	*,
	cmc: int | None,
	cmc_lt: int | None,
	cmc_lte: int | None,
	cmc_gt: int | None,
	cmc_gte: int | None,
) -> None:
	comparators = {
		"cmc": cmc,
		"cmc_lt": cmc_lt,
		"cmc_lte": cmc_lte,
		"cmc_gt": cmc_gt,
		"cmc_gte": cmc_gte,
	}
	if cmc is not None and any(value is not None for key, value in comparators.items() if key != "cmc"):
		raise ValueError("Use cmc o comparadores de rango, pero no ambos")
	if cmc_lt is not None and cmc_lte is not None:
		raise ValueError("Use cmc_lt o cmc_lte, pero no ambos")
	if cmc_gt is not None and cmc_gte is not None:
		raise ValueError("Use cmc_gt o cmc_gte, pero no ambos")
	for key, value in comparators.items():
		if value is not None and value < 0:
			raise ValueError(f"{key} debe ser >= 0")

	range_values, range_metadata = _range_from_filters(
		cmc=cmc,
		cmc_lt=cmc_lt,
		cmc_lte=cmc_lte,
		cmc_gt=cmc_gt,
		cmc_gte=cmc_gte,
	)
	if range_values is not None and len(range_values) == 0:
		raise ValueError("Los filtros de CMC forman un rango vacío")


def _build_search_metadata(
	*,
	requested_filters: dict[str, object],
	backend_filters: dict[str, object],
	local_filters: dict[str, object],
	normalized_filters: dict[str, object],
	page: int | None,
) -> dict[str, object]:
	unsupported_filters = []
	if local_filters.get("keywords"):
		unsupported_filters.append("keywords_backend")
	if page is not None and local_filters:
		unsupported_filters.append("page_with_local_filters")
	return {
		"requested_filters": requested_filters,
		"backend_filters": backend_filters,
		"local_filters": local_filters,
		"normalized_filters": normalized_filters,
		"unsupported_filters": unsupported_filters,
	}


def search_cards(
	*,
	name: str | None = None,
	colors: str | list[str] | None = None,
	supertypes: str | list[str] | None = None,
	types: str | list[str] | None = None,
	subtypes: str | list[str] | None = None,
	set_code: str | None = None,
	rarity: str | None = None,
	game_format: str | None = None,
	legality: str | None = None,
	cmc: int | None = None,
	cmc_lt: int | None = None,
	cmc_lte: int | None = None,
	cmc_gt: int | None = None,
	cmc_gte: int | None = None,
	text: str | None = None,
	keywords: str | list[str] | None = None,
	page: int | None = None,
	page_size: int = 50,
	include_metadata: bool = False,
) -> list[dict] | dict[str, object]:
	"""
	Busca cartas usando filtros compatibles con la API de cartas.

	Nota:
	- La API no soporta comparadores directos de CMC. Los rangos acotados se
	  expanden a consultas exactas por CMC; los rangos sin cota superior se
	  resuelven recuperando candidatos y filtrando localmente.
	- keywords se exponen como contrato de alto nivel, pero hoy se verifican
	  localmente sobre el campo Oracle text.
	"""
	_validate_cmc_filters(
		cmc=cmc,
		cmc_lt=cmc_lt,
		cmc_lte=cmc_lte,
		cmc_gt=cmc_gt,
		cmc_gte=cmc_gte,
	)

	colors_value = _normalize_colors(colors)
	supertypes_value = _normalize_csv(supertypes)
	types_value = _normalize_csv(types)
	subtypes_value = _normalize_csv(subtypes)
	text_value = text.strip() if text and text.strip() else None
	keywords_value = _normalize_keywords(keywords)

	if page is not None and (
		keywords_value
		or cmc_lt is not None
		or cmc_lte is not None
		or cmc_gt is not None
		or cmc_gte is not None
	):
		raise ValueError(
			"page solo es compatible con búsquedas exactas; no con filtros sintéticos o verificación local"
		)

	requested_filters = {
		"name": name,
		"colors": colors,
		"supertypes": supertypes,
		"types": types,
		"subtypes": subtypes,
		"set_code": set_code,
		"rarity": rarity,
		"game_format": game_format,
		"legality": legality,
		"cmc": cmc,
		"cmc_lt": cmc_lt,
		"cmc_lte": cmc_lte,
		"cmc_gt": cmc_gt,
		"cmc_gte": cmc_gte,
		"text": text,
		"keywords": keywords,
		"page": page,
		"page_size": page_size,
	}
	normalized_filters = {
		"colors": colors_value,
		"keywords": keywords_value,
		"text": text_value,
	}

	common = {
		"name": name,
		"colors": colors_value,
		"supertypes": supertypes_value,
		"types": types_value,
		"subtypes": subtypes_value,
		"set": set_code,
		"rarity": rarity,
		"gameFormat": game_format,
		"legality": legality,
		"text": text_value,
		"page": page,
		"pageSize": page_size,
	}
	backend_filters = {key: value for key, value in common.items() if value is not None}
	start_time = time.monotonic()
	logger.info(
		"cards_search_tool_started",
		extra={
			"event": "cards_search_tool_started",
			"component": "cards_search_tool",
			"query": name,
			"requested_filters": requested_filters,
			"backend_filters": backend_filters,
		},
	)

	results: list[dict] = []
	range_values, range_metadata = _range_from_filters(
		cmc=cmc,
		cmc_lt=cmc_lt,
		cmc_lte=cmc_lte,
		cmc_gt=cmc_gt,
		cmc_gte=cmc_gte,
	)
	local_filters: dict[str, object] = {}

	if range_metadata["strategy"] == "unbounded":
		cards = _query_cards(**common)
		results.extend(_card_to_dict(card) for card in cards)
		local_filters.update({
			"cmc_gt": cmc_gt,
			"cmc_gte": cmc_gte,
		})
	else:
		for cmc_value in range_values or []:
			cards = _query_cards(cmc=str(cmc_value), **common)
			results.extend(_card_to_dict(card) for card in cards)

	if any(value is not None for value in (cmc_gt, cmc_gte, cmc_lt, cmc_lte)) and range_metadata["strategy"] == "unbounded":
		results = [
			card
			for card in results
			if _card_matches_cmc_bounds(
				card,
				cmc_gt=cmc_gt,
				cmc_gte=cmc_gte,
				cmc_lt=cmc_lt,
				cmc_lte=cmc_lte,
			)
		]

	if keywords_value:
		results = [card for card in results if _card_matches_keywords(card, keywords_value)]
		local_filters["keywords"] = keywords_value

	deduped = _dedupe_cards(results)
	sorted_results = sorted(deduped, key=lambda c: (c.get("cmc") or 0, c.get("name") or ""))
	metadata = _build_search_metadata(
		requested_filters=requested_filters,
		backend_filters=backend_filters,
		local_filters={key: value for key, value in local_filters.items() if value is not None},
		normalized_filters=normalized_filters,
		page=page,
	)
	duration_ms = round((time.monotonic() - start_time) * 1000, 2)
	logger.info(
		"cards_search_tool_completed",
		extra={
			"event": "cards_search_tool_completed",
			"component": "cards_search_tool",
			"query": name,
			"hit_count": len(sorted_results),
			"duration_ms": duration_ms,
			"status": "success",
			"requested_filters": metadata["requested_filters"],
			"backend_filters": metadata["backend_filters"],
			"local_filters": metadata["local_filters"],
			"unsupported_filters": metadata["unsupported_filters"],
		},
	)
	if include_metadata:
		return {
			"results": sorted_results,
			"applied_filters": {
				"backend": metadata["backend_filters"],
				"local_verification": metadata["local_filters"],
			},
			"normalized_filters": metadata["normalized_filters"],
			"unsupported_filters": metadata["unsupported_filters"],
		}
	return sorted_results


def get_card_details(*, name: str | None = None, multiverse_id: int | None = None) -> dict | None:
	"""Obtiene detalle de una carta por nombre o multiverse_id."""
	if not name and multiverse_id is None:
		raise ValueError("Debes indicar name o multiverse_id")

	if multiverse_id is not None:
		card = _execute_sdk_call(lambda: Card.find(multiverse_id))
		return _card_to_dict(card) if card else None

	cards = _query_cards_page(name=name, pageSize=1)
	if not cards:
		return None
	return _card_to_dict(cards[0])
