"""A6 "My policies": POST /api/portfolio/read, /api/portfolio/check, /api/portfolio/example.

Uploads replace an account aggregator or ABHA pull (FEATURES row 14): the user
uploads or pastes their own documents, nothing is fetched from any account, and
nothing is stored. A PDF is read in memory exactly as A2 reads one, and every
response says ``stored: false``.

``read``: ``{"text" | "pdf_base64", "kind"?: "health"|"life"|"auto"}``. Every
field read, with page and line, conflicts for the user to settle, and for a
health schedule the parsed-library policies whose UIN is on the page; for a
life schedule IRDAI's listing of the UIN and the plan type with its source.

``check``: the household and its policies, confirmed by the user::

    {"today"?: "YYYY-MM-DD",
     "household": {"members": [{"age", "name"?, "sex"?, "relation"?,
                                "annual_income"?, "dependant"?}],
                   "price_level"?, "room_rate"?, "plans_child"?, "life_multiple"?},
     "health": [{"id"?, "policy": {"doc_id" | "uin"} | {"spec": {...}}
                                  | {"typed": {"sum_insured", "insurer"?, ...}},
                 "schedule_text"? | "schedule_pdf_base64"?, "personal"?: {...A2...},
                 "covers"?: [member index], "floater"?: bool, "kind"?: "indemnity"|"benefit",
                 "premium"?, "premium_frequency"?, "label"?}],
     "life": [{"id"?, "schedule_text"? | "schedule_pdf_base64"?, "life_assured"?: index,
               "insurer"?, "product_name"?, "uin"?, "plan_type"?, "sum_assured"?,
               "premium"?, "premium_frequency"?, "start"?, "end"?, "next_due"?,
               "policy_number"?, "label"?}]}

What the user typed wins over what a schedule says (A2's rule: the user has
seen the reading). Returns ``bima.portfolio.check.portfolio``.

``example``: the synthetic demo household (``prototype/portfolio_demo.json``).
"""
from __future__ import annotations

import json
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from ..personal.policy import Provided, from_schedule, from_user
from ..personal.schedule import ScheduleResult
from ..portfolio import check as pf
from ..portfolio import documents as docs
from ..portfolio.model import FREQUENCY, PLAN_TYPES, HealthHolding, Household, LifeHolding, Person
from ..schemas.build import absent, sourced
from ..schemas.policy_spec import (
    ClaimsProcedure,
    CoPay,
    Limit,
    LimitBasis,
    Money,
    PolicySpec,
    RoomRentRule,
)
from .adjudication import BadRequest
from .mypolicy import NOT_STORED, _pages, _plain, build_personal

ROOT = Path(__file__).resolve().parents[3]
DEMO = ROOT / "prototype" / "portfolio_demo.json"
MAX_MEMBERS = 12
MAX_POLICIES = 12
TYPED_NOTE = ("Typed in by hand: only the values you typed are applied. Waiting periods, "
              "exclusions and sub-limits of your wording are not known, so the policy may "
              "pay less than shown.")


def _today(payload: dict) -> date:
    raw = payload.get("today")
    if raw in (None, ""):
        return date.today()
    try:
        return date.fromisoformat(str(raw))
    except ValueError as exc:
        raise BadRequest("today: a date as YYYY-MM-DD") from exc


def _dec(value, field: str, *, positive: bool = False) -> Decimal:
    try:
        d = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise BadRequest(f"{field}: {value!r} is not a number") from exc
    if not d.is_finite() or d < 0 or (positive and d == 0):
        raise BadRequest(f"{field}: must be {'more than' if positive else 'at least'} zero")
    return d


def _day(value, field: str) -> date:
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError) as exc:
        raise BadRequest(f"{field}: expected YYYY-MM-DD, got {value!r}") from exc


def _given(d: dict, key: str) -> bool:
    return d.get(key) not in (None, "")


def _reading(res: ScheduleResult, name: str) -> Provided:
    r = res.one(name)
    return from_schedule(r.value, r.page, r.quote) if r is not None else Provided()


# --------------------------------------------------------------------- read

def read(payload: dict) -> dict:
    pages = _pages(payload, "document")
    kind = str(payload.get("kind") or "auto").lower()
    if kind not in ("auto", "health", "life"):
        raise BadRequest("kind: 'health', 'life' or 'auto'")
    detected = docs.detect_kind(pages)
    if kind == "auto":
        if detected == "unknown":
            raise BadRequest("kind: could not tell whether this is a health or a life "
                             "schedule; send kind 'health' or 'life'")
        kind = detected
    base = {"kind": kind, "detected": detected, "stored": False, "privacy": NOT_STORED,
            "check": ("Read by pattern matching, not by a person. Check each value "
                      "against the line it was read from before using it.")}
    if kind == "health":
        res = docs.read_health(pages)
        return {**base, "fields": docs.readings_json(res),
                "conflicts": {k: [_plain(v) for v in vs] for k, vs in res.conflicts.items()},
                "notes": res.notes, "library_matches": docs.library_matches(res),
                "next": ("Pick your policy from the library (matched by UIN, or search by "
                         "name), upload its wording, or type the values in.")}
    res = docs.read_life(pages)
    uin = res.one("uin")
    name = res.one("product_name")
    plan = docs.life_plan_type(uin.value if uin else None, name.value if name else None)
    return {**base, "fields": docs.readings_json(res),
            "conflicts": {k: [_plain(v) for v in vs] for k, vs in res.conflicts.items()},
            "notes": res.notes, "plan_type": plan,
            "next": "Check the values, say whose life it is, then add it to the household."}


# -------------------------------------------------------------------- build

def typed_spec(t: dict, hid: str) -> PolicySpec:
    """A PolicySpec holding only what the user typed; everything else absent."""
    if not isinstance(t, dict) or not _given(t, "sum_insured"):
        raise BadRequest(f"health {hid}: policy.typed.sum_insured is required")
    doc = f"typed-{hid}"

    def told(value, what):
        return sourced(value, doc_id=doc, page=1, clause_id="You told us",
                       quote=f"{what}: {value}", extractor="user")

    si = _dec(t["sum_insured"], f"health {hid}: typed.sum_insured", positive=True)
    room = absent("not typed")
    if _given(t, "room_limit_per_day"):
        amt = _dec(t["room_limit_per_day"], f"health {hid}: typed.room_limit_per_day")
        room = told(Limit(basis=LimitBasis.ABSOLUTE, amount=amt, per="day"),
                    "Room rent limit (Rs a day)")
    elif _given(t, "room_cap_pct"):
        pct = _dec(t["room_cap_pct"], f"health {hid}: typed.room_cap_pct")
        if pct > 100:
            raise BadRequest(f"health {hid}: typed.room_cap_pct above 100")
        room = told(Limit(basis=LimitBasis.PCT_SUM_INSURED, percent=pct, per="day"),
                    "Room rent limit (% of sum insured a day)")
    copay = absent("not typed")
    if _given(t, "co_pay_pct"):
        pct = _dec(t["co_pay_pct"], f"health {hid}: typed.co_pay_pct")
        if pct > 100:
            raise BadRequest(f"health {hid}: typed.co_pay_pct above 100")
        if pct > 0:
            copay = told(CoPay(percent=pct, applies_when="always"), "Co-payment (%)")
    ded = absent("not typed")
    if _given(t, "deductible"):
        d = _dec(t["deductible"], f"health {hid}: typed.deductible")
        if d > 0:
            ded = told(Money(amount=d), "Deductible (Rs)")
    prop = absent("not typed")
    if isinstance(t.get("proportionate"), bool):
        prop = told(t["proportionate"], "Proportionate deduction applies")
    none = absent("not typed")
    # The schema needs a list with evidence; the quote says it was not typed.
    # The engine then applies none, which TYPED_NOTE tells the user.

    def empty(what):
        return sourced([], doc_id=doc, page=1, clause_id="Not typed",
                       quote=f"{what}: not typed, so not known", extractor="user")
    return PolicySpec(
        insurer=str(t.get("insurer") or "Your insurer").strip(),
        product_name=str(t.get("product_name") or "Typed-in policy").strip(),
        uin=None, doc_id=doc, source_kind="cis",
        sum_insured=told(Money(amount=si), "Sum insured (Rs)"),
        cumulative_bonus_pct=none, restoration_available=none, deductible=ded,
        co_pay=copay,
        room_rent=RoomRentRule(normal_room=room, icu=none, room_category=none,
                               proportionate_deduction_applies=prop,
                               proportionate_deduction_excluded_heads=none),
        sub_limits=empty("Sub-limits"), pre_hospitalisation_days=none, post_hospitalisation_days=none,
        day_care_covered=none, ayush_covered=none, domiciliary_covered=none,
        waiting_periods=empty("Waiting periods"),
        exclusions=empty("Exclusions"),
        claims_procedure=ClaimsProcedure(cashless_preauth_hours=none,
                                         emergency_intimation_hours=none,
                                         planned_intimation_hours=none,
                                         document_submission_days=none))


def _covers(raw, hid: str, n: int) -> list[int]:
    if raw is not None:
        if not isinstance(raw, list) or not all(isinstance(i, int) and not isinstance(i, bool)
                                                for i in raw):
            raise BadRequest(f"health {hid}: covers is a list of member indices")
        bad = [i for i in raw if not 0 <= i < n]
        if bad:
            raise BadRequest(f"health {hid}: covers {bad} are not members of the household")
        return sorted(set(raw))
    if n == 1:
        return [0]
    raise BadRequest(f"health {hid}: covers: say which members (by index) this policy "
                     "covers")


def _health(h: dict, i: int, n: int) -> HealthHolding:
    if not isinstance(h, dict):
        raise BadRequest(f"health[{i}]: expected an object")
    hid = str(h.get("id") or f"H{i + 1}")
    kind = h.get("kind") or "indemnity"
    if kind not in ("indemnity", "benefit"):
        raise BadRequest(f"health {hid}: kind is 'indemnity' or 'benefit'")
    policy = h.get("policy") or {}
    if not isinstance(policy, dict):
        raise BadRequest(f"health {hid}: policy must be an object")
    sched_pages = None
    if h.get("schedule_text") or h.get("schedule_pdf_base64"):
        sched_pages = _pages({"text": h.get("schedule_text"),
                              "pdf_base64": h.get("schedule_pdf_base64")}, "schedule")
    notes: list[str] = []
    unreadable = None
    source = "library"
    pp = None
    if policy.get("typed"):
        source = "typed"
        spec = typed_spec(policy["typed"], hid)
        policy = {"spec": spec.model_dump(mode="json")}
        notes.append(TYPED_NOTE)
    elif policy.get("spec"):
        source = "wording"
    if policy:
        req = {"policy": policy, "schedule_text": h.get("schedule_text"),
               "schedule_pdf_base64": h.get("schedule_pdf_base64"),
               "personal": h.get("personal") or {}}
        try:
            pp, info = build_personal(req)
        except BadRequest as exc:
            raise BadRequest(f"health {hid}: {exc}") from exc
        notes.extend(info.get("notes") or [])
        if source == "typed":
            pp.sum_insured = from_user(pp.spec.sum_insured.value.amount) \
                if not pp.sum_insured.given else pp.sum_insured
    else:
        unreadable = ("could not read this policy: no library match, wording or typed "
                      "values were given")
    covers = _covers(h.get("covers"), hid, n)

    extra = docs.read_health(sched_pages) if sched_pages else ScheduleResult()
    notes.extend(n_ for n_ in extra.notes if n_.split(":")[0] in
                 ("premium", "premium_before_tax", "premium_frequency", "floater", "uin"))
    floater = (from_user(bool(h["floater"])) if isinstance(h.get("floater"), bool)
               else _reading(extra, "floater"))
    premium = (from_user(_dec(h["premium"], f"health {hid}: premium"))
               if _given(h, "premium") else _reading(extra, "premium"))
    freq = h.get("premium_frequency")
    if _given(h, "premium_frequency"):
        if freq not in FREQUENCY:
            raise BadRequest(f"health {hid}: premium_frequency is one of {list(FREQUENCY)}")
        frequency = from_user(freq)
    else:
        frequency = _reading(extra, "premium_frequency")
    return HealthHolding(id=hid, source=source, personal=pp, covers=covers, kind=kind,
                         floater=floater, premium=premium, premium_frequency=frequency,
                         label=(str(h["label"]).strip() if _given(h, "label") else None),
                         unreadable=unreadable, notes=notes)


def _life(p: dict, i: int, n: int) -> LifeHolding:
    if not isinstance(p, dict):
        raise BadRequest(f"life[{i}]: expected an object")
    lid = str(p.get("id") or f"L{i + 1}")
    res = ScheduleResult()
    if p.get("schedule_text") or p.get("schedule_pdf_base64"):
        res = docs.read_life(_pages({"text": p.get("schedule_text"),
                                     "pdf_base64": p.get("schedule_pdf_base64")}, "schedule"))
    who = p.get("life_assured")
    if who is not None and (not isinstance(who, int) or isinstance(who, bool)
                            or not 0 <= who < n):
        raise BadRequest(f"life {lid}: life_assured is a member index")

    def money(key, field):
        if _given(p, key):
            return from_user(_dec(p[key], f"life {lid}: {key}"))
        return _reading(res, field)

    def day(key, field):
        if _given(p, key):
            return from_user(_day(p[key], f"life {lid}: {key}"))
        return _reading(res, field)

    def text(key, field):
        if _given(p, key):
            return from_user(str(p[key]).strip())
        return _reading(res, field) if field else Provided()

    freq = text("premium_frequency", "premium_frequency")
    if freq.given and freq.value not in FREQUENCY:
        raise BadRequest(f"life {lid}: premium_frequency is one of {list(FREQUENCY)}")
    uin = text("uin", "uin")
    name = text("product_name", "product_name")
    notes = list(res.notes)
    if _given(p, "plan_type"):
        if p["plan_type"] not in PLAN_TYPES:
            raise BadRequest(f"life {lid}: plan_type is one of {list(PLAN_TYPES)}")
        plan = from_user(p["plan_type"])
    else:
        guess = docs.life_plan_type(uin.value if uin.given else None,
                                    name.value if name.given else None)
        plan = Provided()
        if guess["value"]:
            plan = Provided(value=guess["value"], source="schedule",
                            page=uin.page or name.page, quote=guess["from"])
    insurer = text("insurer", None)
    if not insurer.given and uin.given:
        listed = docs.life_products.listed(uin.value)
        if listed:
            insurer = Provided(value=listed["insurer"], source="schedule", page=uin.page,
                               quote=f"IRDAI list of life products, UIN {uin.value}")
            if not name.given:
                name = Provided(value=listed["product_name"], source="schedule",
                                page=uin.page,
                                quote=f"IRDAI list of life products, UIN {uin.value}")
    return LifeHolding(
        id=lid, life_assured=who, insurer=insurer, product_name=name, uin=uin,
        plan_type=plan, sum_assured=money("sum_assured", "sum_assured"),
        premium=money("premium", "premium"), premium_frequency=freq,
        start=day("start", "start"), end=day("end", "end"),
        next_due=day("next_due", "next_due"),
        policy_number=text("policy_number", "policy_number"),
        label=(str(p["label"]).strip() if _given(p, "label") else None), notes=notes)


def _person(m: dict, i: int) -> Person:
    if not isinstance(m, dict):
        raise BadRequest(f"household.members[{i}]: expected an object")
    age = m.get("age")
    if not isinstance(age, int) or isinstance(age, bool) or not 0 <= age <= 120:
        raise BadRequest(f"household.members[{i}].age: a whole number from 0 to 120")
    sex = m.get("sex")
    if sex not in (None, "", "male", "female"):
        raise BadRequest(f"household.members[{i}].sex: 'male', 'female' or empty")
    income = (_dec(m["annual_income"], f"household.members[{i}].annual_income")
              if _given(m, "annual_income") else None)
    dep = m.get("dependant")
    return Person(age=age, name=(str(m["name"]).strip() if _given(m, "name") else None),
                  sex=sex or None, relation=(str(m["relation"]).strip().lower()
                                             if _given(m, "relation") else None),
                  annual_income=income or None,
                  dependant=dep if isinstance(dep, bool) else None)


def build_household(payload: dict) -> Household:
    hh = payload.get("household")
    if not isinstance(hh, dict):
        raise BadRequest("household: required, with members")
    members = hh.get("members")
    if not isinstance(members, list) or not members:
        raise BadRequest("household.members: at least one member")
    if len(members) > MAX_MEMBERS:
        raise BadRequest(f"household.members: at most {MAX_MEMBERS}")
    people = [_person(m, i) for i, m in enumerate(members)]
    health = payload.get("health") or []
    life = payload.get("life") or []
    if not isinstance(health, list) or not isinstance(life, list):
        raise BadRequest("health and life: lists of policies")
    if len(health) + len(life) > MAX_POLICIES:
        raise BadRequest(f"at most {MAX_POLICIES} policies in one household")
    out = Household(members=people,
                    health=[_health(h, i, len(people)) for i, h in enumerate(health)],
                    life=[_life(p, i, len(people)) for i, p in enumerate(life)])
    ids = [h.id for h in out.health] + [p.id for p in out.life]
    if len(set(ids)) != len(ids):
        raise BadRequest(f"policy ids must be different: {ids}")
    if _given(hh, "price_level"):
        out.price_level = from_user(_dec(hh["price_level"], "household.price_level",
                                         positive=True))
    if _given(hh, "room_rate"):
        out.room_rate = from_user(_dec(hh["room_rate"], "household.room_rate",
                                       positive=True))
    if isinstance(hh.get("plans_child"), bool):
        out.plans_child = from_user(hh["plans_child"])
    if _given(hh, "life_multiple"):
        mult = _dec(hh["life_multiple"], "household.life_multiple", positive=True)
        if mult > 100:
            raise BadRequest("household.life_multiple: at most 100")
        out.life_multiple = from_user(mult)
    return out


def check(payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise BadRequest("expected a JSON object")
    hh = build_household(payload)
    try:
        body = pf.portfolio(hh, _today(payload))
    except ValueError as exc:
        raise BadRequest(str(exc)) from exc
    return {**body, "stored": False, "privacy": NOT_STORED}


def example(_: dict) -> dict:
    demo = json.loads(DEMO.read_text(encoding="utf-8"))
    return {"request": demo["request"], "documents": demo["documents"],
            "synthetic_note": demo["_note"]}
