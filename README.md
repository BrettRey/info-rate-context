# Context-window sensitivity of cross-linguistic information rate

Reproduction code for Brett Reynolds’s extension of Coupé, Oh, Dediu and Pellegrino (2019). The analysis varies how much context a syllable model can use and compares cross-language variation in estimated bits per second with variation in syllables per second.

- [Rebuild the corpora and run the pipeline](REPRODUCE.md)
- [OSF registration](https://osf.io/m4cjp/)
- [Timestamped preregistration record](https://github.com/BrettRey/info-rate-context-prereg)
- [Original study](https://doi.org/10.1126/sciadv.aaw2594)

This initial code release contains the corpus selection records, fetchers, syllabification, scoring and reporting code for the context-window analysis. It includes a quick check using the 2019 authors’ released table. The corrected results and figures will follow after verification.

## Quick check

From the repository root, with Python 3.12 or later:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install pandas scipy
bash src/fetch_ref.sh
.venv/bin/python src/stage1_reference.py
```

The script reproduces the published mean of 39.15 bits per second across the released reading rows. The full pipeline uses additional tools and pinned corpus inputs listed in [the reproduction guide](REPRODUCE.md).

## Licences

Project software is [MIT-licensed](LICENSE). Project-created rebuild manifests and checksums are released under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). Source datasets and tools retain their own terms. See [data and tool attribution](REPRODUCE.md#data-and-tool-attribution).
