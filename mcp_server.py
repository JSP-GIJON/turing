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
    """Search MTG cards with explicit backend and local-verification filters.

    Args:
        name: Card name (exact or partial matching behavior depends on MTG API backend).
        colors: Color filter using W/U/B/R/G. Accepts CSV string or list.
            Example: "W,U" or ["W", "U"].
        supertypes: Supertype filter. Accepts CSV string or list.
            Example: "Legendary".
        types: Main card types filter. Accepts CSV string or list.
            Example: "Creature" or ["Instant", "Sorcery"].
        subtypes: Subtype filter. Accepts CSV string or list.
            Example: "Warrior".
        set_code: MTG set code. Example: "KTK".
        rarity: Card rarity. Example: "Rare", "Mythic Rare".
        game_format: Format filter. Example: "Commander", "Standard".
        legality: Legality within game_format. Example: "Legal", "Banned".
        cmc: Exact converted mana cost. Mutually exclusive with cmc_* range params.
        cmc_lt: CMC strictly less than N.
        cmc_lte: CMC less than or equal to N.
        cmc_gt: CMC strictly greater than N.
        cmc_gte: CMC greater than or equal to N.
        text: Oracle/rules text backend filter.
        keywords: Ability keywords validated locally over Oracle text.
            Example: "flying,lifelink" or ["flying", "lifelink"].
        page: Explicit page number. Only valid with exact backend-searchable filters.
        page_size: Page size forwarded as pageSize to the backend.

    Important constraints:
        - Use cmc OR CMC range comparators, never both.
        - Use only one upper bound: cmc_lt OR cmc_lte.
        - Use only one lower bound: cmc_gt OR cmc_gte.
        - page cannot be combined with synthetic/local filters (keywords or open CMC ranges).

    Returns:
        dict with:
        - results: List of normalized card objects.
        - applied_filters.backend: Filters sent to MTG backend.
        - applied_filters.local_verification: Filters evaluated locally.
        - normalized_filters: Normalized values used internally.
        - unsupported_filters: Limitations detected during execution.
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
    """Get full card details by name or multiverse_id.

    Provide at least one identifier.
    Prefer multiverse_id when available for deterministic lookup.
    """
    return get_card_details(name=name, multiverse_id=multiverse_id)


if __name__ == "__main__":
    try:
        warmup_rules_search()
    except Exception:
        logger.exception("Failed to warm up mtg_search_rules; continuing without preload")
    server.run()
