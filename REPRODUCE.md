# Reproduce the analysis

Run commands from this checkout’s root. The code is based on the production snapshot used for the Vietnamese labeling correction. This export makes the path to the reading-text supplement explicit and uses portable defaults for the Thai tools. The registered production run and its proof are documented in the [timestamped preregistration record](https://github.com/BrettRey/info-rate-context-prereg).

## 1. Prepare the environment

The production environment used Python 3.12, KenLM, espeak-ng, and a separate Attacut environment. The [main Python pins](scripts/cloud/requirements-main.txt) and [Attacut pins](scripts/cloud/requirements-attacut.txt) record package versions. Some packages require platform-specific builds. The analysis reads the following absolute paths from the environment.

| Variable | What it points to |
| --- | --- |
| `INFO_RATE_KENLM` | Directory containing `lmplz` and `build_binary` |
| `INFO_RATE_ESPEAK` | espeak-ng executable |
| `INFO_RATE_ATTACUT_VENV` | Attacut virtual environment |
| `INFO_RATE_THAI_MODEL` | Local Thai G2P model archive |

Some standalone estimator checks also look for KenLM in `~/src/kenlm/build/bin`. See [the corpus and tool configuration](config/languages.yaml) for the source versions and language-specific processing. The full run used a compute cluster and large local scratch space.

## 2. Rebuild and verify the inputs

Fetch the 2019 reading-rate data. Obtain Supplementary Text S3 from the [original article](https://doi.org/10.1126/sciadv.aaw2594). Supply a UTF-8 extraction that retains the `Passage` headings and language codes. The script checks that it recovered all 255 language–text pairs.

```bash
bash src/fetch_ref.sh
.venv/bin/python src/extract_texts.py /path/to/supplement-text.md
```

The published corpus design uses OpenSubtitles v2024 for 16 languages and Cantonese Wikipedia for Cantonese. The comparison run uses Wikipedia for all 17 languages. The Wikipedia fetcher also writes the second Thai prose variant. The sources are pinned in [the corpus configuration](config/languages.yaml).

```bash
.venv/bin/python src/stage2_opensubtitles.py CAT CMN DEU ENG EUS FIN FRA HUN ITA JPN KOR SPA SRP THA TUR VIE
.venv/bin/python src/stage2_wikipedia.py CAT CMN DEU ENG EUS FIN FRA HUN ITA JPN KOR SPA SRP THA TUR VIE YUE
.venv/bin/python src/stage2_check.py
.venv/bin/python scripts/verify-rebuilt-corpora.py
```

[The archived selection records](reference/stage2-manifest/) contain source IDs, input hashes or archive identifiers, and cleaning counts. The fetchers write new selection records under `results/stage2/manifest/`. The verifier checks the decompressed bytes against [the cleaned corpus hashes](reference/cleaned-content-sha256.json). It writes a new counts manifest with the rebuilt archives’ compressed hashes. This allows for gzip timestamps that differ across rebuilds. If verification fails, check source versions, archive identifiers and selection records before proceeding.

## 3. Rebuild the lexical resources

Use the Wiktextract snapshot identified in [the lexicon provenance](resources/lexicons-provenance.json) and [the onset lexicon provenance](resources/onset-lexicons-provenance.json). Put the matching raw extract at `data/raw/wiktionary/raw-wiktextract-data.jsonl.gz` and keep the archival provenance to compare the rebuilt resources against. The onset lists for Japanese and Thai also require their language extracts.

```bash
.venv/bin/python src/stage3_wiktionary_filter.py
.venv/bin/python src/stage3_wiktionary_filter.py Japanese Thai
.venv/bin/python src/stage3/build_lexicons.py
.venv/bin/python src/stage3/build_onset_lexicons.py
```

Obtain the Lexique 4.1 table identified in [the French lexicon provenance](resources/fra-lexique-provenance.json), verify its source hash, and place it at `resources/lexique/Lexique4.1.tsv`.

```bash
.venv/bin/python src/stage3/build_french_lexicon.py
```

## 4. Count syllables, freeze the inputs, then fit and report

Counts use the verified corpus manifest. The scoring phase takes the counts record, reading TSV and a timestamped freeze with its proof and recorded block headers. Match the filenames below to your run.

```bash
.venv/bin/python -I -B - <<'PY'
from runpy import run_path

counts = run_path("src/stage7/counts_phase.py")
record = "data/interim/counts/run-record.json"
counts["run"]("data/interim/rebuilt-corpora.json", "data/interim/counts", simulated=False)

entropy = run_path("src/stage7/entropy_phases.py")
entropy["build_freeze_archive"](record, "data/interim/freeze.tar.gz")
PY
```

Timestamp that archive separately with OpenTimestamps. Once the proof is anchored, supply the matching block headers and run the scoring and reporting entry point.

```bash
.venv/bin/python -I -B - <<'PY'
from runpy import run_path

entropy = run_path("src/stage7/entropy_phases.py")
entropy["run"](
    "data/interim/counts/run-record.json",
    "entropy-fir",
    readings="data/ref/InfoRateData.csv",
    texts="data/ref/texts.tsv",
    digit_readings="resources/digit-readings/readings.tsv",
    freeze_archive="data/interim/freeze.tar.gz",
    freeze_proof="data/interim/freeze.tar.gz.ots",
    block_headers="data/interim/block-headers.json",
)
PY
```

The freeze binds the code, resources, environment and counts. For a new run from this export, build and timestamp a new freeze. The [preregistration record](https://github.com/BrettRey/info-rate-context-prereg) describes the original run’s freeze and proof.

## Data and tool attribution

- [Coupé et al.’s repository](https://github.com/keruiduo/SupplMatInfoRate) licenses the reading-rate tables under CC BY 4.0 and its analysis code under BSD-3-Clause. The supplement provides the reading passages under the article’s terms.
- [OPUS OpenSubtitles v2024](https://opus.nlpl.eu/OpenSubtitles-v2024.php) is the source of the subtitle sample. Cite Lison and Tiedemann (2016) and credit [OpenSubtitles](https://www.opensubtitles.org/). This repository provides source selection records and fetchers.
- [Wikimedia’s Wikipedia dataset](https://huggingface.co/datasets/wikimedia/wikipedia) supplies the article snapshot. Its dataset card describes CC BY-SA and GFDL terms.
- The lexicon provenance files identify Lexique 4.1 and the Wiktionary/Wiktextract inputs, their licences, and the builders that produce the resources locally.
