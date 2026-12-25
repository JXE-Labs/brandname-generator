# brandname-generator

Unified, deterministic Python brand-name generator (**low-coupling library + thin CLI**).

Combines:
- **Character n-gram Markov generation** (transition modeling inspired by `Rickmsd/namemaker`).
- **Phonotactic syllable assembly** (legal onset/nucleus/coda patterns inspired by `greghaskins/gibberish`).
- **Clean root + suffix blending**.
- **Hard filtering, anti-slop blocklist, CSV competitor collision guard, and multi-axis scoring** (`0–100`).

## Lexical Source (Zero Hand-Curated Wordlists)

`brandname_gen.corpus` automatically uses the strongest available source:
1. **`pronouncing` (CMUdict) + `wordfreq`** — when installed (`pip install ".[nlp]"`): real ARPAbet phonemes, syllable counts, legal clusters, and Zipf-frequency weighting.
2. **`/usr/share/dict/words`** — automatic zero-dependency fallback on macOS/Linux.
3. **`--corpus path/to/words.txt`** — optional override for vertical or non-English word sets.

## Library Usage (`brandname_gen`)

Pure library — zero `argparse`, zero stdout prints.

```python
from brandname_gen import BrandNameGenerator, GeneratorConfig

config = GeneratorConfig(
    mood="clinical",        # "clinical" | "calm" | "warm" | "neutral"
    count=20,
    min_len=4,
    max_len=9,
    markov_order=2,
    temperature=1.0,
    seed=42,
    strict_novelty=True,
    exclude_csvs=["path/to/discovery.csv"],
)

gen = BrandNameGenerator(config)
for c in gen.generate():
    print(c.name, c.score.total, c.source_step, c.syllables, c.sound_profile)
```

## CLI Usage (`brandname_gen_cli`)

```bash
# Default unified hybrid pipeline (reproducible seed)
python3 -m brandname_gen_cli --mood clinical --count 20 --seed 42

# Exclude competitors from discovery CSV globs and emit JSON
python3 -m brandname_gen_cli \
  --mood calm \
  --exclude-csv "essentials/research/references/BPC/Archetype 1/02-waves/*/discovery.csv" \
  --count 20 \
  --json

# Score & collision-check a human shortlist candidate
python3 -m brandname_gen_cli --check-name "CoreDose" --exclude-csv "path/to/*/discovery.csv"
```

## Tests

```bash
python3 -m unittest discover -s tests -v
```
