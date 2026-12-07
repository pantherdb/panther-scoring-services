"""The API's settings, read from environment variables prefixed `PANTHER_API_`.

The lifespan reads them once, when the app starts, so an invalid value stops the API before it
takes a request. There is no `.env` file. docs/testing/api.md lists the variables.
"""

import re
from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# The default, and the most allowed, for hmmscore's residue limit. It lives with hmmscore's input,
# so the workers, which import that module, don't load the settings.
from panther_api.jobs.hmmscore import HMMSCORE_MAX_RESIDUES
from panther_api.jobs.treegrafter import TREEGRAFTER_MAX_RESIDUES

MIB = 1024 * 1024

MAX_BODY_BYTES = 16 * MIB
"""The default limit on a request body. It fits the largest valid request: a `refmap` job of
100,000 IDs of 64 characters is about 13 MB of JSON when every `"` or `\\` is escaped."""

RESULTS_BUDGET_MIB = 256
"""The default budget for the finished jobs' results: about 50 jobs of 100,000 IDs, a starting
point the server sets to suit it (openspec wire-refmap, design.md, decision 4)."""

MAX_QUEUED_JOBS = 50
"""The default cap on jobs waiting for a worker. Why 50: openspec harden-api-for-hosting,
design.md, decision 3."""

HMMSCORE_TIME_LIMIT_SECONDS = 720
"""The default time limit of an hmmscore job of 10,000 residues, the most a job gets: about three
times the 240 s a 10,000-residue query should take, scaled from the library survey's times
(openspec add-hmmscore-job, design.md, decision 5). `titin-10000` took 231 s on the full library
(#68)."""

HMMSCORE_MIN_TIME_LIMIT_SECONDS = 120
"""The default time limit of the shortest hmmscore sequence: what every search costs whatever its
length, since `hmmscan` reads the whole library (openspec wire-hmmscore, design.md, decision 3;
divergence row 14)."""

TREEGRAFTER_TIME_LIMIT_SECONDS = 720
"""The default time limit of a graft of 10,000 residues: hmmscore's. `titin-10000` took 64.9 s on
the server (#94), so length matters less than for hmmscore; the ceiling is for a slow or busy
server (openspec add-treegrafter-job, design.md, decision 4; divergence row 17)."""

TREEGRAFTER_MIN_TIME_LIMIT_SECONDS = 300
"""The default time limit of the shortest graft: what any graft costs whatever its length, about
40 s of `hmmsearch` reading the library, then EPA-ng and EBI's steps. The slowest graft measured on
the server took 65.7 s, so this is about 4.5 times it (#94)."""

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]
"""The log levels a setting may name. Not CRITICAL: the API logs nothing at that level, so it
would silence the log (openspec add-api-logging, design.md, decision 6)."""

ORIGIN = re.compile(r"https?://[^/\s*?#@]+")
"""A browser origin: a scheme and a host, with any port, and no path, wildcard or trailing `/`."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PANTHER_API_")

    job_workers: int = Field(default=2, ge=1, description="Worker processes that run jobs")
    job_expiry_seconds: int = Field(
        default=24 * 60 * 60, ge=1, description="How long a finished job is kept"
    )
    results_budget_mib: int = Field(
        default=RESULTS_BUDGET_MIB,
        ge=1,
        description=(
            "The memory the finished jobs' results may take, in MiB of JSON; over it, the oldest "
            "finished jobs expire first"
        ),
    )
    max_queued_jobs: int = Field(
        default=MAX_QUEUED_JOBS,
        ge=0,
        description="Jobs that may wait for a worker; one more is refused with a 503",
    )
    max_body_bytes: int = Field(
        default=MAX_BODY_BYTES,
        ge=1,
        description="The largest request body accepted, in bytes; a larger one is a 413",
    )
    # hmmscore's limits: the defaults are starting points the server sets once measured there
    # (#68; openspec add-hmmscore-job, design.md, decision 5).
    hmmscore_max_residues: int = Field(
        default=HMMSCORE_MAX_RESIDUES,
        ge=1,
        le=HMMSCORE_MAX_RESIDUES,
        description=(
            "The most residues an hmmscore sequence may have, at most 10,000; a longer one is a 422"
        ),
    )
    hmmscore_time_limit_seconds: int = Field(
        default=HMMSCORE_TIME_LIMIT_SECONDS,
        ge=1,
        description=(
            "How long an hmmscore job may run at 10,000 residues, the most a job gets; a shorter "
            "sequence gets less, down to the minimum time limit"
        ),
    )
    hmmscore_min_time_limit_seconds: int = Field(
        default=HMMSCORE_MIN_TIME_LIMIT_SECONDS,
        ge=1,
        description=(
            "How long an hmmscore job of the shortest sequence may run, at most the time limit; a "
            "longer one gets more, in proportion to its residues, up to the time limit at 10,000"
        ),
    )
    hmmscore_max_running: int = Field(
        default=1,
        ge=1,
        description="hmmscore jobs that may run at once; more wait, queued, without a worker",
    )
    hmmscore_cpu: int = Field(
        default=0,
        ge=0,
        description="--cpu for each hmmscore job, passed to both hmmscan and hmmsearch",
    )
    # treegrafter's limits (openspec add-treegrafter-job, design.md, decisions 2, 4 and 6).
    treegrafter_max_residues: int = Field(
        default=TREEGRAFTER_MAX_RESIDUES,
        ge=1,
        le=TREEGRAFTER_MAX_RESIDUES,
        description=(
            "The most residues a treegrafter sequence may have, at most 10,000; a longer one is a "
            "422"
        ),
    )
    treegrafter_time_limit_seconds: int = Field(
        default=TREEGRAFTER_TIME_LIMIT_SECONDS,
        ge=1,
        description=(
            "How long a treegrafter job may run at 10,000 residues, the most a job gets; a shorter "
            "sequence gets less, down to the minimum time limit"
        ),
    )
    treegrafter_min_time_limit_seconds: int = Field(
        default=TREEGRAFTER_MIN_TIME_LIMIT_SECONDS,
        ge=1,
        description=(
            "How long a treegrafter job of the shortest sequence may run, at most the time limit; "
            "a longer one gets more, in proportion to its residues, up to the time limit at 10,000"
        ),
    )
    treegrafter_max_running: int = Field(
        default=1,
        ge=1,
        description="treegrafter jobs that may run at once; more wait, queued, without a worker",
    )
    hmm_library_max_running: int = Field(
        default=1,
        ge=1,
        description=(
            "hmmscore and treegrafter jobs, together, that may run at once, besides each one's own "
            "cap: each reads a PANTHER HMM library of 3.4 GB or more"
        ),
    )
    log_level: LogLevel = Field(
        default="INFO",
        description="The lowest level logged: DEBUG, INFO, WARNING or ERROR, in any case",
    )
    # NoDecode: the variable is a comma-separated list, not JSON.
    cors_origins: Annotated[tuple[str, ...], NoDecode] = Field(
        default=(),
        description=(
            "Browser origins allowed to call the API from another site, comma-separated, such as "
            "https://pantherdb.github.io; empty allows none, and adds no CORS headers"
        ),
    )

    @model_validator(mode="after")
    def _floor_within_the_time_limit(self) -> Self:
        """Refuse a minimum time limit over the time limit, naming both settings, for each
        service with a time limit by length."""
        for service, floor, ceiling in (
            ("HMMSCORE", self.hmmscore_min_time_limit_seconds, self.hmmscore_time_limit_seconds),
            (
                "TREEGRAFTER",
                self.treegrafter_min_time_limit_seconds,
                self.treegrafter_time_limit_seconds,
            ),
        ):
            if floor > ceiling:
                raise ValueError(
                    f"PANTHER_API_{service}_MIN_TIME_LIMIT_SECONDS ({floor}) must be at most "
                    f"PANTHER_API_{service}_TIME_LIMIT_SECONDS ({ceiling})"
                )
        return self

    @field_validator("log_level", mode="before")
    @classmethod
    def _upper_case_level(cls, value: object) -> object:
        """Accept a level in any case, such as `debug`."""
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        """Split the comma-separated list, and refuse anything that isn't an exact origin."""
        if not isinstance(value, str):
            return value
        origins = tuple(origin.strip() for origin in value.split(",") if origin.strip())
        for origin in origins:
            if not ORIGIN.fullmatch(origin):
                # The value is configuration, not request data, so it may be named.
                raise ValueError(
                    f"{origin!r} isn't an origin: give the scheme and host only, such as "
                    "https://pantherdb.github.io, with no path, no trailing / and no *"
                )
        return origins
