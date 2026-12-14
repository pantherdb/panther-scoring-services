# treegrafter Golden Files

The files the `treegrafter` tests compare against, and the inputs that produce them. Every file here is stored byte for byte (`-text` in `.gitattributes`).

Release 19's are at the top, in `inputs/`, `parity/` and `library/`. A later release's are in a folder named for it, laid out the same way: release 20's in [`20/`](#20-release-20). `example/` serves every release.

## `example/`: The Site's Example

| File | What it is | sha256 |
| ---- | ---------- | ------ |
| `apoe.fasta` | Human APOE, the sequence search form's example, under `>sequence`: a copy of hmmscore's `example/apoe.fasta`, which says where it's from | `e1a6ca45e9377ec39a7cd19c4edc99649d5f73b98078d666cfd58ae291b68dd3` |

Each service's tests read their own copy, so a change to one service's example never changes the other's tests.

## The Cases

`cases.json` lists each case and why it's there, and `inputs/<case>.txt` is the engine's sequence, as the API sends it: no header, no whitespace, upper case, and no final line feed. Why each case is in the set is also in [inputs.md](../../../../docs/parity/inputs.md#treegrafter). `cases.json`'s sha256 is `e7cf3fd4f712770cc2edb82db81a2279088c4c328751bce57fbb1d6df6245aba`.

| File | Made from | sha256 |
| ---- | --------- | ------ |
| `apoe.txt` | `example/apoe.fasta`, normalised as the API does: the header and line breaks removed. The same as hmmscore's `apoe.txt` | `eddd8b84fbb094df0b4067ca1d0b9b137ddaee4f8b3a548fcff5152e92a4dd4b` |
| `hbb.txt` | Human HBB, `https://rest.uniprot.org/uniprotkb/P68871.fasta` (sha256 `a976e8ef07b298781398d4a66d52ddf13b796e991baa7e4e499732ecc6689107` on 2026-11-24), normalised | `9ebf320eb707d71644444fe5006ed58af56a0bf0ec9568eb6a3a65e0e8191465` |
| `hba.txt` | Human HBA, `https://rest.uniprot.org/uniprotkb/P69905.fasta` (sha256 `aecc3cb75f840f242f6b4489d501384d0c50cf0d61a8dab5a1dab81a80aa4bae` on 2026-11-24), normalised | `14725a10598943a7aa719eed7d24c7fee599192a6c63c75b051ee6f156341242` |
| `pthr11034.txt` | Human NDRG1, a leaf of PTHR11034's tree, `https://rest.uniprot.org/uniprotkb/Q92597.fasta` (sha256 `3adb3dfd65056d7b0a7f6d3b89e596b94ea623fe96aa61bb858f13923899e236` on 2026-11-24), normalised | `e60fb3a5a1c9eb9cd1346cd7a533c0e72c427662cbc56d6bf46659a7639d058c` |
| `apoe-hbb.txt` | `apoe.txt`, then `hbb.txt` | `92b75ae2846412b6fd3c70c8c57e8c73be2f241283dba941cbe5078942f79f28` |
| `apoe-peptide60.txt` | `apoe.txt`'s residues 91 to 150 | `1a2ad7cca51de067fc14342663467a462de43ffd8cebcb635e94e9467bfa7984` |
| `random300.txt` | 300 residues drawn from the 20 standard amino acids by Python's `random.Random(20261124).choices("ACDEFGHIKLMNPQRSTVWY", k=300)` | `832660b384001b98a53f526dde4cc51ac63d36d3688d1e52084f54803a944b3e` |
| `apoe-stop.txt` | `apoe.txt` and a final `*`. The same as hmmscore's | `b64a04acd0982ec17f0f01ff62473bfa5661bb38fac5410c494264ce75f3d643` |
| `apoe-dot.txt` | `apoe.txt` with a `.` after residues 80, 160 and 240. The same as hmmscore's | `f0badc8ce30618d1012d270197e282394e79900363b70ef852db700b8fdc734a` |
| `apoe-underscore.txt` | `apoe.txt` with a `_` after residues 80, 160 and 240. The same as hmmscore's | `2596905a7905a695625c314d2f5bbf428a318169994de5d976b8d2f0c2a4cae4` |
| `apoe-star.txt` | `apoe.txt` with a `*` after residues 80, 160 and 240. The same as hmmscore's | `86a194dff090e9f696d3025a81fc7dd7af3e1c91c3f6f8bbf966af282460f17e` |
| `apoe-uncommon.txt` | `apoe.txt` with `B`, `J`, `O`, `U`, `X` and `Z` in place of residues 50, 100, 150, 200, 250 and 300. The same as hmmscore's | `bc05a1b391135bb9d561ec820158d61998319d305e0e2d1be488a19e19931560` |

## `parity/`: The Goldens

What EBI's command line answered, for `tests/test_treegrafter_parity.py` and `panther-engine treegrafter parity check`. The reference is EBI's `treegrafter` at the commit `engine/pyproject.toml` pins, in the engine image, with HMMER 3.4 and EPA-ng 0.3.8: `hmmsearch` with `treegrafter.sh`'s flags, then `treegrafter run -e 0.00000001 --print-go` ([golden-setup.md](../../../../docs/parity/golden-setup.md#treegrafter)). Each case's `result.tsv` is that command's output, the header and a row, or the header alone for no hit.

- **`parity/fixture/`:** made on the committed fixture, `../../fixtures/treegrafter/`, with release 2026-08-28, on `linux/amd64`, on 2026-11-24, by `panther-engine treegrafter parity reference`. The engine matched every case on both `linux/amd64` and `linux/arm64`, so there's no `fixture-arm64/` copy. The same EBI code in InterPro's `interpro/panther:1.0`, with HMMER 3.3 and Biopython 1.83, gave every `result.tsv` byte for byte ([golden-setup.md](../../../../docs/parity/golden-setup.md#the-cross-check-in-interpros-published-image)).

| Case | `result.tsv`'s sha256 |
| ---- | --------------------- |
| `apoe` | `ce64b1ec82ed9ad421f09ccfb6d319befed18311e8d5893d4d50d6d48eda8b42` |
| `hbb` | `a875a77c496cd4e9bde569353704db5b5954ba38a5fde4bdc54eee5af3d07618` |
| `hba` | `38281d7cf3cf3c404611612eb67a7aafefdbe55e51a5771ff78543d814420f83` |
| `pthr11034` | `7d862469559556f226b0dced6c4cdd978e7597eb8c49a2ca1d40e27afc2ad894` |
| `apoe-hbb` | `7d5f701800d123f33ef36f4070033f238a4a251f13e4288100020514f8d917a8` |
| `apoe-peptide60` | `e51dec7a593a60b31c0fea9c2f82bf97e3739e1e4c67b6f909839c251a62986e` |
| `random300` | `e51dec7a593a60b31c0fea9c2f82bf97e3739e1e4c67b6f909839c251a62986e` |
| `apoe-stop` | `dfa768bb5c6eb802139a79192ac6a37ba8a110941752fe9568b41f9f5377b552` |
| `apoe-dot` | `3173b726b4ed9e7a932dbd051dbe3a7948294f4ef94534fd8b0c987c710fcdc9` |
| `apoe-underscore` | `3173b726b4ed9e7a932dbd051dbe3a7948294f4ef94534fd8b0c987c710fcdc9` |
| `apoe-star` | `3173b726b4ed9e7a932dbd051dbe3a7948294f4ef94534fd8b0c987c710fcdc9` |
| `apoe-uncommon` | `eaa924d8d198c4e4b5a6f198524920e7f4340f5405cf75656577dee13e286f5b` |

- **`parity/full-arm64/`:** the same cases on the full library, with release 2026-08-28, on `linux/arm64`, on 2026-11-24, by `parity reference --goldens full`, with the engine matching all twelve. Each gives the fixture's row, as `-Z 65000000` makes the E-values the library's. There's no amd64 run yet, which writes `parity/full/`. It's for checks by hand: CI doesn't run it. The full-library set of 30 more proteins is in [`library/`](library/README.md).

| Case | `result.tsv`'s sha256 |
| ---- | --------------------- |
| `apoe` | `ce64b1ec82ed9ad421f09ccfb6d319befed18311e8d5893d4d50d6d48eda8b42` |
| `hbb` | `a875a77c496cd4e9bde569353704db5b5954ba38a5fde4bdc54eee5af3d07618` |
| `hba` | `38281d7cf3cf3c404611612eb67a7aafefdbe55e51a5771ff78543d814420f83` |
| `pthr11034` | `7d862469559556f226b0dced6c4cdd978e7597eb8c49a2ca1d40e27afc2ad894` |
| `apoe-hbb` | `7d5f701800d123f33ef36f4070033f238a4a251f13e4288100020514f8d917a8` |
| `apoe-peptide60` | `e51dec7a593a60b31c0fea9c2f82bf97e3739e1e4c67b6f909839c251a62986e` |
| `random300` | `e51dec7a593a60b31c0fea9c2f82bf97e3739e1e4c67b6f909839c251a62986e` |
| `apoe-stop` | `dfa768bb5c6eb802139a79192ac6a37ba8a110941752fe9568b41f9f5377b552` |
| `apoe-dot` | `3173b726b4ed9e7a932dbd051dbe3a7948294f4ef94534fd8b0c987c710fcdc9` |
| `apoe-underscore` | `3173b726b4ed9e7a932dbd051dbe3a7948294f4ef94534fd8b0c987c710fcdc9` |
| `apoe-star` | `3173b726b4ed9e7a932dbd051dbe3a7948294f4ef94534fd8b0c987c710fcdc9` |
| `apoe-uncommon` | `eaa924d8d198c4e4b5a6f198524920e7f4340f5405cf75656577dee13e286f5b` |

## `20/`: Release 20

Release 20's goldens, laid out as release 19's: [`20/cases.json`](20/cases.json), `20/inputs/` and `20/parity/`, and the full-library set in `20/library/`. They are made on release 20's library, `PANTHER20.0_data.tar.gz`, and its PAINT annotation release 2026-12-15, GO release 2026-08-05, both pinned by `engine/src/panther_engine/treegrafter/pins/20.json`. The fixture is [`../../fixtures/treegrafter/20/`](../../fixtures/treegrafter/20/README.md), with release 19's three families. What release 20's library holds is in [the survey doc](../../../../docs/parity/treegrafter-library-survey.md#release-20s-library).

### `20/cases.json` and `20/inputs/`

Release 19's proteins, byte for byte: every `20/inputs/<case>.txt` is release 19's `inputs/<case>.txt`, and `tests/test_treegrafter_parity.py` checks it. Only why a case is there changed, for the four cases below, since release 20 answers them differently. `20/cases.json`'s sha256 is `b0de31297e43304189ea77a12072f6c312c2cddd462f1353d0dd0884362f0cd4`.

| Case | Release 19's hit | Release 20's hit | What changed |
| ---- | ---------------- | ---------------- | ------------ |
| `apoe` | `PTHR18976:SF2` at `AN163` | `PTHR18976:SF2` at `AN113` | Another node of the same subfamily |
| `pthr11034` | `PTHR11034`, the family alone | `PTHR11034:SF18` at `AN121` | Placed. No family of 20 has a leaf without an alignment row, so the family-alone path is release 19's goldens' alone |
| `apoe-hbb` | `PTHR11442:SF42` at `AN248` | `PTHR18976:SF2` at `AN113` | APOE's family now has the higher full-sequence score, so EBI's code keeps it |
| `apoe-peptide60` | no hit: over the 1e-8 cutoff | `PTHR18976:SF2` at `AN113` | A hit, at 2.9e-13, under the cutoff. The path where EBI's 1e-8 cutoff drops a reported sequence is release 19's goldens' alone |

### `20/parity/`

As release 19's [`parity/`](#parity-the-goldens): EBI's command line, at the pinned commit, in the engine image.

- **`20/parity/fixture/`:** made on release 20's fixture, on `linux/amd64`, on 2026-12-14, by `panther-engine treegrafter parity reference --panther 20`, in `panther-engine:add-panther-20-amd64`. The engine matched all twelve on `linux/amd64` and on `linux/arm64`, so there's no `fixture-arm64/` copy.
- **`20/parity/full-arm64/`:** the same cases on release 20's full library, with release 2026-12-15 active, on `linux/arm64`, on 2026-12-14, by `parity reference --panther 20 --goldens full`, with the engine matching all twelve. Every `result.tsv` is the fixture's, byte for byte. It's for checks by hand: CI doesn't run it.

| Case | Hit | `result.tsv`'s sha256, in `fixture/` and `full-arm64/` |
| ---- | --- | ------------------------------------------------------ |
| `apoe` | `PTHR18976:SF2` at `AN113` | `da853ce6d4e4d0fe93c165d9b9a55bd48870051aee180d1a1da187d4a6bee10d` |
| `hbb` | `PTHR11442:SF42` at `AN244` | `a3ef360fb14b46c9230efa5075a336e030a427e6800691aa167f8dd4cafbbf42` |
| `hba` | `PTHR11442:SF48` at `AN32` | `a8059b5f1d991cad38ac932c31c8d741992d51d3a359f9d5d7c7353aaf46120b` |
| `pthr11034` | `PTHR11034:SF18` at `AN121` | `e4194960003ad961377e25cd5eb7b841484272cd965c4bc12a56b3afc924eabc` |
| `apoe-hbb` | `PTHR18976:SF2` at `AN113` | `62aaa49eb4508fa7ac4848167e63f76f5363ea5a728a2f8c634384dd53b4b182` |
| `apoe-peptide60` | `PTHR18976:SF2` at `AN113` | `cdf0b1dd563c2ff987b0954be5111aef64d00d69dc503f6ed8c18b45228e6e82` |
| `random300` | no hit | `e51dec7a593a60b31c0fea9c2f82bf97e3739e1e4c67b6f909839c251a62986e` |
| `apoe-stop` | `PTHR18976:SF2` at `AN113` | `da853ce6d4e4d0fe93c165d9b9a55bd48870051aee180d1a1da187d4a6bee10d` |
| `apoe-dot` | `PTHR18976:SF2` at `AN113` | `90a57c8227e3a9579f32ba49b4b51b35be46fe267f3a747f90a5160eba981b36` |
| `apoe-underscore` | `PTHR18976:SF2` at `AN113` | `90a57c8227e3a9579f32ba49b4b51b35be46fe267f3a747f90a5160eba981b36` |
| `apoe-star` | `PTHR18976:SF2` at `AN113` | `90a57c8227e3a9579f32ba49b4b51b35be46fe267f3a747f90a5160eba981b36` |
| `apoe-uncommon` | `PTHR18976:SF2` at `AN113` | `c54914bfa5a4556624d5b207f405abca994a8a287770588b2d35d222c10fd997` |

### `20/library/`: The Full-Library Set

Release 19's [thirty proteins](library/README.md), byte for byte, grafted on release 20's full library with release 2026-12-15 active, on `linux/arm64`, on 2026-12-14, by `parity reference --panther 20 --goldens full --golden tests/golden/treegrafter/20/library`. The engine matched all thirty. Each graft took about 66 s, and the run, both sets, EBI's command line then the engine, took 100 minutes. It's for checks by hand: CI doesn't run it. Four cases' reasons changed: `slc15a5`'s tree has 2,483 leaves in 20, still the largest, and `ap3b1`, `cox6b1` and `mocs2`, of three of the ten families release 19 can't place, are placed. `20/library/cases.json`'s sha256 is `7afa2552e71080a7b79f0fe2feb1509aada62d9282abf3fb4c56ae16242df23e`.

| Case | Hit | `result.tsv`'s sha256 |
| ---- | --- | --------------------- |
| `cftr` | `PTHR24223:SF19` at `AN1681` | `685ccba2156ff74d9bb92bd35888710412bc093ea0938599a9095edef109c279` |
| `dync1h1` | `PTHR46532:SF16` at `AN14` | `31336b63eff34fffdbb05613f054c6af81fb679231a64d943ccc99da9be6f56c` |
| `titin-10000` | `PTHR47633:SF4` at `AN92` | `8be736af9e4888ae1eadac6fcd1510046416fda08065ef872b08faf49b9a491c` |
| `or1a1` | `PTHR48001:SF50` at `AN1598` | `c6792a5179a6dbf0a5ca12e2197a722b59a7c36e9f443bda17b73770e82cd8b9` |
| `mapk1` | `PTHR24055:SF584` at `AN1415` | `5fc64c17984599c66d516afca6b1674d6ccce38efb82a204fa1fed7f1edf35d1` |
| `h3-1` | `PTHR11426:SF242` at `AN315` | `30181e4dc8ea3223598f41e16bb1f8c56be1071b8adc322513ac2075e1de0f52` |
| `actb` | `PTHR11937:SF575` at `AN1534` | `845fd843e59bf3968907174304f9fd5cbe7c252a620582e66c0b927e1bd7e8ea` |
| `calm1` | `PTHR23048:SF66` at `AN404` | `0ee8eca9027dc93aaf4ce1de2df212584f2fffa208e49626b382d6ea2ee6fccf` |
| `tp53` | `PTHR11447:SF6` at `AN14` | `ff8c04e6b91df0937293e4b289755822264800ad0da64bf31e93348d1e3d1929` |
| `brca1` | `PTHR13763:SF11` at `AN23` | `c2947b17748f344d7a214f671bec0fe9381b19070aa8efde53b3cc9af1da85eb` |
| `egfr` | `PTHR24416:SF91` at `AN1029` | `7376bf875f66e75cff83904fa5e9660dc11476b5fc32a1a9d43273137b95b6a2` |
| `ins` | `PTHR11454:SF34` at `AN13` | `331d820cce4a569b6b104df76e9a91647abc9efcaa4a8a45ea40bc319792f55e` |
| `gapdh` | `PTHR10836:SF111` at `AN74` | `4c50e7221c9c320872013d9509bfc696891e1ace522b00c385f077bfee498464` |
| `rho` | `PTHR24240:SF15` at `AN76` | `d896fd4eaca28fed823166244a5366d906c74ae0ddf003fd2cb6919963d42e1d` |
| `ubb` | `PTHR10666:SF437` at `AN488` | `cd24931646a8000a769a46a2412fb144d189584e32308abbd20fbbe4702a0fb9` |
| `kras` | `PTHR24070:SF388` at `AN1427` | `1d253303f68c232398fe48958744e1aec6b80221a228df4cfa1c1a43b0822f8c` |
| `lyz` | `PTHR11407:SF28` at `AN223` | `91546ee73b5fea1a991f3fca8653eba1a6ee051e43c753d7a84219a853ab6da0` |
| `groel` | `PTHR45633:SF55` at `AN793` | `6160ed62f37dab72c93c93806f09c33237afa02169a92e60780a2dde1ddffa84` |
| `reca` | `PTHR45900:SF1` at `AN273` | `56bcde90c6f1d4e139a5537a2c269be74f4ab75b6351d61c4431ef303a411f9c` |
| `sars2-spike` | no hit | `e51dec7a593a60b31c0fea9c2f82bf97e3739e1e4c67b6f909839c251a62986e` |
| `cdc28` | `PTHR24056:SF585` at `AN740` | `38c8db5bb1824bd7ac98b81f3dcf4d6d7bbd8bb1888e096bc2d03f1b9e5d7196` |
| `rbcl` | `PTHR42704:SF17` at `AN29` | `356b4308bb450ebf942f24d4d6748c3c399fcfb3d70ec5e2e26fdab6e875042e` |
| `notch` | `PTHR45836:SF23` at `AN236` | `2c34082f5a1fabc822d77a39fa3077f79eb58a36a23f5fa351fd1d8ea44042c2` |
| `bacteriorhodopsin` | `PTHR28286:SF3` at `AN54` | `dd61db5e50106a8d044279283b78d25e28b8aff01cc5d4c8c464fb82eb233168` |
| `flc` | `PTHR48019:SF256` at `AN607` | `f29c5abbf883b95c2609a907a3b354c59a09941fe249159e21288ea3a690929a` |
| `laci` | `PTHR30146:SF138` at `AN192` | `044a6a7637e5cafd17854963117a539af5105b0f241f062b1d102fce675cbdcd` |
| `slc15a5` | `PTHR11654:SF91` at `AN97` | `43f0583ec9edecb854024e23ea6fe380b2eddf215103954ad573b21a92042d47` |
| `ap3b1` | `PTHR11134:SF10` at `AN473` | `1caa9ee7709c51f37f7e6bf61208289ff1903fa52910401cd4f018cb99bd97a7` |
| `cox6b1` | `PTHR11387:SF16` at `AN44` | `d53afa4c80207a9638a29bbeffe1a47df1615ea04eb057f3de100e6f09b6afea` |
| `mocs2` | `PTHR23404:SF2` at `AN80` | `90c6b4bcbe92691716f82938e1cae79edd6db8216cd312295e77a184903a44fa` |
