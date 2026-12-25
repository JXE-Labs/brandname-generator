# AGENTS.md — `brandname-generator`

Concise operating guide for humans and coding agents using or modifying `JXE-Labs/brandname-generator`.

## 1. Purpose & Architecture

Configurable, low-coupling Python brand-name generator that outputs **always-Latin (`a–z`)** coined candidates with explainable scoring and collision checks.

- **Pure library (`brandname_gen/`):** zero `argparse`, zero `stdout` prints, zero CLI imports.
  - `models.py` — dataclasses (`GeneratorConfig`, `ScoreBreakdown`, `Candidate`, `CheckResult`).
  - `corpus.py` — dictionary loading (`wordfreq` + `NFKD` ASCII fold + built-in Hindi Devanagari & Tamil maps + `pypinyin` for `zh` + `pykakasi` for `ja`/`jp` + `/usr/share/dict/words` offline fallback for `en`), multi-language balanced merging, `load_novelty_words()` (English top 50k).
  - `mood_taxonomy.py` — canonical 27-term **PAD** (*Pleasure, Arousal, Dominance* ∈ `[-1.0, +1.0]`) vocabulary (Plutchik 1980 + Ou et al. 2004 / Sanzo Wada). Zero invented aliases.
  - `phonetics.py` — syllables (uses `pronouncing`/CMUdict when installed), CV pattern, Soundex, Levenshtein, internal bouba/kiki sharpness, legal onset/coda extraction.
  - `pipeline.py` — **single sequential 3-stage pipeline run on EVERY candidate** (never coin-flip between generators).
  - `filters.py` — length, vowel, cluster, cliché/slop stem blocklist (`data/blocklists.json`), unsafe substring blocklist, novelty check, `discovery.csv` exact/substring/fuzzy/Soundex collision guard.
  - `scorer.py` — `0–100` scorer (`pronounceability` 30, `rhythm` 20, `novelty` 20, `visual_balance` 15, `sound_mood` 15).
  - `generator.py` — `BrandNameGenerator` facade (`generate()`, `check_name()`), unseeded band shuffle for OS-random variety, top-K diversity filter (`levenshtein <= 2` or shared 3-char prefix), `nearest_root` lookup.
- **Thin CLI (`brandname_gen_cli/`):** `cli.py` + `__main__.py`. Depends only on `brandname_gen`. Catches `(ValueError, RuntimeError, OSError)` and prints a 1-line `error: ...` to `stderr` with exit code `2` (never raw tracebacks).

## 2. Environment Setup (`uv`, no global `PATH`)

Python version is pinned in `.python-version` (`3.14`). Do **not** install onto global `PATH` or add `[project.scripts]` back.

```bash
uv sync --extra all   # installs wordfreq, pronouncing, pypinyin (zh), pykakasi (ja)
```

Run from anywhere via `--directory`:

```bash
uv run --directory <path/to/brandname-generator> python -m brandname_gen_cli ...
```

## 3. Unified 3-Stage Pipeline (Defaults)

Every generated word passes all three stages with normalized pull weights (`m + p + r = 1.0`):

1. **Phonotactic skeleton (`phonotactic_weight=0.20`)** — constrains legal `C/V` syllable rhythm and clean onset/coda letters.
2. **Markov fill (`markov_weight=0.60`)** — fills each slot using `wordfreq` `order=2` (or `3`) n-gram probabilities steered directly by target PAD `sharpness` and `temperature=0.69`.
3. **Root-suffix closure (`root_suffix_weight=0.20`)** — pulls word tails toward clean endings (`data/blocklists.json`) while preserving recognizable stems.

Default run behavior: **`seed=None`** (`secrets.SystemRandom()` — true OS entropy every run + band shuffle over top high-scoring pool), **`min_len=4`**, **`max_len=11`**.

## 4. CLI Reference

```bash
uv run python -m brandname_gen_cli [OPTIONS]
```

| Flag | Default | Purpose |
| --- | --- | --- |
| `--lang` | `en` | Single or comma-mixed codes (`en`, `fr`, `de`, `hi`, `ta`, `zh`, `ja`/`jp`, or `en,jp,de`). Always outputs Latin `a–z`. |
| `--mood` | `neutral` | One or more comma/`+`-separated canonical terms (repeat to weight, e.g. `calm,calm,authoritative`) **or** raw `pad=P,A,D`. |
| `--list-moods` | off | Print all 27 canonical mood/emotion names with `P, A, D, SHARP` values and exit `0` (supports `--json`). |
| `--count` | `20` | Number of candidates to return. |
| `--min-len` / `--max-len` | `4` / `11` | Hard character-length bounds. |
| `--order` | `2` | Markov n-gram order (`2–5`; `4–5` best with longer `--max-len` to avoid over-memorizing short words). |
| `--temperature` | `0.69` | Sampling spread (`0.3–2.5`). Higher = wilder, lower = tighter to corpus. |
| `--markov-weight` | `0.60` | Stage 2 n-gram cadence pull. |
| `--phonotactic-weight` | `0.20` | Stage 1 syllable rhythm pull. |
| `--root-suffix-weight` | `0.20` | Stage 3 clean-ending closure pull. |
| `--seed` | `None` | Optional integer seed for reproducible output. Omit for OS-random variety. |
| `--corpus` | `None` | Optional custom plain-text wordlist path (overrides `wordfreq` / system dict). |
| `--exclude-csv` | `[]` | Repeatable `discovery.csv` path or glob (`brand` column checked for exact/substring/fuzzy/Soundex collisions). |
| `--allow-corpus-words` | off | Allow dictionary words verbatim (disables `strict_novelty`). |
| `--check-name` | `None` | Score & collision-check a human candidate instead of generating (`PASS` or `REJECT (reasons)`). |
| `--json` / `--csv` | table | Machine-readable output format (mutually exclusive). |

**Exit codes:** `0` success · `2` invalid mood/args/corpus/IO error (`error: ...` on `stderr`).

### Common Recipes

```bash
# Inspect exact canonical mood vocabulary
uv run python -m brandname_gen_cli --list-moods

# Multi-language + multi-mood shortlist excluding competitor CSVs
uv run python -m brandname_gen_cli \
  --lang de,en,jp,hi,fr,zh \
  --mood "calm,trust,warm,soft" \
  --min-len 5 --max-len 8 \
  --exclude-csv "path/to/*/discovery.csv" \
  --count 10

# Pure pinyin stems without Latin suffix endings
uv run python -m brandname_gen_cli --lang zh --mood "cool,restrained" --root-suffix-weight 0 --count 10

# Validate a human shortlist name
uv run python -m brandname_gen_cli --check-name "ExampleName" --exclude-csv "path/to/*/discovery.csv" --json
```

## 5. Standardized Mood Vocabulary (27 Terms, No Aliases)

- **Plutchik (1980) — 8 primary emotions:** `joy`, `trust`, `fear`, `surprise`, `sadness`, `disgust`, `anger`, `anticipation`.
- **Ou et al. (2004) / Sanzo Wada — 10 moods:** `airy`, `cool`, `grounded`, `hard`, `heavy`, `high-contrast`, `neutral`, `soft`, `tonal`, `warm`.
- **Ou et al. (2004) / Sanzo Wada — 9 emotions:** `active`, `authoritative`, `balanced`, `calm`, `energetic`, `gentle`, `inviting`, `passive`, `restrained`.
- **Never add ad-hoc aliases** (e.g. `clinical`, `editorial`, `bold`). Compose canonical terms or pass `pad=P,A,D`.

## 6. Library API

```python
from brandname_gen import BrandNameGenerator, GeneratorConfig

cfg = GeneratorConfig(
    lang="en,jp,de",
    mood="trust,calm,restrained,authoritative",
    count=10,
    min_len=4,
    max_len=11,
    markov_order=2,
    temperature=0.69,
    markov_weight=0.60,
    phonotactic_weight=0.20,
    root_suffix_weight=0.20,
    seed=None,
    exclude_csvs=["brands.csv"],
)
gen = BrandNameGenerator(cfg)
for c in gen.generate():
    print(c.name, c.score.total, c.syllables, c.nearest_root)

check = gen.check_name("ExampleName")
```

## 7. Known Limits & Rules for Agents

- **`NEAREST ROOT` ≠ etymology/meaning:** it reports the closest phonetic/stem neighbor in the loaded corpus + language tag. Always run live trademark (e.g. Class 3) and domain checks before locking any name.
- **English-only broad novelty guard:** `load_novelty_words()` guards against English top 50k words; non-English real-word collisions outside the sampled slice are still possible.
- **License boundary:** do not add `NRCLex` / NRC Emotion Lexicon (non-commercial research-only license).
- **Keep coupling low:** never import `argparse`, `brandname_gen_cli`, or write to `stdout` inside `brandname_gen/`.
- **Tests:** run `uv run python -m unittest discover -s tests -v` before every commit.
- **Repo hygiene:** never commit `.venv/`, `__pycache__/`, `build/`, `*.egg-info/`, or private/internal repo paths inside docs or examples.
