Simpan blok Markdown di bawah ini sebagai file (misalnya `TASK_QURAN_BRF.md`) lalu berikan langsung ke coding agent di PC Anda untuk dieksekusi.

```markdown
# Task: Al-Qur'an Indonesian & Arabic Braille (.brf) Generator for Orbit Reader 20

## 1. Objective
Build a reliable, reproducible Python CLI tool that fetches/reads verified Al-Qur'an text (Arabic with full harakat + Indonesian translation aligned with Kemenag RI) and converts it into **ASCII Braille (`.brf`)** files formatted specifically for **Orbit Reader 20** (20 Braille cells per line) for the **Braillify Library**.

---

## 2. Target Project Structure
Create the following structure in the current workspace:

```text
quran-brf-generator/
├── data/
│   └── raw/                  # Cached JSON datasets (Surah 1–114)
├── output/
│   ├── per_surah/            # 001_al_fatihah.brf ... 114_an_nas.brf
│   └── sample/               # Sample test outputs
├── src/
│   ├── __init__.py
│   ├── fetcher.py            # Fetch & cache verified Quran JSON (Arabic + ID)
│   ├── converter.py          # Liblouis wrapper (Python binding + CLI fallback)
│   ├── formatter.py          # Orbit 20 line-wrapping (20 chars) & BRF layout
│   └── main.py               # CLI entrypoint
├── tests/
│   └── test_converter.py     # Unit tests & BRF ASCII validation
├── requirements.txt
└── README.md

```

---

## 3. Environment & Liblouis Dependency Strategy

`liblouis` can be tricky on Windows vs Linux. Implement `src/converter.py` with a **dual-backend strategy**:

1. **Primary Backend:** Python `louis` binding (`import louis`).
2. **Fallback Backend:** Subprocess call to `lou_translate` CLI binary (if `louis` Python wheel is unavailable on Windows or fails to load `liblouis.dll`).
3. **Required Liblouis Tables:**
* Arabic (Grade 1 with diacritics): `ar-ar-g1.utb`
* Indonesian (Grade 1): `id-id-g1.utb`
* Output Display Table (ASCII Braille for `.brf`): `unicode.dis` or standard US/North American ASCII Braille (`en-us-brf.dis` / default `.brf` ASCII output).
* *Important:* Verify that the output characters are strictly **printable 7-bit ASCII** (standard `.brf` format, uppercase/lowercase ASCII Braille range `0x20`–`0x5F` + `\r\n` or `\n`) so Orbit Reader 20 renders them without encoding errors.



*Agent Action:* Check if `louis` or `lou_translate` is already installed in the current environment (`python -c "import louis"` or `where lou_translate` / `which lou_translate`). If missing, document the exact installation command in `README.md` and install what is possible via `pip`.

---

## 4. Data Source Specification (`src/fetcher.py`)

Fetch and cache Al-Qur'an data (Arabic text with harakat + Kemenag Indonesian translation) from a reliable open API (e.g., `https://equran.id/api/v2/surat/{nomor}` or `https://api.alquran.cloud/v1/surah/{nomor}/editions/quran-uthmani,id.indonesian`).

* Cache each surah locally in `data/raw/surah_{001..114}.json` so repeated runs do not hit the network.
* Normalize the internal verse schema to:
```json
{
  "surah_number": 1,
  "surah_name": "Al-Fatihah",
  "verses": [
    {
      "ayah": 1,
      "ar": "بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ",
      "id": "Dengan nama Allah Yang Maha Pengasih, Maha Penyayang."
    }
  ]
}

```


* Include a `--offline-sample` mode using built-in Al-Fatihah (Surah 1) data so tests can run without internet access.

---

## 5. Orbit Reader 20 Formatting Rules (`src/formatter.py`)

* **Max Line Width:** `20` characters per line (configurable via `--width 20`).
* **Line Ending:** `\r\n` (CRLF, standard for `.brf` files on Orbit Reader 20).
* **Layout per Surah:**
1. Surah header in Indonesian Braille (e.g., `Surah 1 Al-Fatihah`).
2. Separator line (`--------------------` or blank line).
3. For each verse:
* Verse marker in Indonesian Braille (`Ayat 1`).
* Arabic text converted via `ar-ar-g1.utb`, wrapped cleanly to 20 chars.
* Indonesian translation converted via `id-id-g1.utb`, wrapped cleanly to 20 chars.
* One blank line between verses.




* **Modes:** Support `--mode bilingual` (Arabic + ID, default), `--mode ar` (Arabic only), and `--mode id` (Indonesian only).

---

## 6. CLI Interface (`src/main.py`)

Implement a clean CLI using `argparse`:

```bash
# Generate single surah (e.g., Al-Fatihah)
python -m src.main --surah 1 --mode bilingual --width 20 --out output/sample/001_al_fatihah.brf

# Generate a range of surahs (e.g., Juz Amma: 78-114)
python -m src.main --range 78-114 --mode bilingual --out-dir output/per_surah/

# Generate all 114 surahs
python -m src.main --all --mode bilingual --out-dir output/per_surah/

```

---

## 7. Verification & Acceptance Criteria

Before finishing, the agent MUST run and verify all of the following:

1. Run `pytest` on `tests/test_converter.py`:
* Verify no line in the generated `.brf` exceeds 20 characters (excluding `\r\n`).
* Verify every character in the `.brf` file is valid 7-bit ASCII (no stray Unicode/UTF-8 Arabic bytes leaked into `.brf`).
* Verify non-empty translation output for both Arabic (`ar-ar-g1.utb`) and Indonesian (`id-id-g1.utb`).


2. Generate `output/sample/001_al_fatihah.brf` and print the first 25 lines to the terminal for visual inspection.
3. Update `README.md` with setup instructions (Windows & Linux/Jetson) and usage examples.

```

<FollowUp label="Mau saya tambahkan juga mode split per Juz (Juz 1–30) ke dalam spesifikasi Markdown ini?" query="Tambahkan spesifikasi fitur split per Juz (Juz 1 sampai 30) ke dalam dokumen Markdown tersebut agar sesuai struktur mushaf cetak 30 jilid."/>

```
