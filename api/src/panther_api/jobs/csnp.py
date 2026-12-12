"""The `csnp` job's input and result: PANTHER-PSEP coding-SNP scoring, one protein per job.

The input rules are openspec's `scoring-input`. They follow the legacy website's form
(`CsnpScoreForm.java`), which normalised the input before `snpScore.cgi` saw it; design.md of
`add-csnp-job` gives the legacy line for each. No message quotes the submitted value.

The result mirrors the engine's `panther_engine.csnp` dataclasses, field for field, and
`run_csnp()` converts between the two: it's what a worker runs for a `csnp` job. The one
exception is `panther`: cSNP serves only its frozen PANTHER 9 data, so the field takes only `"9"`
and stays in the API, and the engine's input has no such field (openspec add-panther-20,
design.md, decision 3). A worker process
imports this module, so keep its imports light and set up no state at import time.
"""

import re
from typing import Annotated

from panther_engine import csnp as engine
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from panther_api.jobs.fields import (
    LONGEST_RAW_SEQUENCE,
    PRINTABLE,
    SPECIES_CODE,
    SequenceRules,
    count,
    normalise_sequence,
)
from panther_api.jobs.release import release_check, release_schema

LONGEST_SEQUENCE = 50_000
"""Residues, after normalising: the website's limit (`errors.sequence.too.long`)."""

MOST_SUBSTITUTIONS = 1_000
LONGEST_SUBSTITUTION = 32

# The website's form checked only the length, so any printable ASCII reached the CGI.
_SEQUENCE_RULES = SequenceRules(
    characters=PRINTABLE,
    more_than_one=(
        "The sequence has more than one '>', so it holds more than one sequence. "
        "Submit one protein."
    ),
    no_residues="The sequence has no residues.",
    not_residues=(
        "The sequence has a character that isn't printable ASCII. Use one-letter residue codes."
    ),
)
# The legacy CGI's substitution form, after upper-casing: wild-type residue, position, residue.
_SUBSTITUTION = re.compile(r"[A-Z][0-9]+[A-Z]")


def _normalise_sequence(value: str) -> str:
    """Normalise as the website's form did: trim, drop one header line and all whitespace."""
    residues = normalise_sequence(value, _SEQUENCE_RULES)
    if len(residues) > LONGEST_SEQUENCE:
        raise ValueError(f"The sequence has more than {LONGEST_SEQUENCE:,} residues.")
    return residues


def _normalise_substitution(value: str) -> str:
    """Upper-case the token, as the website did, and keep it only in the legacy CGI's form.

    The CGI dropped any other token without a row (`snpScore.cgi` 212 to 214), so rejecting it
    loses no score. Decided with the engine developer on PR #19 (2026-10-30). The ASCII check
    comes first: str.upper() turns some other letters into ASCII ones (dotless i into I).
    """
    if not PRINTABLE.fullmatch(value) or not _SUBSTITUTION.fullmatch(value.upper()):
        raise ValueError(
            "Each substitution must be a residue letter, a position and a residue letter, "
            "such as L46P."
        )
    return value.upper()


def _check_species(value: str) -> str:
    if not SPECIES_CODE.fullmatch(value):
        raise ValueError(
            "The species must be a PANTHER species code of 1 to 5 upper-case letters or digits, "
            "such as HUMAN."
        )
    return value


def _check_species_scored(value: str) -> str:
    """After the shape check: a species the engine scores against, so `score()` never refuses it."""
    if value not in engine.SPECIES_CODES:
        raise ValueError(
            "cSNP scoring has no sequences for this species. Use a PANTHER species code from "
            "the cSNP data, such as HUMAN or MOUSE."
        )
    return value


Sequence = Annotated[
    str,
    Field(max_length=LONGEST_RAW_SEQUENCE),
    AfterValidator(_normalise_sequence),
]
Substitution = Annotated[
    str,
    StringConstraints(min_length=1, max_length=LONGEST_SUBSTITUTION),
    AfterValidator(_normalise_substitution),
]


class CsnpInput(BaseModel):
    """One protein, the substitutions to score in it, and its species.

    `sequence` is the protein, as plain residues or FASTA with one header line. Whitespace and
    the header are removed and letters upper-cased before scoring. `substitutions` are tokens such
    as `L46P`, positions counted from 1 in this sequence; each is upper-cased and must be a
    residue letter, a position and a residue letter. One that can't be mapped onto the sequence,
    such as a wrong wild-type residue, is reported in the result, not rejected. `species` is a
    PANTHER species code such as `HUMAN`, one of the species in cSNP's data. `panther` is the
    release, `"9"`, cSNP's only one, whether given or left out.
    """

    model_config = ConfigDict(extra="forbid")

    sequence: Sequence
    substitutions: Annotated[list[Substitution], Field(min_length=1, max_length=MOST_SUBSTITUTIONS)]
    # Validators run in order, and the second only if the first passed: one error per species.
    species: Annotated[str, AfterValidator(_check_species), AfterValidator(_check_species_scored)]
    panther: Annotated[
        str,
        release_check("cSNP", lambda: (engine.DATA_VERSION,)),
        release_schema((engine.DATA_VERSION,), engine.DATA_VERSION),
    ] = engine.DATA_VERSION

    def log_summary(self) -> str:
        """The input's size for the log: the species and counts, never the residues or tokens."""
        return (
            f"{self.species}, {count(len(self.sequence), 'residue')}, "
            f"{count(len(self.substitutions), 'substitution')}"
        )


class SubstitutionScore(BaseModel):
    """One substitution's score, as the legacy service reported it.

    `age` is how long the position has been preserved, in millions of years, and `pdel` the
    probability of a deleterious effect as the legacy two-decimal string, such as "0.50". Either
    may be null, as when the substitution wasn't scored. `message` is the legacy text: the
    prediction, or why it wasn't scored.
    """

    substitution: str
    age: int | None
    message: str
    pdel: str | None


class CsnpResult(BaseModel):
    """The PANTHER family the protein was placed in, null with no family hit, and the scores."""

    family: str | None
    scores: list[SubstitutionScore]


def run_csnp(request: CsnpInput) -> CsnpResult:
    """Score the input with the engine. Runs in a worker process, never on the event loop.

    `panther` isn't passed on: it can only be cSNP's one release, which the engine always reads.
    The engine reads its data folder from `PANTHER_DATA_DIR`, which a worker inherits. Its
    exceptions pass through unchanged: the runner turns an `InputError` into a 422 problem, and
    anything else into the generic 500.
    """
    result = engine.score(
        engine.CsnpInput(
            sequence=request.sequence,
            substitutions=tuple(request.substitutions),
            species=request.species,
        )
    )
    return CsnpResult(
        family=result.family,
        scores=[
            SubstitutionScore(
                substitution=item.substitution, age=item.age, message=item.message, pdel=item.pdel
            )
            for item in result.scores
        ],
    )
