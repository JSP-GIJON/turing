from __future__ import annotations

import time

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

from logging_utils import bind_trace_id, clear_trace_id, setup_logging
from tools.search_cards import get_card_details, search_cards
from tools.search_rules import search_rules

logger = setup_logging(name="mtg_helper.api", category="api")
app = FastAPI(title="MTG Helper Demo", version="0.1.0")


class RouteRequest(BaseModel):
	query: str


@app.get("/health")
def health() -> dict:
    trace_id, token = bind_trace_id()
    logger.info(
        "health_check",
        extra={
            "event": "health_check",
            "component": "api",
            "path": "/health",
            "method": "GET",
            "trace_id": trace_id,
            "status": "ok",
        },
    )
    clear_trace_id(token)
    return {"status": "ok"}


@app.get("/rules/search")
def rules_search(q: str = Query(..., min_length=2), n_results: int = 5) -> dict:
    trace_id, token = bind_trace_id()
    start = time.perf_counter()
    logger.info(
        "rules_search_requested",
        extra={
            "event": "rules_search_requested",
            "component": "api",
            "path": "/rules/search",
            "method": "GET",
            "query": q,
            "n_results": n_results,
            "trace_id": trace_id,
        },
    )
    try:
        results = search_rules(q, n_results=n_results)
        logger.info(
            "rules_search_finished",
            extra={
                "event": "rules_search_finished",
                "component": "api",
                "trace_id": trace_id,
                "hit_count": len(results),
                "rule_ids": [r["rule_id"] for r in results[:5]],
                "latency_ms": round((time.perf_counter() - start) * 1000, 2),
                "status": "success",
            },
        )
        return {"results": results}
    except Exception as exc:
        logger.exception(
            "rules_search_error",
            extra={
                "event": "rules_search_error",
                "component": "api",
                "trace_id": trace_id,
                "query": q,
                "status": "error",
                "error": str(exc),
            },
        )
        raise HTTPException(status_code=500, detail=f"rules search failed: {exc}") from exc
    finally:
        clear_trace_id(token)


@app.get("/cards/search")
def cards_search(
    name: str | None = None,
    colors: str | None = None,
    supertypes: str | None = None,
    types: str | None = None,
    subtypes: str | None = None,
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
    keywords: str | None = None,
    page: int | None = None,
    page_size: int = 50,
) -> dict:
    trace_id, token = bind_trace_id()
    logger.info(
        "cards_search_requested",
        extra={
            "event": "cards_search_requested",
            "component": "api",
            "path": "/cards/search",
            "method": "GET",
            "query": name,
            "trace_id": trace_id,
            "status": "start",
        },
    )
    try:
        search_payload = search_cards(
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
        cards = search_payload["results"]
        logger.info(
            "cards_search_finished",
            extra={
                "event": "cards_search_finished",
                "component": "api",
                "trace_id": trace_id,
                "hit_count": len(cards),
                "backend_filters": search_payload.get("applied_filters", {}).get("backend"),
                "local_filters": search_payload.get("applied_filters", {}).get("local_verification"),
                "unsupported_filters": search_payload.get("unsupported_filters"),
                "status": "success",
            },
        )
        return {
            "count": len(cards),
            "results": cards,
            "applied_filters": search_payload.get("applied_filters", {}),
            "normalized_filters": search_payload.get("normalized_filters", {}),
            "unsupported_filters": search_payload.get("unsupported_filters", []),
        }
    except ValueError as exc:
        logger.warning(
            "cards_search_validation_error",
            extra={
                "event": "cards_search_validation_error",
                "component": "api",
                "trace_id": trace_id,
                "error": str(exc),
                "status": "validation_error",
            },
        )
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception(
            "cards_search_error",
            extra={
                "event": "cards_search_error",
                "component": "api",
                "trace_id": trace_id,
                "error": str(exc),
                "status": "error",
            },
        )
        raise HTTPException(status_code=500, detail=f"cards search failed: {exc}") from exc
    finally:
        clear_trace_id(token)


@app.get("/cards/detail")
def card_detail(name: str | None = None, multiverse_id: int | None = None) -> dict:
    trace_id, token = bind_trace_id()
    try:
        card = get_card_details(name=name, multiverse_id=multiverse_id)
    except ValueError as exc:
        logger.warning(
            "card_detail_validation_error",
            extra={
                "event": "card_detail_validation_error",
                "component": "api",
                "trace_id": trace_id,
                "error": str(exc),
                "status": "validation_error",
            },
        )
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception(
            "card_detail_error",
            extra={
                "event": "card_detail_error",
                "component": "api",
                "trace_id": trace_id,
                "error": str(exc),
                "status": "error",
            },
        )
        raise HTTPException(status_code=500, detail=f"card detail failed: {exc}") from exc

    if card is None:
        logger.warning(
            "card_detail_not_found",
            extra={
                "event": "card_detail_not_found",
                "component": "api",
                "trace_id": trace_id,
                "status": "not_found",
            },
        )
        raise HTTPException(status_code=404, detail="Card not found")
    logger.info(
        "card_detail_finished",
        extra={
            "event": "card_detail_finished",
            "component": "api",
            "trace_id": trace_id,
            "status": "success",
        },
    )
    clear_trace_id(token)
    return {"result": card}


@app.post("/route")
def route_query(payload: RouteRequest) -> dict:
    """
    Router heuristico minimo para demo:
    - Si el texto parece de busqueda de carta, ruta card_search.
    - Si menciona nombres concretos/interaccion, ruta rules_interaction.
    - En duda, ruta rules_interaction.
    """
    trace_id, token = bind_trace_id()
    q = payload.query.lower()
    search_signals = [
        "busco",
        "buscar",
        "quiero",
        "carta",
        "carta blanca",
        "cartas",
        "coste",
        "cmc",
        "color",
        "criatura",
        "criaturas",
        "warrior",
        "guerrero",
        "flying",
        "vuela",
        "vuelen",
        "lifelink",
        "deathtouch",
        "vigilance",
        "vigilancia",
        "trample",
        "arrolla",
    ]
    interaction_signals = ["si", "entonces", "interaccion", "ninjutsu", "first strike", "dañar primero"]

    if any(s in q for s in search_signals):
        route = "card_search"
    elif any(s in q for s in interaction_signals):
        route = "rules_interaction"
    else:
        route = "rules_interaction"

    logger.info(
        "route_decision",
        extra={
            "event": "route_decision",
            "component": "router",
            "query": payload.query,
            "route": route,
            "trace_id": trace_id,
            "status": "success",
        },
    )
    clear_trace_id(token)
    return {"route": route}
