# UI brief — for the coding agent redesigning these screens

The engine behind this interface is the project's actual contribution: it
computes an insurance settlement deterministically and shows which clause took
every rupee. The current screens are plain on purpose. **Redesign them freely —
with the exceptions in §3, which exist because breaking them would make the
product wrong rather than ugly.**

---

## 1. How to run it

```bash
cd web
npm install
npm run dev:fixtures     # recorded data, no backend needed
```

Open the address it prints. Every screen renders with real recorded responses,
so you never need Python running.

To work against the live engine instead:

```bash
python prototype/app.py      # terminal 1, from the project root
npm run dev                  # terminal 2, inside web/
```

When you are done:

```bash
npm run build                # writes web/dist, which the Python server serves
npm run typecheck            # must pass
```

Commit `web/dist` — it is what ships in the demo zip.

---

## 2. The screens

### Claim adjudication (`src/features/adjudicate/AdjudicateScreen.tsx`)

The only screen that currently exists, and the one the demo is built around.

**What the user is doing:** understanding why a hospital bill of ₹2,61,000
produced a settlement of ₹1,48,275 — and specifically discovering that the
largest single deduction (₹71,750) is not the room charge they would have
argued about (₹20,000), but a *proportionate deduction* that the room upgrade
triggered across every other line of the bill.

**The emotional shape of the screen:** a person who feels cheated arrives, and
leaves understanding exactly what happened and which clause did it. The numbers
should feel inevitable, not hostile.

**Four regions, in importance order:**

1. **The four headline figures** — billed, deducted, payable, percentage
   recovered. This is the summary someone photographs.
2. **The deduction waterfall** — each step with its amount, running total,
   clause id, and a sentence of plain explanation. The proportionate deduction
   is the point of the whole screen; it currently gets a longer bar because it
   is the largest, and that is worth keeping or strengthening.
3. **The verification gate** — a slider that moves the settlement away from the
   engine's answer, and an interval showing what the policy can provably pay.
   See §3.3.
4. **The bill** — editable lines, with each item marked payable or not payable
   against the IRDAI list.

### Future screens

`src/features/` will gain: pre-admission estimate, policy issues and scores,
appeal letters, policy Q&A, ULIP true-cost, insurer scorecard, porting advisor.
Keep the shell (`src/App.tsx`) able to host them; one nav item each is enough.

---

## 3. Rules that must survive the redesign

Each of these is here because a plausible design choice would make the product
dishonest.

### 3.1 Never compute money, scores or dates in the frontend

Every rupee figure comes from the API and is rendered exactly as returned.
Do not round it, do not re-add the steps to check, do not compute a subtotal the
API did not send.

> **Why:** the engine's output is an audit trail a claimant could take to an
> ombudsman. A number computed in JavaScript can disagree with it — through
> floating point, a different rounding rule, or a stale value — and then the
> screen and the audit trail say different things. If you need a figure that
> isn't in the response, ask for it to be added to the API.

`inr()` in `src/lib/api.ts` formats for display only. That is the only numeric
function the UI should have.

### 3.2 Every deduction keeps its clause citation

`step.clause_id` must stay visible next to each deduction, and ideally become
clickable to the clause text when that endpoint exists.

> **Why:** "₹71,750 was deducted" is an accusation. "₹71,750 was deducted under
> clause 4.3, which says *[text]*" is an explanation someone can act on. The
> citation is the product.

### 3.3 The gate's interval and its width stay visible — especially when wide

Show `[p_lo, p_hi]` and `relative_width`, even when the window is 24.7% of the
bill and looks unimpressive.

> **Why:** the gate proves bounds without calling any model. Sometimes those
> bounds are loose. Hiding the width would present a weak guarantee as a strong
> one. A gate that proves `0 ≤ payable ≤ bill` has proved nothing, and the width
> is how a reader sees that. Do not replace it with a tick.

### 3.4 Model-written text is visibly marked, and unverified flags say so

When `capabilities.explanations === "model"`, any prose the model wrote must be
visibly attributed. Anything a model *suggested* rather than a detector *found*
is labelled "model-suggested, unverified".

> **Why:** the project's whole claim is that tools decide and the model only
> explains. If the two are indistinguishable on screen, that claim is not
> checkable by the person reading it.

### 3.5 Offline mode is visibly indicated

The banner showing offline/online and *why* must stay. It currently also says
which trained models are not loaded.

> **Why:** the demo is normally run offline, and someone watching should know
> that the figures are not coming from a language model. It is a feature, not an
> apology.

### 3.6 Keep the disclaimers

On the letters and ULIP screens when they arrive: "This letter is a draft to
help you. It is not legal advice." and "This compares cash flows under stated
assumptions. It is not financial advice."

---

## 4. What you are free to change

Everything else, including:

- layout, grid, spacing, the whole visual system
- colour, typography, iconography, dark mode
- component structure, splitting files, adding a UI library
- copy tone and wording (keep the meaning and the disclaimers)
- animation and interaction, including how the gate slider behaves
- adding charts, as long as they plot values the API returned

The current CSS is one plain file (`src/styles.css`) with CSS custom properties
for colour. Replace it entirely if you want.

---

## 5. Contracts you can rely on

- `src/lib/api.ts` has a TypeScript type for every response. Trust them;
  `npm run typecheck` enforces them.
- `web/API_CONTRACT.md` documents every endpoint with an example.
- `web/fixtures/*.json` are **real recorded responses**, regenerated by
  `python scripts/make_fixtures.py`.
- `tests/test_api_contract.py` fails if a live response stops matching its
  fixture's shape, so the API cannot drift away from what you built against
  without someone noticing.

If you need a field that does not exist, say so — adding it to the API is
correct, and computing it in the UI is not.
