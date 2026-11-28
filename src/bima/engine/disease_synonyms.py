"""Which diagnoses fall under a listed condition: a fixed, cited synonym table.

Owner decision (28 Nov 2026): "Match the waiting-period disease list (and
sub-limits) medically, using a fixed, cited synonym table, no LLM."

A policy names conditions with single words: a specified-disease waiting
period (Excl02) lists "cataract, hernia, haemorrhoids, calculus, ...", and a
sub-limit is named "calculus" or "kidney stone". Until 28 Nov the engine
applied them only when that word was a substring of the diagnosis, so a claim
for "Cholelithiasis" (gallstones, ICD-10 K80) escaped a "calculus" waiting
period that two hand-checkers read as covering it (C3 adjudication,
B3-20261111-00093).

The rule now, for a listed word ``w`` and a diagnosis ``d`` (case-insensitive):

1. the literal keyword still matches: ``w`` is a substring of ``d``, exactly
   as before, so everything that matched before still matches;
2. otherwise ``d`` matches when it contains, on word boundaries, a term of a
   disease group the table maps ``w`` to. A term may take a plural ``s`` or
   ``es``; spaces and hyphens in a term are interchangeable.

Every term carries its citation: an ICD-10 (WHO, 2019 version) code, and the
title, inclusion term or block note under that code it comes from, quoted
verbatim (``evidence``). ``kind`` says how the term relates to that text:
``title`` / ``inclusion`` / ``note`` (the term is the text or a contiguous
part of it), ``derived`` (the same words reordered, e.g. "kidney stone" from
"Stone in kidney"), or ``spelling`` (the American spelling of the WHO word).
Every citation was checked against the WHO ICD-10 2019 browser on
28 Nov 2026 (``data/reference/icd10_who2019_extract.json``, made by
``scripts/icd10_extract.py``; ``tests/test_disease_synonyms.py`` re-checks
each one against that file). Terms that could not be tied to a WHO entry are
left out (``LEFT_OUT``), as are terms whose word would also catch a disease
outside the group.

Words that name a procedure or a body site rather than a disease
(hysterectomy, joint replacement, septoplasty, ...) have no ICD-10 disease
category; they stay literal keywords (``KEYWORD_ONLY``).

No model is involved anywhere: the table is data and the match is a regular
expression.
"""
from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from functools import cache

ICD10_SOURCE = "ICD-10 Version:2019 (WHO), https://icd.who.int/browse10/2019/en"
CHECKED = "2026-11-28"


@dataclass(frozen=True)
class Term:
    """A diagnosis term, and where WHO's ICD-10 puts it."""

    term: str
    code: str
    evidence: str
    kind: str = "inclusion"


@dataclass(frozen=True)
class Group:
    """A disease group: its ICD-10 categories and the terms that fall in it."""

    label: str
    codes: tuple[tuple[str, str], ...]
    terms: tuple[Term, ...]

    @property
    def citation(self) -> str:
        return "; ".join(f"{c} {t}" for c, t in self.codes)


T = Term
GROUPS: dict[str, Group] = {
    "biliary_calculus": Group(
        "gallstones (calculus of gallbladder or bile duct)",
        (("K80", "Cholelithiasis"),),
        (T("cholelithiasis", "K80", "Cholelithiasis", "title"),
         T("cholecystolithiasis", "K80.2", "Cholecystolithiasis"),
         T("choledocholithiasis", "K80.5", "Choledocholithiasis"),
         T("gallstone", "K80.2", "Gallstone (impacted) of:"),
         T("calculus of gallbladder", "K80.2", "Calculus of gallbladder without cholecystitis",
           "title"),
         T("calculus of bile duct", "K80.5",
           "Calculus of bile duct without cholangitis or cholecystitis", "title"))),
    "urinary_calculus": Group(
        "urinary tract stones",
        (("N20", "Calculus of kidney and ureter"), ("N21", "Calculus of lower urinary tract")),
        (T("urolithiasis", "N20-N23", "Urolithiasis", "title"),
         T("nephrolithiasis", "N20.0", "Nephrolithiasis NOS"),
         T("renal calculus", "N20.0", "Renal calculus or stone"),
         T("renal stone", "N20.0", "Renal calculus or stone", "derived"),
         T("stone in kidney", "N20.0", "Stone in kidney"),
         T("kidney stone", "N20.0", "Stone in kidney", "derived"),
         T("staghorn calculus", "N20.0", "Staghorn calculus"),
         T("calculus of kidney", "N20.0", "Calculus of kidney", "title"),
         T("calculous pyelonephritis", "N20", "calculous pyelonephritis"),
         T("calculus of ureter", "N20.1", "Calculus of ureter", "title"),
         T("ureteric stone", "N20.1", "Ureteric stone"),
         T("urinary calculus", "N20.9", "Urinary calculus, unspecified", "title"),
         T("calculus in bladder", "N21.0", "Calculus in bladder", "title"),
         T("bladder stone", "N21.0", "Urinary bladder stone"),
         T("calculus in urethra", "N21.1", "Calculus in urethra", "title"))),
    "gallbladder": Group(
        "diseases of the gallbladder",
        (("K81", "Cholecystitis"), ("K82", "Other diseases of gallbladder")),
        (T("gallbladder", "K82", "Other diseases of gallbladder", "title"),
         T("cholecystitis", "K81", "Cholecystitis", "title"))),
    "biliary_tract": Group(
        "diseases of the biliary tract",
        (("K83", "Other diseases of biliary tract"),),
        (T("cholangitis", "K83.0", "Cholangitis", "title"),)),
    "cataract": Group(
        "cataract", (("H25", "Senile cataract"), ("H26", "Other cataract")),
        (T("cataract", "H26.9", "Cataract, unspecified", "title"),)),
    "hernia": Group(
        "abdominal hernia", (("K40-K46", "Hernia"),),
        (T("hernia", "K40-K46", "Hernia", "title"),
         T("bubonocele", "K40", "bubonocele"),
         T("epiplocele", "K46", "epiplocele"))),
    "haemorrhoids": Group(
        "haemorrhoids", (("K64", "Haemorrhoids and perianal venous thrombosis"),),
        (T("haemorrhoid", "K64.9", "Haemorrhoids, unspecified", "title"),
         T("hemorrhoid", "K64.9", "Haemorrhoids, unspecified", "spelling"),
         T("piles", "K64", "piles"))),
    "uterine_leiomyoma": Group(
        "uterine fibroids", (("D25", "Leiomyoma of uterus"),),
        (T("leiomyoma of uterus", "D25", "Leiomyoma of uterus", "title"),
         T("fibromyoma of uterus", "D25", "fibromyoma of uterus"))),
    "arthrosis": Group(
        "osteoarthritis (arthrosis)", (("M15-M19", "Arthrosis"),),
        (T("arthrosis", "M15-M19", "Arthrosis", "title"),
         T("osteoarthrosis", "M15-M19",
           "In this block the term osteoarthritis is used as a synonym for arthrosis or "
           "osteoarthrosis. The term primary has been used with its customary clinical meaning "
           "of no underlying or determining condition identified.", "note"),
         T("polyarthrosis", "M15", "Polyarthrosis", "title"),
         T("coxarthrosis", "M16", "Coxarthrosis [arthrosis of hip]", "title"),
         T("gonarthrosis", "M17", "Gonarthrosis [arthrosis of knee]", "title"))),
    "knee_arthrosis": Group(
        "arthrosis of knee", (("M17", "Gonarthrosis [arthrosis of knee]"),),
        (T("gonarthrosis", "M17", "Gonarthrosis [arthrosis of knee]", "title"),)),
    "coronary": Group(
        "coronary artery disease", (("I25.1", "Atherosclerotic heart disease"),),
        (T("atherosclerotic heart disease", "I25.1", "Atherosclerotic heart disease", "title"),)),
    "caesarean": Group(
        "delivery by caesarean section", (("O82", "Single delivery by caesarean section"),),
        (T("caesarean", "O82", "Single delivery by caesarean section", "title"),
         T("cesarean", "O82", "Single delivery by caesarean section", "spelling"))),
    "glaucoma": Group(
        "glaucoma", (("H40", "Glaucoma"),), (T("glaucoma", "H40", "Glaucoma", "title"),)),
    "hydrocele": Group(
        "hydrocele", (("N43", "Hydrocele and spermatocele"),),
        (T("hydrocele", "N43.3", "Hydrocele, unspecified", "title"),)),
    "endometriosis": Group(
        "endometriosis", (("N80", "Endometriosis"),),
        (T("endometriosis", "N80", "Endometriosis", "title"),
         T("adenomyosis", "N80.0", "Adenomyosis"))),
    "polycystic_ovary": Group(
        "polycystic ovarian syndrome", (("E28.2", "Polycystic ovarian syndrome"),),
        (T("polycystic ovarian syndrome", "E28.2", "Polycystic ovarian syndrome", "title"),
         T("sclerocystic ovary syndrome", "E28.2", "Sclerocystic ovary syndrome"),
         T("stein-leventhal syndrome", "E28.2", "Stein-Leventhal syndrome"))),
    "prostate": Group(
        "hyperplasia of prostate", (("N40", "Hyperplasia of prostate"),),
        (T("hyperplasia of prostate", "N40", "Hyperplasia of prostate", "title"),)),
    "anal_fistula": Group(
        "fistula of anal and rectal regions", (("K60.3", "Anal fistula"), ("K60.4", "Rectal fistula"),
                                                ("K60.5", "Anorectal fistula")),
        (T("fistula", "K60.3", "Anal fistula", "title"),)),
    "anal_fissure": Group(
        "anal fissure", (("K60.0", "Acute anal fissure"), ("K60.1", "Chronic anal fissure"),
                         ("K60.2", "Anal fissure, unspecified")),
        (T("fissure", "K60.2", "Anal fissure, unspecified", "title"),)),
    "sinusitis": Group(
        "sinusitis", (("J01", "Acute sinusitis"), ("J32", "Chronic sinusitis")),
        (T("sinusitis", "J32", "Chronic sinusitis", "title"),)),
    "tonsil": Group(
        "diseases of the tonsils",
        (("J35", "Chronic diseases of tonsils and adenoids"), ("J36", "Peritonsillar abscess")),
        (T("tonsillitis", "J35.0", "Chronic tonsillitis", "title"),
         T("peritonsillar abscess", "J36", "Peritonsillar abscess", "title"),
         T("quinsy", "J36", "Quinsy"))),
    "adenoid": Group(
        "hypertrophy of adenoids", (("J35.2", "Hypertrophy of adenoids"),),
        (T("hypertrophy of adenoids", "J35.2", "Hypertrophy of adenoids", "title"),)),
    "varicose_veins": Group(
        "varicose veins of lower extremities", (("I83", "Varicose veins of lower extremities"),),
        (T("varicose veins", "I83", "Varicose veins of lower extremities", "title"),)),
    "gout": Group("gout", (("M10", "Gout"),), (T("gout", "M10", "Gout", "title"),)),
    "rheumatoid": Group(
        "rheumatoid arthritis",
        (("M05", "Seropositive rheumatoid arthritis"), ("M06", "Other rheumatoid arthritis")),
        (T("rheumatoid arthritis", "M06", "Other rheumatoid arthritis", "title"),)),
    "spondylosis": Group(
        "spondylosis", (("M47", "Spondylosis"),),
        (T("spondylosis", "M47", "Spondylosis", "title"),
         T("osteoarthritis of spine", "M47", "arthrosis or osteoarthritis of spine"),
         T("degeneration of facet joints", "M47", "degeneration of facet joints"))),
    "spondylitis": Group(
        "ankylosing spondylitis", (("M45", "Ankylosing spondylitis"),),
        (T("ankylosing spondylitis", "M45", "Ankylosing spondylitis", "title"),)),
    "disc_disorder": Group(
        "intervertebral disc disorders",
        (("M50", "Cervical disc disorders"), ("M51", "Other intervertebral disc disorders")),
        (T("cervical disc disorder", "M50", "Cervical disc disorders", "title"),
         T("intervertebral disc disorder", "M51", "Other intervertebral disc disorders", "title"),
         T("intervertebral disc displacement", "M51.2",
           "Other specified intervertebral disc displacement", "title"))),
    "nasal_septum": Group(
        "deviated nasal septum", (("J34.2", "Deviated nasal septum"),),
        (T("deviated nasal septum", "J34.2", "Deviated nasal septum", "title"),)),
    "pancreatitis": Group(
        "pancreatitis", (("K85", "Acute pancreatitis"),
                         ("K86.0", "Alcohol-induced chronic pancreatitis"),
                         ("K86.1", "Other chronic pancreatitis")),
        (T("pancreatitis", "K85", "Acute pancreatitis", "title"),)),
    "thyroid": Group(
        "disorders of thyroid gland", (("E00-E07", "Disorders of thyroid gland"),),
        (T("goitre", "E04", "Other nontoxic goitre", "title"),
         T("goiter", "E04", "Other nontoxic goitre", "spelling"),
         T("thyrotoxicosis", "E05", "Thyrotoxicosis [hyperthyroidism]", "title"),
         T("graves disease", "E05.0", "Graves disease"),
         T("myxoedema", "E03.9", "Myxoedema NOS"))),
    "lipoma": Group(
        "benign lipomatous neoplasm", (("D17", "Benign lipomatous neoplasm"),),
        (T("lipoma", "D17.9", "Lipoma NOS"),
         T("benign lipomatous neoplasm", "D17", "Benign lipomatous neoplasm", "title"))),
    "retina": Group(
        "disorders of the retina", (("H30-H36", "Disorders of choroid and retina"),),
        (T("retinopathy", "H35.0", "Retinopathy:"),
         T("retinoschisis", "H33.1", "Retinoschisis and retinal cysts", "title"),
         T("retinitis pigmentosa", "H35.5", "Retinitis pigmentosa"),
         T("central serous chorioretinopathy", "H35.7", "Central serous chorioretinopathy"))),
    "mastoid": Group(
        "mastoiditis", (("H70", "Mastoiditis and related conditions"),),
        (T("mastoiditis", "H70.9", "Mastoiditis, unspecified", "title"),)),
}

#: Each word used in a waiting-period list or a sub-limit name (the B3 / B7
#: generator ``bima.synth.cases``, the wording parser's ``SPECIFIED_VOCAB`` and
#: ``SUB_LIMIT_PROCEDURES``) and the disease groups that fall under it.
WORD_GROUPS: dict[str, tuple[str, ...]] = {
    # generator (B3, B7): waiting-period list and sub-limit names
    "calculus": ("biliary_calculus", "urinary_calculus"),
    "cataract": ("cataract",),
    "hernia": ("hernia",),
    "haemorrhoids": ("haemorrhoids",),
    "fibroid": ("uterine_leiomyoma",),
    "osteoarthritis": ("arthrosis",),
    "knee": ("knee_arthrosis",),
    "coronary": ("coronary",),
    "caesarean": ("caesarean",),
    # wording parser: SPECIFIED_VOCAB
    "glaucoma": ("glaucoma",),
    "hydrocele": ("hydrocele",),
    "myoma": ("uterine_leiomyoma",),
    "endometriosis": ("endometriosis",),
    "polycystic ovar": ("polycystic_ovary",),
    "pcod": ("polycystic_ovary",),
    "prostat": ("prostate",),
    "haemorrhoid": ("haemorrhoids",),
    "hemorrhoid": ("haemorrhoids",),
    "piles": ("haemorrhoids",),
    "fistula": ("anal_fistula",),
    "fissure": ("anal_fissure",),
    "sinusitis": ("sinusitis",),
    "tonsil": ("tonsil",),
    "adenoid": ("adenoid",),
    "gall bladder": ("gallbladder", "biliary_calculus"),
    "gallstone": ("biliary_calculus",),
    "cholecyst": ("gallbladder", "biliary_calculus"),
    "biliary": ("biliary_tract", "biliary_calculus"),
    "kidney stone": ("urinary_calculus",),
    "renal calcul": ("urinary_calculus",),
    "urinary calcul": ("urinary_calculus",),
    "ureteric calcul": ("urinary_calculus",),
    "urolithiasis": ("urinary_calculus",),
    "varicose": ("varicose_veins",),
    "gout": ("gout",),
    "rheumatoid": ("rheumatoid",),
    "spondylosis": ("spondylosis",),
    "spondylitis": ("spondylitis",),
    "intervertebral disc": ("disc_disorder",),
    "nasal septum": ("nasal_septum",),
    "pancreatitis": ("pancreatitis",),
    "thyroid": ("thyroid",),
    "lipoma": ("lipoma",),
    "retina": ("retina",),
    "mastoid": ("mastoid",),
}

#: Words with no ICD-10 disease category of their own: procedures, a site
#: without a disease, or a word too loose to group. They match as literal
#: keywords only, as before.
KEYWORD_ONLY: dict[str, str] = {
    "hysterectomy": "a procedure (ICD-10 classifies diseases, not operations)",
    "joint replacement": "a procedure",
    "arthroplasty": "a procedure",
    "septoplasty": "a procedure",
    "curettage": "a procedure",
    "tympanoplasty": "a procedure",
    "tonsillectomy": "a procedure (sub-limit name)",
    "knee replacement": "a procedure (sub-limit name)",
    "hip replacement": "a procedure (sub-limit name)",
    "disc prolapse": ("ICD-10 files a prolapsed disc as a displacement (M51.2) only through "
                      "its alphabetical index, which was not checked; left literal"),
}

#: Candidate terms left out, and why (a term not tied to a checked WHO entry,
#: or one that would also catch a disease outside the group).
LEFT_OUT: dict[str, str] = {
    "phacoemulsification": "a procedure, not an ICD-10 diagnosis term (draft table, 28 Nov)",
    "lens opacity": "not found in the WHO ICD-10 H25-H28 titles or inclusions",
    "lenticular opacity": "not found in the WHO ICD-10 H25-H28 titles or inclusions",
    "hernioplasty": "a procedure", "herniorrhaphy": "a procedure", "herniotomy": "a procedure",
    "enterocele": ("K46 includes it, but vaginal enterocele is N81.5 (genital prolapse), so "
                   "the word alone would catch a non-hernia"),
    "myoma": "as a term: not a WHO ICD-10 D25 title or inclusion (it is kept as a listed word)",
    "fibroid": "as a term: not a WHO ICD-10 D25 title or inclusion (kept as the listed word)",
    "degenerative joint disease": "not found in the WHO ICD-10 M15-M19 titles or inclusions",
    "sialolithiasis": "salivary stones (K11.5): not in the listed 'calculus' groups (K80, N20-N21)",
    "ureterolithiasis": "not found in the WHO ICD-10 N20 titles or inclusions",
    "varix": ("I83.9 includes it for the lower limb or an unspecified site, but oesophageal "
              "varices are I85, so the word alone would catch a non-I83 disease"),
    "phlebectasia": "as varix",
    "myocardial infarction": "I21: ICD-10 does not title or include it under 'coronary'",
    "pcos": "an abbreviation; not in the WHO ICD-10 E28.2 entry",
}

USES = ("waiting_period", "sub_limit")
_MEDICAL: ContextVar[frozenset[str]] = ContextVar("bima_medical_matching",
                                                  default=frozenset(USES))


@contextmanager
def matching(*, waiting_period: bool = True, sub_limit: bool = True) -> Iterator[None]:
    """Choose, for this context only, which matches use the disease groups.

    The default is both. ``matching(waiting_period=False, sub_limit=False)``
    is the literal-keyword engine of before 28 Nov 2026; it exists only so
    that superseded results can be reproduced and re-scored side by side.
    """
    on = frozenset(u for u, flag in (("waiting_period", waiting_period),
                                     ("sub_limit", sub_limit)) if flag)
    token = _MEDICAL.set(on)
    try:
        yield
    finally:
        _MEDICAL.reset(token)


def medical(use: str) -> bool:
    """Whether matches of this use go by disease group in the current context."""
    if use not in USES:
        raise ValueError(f"unknown use {use!r}")
    return use in _MEDICAL.get()


@cache
def _pattern(term: str) -> re.Pattern[str]:
    words = [re.escape(w) for w in re.split(r"[\s-]+", term.strip().lower()) if w]
    return re.compile(r"(?<![a-z0-9])" + r"[\s-]+".join(words) + r"(?:s|es)?(?![a-z0-9])")


@dataclass(frozen=True)
class ConditionMatch:
    """Why a listed word applies to a diagnosis."""

    word: str
    literal: bool
    term: Term | None = None
    group: str | None = None

    @property
    def citation(self) -> str | None:
        """'K80 Cholelithiasis (ICD-10 WHO 2019)' for a group match, else None."""
        if self.term is None:
            return None
        return f"{self.term.code} {self.term.evidence} (ICD-10 WHO 2019)"


def groups_for(word: str) -> tuple[Group, ...]:
    return tuple(GROUPS[g] for g in WORD_GROUPS.get(word.strip().lower(), ()))


def condition_match(word: str, diagnosis: str | None, use: str) -> ConditionMatch | None:
    """Does the listed ``word`` cover ``diagnosis``? None when it does not.

    The literal keyword (a substring, as before 28 Nov 2026) is tried first;
    then, when the context allows the disease groups for ``use``, each term of
    each group the word maps to, on word boundaries.
    """
    diag = (diagnosis or "").lower()
    w = (word or "").strip().lower()
    if not w or not diag:
        return None
    if (word or "").lower() in diag:          # the pre-28-Nov test, unchanged
        return ConditionMatch(word=word, literal=True)
    if not medical(use):
        return None
    for gid in WORD_GROUPS.get(w, ()):
        for term in GROUPS[gid].terms:
            if _pattern(term.term).search(diag):
                return ConditionMatch(word=word, literal=False, term=term, group=gid)
    return None


def sheet_note(word: str) -> str | None:
    """One line for a policy sheet: the cited disease groups a word stands for."""
    groups = groups_for(word)
    if not groups:
        return None
    codes = "; ".join(g.citation for g in groups)
    terms = ", ".join(dict.fromkeys(t.term for g in groups for t in g.terms))
    return f"{word}: ICD-10 {codes} ({terms})"


def table_data() -> dict:
    """The table as plain data, as published in
    ``data/reference/disease_synonyms_table.json`` (``scripts/export_disease_synonyms.py``)
    for checkers that must not import the engine."""
    return {
        "source": ICD10_SOURCE, "checked": CHECKED,
        "rule": ("a listed word covers a diagnosis when the word is a substring of it "
                 "(case-insensitive), or when the diagnosis contains a term of one of the "
                 "word's groups on word boundaries, case-insensitive, spaces and hyphens "
                 "interchangeable, with an optional plural 's' or 'es'"),
        "groups": {gid: {"label": g.label, "codes": [list(c) for c in g.codes],
                         "terms": [{"term": t.term, "code": t.code, "evidence": t.evidence,
                                    "kind": t.kind} for t in g.terms]}
                   for gid, g in GROUPS.items()},
        "word_groups": {w: list(gs) for w, gs in WORD_GROUPS.items()},
        "keyword_only": dict(KEYWORD_ONLY), "left_out": dict(LEFT_OUT)}
