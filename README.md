# Al-Qur'an Indonesian & Arabic Braille (.brf) Generator

CLI tool that fetches verified Al-Qur'an text (Arabic with full harakat + Kemenag RI Indonesian translation) and converts it into 7-bit ASCII Braille (`.brf`) formatted for the **Orbit Reader 20** (20 Braille cells per line, CRLF line endings).

## Project Layout

```text
quran-brf/
├── data/raw/              # Cached surah JSON (surah_001.json .. surah_114.json)
├── output/
│   ├── per_surah/         # Generated surah files (001_al_fatihah.brf .. 114_an_nas.brf)
│   ├── per_juz/           # Generated juz files (juz_01.brf .. juz_30.brf)
│   └── sample/            # Sample output
├── src/
│   ├── fetcher.py         # equran.id + alquran.cloud fetcher & JSON cache
│   ├── converter.py       # Dual-backend Liblouis wrapper + Arabic Uthmani normalizer
│   ├── formatter.py       # Orbit Reader 20 line wrapping & BRF ASCII validator
│   ├── juz.py             # Madinah/Kemenag 30-Juz boundaries & slice extractor
│   └── main.py            # CLI entrypoint
├── tables/
│   ├── id-id-g1.ctb       # Indonesian Grade 1 Liblouis table (from braillify-core)
│   └── quran-id-lpmq.utb  # LPMQ Mushaf Standar Braille Indonesia table (extends ar-ar-g1.utb)
├── tests/
│   └── test_converter.py  # Pytest unit & integration tests
└── requirements.txt
```

## Setup

### 1. Python Dependencies

```bash
python -m pip install -r requirements.txt
```

### 2. Liblouis Installation

`src/converter.py` uses a dual-backend strategy:

1. **Primary:** Python `louis` binding (`import louis`).
2. **Fallback:** `lou_translate` CLI binary (auto-discovered via `LIBLOUIS_BIN`, `PATH`, or project-local `tools/liblouis/bin/lou_translate(.exe)`).

#### Windows

1. Download the official Liblouis Win64 release from <https://github.com/liblouis/liblouis/releases> (e.g., `liblouis-3.40.0-win64.zip`).
2. Extract it to `tools/liblouis/` inside the repository so `tools/liblouis/bin/lou_translate.exe` and `tools/liblouis/share/liblouis/tables/` exist (or add `bin/` to `PATH` / set `LIBLOUIS_BIN`).
3. Verify:

```powershell
tools\liblouis\bin\lou_translate.exe --version
```

#### Linux / NVIDIA Jetson (Ubuntu / Debian)

Install both the CLI binary and Python bindings via `apt`:

```bash
sudo apt-get update
sudo apt-get install -y liblouis-bin liblouis-data python3-louis
```

Verify:

```bash
python3 -c "import louis; print(louis.version())"
which lou_translate
```

## Usage

Generate a single surah (Al-Fatihah, bilingual, 20 cells/line):

```bash
python -m src.main --surah 1 --mode bilingual --width 20 --out output/sample/001_al_fatihah.brf
```

Run completely offline with the built-in Al-Fatihah sample:

```bash
python -m src.main --surah 1 --offline-sample --out output/sample/001_al_fatihah.brf
```

Generate Juz Amma (Surah 78–114):

```bash
python -m src.main --range 78-114 --mode bilingual --out-dir output/per_surah/
```

Generate all 114 surahs:

```bash
python -m src.main --all --mode bilingual --out-dir output/per_surah/
```

Generate a single juz (e.g., Juz 30 / Juz Amma) or all 30 juz:

```bash
python -m src.main --juz 30 --mode bilingual --out output/per_juz/juz_30.brf
python -m src.main --all-juz --mode bilingual --out-dir output/per_juz/
```

Arabic-only or Indonesian-only modes:

```bash
python -m src.main --surah 1 --mode ar --out output/sample/001_al_fatihah_ar.brf
python -m src.main --surah 1 --mode id --out output/sample/001_al_fatihah_id.brf
```

### Waqf & Sajdah Marks (`--waqf-mode {lpmq,inline,strip}`) & `--lpmq-contractive-mad`

By default (`--waqf-mode lpmq`), Quranic waqf and sajdah marks are translated via `tables/quran-id-lpmq.utb` into dedicated LPMQ single-cell Hijaiyah-based Braille symbols (spaced around adjacent words so Orbit Reader 20 readers get clean, compact pause/sajdah cues). You can also pass `--waqf-mode inline` for expanded Arabic parenthetical markers or `--waqf-mode strip` to omit them:

```bash
python -m src.main --surah 107 --mode bilingual --width 20 --waqf-mode lpmq --out output/sample/107_al_ma_un.brf
python -m src.main --surah 107 --mode bilingual --width 20 --waqf-mode inline --out output/sample/107_al_ma_un_inline.brf
python -m src.main --surah 107 --mode bilingual --width 20 --waqf-mode strip --out output/sample/107_al_ma_un_strip.brf
```

Optional `--lpmq-contractive-mad` (default `False`) applies the LPMQ contractive mad rule before Liblouis translation, omitting short vowels (`fathah`/`kasrah`/`dammah`) before matching mad letters (`ا`/`ى`, `يْ`, `وْ`).

| Unicode | Mark | LPMQ BRF | Inline Expansion |
| :--- | :--- | :--- | :--- |
| `U+06D6` | Waqf Shala (`ۖ`) | `&` (dots 12346) | `(صلى)` |
| `U+06D7` | Waqf Qala (`ۗ`) | `)` (dots 23456) | `(قلى)` |
| `U+06D8` | Waqf Lazim (`ۘ`) | `M` (dots 134) | `(م)` |
| `U+06D9` | Waqf La (`ۙ`) | `V` (dots 1236) | `(لا)` |
| `U+06DA` | Waqf Jaiz (`ۚ`) | `J` (dots 245) | `(ج)` |
| `U+06DB` | Waqf Mu'anaqah (`ۛ`) | `33` (dots 25-25) | `(معانقة)` |
| `U+06E9` | Sajdah (`۩`) | `_S` (dots 456-234) | `(سجدة)` |

Note: LPMQ single-cell waqf/sajdah marks and Uthmani Alef variants (`U+0670`, `U+0671`) are implemented in `tables/quran-id-lpmq.utb`. Dedicated dot patterns for *harakat isybaiyyah* (standing fathah/kasrah/dammah) and *madd wajib/lazim* indicators are pending physical LPMQ Mushaf verification.

## Running Tests

```bash
pytest -v tests/test_converter.py
```

## Arabic Braille Reference (Huruf Hijaiyah & Harakat)

Every `.brf` file encodes 6-dot Braille cells as 7-bit ASCII (`en-us-brf.dis` + `quran-id-lpmq.utb`, which extends `ar-ar-g1.utb`) for Orbit Reader 20. The tables below are generated directly from `BrailleConverter.translate_arabic()`.

### 1. Huruf Hijaiyah (28 Letters + Variants)

| Arab | Nama | BRF ASCII | Arab | Nama | BRF ASCII |
| :--- | :--- | :--- | :--- | :--- | :--- |
| ا | Alif | `A` | ض | Dhad | `$` |
| ب | Ba | `B` | ط | Tha | `)` |
| ت | Ta | `T` | ظ | Zha | `=` |
| ث | Tsa | `?` | ع | Ain | `(` |
| ج | Jim | `J` | غ | Ghain | `<` |
| ح | Ha (ح) | `:` | ف | Fa | `F` |
| خ | Kha | `X` | ق | Qaf | `Q` |
| د | Dal | `D` | ك | Kaf | `K` |
| ذ | Dzal | `!` | ل | Lam | `L` |
| ر | Ra | `R` | م | Mim | `M` |
| ز | Zai | `Z` | ن | Nun | `N` |
| س | Sin | `S` | ه | Ha (ه) | `H` |
| ش | Syin | `%` | و | Waw | `W` |
| ص | Shad | `&` | ي | Ya | `I` |

Additional Arabic letters and Hamzah forms:

| Arab | Nama | BRF ASCII |
| :--- | :--- | :--- |
| ة | Ta Marbutah | `*` |
| ى | Alif Maqsurah | `O` |
| ء | Hamzah | `'` |
| أ | Alif Hamzah Atas | `/` |
| إ | Alif Hamzah Bawah | `.` |
| آ | Alif Maddah | `>` |

### 2. Harakat & Syaddah (Example on `ب`)

In Arabic Braille, each harakat is written as a dedicated Braille cell immediately after the consonant (note that `ar-ar-g1.utb` places the Tasydid marker `,` before the consonant or after the vowel depending on context).

| Arab | Harakat | BRF ASCII | Simbol Harakat |
| :--- | :--- | :--- | :--- |
| بَ | Fathah (a) | `B1` | `1` |
| بِ | Kasrah (i) | `BE` | `E` |
| بُ | Dammah (u) | `BU` | `U` |
| بً | Fathatain (an) | `B2` | `2` |
| بٍ | Kasratain (in) | `B9` | `9` |
| بٌ | Dammatain (un) | `B5` | `5` |
| بْ | Sukun | `B3` | `3` |
| بّ | Tasydid / Syaddah | `,B` | `,` |
| بَّ | Tasydid + Fathah | `B1,` | `1,` |
| بِّ | Tasydid + Kasrah | `BE,` | `E,` |
| بُّ | Tasydid + Dammah | `BU,` | `U,` |

### 3. Cara Membaca Contoh Ayat (`بِسْمِ اللّٰهِ`)

Input: `بِسْمِ اللّٰهِ` -> Output BRF: `BES3ME AL,LAHE`

- `BE` = `بِ` (Ba + Kasrah)
- `S3` = `سْ` (Sin + Sukun)
- `ME` = `مِ` (Mim + Kasrah)
- `A` = `ا` (Alif)
- `L` = `ل` (Lam)
- `,LA` = `لَّا` / `لّٰ` (Tasydid + Lam + Alif)
- `HE` = `هِ` (Ha + Kasrah)
