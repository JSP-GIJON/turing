from __future__ import annotations

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel

from tools.search_cards import get_card_details, search_cards
from tools.search_rules import search_rules

app = FastAPI(title="MTG Helper Demo", version="0.1.0")


class RouteRequest(BaseModel):
	query: str


@app.get("/health")
def health() -> dict:
	return {"status": "ok"}


@app.get("/rules/search")
def rules_search(q: str = Query(..., min_length=2), n_results: int = 5) -> dict:
	try:
		return {"results": search_rules(q, n_results=n_results)}
	except Exception as exc:
		raise HTTPException(status_code=500, detail=f"rules search failed: {exc}") from exc


@app.get("/cards/search")
def cards_search(
	name: str | None = None,
	colors: str | None = None,
	types: str | None = None,
	subtypes: str | None = None,
	cmc: int | None = None,
	cmc_lt: int | None = None,
	page_size: int = 50,
) -> dict:
	try:
		cards = search_cards(
			name=name,
			colors=colors,
			types=types,
			subtypes=subtypes,
			cmc=cmc,
			cmc_lt=cmc_lt,
			page_size=page_size,
		)
		return {"count": len(cards), "results": cards}
	except ValueError as exc:
		raise HTTPException(status_code=400, detail=str(exc)) from exc
	except Exception as exc:
		raise HTTPException(status_code=500, detail=f"cards search failed: {exc}") from exc


@app.get("/cards/detail")
def card_detail(name: str | None = None, multiverse_id: int | None = None) -> dict:
	try:
		card = get_card_details(name=name, multiverse_id=multiverse_id)
	except ValueError as exc:
		raise HTTPException(status_code=400, detail=str(exc)) from exc
	except Exception as exc:
		raise HTTPException(status_code=500, detail=f"card detail failed: {exc}") from exc

	if card is None:
		raise HTTPException(status_code=404, detail="Card not found")
	return {"result": card}


@app.post("/route")
def route_query(payload: RouteRequest) -> dict:
	"""
	Router heuristico minimo para demo:
	- Si el texto parece de busqueda de carta, ruta card_search.
	- Si menciona nombres concretos/interaccion, ruta rules_interaction.
	- En duda, ruta rules_interaction.
	"""
	q = payload.query.lower()
	search_signals = ["busco", "buscar", "carta", "coste", "cmc", "color", "warrior", "guerrero"]
	interaction_signals = ["si", "entonces", "interaccion", "ninjutsu", "first strike", "dañar primero"]

	if any(s in q for s in search_signals):
		return {"route": "card_search"}
	if any(s in q for s in interaction_signals):
		return {"route": "rules_interaction"}
	return {"route": "rules_interaction"}
