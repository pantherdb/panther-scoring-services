# Parity Inputs

Each service's test inputs, and why each is in the set. The files are in `engine/tests/golden/<service>/`; how they were made, and how to make them again, is in [golden-setup.md](golden-setup.md). `csnp`, `refmap` and `hmmscore` have inputs so far.

## `csnp`

Quirk IDs (`MAP-4`, `SCORE-2`, …) refer to the legacy behaviour spec, `panther-workspace/legacy/cSNP_analysis/.specs/2026-10-28-legacy-behavior-spec.md`.

| Folder | What it is | Made by |
| ------ | ---------- | ------- |
| `release/` | The PSEP 1.01 release's sample: `HUMAN`, `sample.input`, `sample.fasta` | The release, copied |
| `spec/` | The spec's goldens: §7.3's output, §7.5's input and output | The spec, transcribed; the reference image reproduces them |
| `generated/` | Step-2 runs and step-3 cases, and the reference's output for each | `panther-engine csnp parity`, seed `port-csnp` |
| `blast/` | BLAST+ 2.17.0's output for the three sample proteins | The engine image |

### The Release Sample (§7.3)

35 substitutions in three human proteins, scored in one batch: P26439 (`del1`–`del26`) and Q9H2F3 (`del27`, `del28`) in `PTHR10366`, P78314 (`del29`–`del35`) in `PTHR15126`. They cover:

- **`SCORE-2`:** `del27` and `del28` start the walk at an internal node, column 1380, not Q9H2F3's leaf.
- **The cap:** `del3`, `del26` and `del27` are 4200.
- **`SCORE-6`:** `del14`, `del19` and `del25` are aged 91, Euarchontoglires, and get 0.19.
- **`MAP-5`:** `del26`'s mutant residue keeps the input's trailing space, `P341L`.
- **`SCORE-7`:** the batch spans two families. Spec §7.4 shows the `PTHR15126` rows don't depend on the order, so the port, which scores one family per call, reproduces every row.

`tests/test_csnp_scoring.py` also scores the three proteins end to end, one call each, as the service does: `blastp`, then steps 2 and 3. The API accepts no trailing space, so `del26` is submitted as `P341L`.

### The Edge Cases (§7.5)

Ten SNP lines, run through step 2 with species `NA` against `release/HUMAN`, then step 3, in one batch. How each reaches the service, whose input the API has already checked:

| Case | Input | What it shows | Through the service |
| ---- | ----- | ------------- | ------------------- |
| `e1` | `M1V` | `MAP-4`: the alignment's first residue isn't mapped | The same: "Invalid substitution" |
| `e2` | `G2V` | The next residue is | The same: 910 |
| `e3` | `E10A` | The wild type must come first (`MAP-5`) | The same: "Invalid substitution" |
| `e4` | `A10*` | `MUT` doesn't change the score (`SCORE-12`) | The API rejects `*` |
| `e5` | `A10;E;V` | Fields after `MUT` are ignored | Can't be sent: one token is one substitution |
| `e6` | Protein `NOPE` | No hit: "No PANTHER family" | The query is always `P0001`. No hit comes from the species instead: P26439 for `PLAF7` |
| `e7` | `a10E` | Lower case is a wrong wild type | The API upper-cases it to `A10E`, which is scored |
| `e8` | `Q372R` | The last residue | The same: 97 |
| `e9` | `X373R` | One past the end, with a wrong wild type | The same: "Invalid substitution" |
| `e10` | `A10E` and CRLF | The `\r` stays in the substitution | The API removes whitespace |

`tests/test_csnp_scoring.py` scores `M1V`, `G2V`, `E10A`, `Q372R` and `X373R` through the service, and `A010E` for a leading zero.

### Generated Step-2 Runs

Step 2 alone: BLAST lines and SNP lines, through `parse_blastp.pl`. Each case is one query id, with one or more hits, and its SNPs. 296 SNPs in four runs:

| Run | Species | Cases |
| --- | ------- | ----- |
| `listed` | `HUMAN` | Hand-written alignments, below. 47 SNPs |
| `species` | `RAT` | `MAP-2`: a `MOUSE` hit whose aligned sequences spell `RAT` gets through the filter, and beats a `RAT` hit with a lower identity. A `rat` in lower case doesn't. 3 SNPs |
| `unfiltered` | `NA` | The `listed` alignments without the species filter, so the `MOUSE` hits count. 47 SNPs |
| `random` | `HUMAN` | 30 random alignments with gaps on either side, one to three hits each. SNPs at the start, just after it, after each gap in the query, at the end, past it, and two at random; one in six with a wrong wild type. 199 SNPs |

The `listed` alignments:

| Query | What it shows |
| ----- | ------------- |
| `gap-in-query` | `MAP-4`: the residue right after a gap in the query isn't mapped |
| `gap-in-subject` | A gap in the subject is taken off the mapped position |
| `gaps-both-sides` | Gaps in both, with the alignment starting at query 3 and subject 7 |
| `offset` | `qstart` 5 and `sstart` 20: positions before, at and past the alignment |
| `x-and-stop` | `X` is a residue; `*` is neither a residue nor a gap, so it shifts the column |
| `leading-zero` | `010`, `03`, `0`, `+5` and `10.0`, read as Perl numbers and echoed as written |
| `wrong-wt` | A wrong, a lower-case, a two-letter and an empty wild type |
| `tie` | `MAP-1`: two hits with the same identity, settled by comparing the lines byte by byte (`A` before `a`) |
| `ranking` | 10.00% beats 9.09%: the identity is compared as a number |
| `filtered` | `MAP-2`: a 100% `MOUSE` hit and a 90% `HUMAN` one |
| `no-hit` | SNPs for a protein with no hit |
| `NA` | A query named `NA` never gets a hit: `readBLASToutput` starts with `$lastline = 'NA'` |

The step-2 port passes every one, and the release sample and the edge cases, byte for byte.

### Generated Step-3 Cases

Step 3 alone: snpParse rows, one file per family of the [data sample](csnp-library-survey.md#the-sample), each run through `PANTHER_PSEP1.01.pl` in a fresh process. 648 cases in 16 families.

Per family:

- **A "no family" row,** for `PTHR00000`, which no library has, and **an unmapped row,** with no mapped position.
- **Five genes,** chosen with a seeded `random.Random`. First, for each kind of node on the paths from the genes' start columns to the root, rarest kind first, a gene whose path has one; then genes at random. The start column is the Perl's (`SCORE-2`).
- **Eight positions per gene, grouped by gene,** because the Perl reads the `.paml` again whenever the gene changes (`SCORE-11`):
  - the first and last residues of the gene's `.rst` sequence;
  - one past the last, with the wild type the Perl would find there: `getCorrectnum` takes the last column it steps on;
  - a wrong wild type at a random position;
  - for each kind of node not yet covered in the family, a position whose walk stops at one, found by walking every site;
  - random positions for the rest.
- **The submitted position differs from the mapped one,** so the output shows that the substitution keeps the submitted one (`SCORE-10`).

The five families with no sequence list in their `.rst` (`PTHR11711`, `PTHR19241`, `PTHR21493`, `PTHR23125_2`, `PTHR24073_10_1`) give "Invalid substitution" for every gene's case, before their broken `.paml` is read, in the Perl and in the port.

#### Kinds of Node the Walks Reach

What `parity check` reports for the committed set: the walks that stopped at a node of each kind, and those that visited one.

| Kind | How the Perl ages it | Stopped at | Visited |
| ---- | -------------------- | ---------- | ------- |
| `0>1`, a speciation in a taxon of the species tree | The taxon's age | 224 | 258 |
| `Ev=1>0, not read`: a duplication | Its oldest child plus one, capped at 4200 | 63 | 99 |
| `Ev=0>0, not read` | As a duplication | 16 | 29 |
| `Ev=UNK, not read`: the root of `PTHR24073_7_3` and `PTHR24073_10_1` | As a duplication | 7 | 7 |
| `missing taxon`: a speciation in a taxon the species tree lacks (`DATA-3`) | As a duplication | 24 | 82 |
| `leaf` | 0 | 0 | 295 |

**No `1>0` or `0>0` node is read as an event.** The data writes duplications and `0>0` nodes without `S=`, and the Perl's pattern needs `Ev=…:S=…:ID=…` in that order, so it reads no event for them and ages them as duplications. Spec §4.4 says so. The "Not read" in the kind is the port's, for this report.

**A `0>0` node with a known taxon gets an empty age.** The Perl falls through `getYear`'s `if` chain. No family in the sample has one; the hand-written fixture `PTHR00004` does, and the reference image confirmed the empty age (`tests/test_csnp_psep.py`).

**No walk stops at a leaf:** a leaf's probability is always 1, and its residue is the gene's own.

### The Step-1 Golden

`blast/` holds the BLAST+ 2.17.0 output for the three sample proteins and the form's example (below), each named `P0001`, against the sample's database. Each sample protein's best hit for `HUMAN` has the subject id, start positions and aligned sequences of its first row in `release/HUMAN`, the legacy BLAST+'s output. Only the identity's decimals differ: 2.17.0 writes 3 (`93.801`), the legacy 2 (`93.80`), so step 2 recomputes it with 2 ([tech-stack.md](../design/tech-stack.md#pinning-tool-versions)). The output is the same on arm64 and amd64.

### The Form's Example

The scoring form's example, from the legacy site's help page (`tips_exampleCsnpInput_content.jsp`): human APOE, with `L46P`, `C130R`, `R163C` and `R176C`, for `HUMAN`. It's the first thing most users score, and the generated cases needn't reach its gene or its positions. Its family, `PTHR18976`, joined the data sample for it in `csnp-sample-3`.

- **Step 1:** `blast/APOE.csv`. The best hit for `HUMAN` is `APOE_HUMAN` itself (`P02649`), identical over all 317 residues, so step 2 maps each position to itself.
- **Steps 2 and 3:** `example/apoe.input` holds the four SNP lines as `score()` gives them to step 2. The reference image's output is `apoe.snpparse` and `apoe.out`: L46P 91 Mya and C130R 6 Mya, probably benign; R163C and R176C 220 Mya, possibly damaging.
- **The numbering includes the signal peptide,** as the help page says: `C130R` is APOE4's substitution, which the literature calls C112R.

### What Isn't in the Set

- **A gene missing from the `.orig.tree` (`SCORE-8`).** No BLAST entry whose family has a `.paml` is missing from its tree (`DATA-2`), so the service never sees one. The fixture `PTHR00004` tests the Perl's stale start column instead.
- **A batch spanning families (`SCORE-7`).** The service scores one protein per call. Divergence row 3 stays a proposal for batch use.
- **The full library.** The staging run covers it ([golden-setup.md](golden-setup.md#the-staging-run-on-the-full-library)).

## `refmap`

Quirk IDs (`REFMAP-1`, …) refer to [refmap-legacy-behaviour.md](refmap-legacy-behaviour.md). Each case is an ID list, mapped by `map_panther.pl` against one organism's classification file in a pinned release, or against a small made-up file. The cases are listed in `engine/tests/golden/refmap/cases.json`, in this order, for release 19, and each later release has a golden folder of its own named for it, such as `engine/tests/golden/refmap/20/`, with the same cases and its own outputs.

| Folder | What it is | Made by |
| ------ | ---------- | ------- |
| `release/` | The data server's test lists, `test_geneList` and `test_geneList_values` | `data.pantherdb.org`, copied |
| `cases/` | Hand-made ID lists, and made-up classification files | Written for `port-refmap` |
| `out/` | The reference's output for each case | The `refmap-reference` image |

The parity tests compare the first two fields of each output line with the port's mapping, `NOHIT` for none. The Perl's third field echoes the list's other columns (`REFMAP-5`), which the API doesn't take.

### Against ENDPU

`Endocarpon_pusillum_ENDPU`, the organism of the data's own test. Its file has 9,228 lines in both releases: 1,563 of them `NOHIT` in 19, and 1,550 in 20. These cases need the refmap data.

**In release 20,** every hand-made case gives the same output as in 19, so each still shows what the table says. Only the data's own test lists map differently: 137 of `test_geneList`'s 450 IDs, and 2,754 of `test_geneList_values`'s 9,228, mostly to another subfamily. 20's test lists are the same files as 19's.

| Case | IDs | What it shows |
| ---- | --- | ------------- |
| `test_geneList` | The README's 450 IDs | The data's own test, every one in the file |
| `test_geneList_values` | All 9,228 IDs, each with a value | Every ID of the file, in a two-column list as the enrichment test sent it |
| `repeats` | `U1G4Q5`, `U1GLV9`, `U1HQ27` and `P04217`, each twice | One line each, in order (`REFMAP-4`): a subfamily, a family, a stored `NOHIT` and an ID not in the file |
| `case-and-suffixes` | `u1g4q5`, `U1g4Q5`, `U1G4Q5-2`, `U1G4Q5.1`, … | No folding or stripping (`REFMAP-1`) |
| `first-unmapped` | `P04217` first | The service answers a first ID that doesn't map; only the website dropped it as a header |
| `other-organism` | Three IDs from `ARAVE`'s file | No ID is in two organisms' files, so none maps |
| `punctuation` | `;`, `\|`, `+`, `,` and quotes; one ID of 64 characters | Looked up as they are. 64 characters is the longest ID the API takes |
| `list-endings` | CRLF endings, a `\r` inside an ID, more columns, no final line feed | How the Perl reads a list: every `\r` removed, the first field taken. `refmap map --file` reads lists the same way |

### Made-up Classification Files

What the pinned release never holds, so the port matches the Perl beyond it. These need no data.

| Case | The file | What it shows |
| ---- | -------- | ------------- |
| `repeated-id` | `A1` on two lines | The last line wins (`REFMAP-2`) |
| `crlf` | CRLF endings | Each value keeps its `\r`, and the Perl prints `\r\t\n` (`REFMAP-3`). `NOHIT\r` isn't `NOHIT`, so it's a PANTHER ID |
| `no-second-field` | `A1` alone and `B2` with a tab, after lines giving them values | A later line replaces the value. With no tab, there's none; after a tab, it's empty, since `my ($id, $pthr) = split` keeps a trailing empty field |
| `empty-second-field` | `A1`, two tabs, then a value | An empty PANTHER ID |
| `third-field` | More fields after the value | The second field alone |
| `stored-nohit` | `A1` with `NOHIT` | No PANTHER ID, as for an ID not in the file (`REFMAP-6`) |
| `no-final-line-feed` | A last line with no line feed | The last line is read |

### Divergences

The port refuses these, where the reference answered. Each case names the error and a part of its message, such as `ID 2 isn't 1 to 64 printable ASCII characters` for `empty-line`, and the check requires both, so a case can't pass on a refusal for another reason. Their `out/` files keep the reference's answer as a record.

| Case | Input | Reference | Port | Row |
| ---- | ----- | --------- | ---- | --- |
| `empty-line` | An empty line among the IDs | An empty ID, `NOHIT` (`REFMAP-10`) | `ValueError` | [10](divergences.md) |
| `space-in-id` | `U1G4Q5 U1GLV9` on one line | `NOHIT` | `ValueError` | [10](divergences.md) |
| `id-too-long` | An ID of 65 characters | `NOHIT` | `ValueError` | [10](divergences.md) |
| `non-ascii-id` | An ID with a Latin-1 byte | `NOHIT` | `ValueError` | [10](divergences.md) |
| `unknown-organism` | Organism `HUMAN`, which refmap has no file for | `NOHIT` for every ID (`REFMAP-9`) | `ValueError` | [9](divergences.md) |
| `missing-file` | A classification file that isn't there | `NOHIT` for every ID (`REFMAP-9`) | `MissingDataError` | [9](divergences.md) |

### The refmap Full Run

**M1's acceptance for refmap's engine.** On 2026-11-06, `panther-engine refmap parity full` ran in the `refmap-reference` image on an Apple Silicon Mac, on the pinned release (`engine/src/panther_engine/refmap/pins/19.json`, then `refmap/data.json`), with the seed `port-refmap` ([golden-setup.md](golden-setup.md#the-refmap-full-run)):

- **Organisms:** 1,533, every one in the release.
- **IDs compared:** 23,114,501. That's the release's 22,961,201, each organism's in file order, and 100 extras for each organism.
- **Differences:** none. The first two fields of every line of `map_panther.pl`'s output equal the port's mapping.
- **Time:** 81 s.

**Release 20.** On 2026-12-10, `panther-engine refmap parity full --panther 20` ran the same way, on the 2026-12-15 release (`engine/src/panther_engine/refmap/pins/20.json`), with the same seed:

- **Organisms:** 1,457, every one in the release.
- **IDs compared:** 22,678,216. That's the release's 22,532,516, and 100 extras for each organism.
- **Differences:** none.
- **Time:** 82 s.

The extras are 20 of the organism's IDs repeated, 20 lower-cased, 20 with `-2`, 20 with `.1`, and 20 from the next organism's file. Divergences 9 and 10 can't arise in the run: every organism has its file, and every ID in the release is one the API accepts.

## `hmmscore`

Quirk IDs (`HMMSCORE-1`, …) refer to [hmmscore-legacy-behaviour.md](hmmscore-legacy-behaviour.md), whose Golden Inputs proposed most of these cases. Each case is one protein, scored by the CGI, `scoreAlignXml.cgi`, and by `pantherScore.pl -D B -n`, with HMMER 3.1b2, against each release's data sample, `hmmscore-sample-1` for PANTHER 19 and `hmmscore-sample-2` for PANTHER 20, and, in the staging run, against release 19's full library. Release 19's cases are listed in `engine/tests/golden/hmmscore/parity/cases.json`, in this order, and release 20's in `20/parity/cases.json`. Each input's source and sha256 is in the golden folder's README. The table gives release 19's; release 20's differences are below it.

| Folder | What it is | Made by |
| ------ | ---------- | ------- |
| `parity/inputs/` | Each case's sequence, as the API sends it | Written for `port-hmmscore`, from the example, the release's `test.fasta`, two consensus sequences and titin |
| `parity/sample/` | The reference's outputs on the data sample: `cgi.xml`, `best.tsv` and `hmmsearch/` | The `hmmscore-reference` image, on amd64 |
| `parity/full/` | The same on the full library | The staging run (below) |

A case's expected result comes from `best.tsv`: no hit when it's empty; otherwise divergence 13's pick among its tied IDs, with that line's name, E-value and score, and the alignment from that ID's `hmmsearch` report by the CGI's rule. `cgi.xml` is checked against both: its `<id>` and `<eval>` must be one of `best.tsv`'s lines, and its `<align>`, unescaped, that ID's alignment.

| Case | Sequence | What it shows |
| ---- | -------- | ------------- |
| `apoe` | The HMM scoring help page's example, human APOE, 317 residues | One best hit, `PTHR18976:SF2` at 439.0 bits, with its name and alignment. Also the reference's self-check |
| `test` | The release's own query, `test.fasta`, 381 residues | A query that hits 773 models in 56 families on the full library; on the sample, `PTHR10489:SF627` among ten of those families |
| `tie-pthr35774` | PTHR35774's consensus, 34 residues | The family model and its one subfamily's tie, at 89.5 bits, with 2.3e-27 on the sample and 7.3e-25 on the full library: `best.tsv` lists both, the CGI showed one in hash order (`HMMSCORE-1`), and the port reports `PTHR35774:SF1` ([divergence 13](divergences.md)) |
| `pir-pthr34093` | The consensus of `PTHR34093..pir`, 269 residues, with its masked positions as `X` | A best model read as its family, `PTHR34093`, whose model file holds the family's model, not the one that scored (`HMMSCORE-9`) |
| `no-hit` | 20 `W`s | No model reported, so `hit` is null |
| `over-cutoff` | APOE's residues 189 to 208 | A table with a row whose best E-value, 0.0035, is over 1e-3: no hit (`HMMSCORE-5`'s cutoff) |
| `best-over-cutoff` | 12 residues of the consensus of `PTHR24068.SF460.pir` | The best model by score, SF508 at 13.8 bits, is over 1e-3, at 0.0012, beside SF502 under it, at 13.7 bits and 0.0009: no hit, since `getBestHit` tests the best alone (`HMMSCORE-5`). Found by searching the sample, and the same with 3.1b2 and 3.4. On the full library, no model is under the cutoff |
| `apoe-lower` | The example in lower case | The CGI is posted it in lower case, and the engine gets it upper-cased, as from the API: the same hit |
| `apoe-stop` | The example and a final `*` | A final stop, which `hmmscan` reads as a position: 2.3e-133, not 2.2e-133 |
| `apoe-uncommon` | The example with `B`, `J`, `O`, `U`, `X` and `Z` | The uncommon letters, which both versions read |
| `apoe-dot`, `apoe-underscore`, `apoe-tilde`, `apoe-star` | The example with three of the character, after residues 80, 160 and 240 | What `add-hmmscore-job` left for the goldens: 3.4 scores them as 3.1b2 did, on PANTHER's models. All four give 417.9 bits |
| `titin-10000` | The first 10,000 residues of titin, UniProt Q8WZ42 | The API's residue limit ([divergence 11](divergences.md)), and the time limit's check in the staging run. No family of titin's is in the sample, so there it has no hit. On the full library, it's `PTHR11100:SF29`, titin, at 19443.0 bits |

**In release 20,** the cases are release 19's, on `hmmscore-sample-2`, and every case with a hit has the same hit as in 19. The example's is `PTHR18976:SF2` at 482.9 bits, and `test`'s `PTHR10489:SF627` at 310.7. `test.fasta` hits 817 models in 57 families on release 20's full library. Three cases needed new inputs, since release 20's models don't give what release 19's inputs were there for ([the golden README](../../engine/tests/golden/hmmscore/README.md#20parity)):

| Case | Sequence in release 20 | What it shows |
| ---- | ---------------------- | ------------- |
| `tie-pthr34812`, for `tie-pthr35774` | PTHR34812's consensus, 40 residues. PTHR35774 has two subfamilies in 20, and its consensus gives SF2 alone | The family model and its one subfamily's tie, at 98.0 bits and 4.7e-30 on the sample. The CGI showed `PTHR34812`, and the port reports `PTHR34812:SF3` ([divergence 13](divergences.md)) |
| `over-cutoff` | APOE's residues 190 to 209. Release 19's residues 189 to 208 give 0.001 in 20, on the cutoff | One row, `PTHR18976.SF2.pir` at 11.5 bits and 0.0039: no hit (`HMMSCORE-5`'s cutoff) |
| `best-over-cutoff` | Residues 421 to 432 of the consensus of `PTHR47970.SF29.pir`. Release 19's input has its best model under 1e-3 in 20 | The best model by score, SF40 at 11.8 bits, is over 1e-3, at 0.0012, beside SF29 under it, at 11.6 bits and 0.00075: no hit. Found by release 19's search, on release 20's sample, and the same with 3.1b2 and 3.4 |

### What Isn't in the hmmscore Set

- **Sequences the API refuses** (divergence 12), such as one with `-`, a digit or no letter: the engine never receives them. `score()` raises `ValueError` for each, before any tool runs.
- **A sequence with a header:** the API removes it, and the CGI named every sequence posted without one `sequence`.

### The hmmscore Staging Run

**M1's acceptance for hmmscore's engine.** On 2026-11-17, `parity reference --goldens full` and `parity check --goldens full` ran on PANTHER 19's full library, in the `hmmscore-reference` image through Apptainer ([golden-setup.md](golden-setup.md#the-hmmscore-staging-run-under-apptainer)). The machine was the survey's: `b11-19`, a node of CARC's Endeavour cluster, an AMD EPYC 7513, amd64, with 64 CPUs and 503 GB of memory, the whole node for the job. The engine was at `3b92fe6`, and the library on the cluster's shared BeeGFS file system.

- **The library:** `data verify` found none of its 143,700 listed files missing or differing.
- **The reference:** the self-check passed, and it wrote the 15 cases to `parity/full/`.
- **Differences:** none. `parity check --goldens full` found all 15 cases matching, and exited 0.
- **Time:** the port took 6 to 14 s for each case, at `--cpu 0`, and 233 s for `titin-10000`. The whole job, `data verify` included, took about 3 hours.

Each case has the sample's hit, at the same score, with an E-value about 316 times the sample's: the library has 144,361 models to the sample's 456. `titin-10000` alone has a hit only here. The golden folder's README lists the files and their sha256s, and [the survey](hmmscore-library-survey.md#the-port-at-the-residue-limit) has the timings at the residue limit.

## `treegrafter`

Each case is one protein, grafted by EBI's command line at the pinned commit, and by the engine, against the committed fixture: PANTHER 19's library cut to three families, PTHR18976, PTHR11442 and PTHR11034, with their lines of release 2026-08-28. With `hmmsearch -Z 65000000`, a protein whose best family is one of these gets the full library's numbers. The cases are listed in `engine/tests/golden/treegrafter/cases.json`, in this order, and each input's source and sha256 is in that folder's README.

| Folder | What it is | Made by |
| ------ | ---------- | ------- |
| `inputs/` | Each case's sequence, as the API sends it | Written for `adopt-treegrafter`, from the site's example and UniProt |
| `parity/fixture/` | EBI's `--print-go` output for each case, on the fixture | `panther-engine treegrafter parity reference`, in the engine image, on amd64 |
| `parity/full/` | The same on the full library | The full-library run (below) |

| Case | Sequence | What it shows, on the fixture |
| ---- | -------- | ----------------------------- |
| `apoe` | The site's example, human APOE, 317 residues | One placement: `PTHR18976:SF2` at node `AN163`, 172.6 bits and 5.7e-47, protein class PC00052 and 12 GO terms |
| `hbb` | Human HBB, UniProt P68871 | Five placements in the globins: `PTHR11442:SF42` at `AN248` |
| `hba` | Human HBA, UniProt P69905 | Seven placements: `PTHR11442:SF48` at `AN149` |
| `pthr11034` | Human NDRG1, UniProt Q92597 | A family that can't be placed: its tree's leaf `AN186` has no row in its alignment. The family alone, `PTHR11034`, with `-` for the node, GO terms and protein class |
| `apoe-hbb` | APOE, then HBB | Two families pass: EBI's code keeps the higher full-sequence score, the globins' at 206.0 bits, over APOE's |
| `apoe-peptide60` | APOE's residues 91 to 150 | Reported at a full-sequence E-value of 2.8e-6, so EBI's cutoff at 1e-8 drops it: no hit. No 30 residues of APOE are reported at all |
| `random300` | 300 random residues, from a recorded seed | Nothing reported: no hit |
| `apoe-stop` | APOE and a final `*` | A character the engine takes: AN163, at 5.8e-47 |
| `apoe-dot`, `apoe-underscore`, `apoe-star` | APOE with three of the character, after residues 80, 160 and 240 | HMMER reads `.` and `_` as gaps, and `*` as a position: all three give AN163 at 142.9 bits |
| `apoe-uncommon` | APOE with `B`, `J`, `O`, `U`, `X` and `Z` | The uncommon letters, which EBI's code passes to EPA-ng with `U` and `O` as `X`: AN163 at 166.3 bits |

**In release 20,** the cases are release 19's, byte for byte, on release 20's fixture: the same three families, with their lines of PAINT's 2026-12-15 annotation release. They're listed in `engine/tests/golden/treegrafter/20/cases.json`. Eight cases give what the table says, on release 20's nodes: `hbb` at `AN244` and `hba` at `AN32`, and APOE and its variants at `AN113`. Four answer differently, so release 20 doesn't show what they're there for. Release 19's goldens still do, since release 19 stays pinned ([the golden README](../../engine/tests/golden/treegrafter/README.md#20-release-20)):

| Case | In release 20 | So release 20 doesn't show |
| ---- | ------------- | -------------------------- |
| `apoe` | `PTHR18976:SF2` at `AN113`, 1.7e-79 | Nothing lost: one placement, at another node |
| `pthr11034` | Placed: `PTHR11034:SF18` at `AN121`, protein class PC00203 | A family that can't be placed. No family of 20 has a leaf without an alignment row ([the survey](treegrafter-library-survey.md#release-20s-library)), so no release 20 input can show it |
| `apoe-hbb` | APOE's family, `PTHR18976:SF2` at `AN113`, now has the higher full-sequence score | Nothing lost: EBI's code still keeps the higher score, now the other family's |
| `apoe-peptide60` | A hit, at a full-sequence E-value of 2.9e-13 | A sequence `hmmsearch` reports but EBI's 1e-8 cutoff drops |

### What Isn't in the treegrafter Set

- **Sequences the engine refuses** (divergences 12 and 15), such as one with `~`, `-`, a digit or no letter: the API never sends them. `score()` raises `ValueError` for each, before any tool runs.
- **A failing tool:** EPA-ng's abort, `hmmsearch` exiting with an error, or EBI's parser exiting. The engine fails the graft, where EBI's code printed the family alone or exited, so the scoring tests check these with fake tools instead.

### The treegrafter Full-Library Run

On 2026-11-24, `parity reference --goldens full` and `parity check --goldens full` ran on PANTHER 19's full TreeGrafter library, with release 2026-08-28 active ([golden-setup.md](golden-setup.md#the-treegrafter-full-library-run)). The machine was an M1 Pro, in the engine image on `linux/arm64`, under Docker Desktop with 10 CPUs and 12.5 GB, with the data in a Docker volume. The engine was at `de141db`, with this run's sets.

- **The data:** `data verify` found nothing missing or differing.
- **The goldens' 12 cases:** written to `parity/full-arm64/`, and all 12 match, each byte-identical to its fixture golden.
- **A second set, 30 proteins,** in `engine/tests/golden/treegrafter/library/`, chosen for this run: the spike's own list wasn't kept. The engine matched all 30. It holds:
  - the proteins the spike's Notes name: CFTR, DYNC1H1, titin's first 10,000 residues, OR1A1, MAPK1, H3.1, actin, calmodulin, GroEL and the SARS-CoV-2 spike;
  - more of human, bacterial, plant, yeast and archaeal proteins, from 86 to 4,646 residues;
  - SLC15A5, of PTHR11654, the largest tree;
  - AP3B1, COX6B1 and MOCS2, of three of the ten families that can't be placed, each the family alone.

  Each protein's hit is in that folder's README.
- **Time:** the engine took 43 to 103 s a protein, a median of 50 s: 734 s for the 12 cases, and 1,708 s for the 30. EBI's command line took about as long. Two cases' times, `random300`'s 146 s and `apoe-stop`'s 98 s, are outliers on a laptop that may have slept: the log has a gap of about an hour after them.

**Release 20.** On 2026-12-14, the same two sets ran on PANTHER 20's full TreeGrafter library, with PAINT's 2026-12-15 annotation release active, both pinned by `engine/src/panther_engine/treegrafter/pins/20.json`: `parity reference --panther 20 --goldens full`, then `parity check`, for each set. It was an Apple Silicon Mac, in the engine image on `linux/arm64`, with the data folder `.data/` mounted read-only, and the engine at `c0ab823` with task 4.4's changes.

- **The data:** `data verify --panther 20` found nothing missing or differing.
- **The goldens' 12 cases:** written to `20/parity/full-arm64/`, and all 12 match, each byte-identical to its release 20 fixture golden.
- **The 30 proteins,** release 19's, in `20/library/`: the engine matched all 30. Every protein but the SARS-CoV-2 spike has a hit, as in 19. Only titin's first 10,000 residues and TP53 graft to the same subfamily and node as in 19. AP3B1, COX6B1 and MOCS2 are placed in 20, where 19 gives each the family alone. Notch's best family is another, `PTHR45836`, and the other 23 graft to another node or subfamily of the same family. SLC15A5's tree, PTHR11654's, is still the largest, with 2,483 leaves. Each protein's hit is in the [golden README](../../engine/tests/golden/treegrafter/README.md#20library-the-full-library-set).
- **Time:** the engine took 52 to 115 s a protein, a median of 61 s: 742 s for the 12 cases, and 2,022 s for the 30. With EBI's command line, the run took 100 minutes.
