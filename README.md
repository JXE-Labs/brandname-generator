# brandname-generator

Configurable Python brand-name generator (**low-coupling library + thin CLI**, managed with **`uv`** on Python `3.14` — no global `PATH` install).

Every candidate passes through **one 3-stage pipeline** (default pull weights `60 / 20 / 20`):
- **`markov` (`60%`)** — language n-gram transition pull (`Rickmsd/namemaker`-inspired).
- **`phonotactic` (`20%`)** — legal syllable rhythm constraint (`greghaskins/gibberish`-inspired).
- **`root_suffix` (`20%`)** — clean ending closure (`-a`, `-o`, `-ix`, `-is`, `-en`, `-on`, etc.).

Every candidate then passes the same hard filter, cliché blocklist, CSV collision check, and `0–100` multi-axis scorer.

## Setup (`uv`, isolated `.venv`)

```bash
uv sync --extra all     # installs wordfreq, pronouncing, pypinyin (zh), pykakasi (ja)
```

Run directly from scripts or workflows without installing globally:

```bash
uv run python -m brandname_gen_cli --lang en --mood "cool,restrained,authoritative" --count 10
```

## Lexical Source (Always Latin Output)

Output is always lowercase ASCII Latin letters (`a–z`):
- Latin-script languages (`en`, `fr`, `de`, `es`, etc.): `wordfreq` + Unicode `NFKD` folding (`é` → `e`, `ß` → `ss`).
- Hindi (`hi`): built-in Devanagari-to-Latin phonetic transliteration.
- Tamil (`ta`): built-in Tamil-to-Latin phonetic transliteration.
- Chinese (`zh`): pinyin via `pypinyin` (uses `wordfreq` rank ordering; no `jieba` needed).
- Japanese (`ja` / `jp`): Kanji + Kana + Katakana to Hepburn Romaji via `pykakasi` (zero `mecab` needed).
- Multi-language mixing: comma-separated codes (e.g., `--lang en,jp,de`) blend equal word budgets per language.
- Offline fallback (`en`): `/usr/share/dict/words`.
- Custom override: `--corpus path/to/words.txt`.

## Standardized Mood System (PAD)

Instead of inventing arbitrary mood labels, `--mood` maps every name into the **PAD emotional-state model** (*Mehrabian & Russell, 1994*): three continuous axes from **`-1.0` to `+1.0`**:

| Axis | Meaning | `-1.0` end | `+1.0` end |
| --- | --- | --- | --- |
| **P — Pleasure** | How pleasant/warm vs tense/stark the feel is | tense, stark | inviting, joyful |
| **A — Arousal** | Energy / activation level | calm, still, quiet | energetic, active, surprising |
| **D — Dominance** | Authority / control vs gentleness | gentle, submissive, light | authoritative, grounded, hard |

**Why PAD helps:**
1. **Any brand extract maps cleanly:** A 1-page brand brief rarely has "1 mood." With PAD, you can combine **3, 7, or 10** standardized terms — they average mathematically into **one** exact target coordinate instead of guessing.
2. **Matches color emotion tools:** Uses the exact same PAD + Ou et al. (2004) space used in color-combination systems, keeping naming and visual palette aligned.
3. **Drives sound symbolism (bouba / kiki):** Higher Arousal + Dominance pulls **sharp** sounds (`k, t, p, c, x, s, z, i, e`); lower Arousal + higher Pleasure pulls **soft** sounds (`m, n, l, r, v, w, o, u, a`).

### Canonical Vocabulary (`27` standardized terms)

Inspect all exact coordinates with `uv run python -m brandname_gen_cli --list-moods` (`--json` supported):

- **Plutchik (1980) — 8 primary emotions:** `joy`, `trust`, `fear`, `surprise`, `sadness`, `disgust`, `anger`, `anticipation`
- **Ou et al. (2004) / Sanzo Wada — 10 moods:** `airy`, `cool`, `grounded`, `hard`, `heavy`, `high-contrast`, `neutral`, `soft`, `tonal`, `warm`
- **Ou et al. (2004) / Sanzo Wada — 9 emotions:** `active`, `authoritative`, `balanced`, `calm`, `energetic`, `gentle`, `inviting`, `passive`, `restrained`

Pass **multiple moods** (comma- or `+`-separated) **or** a raw PAD vector (`--mood "pad=0.29,-0.22,0.35"`). Repeat a mood to weight it (e.g., `"calm,calm,authoritative"` = 2:1 toward calm).

## Library Usage (`brandname_gen`)

```python
from brandname_gen import BrandNameGenerator, GeneratorConfig

config = GeneratorConfig(
    lang="en,jp,de",
    mood="trust,calm,restrained,authoritative,cool",
    count=20,
    min_len=4,
    max_len=11,
    markov_order=2,         # 2–5 (4–5 best with longer max_len)
    temperature=0.69,
    markov_weight=0.60,
    phonotactic_weight=0.20,
    root_suffix_weight=0.20,
    seed=None,              # OS-random every run; pass an int to pin
    strict_novelty=True,
    exclude_csvs=["brands.csv"],
)

gen = BrandNameGenerator(config)
for c in gen.generate():
    print(c.name, c.score.total, c.source_step, c.syllables, c.sound_profile)
```

## CLI Examples (`brandname_gen_cli`)

```bash
# View standardized mood table (PAD + sharpness)
uv run python -m brandname_gen_cli --list-moods

# Multi-language + multi-mood (always Latin, OS-random, temp 0.69)
uv run python -m brandname_gen_cli --lang en,jp,de --mood "trust,calm,restrained,authoritative,cool" --count 10

# Raw PAD vector extracted from a brand brief
uv run python -m brandname_gen_cli --lang fr --mood "pad=0.35,-0.20,0.45" --count 10

# Exclude existing brands from CSV globs and emit JSON
uv run python -m brandname_gen_cli --exclude-csv "data/*.csv" --count 20 --json

# Score and collision-check a candidate name
uv run python -m brandname_gen_cli --check-name "ExampleName" --exclude-csv "data/*.csv"
```

## Tests

```bash
uv run python -m unittest discover -s tests -v
```
