"""The treegrafter input rules (openspec scoring-input), on the model, and `run_treegrafter`'s
mapping of the engine's result, in the test process.

The normalised values reach the engine, not the job, so they're checked here. The residue limit is
a setting the router checks (test_jobs.py).
"""

from typing import Any

import pytest
from panther_engine import treegrafter as engine
from pydantic import ValidationError
from pydantic_core import ErrorDetails

from panther_api.jobs.treegrafter import (
    TreegrafterHit,
    TreegrafterInput,
    TreegrafterResult,
    run_treegrafter,
)

MISSING = object()
RAW_LIMIT = 1_000_000
INTERNAL_PATH = "/data/treegrafter/19/library/xyzzy.hmm"


def given(sequence: object) -> dict[str, Any]:
    """The input with this sequence; MISSING leaves it out."""
    return {} if sequence is MISSING else {"sequence": sequence}


def accepted(sequence: str) -> str:
    """Validate, and return the sequence that would be grafted."""
    return TreegrafterInput.model_validate(given(sequence)).sequence


def rejected(sequence: object, marker: str) -> list[ErrorDetails]:
    """Validate, expect a rejection, and return the errors.

    No message may contain `marker`, a distinctive part of the submitted value.
    """
    with pytest.raises(ValidationError) as caught:
        TreegrafterInput.model_validate(given(sequence))
    errors = caught.value.errors()
    for error in errors:
        assert marker not in error["msg"], error["msg"]
    return errors


def locs(errors: list[ErrorDetails]) -> list[tuple[str | int, ...]]:
    return [tuple(error["loc"]) for error in errors]


# Normalised as cSNP's sequence is.


def test_a_fasta_header_and_line_breaks_are_removed() -> None:
    sequence = ">sp|P02649|APOE_HUMAN Apolipoprotein E\nMKVLWAALLV\nTFLAGCQAKV\n"

    assert accepted(sequence) == "MKVLWAALLVTFLAGCQAKV"


def test_lower_case_and_spaces_are_normalised() -> None:
    assert accepted("  mkvl waal\r\n") == "MKVLWAAL"


# Letters, and `.`, `_` and `*` anywhere, with at least one letter.

# As Pydantic gives them; problems.py drops the "Value error, " a 422 would otherwise show.
NO_RESIDUES = "Value error, The sequence has no residues."
NOT_RESIDUES = (
    "Value error, The sequence must be one-letter residue codes, the letters A to Z, and may "
    "also hold . _ and *. Remove any ~, -, digit, other punctuation or other character."
)


@pytest.mark.parametrize(
    ("sequence", "grafted"),
    [
        ("MKV*L", "MKV*L"),
        ("mkv.l", "MKV.L"),
        ("MKV_L", "MKV_L"),
        ("MKVL*", "MKVL*"),
        ("mkvbjouxz\n", "MKVBJOUXZ"),
        ("._*MKV", "._*MKV"),
    ],
    ids=["inner stop", "dot", "underscore", "final stop", "uncommon letters", "before the letters"],
)
def test_characters_ebis_code_grafts_are_accepted(sequence: str, grafted: str) -> None:
    assert accepted(sequence) == grafted


def test_every_letter_is_accepted() -> None:
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

    assert accepted(letters.lower() + letters) == letters + letters


@pytest.mark.parametrize(
    "sequence",
    ["MKV~L", "MKV-L"],
    ids=["tilde", "dash"],
)
def test_a_tilde_or_a_dash_is_rejected(sequence: str) -> None:
    # Divergence row 15: EBI's code took both, the engine refuses them.
    errors = rejected(sequence, sequence)

    assert locs(errors) == [("sequence",)]
    assert errors[0]["msg"] == NOT_RESIDUES


@pytest.mark.parametrize(
    "sequence",
    ["MKV1L", "MKV+L", "MKV>LW", "MKV,L", "MKVÄL", "MKV\u0000L", "MKVß"],
    ids=["digit", "plus", "greater-than", "comma", "not ascii", "control", "upper-cases to ascii"],
)
def test_another_character_grafting_doesnt_read_is_rejected(sequence: str) -> None:
    errors = rejected(sequence, sequence)

    assert locs(errors) == [("sequence",)]
    assert errors[0]["type"] == "value_error"
    assert errors[0]["msg"] == NOT_RESIDUES


def test_a_rejected_character_isnt_in_the_message() -> None:
    errors = rejected(">xyzzy\nQWERTYXYZZY~QWERTY", "QWERTY")

    assert locs(errors) == [("sequence",)]
    assert "xyzzy" not in errors[0]["msg"].lower()


@pytest.mark.parametrize(
    "sequence",
    [">only a header xyzzy", "*", "._", "**", ">only a header xyzzy\n*"],
    ids=[
        "only a header",
        "a stop",
        "a dot and an underscore",
        "two stops",
        "a stop after a header",
    ],
)
def test_no_letters_has_no_residues(sequence: str) -> None:
    errors = rejected(sequence, "xyzzy")

    assert locs(errors) == [("sequence",)]
    assert errors[0]["msg"] == NO_RESIDUES


def test_no_letters_and_a_refused_character_gets_the_characters_message() -> None:
    assert rejected("*~", "*~")[0]["msg"] == NOT_RESIDUES


@pytest.mark.parametrize(
    ("sequence", "marker"),
    [
        ("", "MKV"),
        (" \n\t ", "MKV"),
        (">one xyzzy\nMKV\n>two\nMKV", "xyzzy"),
        (">xyzzy\nMKV>LW", "xyzzy"),
        ("MKVxyzzy>>", "xyzzy"),
    ],
    ids=[
        "empty",
        "only whitespace",
        "two sequences",
        "a greater-than after a header",
        "two greater-than signs",
    ],
)
def test_a_sequence_that_cant_be_one_protein_is_rejected(sequence: str, marker: str) -> None:
    assert locs(rejected(sequence, marker)) == [("sequence",)]


def test_too_long_before_normalising_is_rejected_by_its_length() -> None:
    # One residue once normalised: the raw length rejects it, not the residue limit.
    errors = rejected("M" + " " * RAW_LIMIT, "MMM")

    assert locs(errors) == [("sequence",)]
    assert errors[0]["type"] == "string_too_long"


def test_the_longest_raw_sequence_is_accepted() -> None:
    assert accepted("M" + " " * (RAW_LIMIT - 1)) == "M"


def test_no_residue_limit_in_the_model() -> None:
    # The configured limit is the router's (design.md, decision 2).
    assert len(accepted("A" * 50_001)) == 50_001


def test_a_sequence_that_isnt_a_string_is_rejected() -> None:
    assert locs(rejected(12345, "12345")) == [("sequence",)]


def test_no_sequence_is_rejected() -> None:
    assert locs(rejected(MISSING, "MKV")) == [("sequence",)]


def test_a_field_the_input_doesnt_take_is_rejected() -> None:
    with pytest.raises(ValidationError) as caught:
        TreegrafterInput.model_validate({"sequence": "MKV", "species": "HUMAN"})

    assert locs(caught.value.errors()) == [("species",)]


# Residues: every character but a final `*`, as hmmscore counts them.


def test_residues_count_the_letters() -> None:
    assert TreegrafterInput.model_validate(given("MKVLW")).residues == 5


def test_residues_count_dots_underscores_and_inner_stops() -> None:
    assert TreegrafterInput.model_validate(given("MK.V_LW*Q")).residues == 9


def test_a_final_stop_isnt_a_residue() -> None:
    assert TreegrafterInput.model_validate(given("MKVLW*")).residues == 5


# The log's summary (scoring-jobs: The size of a job's input).


def test_the_log_summary_gives_the_residues_not_the_sequence() -> None:
    summary = TreegrafterInput.model_validate(
        given(">sp|header\nMKVLW AALLV\nQWERT*")
    ).log_summary()

    assert summary == "PANTHER 19, 15 residues"
    for value in ("MKVLW", "QWERT", "header"):
        assert value not in summary


def test_the_log_summary_says_one_in_the_singular() -> None:
    assert TreegrafterInput.model_validate(given("M")).log_summary() == "PANTHER 19, 1 residue"


# The result: every field required; only `hit` and three of its fields nullable.


def test_a_hit_needs_every_field() -> None:
    with pytest.raises(ValidationError) as caught:
        TreegrafterHit.model_validate({"panther_id": "PTHR00000"})

    assert sorted(locs(caught.value.errors())) == [
        ("ali_from",),
        ("ali_to",),
        ("domain_evalue",),
        ("domain_score",),
        ("env_from",),
        ("env_to",),
        ("evalue",),
        ("go_terms",),
        ("graft_point",),
        ("hmm_from",),
        ("hmm_to",),
        ("node_id",),
        ("protein_class",),
        ("score",),
    ]


def test_the_result_needs_hit_even_when_null_and_annotations() -> None:
    with pytest.raises(ValidationError) as caught:
        TreegrafterResult.model_validate({})

    assert sorted(locs(caught.value.errors())) == [("annotations",), ("hit",)]
    assert TreegrafterResult.model_validate({"hit": None, "annotations": "2026-08-28"}).hit is None


# run_treegrafter, with the engine's `score` replaced. Made-up values: no real family.

PLACED = engine.TreegrafterHit(
    panther_id="PTHR00000:SF1",
    node_id="AN1",
    graft_point="PTN000000001",
    go_terms=("GO:0000001", "GO:0000002"),
    protein_class="PC00000",
    score="172.6",
    evalue="5.7e-47",
    domain_score="170.1",
    domain_evalue="2.0e-46",
    hmm_from=1,
    hmm_to=300,
    ali_from=2,
    ali_to=301,
    env_from=1,
    env_to=305,
)

ALONE = engine.TreegrafterHit(
    panther_id="PTHR00000",
    node_id=None,
    graft_point=None,
    go_terms=(),
    protein_class=None,
    score="40.0",
    evalue="1.0e-10",
    domain_score="39.5",
    domain_evalue="2.0e-10",
    hmm_from=10,
    hmm_to=90,
    ali_from=12,
    ali_to=88,
    env_from=8,
    env_to=95,
)


def replace_score(
    monkeypatch: pytest.MonkeyPatch, hit: engine.TreegrafterHit | None
) -> list[tuple[engine.TreegrafterInput, dict[str, object]]]:
    calls: list[tuple[engine.TreegrafterInput, dict[str, object]]] = []

    def score(request: engine.TreegrafterInput, **options: object) -> engine.TreegrafterResult:
        calls.append((request, options))
        return engine.TreegrafterResult(hit=hit, annotations="2026-08-28")

    monkeypatch.setattr("panther_engine.treegrafter.score", score)
    return calls


def test_run_treegrafter_maps_a_placed_hit_field_for_field(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = replace_score(monkeypatch, PLACED)

    result = run_treegrafter(
        TreegrafterInput.model_validate({"sequence": ">P1\nmkv\nlw*"}), timeout=313
    )

    assert result == TreegrafterResult(
        hit=TreegrafterHit(
            panther_id="PTHR00000:SF1",
            node_id="AN1",
            graft_point="PTN000000001",
            go_terms=["GO:0000001", "GO:0000002"],
            protein_class="PC00000",
            score="172.6",
            evalue="5.7e-47",
            domain_score="170.1",
            domain_evalue="2.0e-46",
            hmm_from=1,
            hmm_to=300,
            ali_from=2,
            ali_to=301,
            env_from=1,
            env_to=305,
        ),
        annotations="2026-08-28",
    )
    # The sequence as the model normalised it, unchanged, and the time limit.
    assert calls == [(engine.TreegrafterInput("MKVLW*"), {"timeout": 313})]


def test_run_treegrafter_maps_a_family_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    replace_score(monkeypatch, ALONE)

    result = run_treegrafter(TreegrafterInput.model_validate({"sequence": "MKV"}), timeout=300)

    assert result.hit is not None
    assert result.hit.model_dump() == {
        "panther_id": "PTHR00000",
        "node_id": None,
        "graft_point": None,
        "go_terms": [],
        "protein_class": None,
        "score": "40.0",
        "evalue": "1.0e-10",
        "domain_score": "39.5",
        "domain_evalue": "2.0e-10",
        "hmm_from": 10,
        "hmm_to": 90,
        "ali_from": 12,
        "ali_to": 88,
        "env_from": 8,
        "env_to": 95,
    }


def test_run_treegrafter_maps_no_hit(monkeypatch: pytest.MonkeyPatch) -> None:
    replace_score(monkeypatch, None)

    result = run_treegrafter(TreegrafterInput.model_validate({"sequence": "MKV"}), timeout=300)

    assert result == TreegrafterResult(hit=None, annotations="2026-08-28")


def test_run_treegrafter_passes_the_engines_errors_on(monkeypatch: pytest.MonkeyPatch) -> None:
    def score(_request: engine.TreegrafterInput, **_options: object) -> engine.TreegrafterResult:
        raise engine.TreegrafterError(f"epa-ng exited with status 1: {INTERNAL_PATH}")

    monkeypatch.setattr("panther_engine.treegrafter.score", score)

    with pytest.raises(engine.TreegrafterError):
        run_treegrafter(TreegrafterInput.model_validate({"sequence": "MKV"}), timeout=300)
