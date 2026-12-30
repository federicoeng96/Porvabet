"""The list of the sites the user compares, as the settings page changes it."""

from tests.test_bet_register import _prediction, client, match, site, type_odds  # noqa: F401


def test_the_sites_at_the_start(client):  # noqa: F811
    sites = client.get("/bookmakers").json()
    assert [s["name"] for s in sites] == ["ePlay24", "Sisal", "Betsson", "bet365"]
    assert all(s["active"] for s in sites)


def test_a_site_is_added_once_and_turned_off(client):  # noqa: F811
    added = client.post("/bookmakers", json={"name": "  Nuovo   sito "}).json()
    assert (added["name"], added["active"], added["used"]) == ("Nuovo sito", True, False)
    for name in ("nuovo sito", "SISAL", " ", "Market Average", "Stimata"):
        assert client.post("/bookmakers", json={"name": name}).status_code == 409, name
    assert client.post("/bookmakers", json={"name": "x" * 41}).status_code == 422

    assert client.patch(f"/bookmakers/{added['id']}", json={"active": False}).json()["active"] is False
    assert client.delete(f"/bookmakers/{added['id']}").status_code == 204
    assert client.delete(f"/bookmakers/{added['id']}").status_code == 404


def test_at_least_one_site_stays_on(client):  # noqa: F811
    *others, last = client.get("/bookmakers").json()
    for other in others:
        assert client.patch(f"/bookmakers/{other['id']}", json={"active": False}).status_code == 200
    assert client.patch(f"/bookmakers/{last['id']}", json={"active": False}).status_code == 409
    assert client.delete(f"/bookmakers/{last['id']}").status_code == 409


def test_prices_already_saved_are_never_lost(db_session, match, client):  # noqa: F811
    home = _prediction(db_session, match, "HOME")
    type_odds(db_session, home.market_outcome_id, 2.1, "Sisal")
    sisal = site(db_session, "Sisal")
    refused = client.delete(f"/bookmakers/{sisal}")
    assert refused.status_code == 409 and "puoi solo spegnerlo" in refused.json()["detail"]

    def shown():
        markets = client.get(f"/matches/{match.id}").json()["markets"]
        outcomes = [o for m in markets for o in m["outcomes"]]
        return [p["odds"] for o in outcomes for p in o["prices"]]

    assert shown() == [2.1]
    client.patch(f"/bookmakers/{sisal}", json={"active": False})
    assert shown() == []
    client.patch(f"/bookmakers/{sisal}", json={"active": True})
    assert shown() == [2.1]
