from fastapi.testclient import TestClient

from main import app


client = TestClient(app)


def test_health_endpoint():
	response = client.get("/health")
	assert response.status_code == 200
	assert response.json()["status"] == "ok"


def test_route_card_search_signal():
	response = client.post("/route", json={"query": "Busco una carta blanca coste 1"})
	assert response.status_code == 200
	assert response.json()["route"] == "card_search"


def test_route_rules_interaction_default():
	response = client.post("/route", json={"query": "Como funciona el mana en magic"})
	assert response.status_code == 200
	assert response.json()["route"] == "rules_interaction"


def test_route_ability_based_card_search_signal():
	response = client.post("/route", json={"query": "Quiero criaturas azules que vuelen y cuesten 3 o menos"})
	assert response.status_code == 200
	assert response.json()["route"] == "card_search"
