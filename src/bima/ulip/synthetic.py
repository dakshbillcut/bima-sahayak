"""A7 — synthetic illustrations, for the demo and the tests. **Not real policies.**

No filled-in benefit illustration from a real policy was available to the
project (``reports/A7_ulip.md`` says how that was searched). So the demo and
the parser tests use illustrations built here, in the prescribed layouts, and
every response that carries one says ``source.kind == "synthetic"``.

The projection is a plain yearly model of a unit-linked fund, enough to give
internally consistent figures:

* at the start of year k the premium arrives, the premium allocation charge
  is taken, then the policy administration and mortality charges, each with
  GST on it;
* the fund grows at the gross rate for the year;
* the fund management charge (with GST) is taken from the grown fund.

It is **not** IRDAI's Annexure 9 calculation, which runs month by month, and
its charge levels are invented, not any insurer's. Its printed net yield
follows Annexure 1's definition: the yield on the fund computed *without*
mortality and morbidity charges.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import finance
from .illustration import Illustration, Row, Scenario, Source


@dataclass
class UlipCharges:
    """Synthetic charge levels. Every number is a made-up parameter."""
    allocation_pct: list[float] = field(default_factory=lambda: [6.0, 4.0, 4.0, 3.0, 3.0])
    admin_per_year: float = 1200.0
    mortality_per_1000_at_30: float = 1.0
    mortality_growth: float = 0.09          # per year of age, compounded
    fmc_pct: float = 1.35
    gst_pct: float = 18.0
    discontinuance: list[float] = field(default_factory=lambda: [6000, 5000, 4000, 2000, 0])

    def scaled(self, factor: float) -> UlipCharges:
        return UlipCharges([a * factor for a in self.allocation_pct], self.admin_per_year * factor,
                           self.mortality_per_1000_at_30 * factor, self.mortality_growth,
                           self.fmc_pct * factor, self.gst_pct,
                           [d * factor for d in self.discontinuance])


def project(*, premium: float, premium_term: int, policy_term: int, age: int,
            sum_assured: float, gross_pct: float, charges: UlipCharges,
            with_mortality: bool = True) -> list[Row]:
    gst = charges.gst_pct / 100.0
    g = gross_pct / 100.0
    fund, paid, rows = 0.0, 0.0, []
    for k in range(1, policy_term + 1):
        p = premium if k <= premium_term else 0.0
        paid += p
        pac = p * (charges.allocation_pct[k - 1] if k <= len(charges.allocation_pct) else 0.0) / 100
        admin = charges.admin_per_year
        q = charges.mortality_per_1000_at_30 * (1 + charges.mortality_growth) ** (age + k - 1 - 30)
        sar = max(sum_assured - fund, 0.0)                  # sum at risk
        mort = q * sar / 1000.0 if with_mortality else 0.0
        fund += p - pac - admin - mort - gst * (pac + admin + mort)
        before_fmc = fund * (1 + g)
        fmc = before_fmc * charges.fmc_pct / 100.0
        fund = before_fmc - fmc * (1 + gst)
        disc = charges.discontinuance[k - 1] if k <= len(charges.discontinuance) else 0.0
        rows.append(Row(
            year=k, premium=round(p), mortality=round(mort), other_charges=round(pac + admin + fmc),
            gst=round(gst * (pac + admin + mort + fmc)), fund_end=round(fund),
            surrender=round(max(fund - disc, 0.0)),
            death_benefit=round(max(sum_assured, fund, 1.05 * paid)),
            premium_allocation=round(pac), policy_admin=round(admin), guarantee=0, fmc=round(fmc)))
    return rows


def ulip(*, premium: float, premium_term: int, policy_term: int, age: int,
         sum_assured: float, charges: UlipCharges | None = None,
         product_name: str = "Synthetic ULIP (demo, not a real product)") -> Illustration:
    charges = charges or UlipCharges()
    scenarios = []
    for label, gross in (("4%", 4.0), ("8%", 8.0)):
        rows = project(premium=premium, premium_term=premium_term, policy_term=policy_term,
                       age=age, sum_assured=sum_assured, gross_pct=gross, charges=charges)
        net = None
        if gross == 8.0:
            # Annexure 1: the printed net yield leaves mortality out.
            no_mort = project(premium=premium, premium_term=premium_term,
                              policy_term=policy_term, age=age, sum_assured=sum_assured,
                              gross_pct=gross, charges=charges, with_mortality=False)
            flows = finance.policy_flows([premium] * premium_term,
                                         {policy_term: no_mort[-1].fund_end})
            net = round(finance.irr(flows) * 100, 2)
        scenarios.append(Scenario(label=label, gross_pct=gross, rows=rows,
                                  printed_net_yield_pct=net))
    return Illustration(kind="linked", annexure=1, product_name=product_name, age=age,
                        policy_term=policy_term, premium_term=premium_term,
                        sum_assured=sum_assured, annual_premium=premium, scenarios=scenarios,
                        source=Source(kind="synthetic",
                                      note="built by bima.ulip.synthetic; not a real policy"))


def endowment(*, premium: float, premium_term: int, policy_term: int, age: int,
              sum_assured: float, maturity: float, gsv_pct: list[float] | None = None,
              product_name: str = "Synthetic endowment (demo, not a real product)"
              ) -> Illustration:
    """A non-par plan with every benefit fixed (Annexure 6). Figures are made up."""
    gsv_pct = gsv_pct or [0, 30, 35, 50, 50, 50, 50, 55, 60, 65, 70, 75, 80, 85, 90]
    rows = []
    for k in range(1, policy_term + 1):
        p = premium if k <= premium_term else 0.0
        paid = premium * min(k, premium_term)
        pct = gsv_pct[k - 1] if k <= len(gsv_pct) else gsv_pct[-1]
        rows.append(Row(year=k, premium=round(p), survival_benefit=0,
                        maturity_benefit=round(maturity) if k == policy_term else 0,
                        death_benefit=round(max(sum_assured, 1.05 * paid)),
                        surrender=round(paid * pct / 100)))
    return Illustration(kind="non_linked", participating=False, annexure=6,
                        product_name=product_name, age=age, policy_term=policy_term,
                        premium_term=premium_term, sum_assured=sum_assured,
                        annual_premium=premium,
                        scenarios=[Scenario(label="guaranteed", gross_pct=None, rows=rows)],
                        source=Source(kind="synthetic",
                                      note="built by bima.ulip.synthetic; not a real policy"))


def _n(v: float | None) -> str:
    """Indian digit grouping, as illustrations print: 12,34,567."""
    if v is None:
        return "-"
    digits = str(abs(round(v)))
    if len(digits) > 3:
        head, parts = digits[:-3], [digits[-3:]]
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        digits = ",".join(parts)
    return ("-" if v < 0 else "") + digits


def render_annexure_1(ill: Illustration) -> str:
    """The illustration as Annexure 1 text (header and Part A), as a PDF reader would give it."""
    four, eight = ill.scenario("4%"), ill.scenario("8%")
    lines = [
        "Annexure 1 : BI for Linked Insurance Products - Life",
        "Name of the Prospect/Policy holder: (synthetic)",
        f"Name of the Product: {ill.product_name}",
        f"Age: {ill.age}",
        f"Unique identification no.: {ill.uin or 'not applicable (synthetic)'}",
        "GST rate: 18%",
        f"Sum assured: Rs. {_n(ill.sum_assured)}",
        f"Policy Term & Premium Payment Term: {ill.policy_term} years & {ill.premium_term} years",
        f"Amount of Instalment premium: Rs. {_n(ill.annual_premium)}",
        "Mode of payment of premium: Annual",
        "",
        f"Gross Yield 8% p.a. Net Yield {eight.printed_net_yield_pct:.2f}%",
        "",
        "Part A At 4% p.a. Gross Investment Return At 8% p.a. Gross Investment Return",
        "Policy Annualized Mortality, Other GST Fund at Surrender Death Mortality, Other GST "
        "Fund at Surrender Death",
        "Year Premium Morbidity Charges* End of Value Benefit Morbidity Charges* End of Value "
        "Benefit",
        "1 2 3 4 5 6 7 8 9 10 11 12 13 14",
    ]
    for r4 in four.rows:
        r8 = eight.row(r4.year)
        cells = [r4.year, r4.premium, r4.mortality, r4.other_charges, r4.gst, r4.fund_end,
                 r4.surrender, r4.death_benefit, r8.mortality, r8.other_charges, r8.gst,
                 r8.fund_end, r8.surrender, r8.death_benefit]
        lines.append(" ".join(str(cells[0]) if i == 0 else _n(c) for i, c in enumerate(cells)))
    lines += ["*See Part B for details.",
              "IN THIS POLICY, THE INVESTMENT RISK IS BORNE BY THE POLICYHOLDER AND THE ABOVE "
              "INTEREST RATES ARE ONLY FOR ILLUSTRATIVE PURPOSE."]
    return "\n".join(lines) + "\n"


def render_annexure_6(ill: Illustration) -> str:
    g = ill.scenario("guaranteed")
    lines = [
        "Annexure 6 : BI for Non - Linked Non Par Products-Life",
        f"Name of the Product: {ill.product_name}",
        f"Age: {ill.age}",
        f"Policy term: {ill.policy_term} years",
        f"Premium Payment Term: {ill.premium_term} years",
        f"Amount of Instalment premium: Rs. {_n(ill.annual_premium)}",
        f"Sum Assured Rs. {_n(ill.sum_assured)}",
        "Policy Single/Annualized Guaranteed Non-Guaranteed",
        "year Premium Survival benefits/Loyalty Additions Other Benefits if any Maturity Benefit "
        "Death Benefit guaranteed surrender value (GSV) Special surrender (SSV) value "
        "surrender value payable",
    ]
    for r in g.rows:
        lines.append(" ".join([str(r.year), _n(r.premium), _n(r.survival_benefit), "0",
                               _n(r.maturity_benefit), _n(r.death_benefit), _n(r.surrender),
                               "0", _n(r.surrender)]))
    lines.append("Note : Annualized premium excludes underwriting extra premium, frequency "
                 "loadings on premiums, the premiums paid towards the riders, if any and Goods "
                 "& Service Tax.")
    return "\n".join(lines) + "\n"
