"""The procedure picker on "My policy" (A2; open since A2's report, section 7).

V0's "Before admission" lets the user pick a procedure from the published
CGHS and PMJAY schedules; A2 took only the hospital's estimate or one typed
cost. Now the A2 estimate takes the picked procedure too, and the server, not
the browser, looks up the schedule rate: the response names the schedule,
its year and its rate, and says when the user changed the cost.
"""
from __future__ import annotations

from decimal import Decimal

from bima.api.estimate import BILL_SHAPE, TIER_MULTIPLIER, find_procedure
from bima.api.router import dispatch

from .test_api_mypolicy import REQUEST


def pick(query: str) -> dict:
    status, body = dispatch("POST", "/api/procedures", {"query": query, "limit": 5})
    assert status == 200 and body["results"], body
    return body["results"][0]


def with_procedure(hit: dict, **admission) -> dict:
    a = {k: v for k, v in REQUEST["admission"].items() if k != "procedure_cost"}
    a.update(procedure_name=hit["name"], procedure_code=hit["code"],
             procedure_source=hit["source"], procedure_cost=hit["cost"], **admission)
    return {**REQUEST, "admission": a}


def test_the_schedule_rate_is_looked_up_on_the_server():
    hit = pick("cataract")
    p = find_procedure(hit["source"], hit["code"], hit["name"])
    assert p is not None and float(p.cost) == hit["cost"]
    assert find_procedure(hit["source"], hit["code"], "Not a procedure") is None
    assert find_procedure("Invented schedule", hit["code"], hit["name"]) is None


def test_a_picked_procedure_is_priced_and_named_with_its_schedule():
    hit = pick("cataract")
    status, body = dispatch("POST", "/api/mypolicy/estimate", with_procedure(hit))
    assert status == 200, body
    proc = body["admission"]["procedure"]
    assert proc["source"] == hit["source"] and proc["year"] == hit["year"]
    assert proc["schedule_cost"] == hit["cost"] and proc["cost_used"] == hit["cost"]
    assert proc["edited"] is False
    assert hit["source"] in body["admission"]["bill_source"]
    assert hit["year"] in body["admission"]["bill_source"]


def test_the_city_tier_scales_the_schedule_rate_before_the_bill_shape():
    """Metro x1.25, then each head's share of the adjusted cost, rounded to
    the rupee; the room is priced per option on top."""
    hit = pick("cataract")
    status, body = dispatch("POST", "/api/mypolicy/estimate",
                            with_procedure(hit, city_tier="metro"))
    assert status == 200, body
    adjusted = (Decimal(str(hit["cost"])) * TIER_MULTIPLIER["metro"]).quantize(Decimal("1"))
    heads = sum(((adjusted * share).quantize(Decimal("1")) for _, share, _ in BILL_SHAPE),
                Decimal(0))
    days = REQUEST["admission"]["days"]
    for o in body["options"]:
        room = Decimal(str(o["room_rate_per_day"])) * days
        assert Decimal(str(o["bill"])) == room + heads, o["room"]
    assert body["admission"]["procedure"]["tier_multiplier"] == 1.25
    assert body["admission"]["city_tier"] == "metro"


def test_a_changed_cost_is_used_and_said():
    hit = pick("cataract")
    req = with_procedure(hit)
    req["admission"]["procedure_cost"] = hit["cost"] + 5000
    status, body = dispatch("POST", "/api/mypolicy/estimate", req)
    assert status == 200, body
    proc = body["admission"]["procedure"]
    assert proc["edited"] is True and proc["cost_used"] == hit["cost"] + 5000
    assert "you changed" in body["admission"]["bill_source"]


def test_a_procedure_not_in_the_schedules_is_refused():
    hit = pick("cataract")
    req = with_procedure({**hit, "name": "Invented procedure"})
    status, body = dispatch("POST", "/api/mypolicy/estimate", req)
    assert status == 400 and "procedure" in body["error"]


def test_a_typed_cost_without_a_pick_still_works():
    status, body = dispatch("POST", "/api/mypolicy/estimate", REQUEST)
    assert status == 200
    assert body["admission"]["procedure"] is None
    assert "typed" in body["admission"]["bill_source"]


def test_the_preauth_pack_carries_the_picked_procedure():
    hit = pick("cataract")
    req = with_procedure(hit, room_rate_per_day=5000, room_type="Shared room")
    status, body = dispatch("POST", "/api/mypolicy/preauth", req)
    assert status == 200, body
    assert body["procedure"]["source"] == hit["source"]
