# brandname-generator

Configurable Python brand-name generator (**low-coupling library + thin CLI**).

Every candidate passes through one 3-stage pipeline (default pull weights `60 / 20 / 20`):
- **`markov` (`60%`)** — language n-gram transition pull (`Rickmsd/namemaker`-inspired).
- **`phonotactic` (`20%`)** — legal syllable rhythm constraint (`greghaskins/gibberish`-inspired).
- **`root_suffix` (`20%`)** — clean ending closure (`-a`, `-o`, `-ix`, `-is`, `-en`, `-on`, etc.).

Every candidate passes the same hard filter, cliché blocklist, CSV collision check, and `0–100` multi-axis scorer.

## Installation

```bash
pip install .
# Optional Chinese (Hanzi -> Latin pinyin) support:
pip install ".[zh]"
```

## Lexical Source

Output is always lowercase ASCII Latin letters (`a–z`):
- Latin-script languages (`en`, `fr`, `de`, `es`, etc.): `wordfreq` + Unicode `NFKD` folding (`é` → `e`, `ß` → `ss`).
- Hindi (`hi`): built-in Devanagari-to-Latin phonetic transliteration.
- Chinese (`zh`): pinyin via optional `pypinyin` extra (uses `wordfreq` rank ordering without requiring `jieba`).
- Offline fallback (`en`): `/usr/share/dict/words`.
- Custom override: `--corpus path/to/words.txt`.

## Library Usage (`brandname_gen`)

```python
from brandname_gen import BrandNameGenerator, GeneratorConfig

config = GeneratorConfig(
    lang="en",
    mood="neutral",         # "clinical" | "calm" | "warm" | "neutral"
    count=20,
    min_len=4,
    max_len=9,
    markov_order=2,
    temperature=0.69,
    markov_weight=0.60,
    phonotactic_weight=0.20,
    root_suffix_weight=0.20,
    seed=None,              # OS-random by default; pass an int to pin
    strict_novelty=True,
    exclude_csvs=["brands.csv"],
)

gen = BrandNameGenerator(config)
for c in gen.generate():
    print(c.name, c.score.total, c.source_step, c.syllables, c.sound_profile)
```

## CLI Usage (`brandname_gen_cli`)

```bash
# Default weighted pipeline (OS-random each run, temperature 0.69)
python3 -m brandname_gen_cli --lang en --mood clinical --count 20

# French, German, Hindi, or Chinese inspiration (always Latin output)
python3 -m brandname_gen_cli --lang fr --mood calm --count 10
python3 -m brandname_gen_cli --lang de --mood clinical --count 10
python3 -m brandname_gen_cli --lang hi --mood warm --count 10
python3 -m brandname_gen_cli --lang zh --mood calm --count 10 --root-suffix-weight 0

# Exclude existing brands from CSV globs and emit JSON
python3 -m brandname_gen_cli --exclude-csv "data/*.csv" --count 20 --json

# Score and collision-check a candidate name
python3 -m brandname_gen_cli --check-name "ExampleName" --exclude-csv "data/*.csv"
```

## Tests

```bash
python3 -m unittest discover -s tests -v
```
