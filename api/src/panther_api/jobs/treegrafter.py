"""The `treegrafter` job's input and result: one protein grafted onto its PANTHER family's tree.

The input rules are openspec's `scoring-input`. The sequence is normalised as cSNP's and
hmmscore's are, then holds only what the engine's grafting takes: letters, `.`, `_` and `*`, with
at least one letter (openspec add-treegrafter-job, design.md, decision 2). `~` and `-` are refused
(divergence row 15). No message quotes the submitted value. The residue limit is a setting, so the
router checks it, not the model.

The result mirrors the engine's `panther_engine.treegrafter` dataclasses, field for field
(decision 3), and `run_treegrafter()` converts between the two: it's what a worker runs for a
`treegrafter` job. A worker process imports this module, so keep its imports light and set up no
state at import time. Importing `panther_engine.treegrafter` loads neither EBI's code nor
Biopython.
"""

import re
from typing import Annotated

from panther_engine import treegrafter as engine
from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from panther_api.jobs.fields import (
    LONGEST_RAW_SEQUENCE,
    SequenceRules,
    count,
    normalise_sequence,
)
from panther_api.jobs.release import release_check, release_schema

TREEGRAFTER_MAX_RESIDUES = 10_000
"""The most residues a treegrafter sequence may ever have, and the setting's default, as for
hmmscore: one limit across the website's sequence services (divergence row 16). A server may set
`PANTHER_API_TREEGRAFTER_MAX_RESIDUES` lower (settings.py, which imports it from here). It's here,
not in settings.py, so a worker importing work.py doesn't load the settings."""

STOP = "*"
"""A stop. A final one isn't counted as a residue, as for hmmscore."""

_SEQUENCE_RULES = SequenceRules(
    # The engine's `[A-Z._*]` after upper-casing, with at least one letter, so the API never sends
    # a sequence `score()` refuses with ValueError (design.md, decision 2).
    characters=re.compile(r"[A-Za-z._*]+"),
    needs_a_letter=True,
    more_than_one=(
        "The sequence has more than one '>', so it holds more than one sequence. "
        "Submit one protein."
    ),
    no_residues="The sequence has no residues.",
    not_residues=(
        "The sequence must be one-letter residue codes, the letters A to Z, and may also hold "
        ". _ and *. Remove any ~, -, digit, other punctuation or other character."
    ),
)


def _normalise_sequence(value: str) -> str:
    """Normalise as cSNP's sequence is, then keep only letters, `.`, `_` and `*`, with at least
    one letter."""
    return normalise_sequence(value, _SEQUENCE_RULES)


Sequence = Annotated[
    str,
    Field(max_length=LONGEST_RAW_SEQUENCE),
    AfterValidator(_normalise_sequence),
]


class TreegrafterInput(BaseModel):
    """One protein to graft onto its PANTHER family's tree.

    `sequence` is the protein, as plain residues or FASTA with one header line. Whitespace and the
    header are removed and letters upper-cased before grafting. It may hold only the letters A to
    Z, `.`, `_` and `*`, and at least one letter: `~` and `-` are refused. It may have at most as
    many residues as the API is configured to take, 10,000 by default and never more. Residues are
    every character but a final `*`, as for hmmscore. A longer sequence is a 422 naming the limit.
    `panther` is the release whose library and trees graft it, treegrafter's default release when
    left out.
    """

    model_config = ConfigDict(extra="forbid")

    sequence: Sequence
    panther: Annotated[
        str,
        release_check("treegrafter", lambda: engine.RELEASES),
        release_schema(engine.RELEASES, engine.DEFAULT_RELEASE),
    ] = engine.DEFAULT_RELEASE

    @property
    def residues(self) -> int:
        """The sequence's residues: every character but a final `*`, as hmmscore counts them."""
        return len(self.sequence.removesuffix(STOP))

    def log_summary(self) -> str:
        """The input's size for the log: the release and the residues, never the sequence."""
        return f"PANTHER {self.panther}, {count(self.residues, 'residue')}"


class TreegrafterHit(BaseModel):
    """The best family's graft, with the fields of EBI's output row.

    `panther_id` is the graft node's subfamily, else the family, such as `PTHR18976:SF2`.
    `node_id` is the graft node in the family's tree, such as `AN163`, and `graft_point` its
    public ID, such as `PTN002498710`. `go_terms` and `protein_class` are the graft node's PAINT
    annotations. For a family whose tree the sequence can't be placed in, `node_id`,
    `graft_point` and `protein_class` are null and `go_terms` is empty. `score` and `evalue` are
    the full sequence's bit score and E-value, and `domain_score` and `domain_evalue` the best
    domain's, as `hmmsearch` printed them. The coordinates are the best domain's: on the HMM
    (`hmm_from`, `hmm_to`), and on the sequence, of the alignment (`ali_from`, `ali_to`) and its
    envelope (`env_from`, `env_to`).
    """

    panther_id: str
    node_id: str | None
    graft_point: str | None
    go_terms: list[str]
    protein_class: str | None
    score: str
    evalue: str
    domain_score: str
    domain_evalue: str
    hmm_from: int
    hmm_to: int
    ali_from: int
    ali_to: int
    env_from: int
    env_to: int


class TreegrafterResult(BaseModel):
    """The best family's graft, or null when no family passes the cutoff, and the date,
    `YYYY-MM-DD`, of the PAINT annotation release the graft read."""

    hit: TreegrafterHit | None
    annotations: str


def run_treegrafter(request: TreegrafterInput, *, timeout: float) -> TreegrafterResult:
    """Graft the input with the engine. Runs in a worker process, never on the event loop.

    The sequence goes to the engine as the model normalised it, with `timeout`, in seconds, for
    the whole graft, counted from this call. The engine reads its data folder from
    `PANTHER_DATA_DIR`, which a worker inherits. Its exceptions pass through unchanged, for the
    runner to sort.
    """
    result = engine.score(
        engine.TreegrafterInput(sequence=request.sequence, panther=request.panther),
        timeout=timeout,
    )
    hit = result.hit
    if hit is None:
        return TreegrafterResult(hit=None, annotations=result.annotations)
    return TreegrafterResult(
        hit=TreegrafterHit(
            panther_id=hit.panther_id,
            node_id=hit.node_id,
            graft_point=hit.graft_point,
            go_terms=list(hit.go_terms),
            protein_class=hit.protein_class,
            score=hit.score,
            evalue=hit.evalue,
            domain_score=hit.domain_score,
            domain_evalue=hit.domain_evalue,
            hmm_from=hit.hmm_from,
            hmm_to=hit.hmm_to,
            ali_from=hit.ali_from,
            ali_to=hit.ali_to,
            env_from=hit.env_from,
            env_to=hit.env_to,
        ),
        annotations=result.annotations,
    )
