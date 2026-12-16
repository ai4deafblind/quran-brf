from __future__ import annotations

import re
from pathlib import Path

import pytest

from src.converter import BrailleConverter, normalize_arabic_for_braille
from src.fetcher import OFFLINE_AL_FATIHAH, fetch_surah, surah_filename
from src.formatter import format_juz, format_surah, validate_brf, wrap_brf_line
from src.juz import JUZ_RANGES, extract_juz_slices, juz_filename
from src.main import main

HEX_ESCAPE_RE = re.compile(r"\\X[0-9A-Fa-f]{4,}")


@pytest.fixture(scope="module")
def converter() -> BrailleConverter:
    return BrailleConverter()


def test_arabic_and_indonesian_translations_non_empty_and_clean(
    converter: BrailleConverter,
) -> None:
    for verse in OFFLINE_AL_FATIHAH.verses:
        ar_brf = converter.translate_arabic(verse.ar)
        id_brf = converter.translate_indonesian(verse.id)

        assert ar_brf.strip(), f"Empty Arabic Braille for ayah {verse.ayah}"
        assert id_brf.strip(), f"Empty Indonesian Braille for ayah {verse.ayah}"
        assert not HEX_ESCAPE_RE.search(ar_brf), f"Hex escape leaked in Arabic ayah {verse.ayah}: {ar_brf}"
        assert not HEX_ESCAPE_RE.search(id_brf), f"Hex escape leaked in Indonesian ayah {verse.ayah}: {id_brf}"

        for ch in ar_brf + id_brf:
            assert 0x20 <= ord(ch) <= 0x5F, f"Invalid BRF byte {ch!r} (U+{ord(ch):04X})"


def test_normalize_arabic_strips_uthmani_marks() -> None:
    sample = "صِرَاطَ الَّذِيْنَ اَنْعَمْتَ عَلَيْهِمْ ەۙ غَيْرِ الْمَغْضُوْبِ عَلَيْهِمْ وَلَا الضَّاۤلِّيْنَ ࣖ"
    normalized_strip = normalize_arabic_for_braille(sample, waqf_mode="strip")
    for forbidden in ("\u06D5", "\u06D9", "\u06E4", "\u08D6"):
        assert forbidden not in normalized_strip
    assert "\u0670" not in normalize_arabic_for_braille("الرَّحْمٰنِ", waqf_mode="strip")
    assert "ا" in normalize_arabic_for_braille("الرَّحْمٰنِ", waqf_mode="strip")

    normalized_lpmq = normalize_arabic_for_braille(sample, waqf_mode="lpmq")
    for forbidden in ("\u06D5", "\u06E4", "\u08D6"):
        assert forbidden not in normalized_lpmq
    assert "\u06D9" in normalized_lpmq
    assert "\u0670" in normalize_arabic_for_braille("الرَّحْمٰنِ", waqf_mode="lpmq")


def test_wrap_brf_line_word_aware_and_hard_splits_long_tokens() -> None:
    wrapped = wrap_brf_line("HELLO WORLD FROM ORBIT READER", width=12)
    assert wrapped == ["HELLO WORLD", "FROM ORBIT", "READER"]
    assert all(len(line) <= 12 for line in wrapped)

    hard = wrap_brf_line("ABCDEFGHIJKLMNOPQRSTUVWX", width=10)
    assert hard == ["ABCDEFGHIJ", "KLMNOPQRST", "UVWX"]


@pytest.mark.parametrize("mode", ["bilingual", "ar", "id"])
def test_format_surah_modes_crlf_width_and_ascii(
    converter: BrailleConverter,
    mode: str,
) -> None:
    brf = format_surah(OFFLINE_AL_FATIHAH, converter, mode=mode, width=20)
    raw = brf.encode("ascii")

    assert b"\r\n" in raw
    assert b"\n" not in raw.replace(b"\r\n", b"")
    assert not HEX_ESCAPE_RE.search(brf)

    lines = brf.split("\r\n")
    assert lines[-1] == ""
    for line in lines[:-1]:
        assert len(line) <= 20, f"Line exceeds 20 chars: {line!r}"
        for ch in line:
            assert 0x20 <= ord(ch) <= 0x5F

    assert "-" * 20 in lines
    validate_brf(brf, width=20)


def test_format_surah_mode_line_counts(converter: BrailleConverter) -> None:
    bilingual = format_surah(OFFLINE_AL_FATIHAH, converter, mode="bilingual", width=20)
    ar_only = format_surah(OFFLINE_AL_FATIHAH, converter, mode="ar", width=20)
    id_only = format_surah(OFFLINE_AL_FATIHAH, converter, mode="id", width=20)

    assert len(bilingual.split("\r\n")) > len(ar_only.split("\r\n"))
    assert len(bilingual.split("\r\n")) > len(id_only.split("\r\n"))


def test_format_surah_custom_width(converter: BrailleConverter) -> None:
    brf = format_surah(OFFLINE_AL_FATIHAH, converter, mode="bilingual", width=32)
    lines = brf.split("\r\n")[:-1]
    assert lines[1] == "-" * 32
    assert all(len(line) <= 32 for line in lines)


def test_offline_sample_fetcher_and_filename(tmp_path: Path) -> None:
    surah = fetch_surah(1, cache_dir=tmp_path, offline_sample=True)
    assert surah.surah_number == 1
    assert surah.surah_name == "Al-Fatihah"
    assert len(surah.verses) == 7
    assert surah_filename(surah) == "001_al_fatihah.brf"

    with pytest.raises(ValueError):
        fetch_surah(2, cache_dir=tmp_path, offline_sample=True)


def test_cli_end_to_end_offline_sample(tmp_path: Path) -> None:
    out_file = tmp_path / "001_al_fatihah.brf"
    exit_code = main(
        [
            "--surah",
            "1",
            "--mode",
            "bilingual",
            "--width",
            "20",
            "--out",
            str(out_file),
            "--cache-dir",
            str(tmp_path / "cache"),
            "--offline-sample",
        ]
    )
    assert exit_code == 0
    assert out_file.is_file()

    raw = out_file.read_bytes()
    assert b"\r\n" in raw
    assert b"\n" not in raw.replace(b"\r\n", b"")
    text = raw.decode("ascii")
    validate_brf(text, width=20)
    assert not HEX_ESCAPE_RE.search(text)


def test_indonesian_normalizes_transliteration_diacritics(converter: BrailleConverter) -> None:
    sample = "Pada hari ketika Rūḥ dan malaikat berdiri; ‘Qur’ān’ “mulia”."
    out = converter.translate_indonesian(sample)
    assert out
    assert not HEX_ESCAPE_RE.search(out)
    for ch in out:
        assert 0x20 <= ord(ch) <= 0x5F


def test_long_text_chunks_without_buffer_overflow(converter: BrailleConverter) -> None:
    long_id = " ".join(["Dengan nama Allah Yang Maha Pengasih lagi Maha Penyayang."] * 30)
    assert len(long_id) > 1000
    out = converter.translate_indonesian(long_id)
    assert out
    assert not HEX_ESCAPE_RE.search(out)
    for ch in out:
        assert 0x20 <= ord(ch) <= 0x5F


def test_indonesian_symmetric_parentheses(converter: BrailleConverter) -> None:
    assert converter.translate_indonesian("(yaitu)") == "7YAITU7"


def test_batch_translation_matches_single_item(converter: BrailleConverter) -> None:
    ar_inputs = [v.ar for v in OFFLINE_AL_FATIHAH.verses] + [""]
    ar_batch = converter.translate_arabic_batch(ar_inputs)
    ar_single = [converter.translate_arabic(t) for t in ar_inputs]
    assert ar_batch == ar_single

    long_id = " ".join(["Dengan nama Allah Yang Maha Pengasih lagi Maha Penyayang."] * 30)
    id_inputs = [v.id for v in OFFLINE_AL_FATIHAH.verses] + ["", long_id]
    id_batch = converter.translate_indonesian_batch(id_inputs)
    id_single = [converter.translate_indonesian(t) for t in id_inputs]
    assert id_batch == id_single


def test_juz_30_extract_format_and_cli_end_to_end(tmp_path: Path) -> None:
    assert len(JUZ_RANGES) == 30
    assert juz_filename(30) == "juz_30.brf"

    slices = extract_juz_slices(30, cache_dir=Path("data/raw"))
    assert len(slices) == 37
    assert slices[0].surah_number == 78
    assert slices[0].verses[0].ayah == 1
    assert slices[-1].surah_number == 114
    assert slices[-1].verses[-1].ayah == 6

    converter = BrailleConverter()
    brf = format_juz(30, slices, converter, mode="bilingual", width=20)
    validate_brf(brf, width=20)
    assert not HEX_ESCAPE_RE.search(brf)

    out_file = tmp_path / "juz_30.brf"
    exit_code = main(
        [
            "--juz",
            "30",
            "--mode",
            "bilingual",
            "--width",
            "20",
            "--out",
            str(out_file),
            "--cache-dir",
            "data/raw",
        ]
    )
    assert exit_code == 0
    assert out_file.is_file()
    raw = out_file.read_bytes()
    assert b"\r\n" in raw
    assert b"\n" not in raw.replace(b"\r\n", b"")
    validate_brf(raw.decode("ascii"), width=20)


def test_waqf_marks_inline_vs_strip_all_seven_marks(converter: BrailleConverter) -> None:
    sample = "ا\u06d6 ب\u06d7 ت\u06d8 ث\u06d9 ج\u06da ح\u06db خ\u06e9"
    inline_brf = converter.translate_arabic(sample, waqf_mode="inline")
    strip_brf = converter.translate_arabic(sample, waqf_mode="strip")

    assert inline_brf != strip_brf
    assert len(inline_brf) > len(strip_brf)
    assert not HEX_ESCAPE_RE.search(inline_brf)
    assert not HEX_ESCAPE_RE.search(strip_brf)
    for ch in inline_brf + strip_brf:
        assert 0x20 <= ord(ch) <= 0x5F, f"Invalid BRF byte {ch!r} (U+{ord(ch):04X})"

    strip_converter = BrailleConverter(waqf_mode="strip")
    assert strip_converter.translate_arabic(sample) == strip_brf
    assert strip_converter.translate_arabic_batch([sample]) == [strip_brf]
    assert converter.translate_arabic_batch([sample], waqf_mode="inline") == [inline_brf]

    with pytest.raises(ValueError):
        normalize_arabic_for_braille(sample, waqf_mode="invalid")
    with pytest.raises(ValueError):
        BrailleConverter(waqf_mode="invalid")


def test_format_surah_with_waqf_marks_orbit_reader_20_compliance(
    converter: BrailleConverter,
) -> None:
    surah_107 = fetch_surah(107, cache_dir=Path("data/raw"))
    brf_inline = format_surah(surah_107, converter, mode="bilingual", width=20)
    validate_brf(brf_inline, width=20)
    assert not HEX_ESCAPE_RE.search(brf_inline)
    assert b"\n" not in brf_inline.encode("ascii").replace(b"\r\n", b"")


def test_cli_waqf_mode_inline_vs_strip(tmp_path: Path) -> None:
    out_inline = tmp_path / "107_inline.brf"
    out_strip = tmp_path / "107_strip.brf"

    rc_inline = main(
        [
            "--surah",
            "107",
            "--mode",
            "ar",
            "--width",
            "20",
            "--waqf-mode",
            "inline",
            "--out",
            str(out_inline),
            "--cache-dir",
            "data/raw",
        ]
    )
    rc_strip = main(
        [
            "--surah",
            "107",
            "--mode",
            "ar",
            "--width",
            "20",
            "--waqf-mode",
            "strip",
            "--out",
            str(out_strip),
            "--cache-dir",
            "data/raw",
        ]
    )

    assert rc_inline == 0
    assert rc_strip == 0

    inline_text = out_inline.read_bytes().decode("ascii")
    strip_text = out_strip.read_bytes().decode("ascii")
    validate_brf(inline_text, width=20)
    validate_brf(strip_text, width=20)
    assert not HEX_ESCAPE_RE.search(inline_text)
    assert not HEX_ESCAPE_RE.search(strip_text)
    assert inline_text != strip_text
    assert len(inline_text) > len(strip_text)


@pytest.mark.parametrize(
    ("mark", "expected_brf"),
    [
        ("\u06d8", "M"),
        ("\u06d7", ")"),
        ("\u06da", "J"),
        ("\u06d6", "&"),
        ("\u06d9", "V"),
        ("\u06db", "33"),
        ("\u06e9", "_S"),
    ],
)
def test_lpmq_waqf_marks_exact_brf_cells(
    converter: BrailleConverter,
    mark: str,
    expected_brf: str,
) -> None:
    assert converter.waqf_mode == "lpmq"
    assert converter.translate_arabic(mark) == expected_brf
    assert converter.translate_arabic_batch([mark]) == [expected_brf]


def test_lpmq_contractive_mad() -> None:
    default_conv = BrailleConverter(waqf_mode="lpmq", lpmq_contractive_mad=False)
    contractive_conv = BrailleConverter(waqf_mode="lpmq", lpmq_contractive_mad=True)

    assert default_conv.translate_arabic("يَتُوْبُ") == "I1TUW3BU"
    assert contractive_conv.translate_arabic("يَتُوْبُ") == "I1TWBU"
    assert contractive_conv.translate_arabic("قَالَ") == "QAL1"
    assert contractive_conv.translate_arabic("قِيْلَ") == "QIL1"
    assert contractive_conv.translate_arabic_batch(["يَتُوْبُ"]) == ["I1TWBU"]


def test_lpmq_mode_clean_ascii_across_surahs(converter: BrailleConverter) -> None:
    surah_1 = fetch_surah(1, cache_dir=Path("data/raw"))
    surah_2 = fetch_surah(2, cache_dir=Path("data/raw"))
    surah_107 = fetch_surah(107, cache_dir=Path("data/raw"))

    verses = surah_1.verses + surah_2.verses[:5] + surah_107.verses
    for verse in verses:
        brf = converter.translate_arabic(verse.ar)
        assert brf.strip()
        assert not HEX_ESCAPE_RE.search(brf), f"Hex escape leaked: {brf}"
        for ch in brf:
            assert 0x20 <= ord(ch) <= 0x5F, f"Invalid BRF byte {ch!r} (U+{ord(ch):04X})"

    validate_brf(format_surah(surah_1, converter, mode="bilingual", width=20), width=20)
    validate_brf(format_surah(surah_107, converter, mode="bilingual", width=20), width=20)


def test_cli_lpmq_contractive_mad_flag(tmp_path: Path) -> None:
    out_default = tmp_path / "001_default.brf"
    out_contractive = tmp_path / "001_contractive.brf"

    assert (
        main(
            [
                "--surah",
                "1",
                "--mode",
                "ar",
                "--out",
                str(out_default),
                "--cache-dir",
                "data/raw",
                "--offline-sample",
            ]
        )
        == 0
    )
    assert (
        main(
            [
                "--surah",
                "1",
                "--mode",
                "ar",
                "--lpmq-contractive-mad",
                "--out",
                str(out_contractive),
                "--cache-dir",
                "data/raw",
                "--offline-sample",
            ]
        )
        == 0
    )

    default_text = out_default.read_bytes().decode("ascii")
    contractive_text = out_contractive.read_bytes().decode("ascii")
    validate_brf(default_text, width=20)
    validate_brf(contractive_text, width=20)
    assert default_text != contractive_text
    assert len(contractive_text) < len(default_text)
