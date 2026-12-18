# Spec Delta

## ADDED Requirements

### Requirement: PANTHER release of a scoring input

A cSNP, refmap, hmmscore or treegrafter input SHALL take an optional `panther`: a string naming one of the PANTHER releases that service serves, `"9"` for cSNP and `"19"` or `"20"` for the others. Without it, the input SHALL mean the service's default release: `"9"` for cSNP, and `"20"` for the others. Any other value MUST be rejected, with an error on `panther` that names the allowed releases and doesn't contain the value. A `tools` input, which reads no data, MUST NOT take it.

#### Scenario: A served release

- **WHEN** an hmmscore input's `panther` is `"19"` or `"20"`
- **THEN** it is accepted, with that release

#### Scenario: No release

- **WHEN** a treegrafter input has no `panther`
- **THEN** it is accepted, with the release `"20"`

#### Scenario: A release the service doesn't serve

- **WHEN** a refmap input's `panther` is `"18"`, `"21"`, a release the engine pins but refmap doesn't serve yet, `"19.0"`, `"PANTHER19"`, `"../19"` or an empty string
- **THEN** it is rejected, with one error on `panther` that names `19` and `20`, and the error doesn't contain the value

#### Scenario: Not a string

- **WHEN** an hmmscore input's `panther` is the number `19` or `null`
- **THEN** it is rejected, with an error on `panther`

#### Scenario: The releases in the schema

- **WHEN** a client fetches `/api/v1/openapi.json`
- **THEN** the refmap, hmmscore and treegrafter inputs each have an optional `panther` whose schema lists `"19"` and `"20"` as its only values, with the default `"20"`, and the cSNP input has an optional `panther` whose schema allows only `"9"`, as a `const`, with the default `"9"`

#### Scenario: cSNP's one release

- **WHEN** a cSNP input's `panther` is `"9"`, or it has no `panther`
- **THEN** it is accepted, with the release `"9"`

#### Scenario: cSNP refuses another release

- **WHEN** a cSNP input's `panther` is `"19"` or `"20"`
- **THEN** it is rejected, with one error on `panther` that names `9`, and the error doesn't contain the value

#### Scenario: tools takes no release

- **WHEN** a `tools` input has `"panther": "19"`
- **THEN** it is rejected, with an error on `panther`, as for any field the `tools` input doesn't take

## MODIFIED Requirements

### Requirement: refmap organism is an organism code

A refmap input SHALL have an `organism` that is one of the codes the engine maps for in the input's release: the UniProt species mnemonic ending one of that release's organisms' long names, such as `ENDPU` for `Endocarpon_pusillum_ENDPU`. There MUST be no default: an input without one is rejected. Any other value MUST be rejected, whatever its shape, so that it never reaches a file name, a command or a pattern. The error MUST NOT contain the value. When the input's `panther` is itself rejected, the organism MUST be checked for its shape only, so the input gets one error, on `panther`.

#### Scenario: An organism code

- **WHEN** a refmap input for release `"19"` has the `organism` `ENDPU`, `ARAVE` or `ECO57`
- **THEN** it is accepted

#### Scenario: A code the engine doesn't map for

- **WHEN** a refmap input for release `"19"` has the `organism` `HUMAN`, `ECOLI` or `ZZZZZ`, codes of the right shape that aren't among the release's organisms
- **THEN** it is rejected, with an error on `organism`, and the error doesn't contain the value

#### Scenario: An organism of another release

- **WHEN** a refmap input names an organism that release 19 lists and release 20 doesn't, once with `panther` `"19"` and once with no `panther`
- **THEN** the first is accepted, and the second is rejected, with an error on `organism` that names release 20 and doesn't contain the value

#### Scenario: Not an organism code

- **WHEN** a refmap input's `organism` is `endpu`, `../../etc/passwd`, `ENDPU|`, `Endocarpon_pusillum_ENDPU` or an empty string
- **THEN** it is rejected, with an error on `organism`, and the error doesn't contain the value

#### Scenario: No organism

- **WHEN** a refmap input has no `organism`
- **THEN** it is rejected, with an error on `organism`

#### Scenario: A rejected release and a valid organism

- **WHEN** a refmap input's `panther` is `"18"` and its `organism` is `ENDPU`
- **THEN** it is rejected with one error, on `panther`
