from __future__ import annotations

import logging

from fastmcp import FastMCP

from tools.search_cards import get_card_details, search_cards
from tools.search_rules import search_rules, warmup_rules_search

server = FastMCP("mtg-helper")
logger = logging.getLogger(__name__)


@server.tool()
def mtg_search_rules(query: str, n_results: int = 5) -> list[dict]:
    """Search indexed Magic Comprehensive Rules chunks by semantic similarity.

    Args:
        query: Natural-language rules question.
        n_results: Max number of retrieved rule chunks.

    Returns:
        List of objects with rule_id, section, text, score, source.
    """
    return search_rules(query=query, n_results=n_results)


@server.tool()
def mtg_search_cards(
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
) -> dict[str, object]:
    """Search MTG cards by structured filters.

    Supports structured card discovery filters and reports which filters were applied
    by the backend versus verified locally.
    """
    return search_cards(
        name=name,
        colors=colors,
        supertypes=supertypes,
        types=types,
        subtypes=subtypes,
        set_code=set_code,
        rarity=rarity,
        game_format=game_format,
        legality=legality,
        cmc=cmc,
        cmc_lt=cmc_lt,
        cmc_lte=cmc_lte,
        cmc_gt=cmc_gt,
        cmc_gte=cmc_gte,
        text=text,
        keywords=keywords,
        page=page,
        page_size=page_size,
        include_metadata=True,
    )


@server.tool()
def mtg_get_card_details(name: str | None = None, multiverse_id: int | None = None) -> dict | None:
    """Get full card details by name or multiverse_id."""
    return get_card_details(name=name, multiverse_id=multiverse_id)


if __name__ == "__main__":
    try:
        warmup_rules_search()
    except Exception:
        logger.exception("Failed to warm up mtg_search_rules; continuing without preload")
    server.run()
