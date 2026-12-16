from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from src.fetcher import Surah, fetch_surah


@dataclass(frozen=True)
class JuzRange:
    juz_number: int
    start_surah: int
    start_ayah: int
    end_surah: int
    end_ayah: int


# Standard Madinah / Kemenag RI 30-Juz boundaries.
JUZ_RANGES: tuple[JuzRange, ...] = (
    JuzRange(1, 1, 1, 2, 141),
    JuzRange(2, 2, 142, 2, 252),
    JuzRange(3, 2, 253, 3, 92),
    JuzRange(4, 3, 93, 4, 23),
    JuzRange(5, 4, 24, 4, 147),
    JuzRange(6, 4, 148, 5, 81),
    JuzRange(7, 5, 82, 6, 110),
    JuzRange(8, 6, 111, 7, 87),
    JuzRange(9, 7, 88, 8, 40),
    JuzRange(10, 8, 41, 9, 92),
    JuzRange(11, 9, 93, 11, 5),
    JuzRange(12, 11, 6, 12, 52),
    JuzRange(13, 12, 53, 14, 52),
    JuzRange(14, 15, 1, 16, 128),
    JuzRange(15, 17, 1, 18, 74),
    JuzRange(16, 18, 75, 20, 135),
    JuzRange(17, 21, 1, 22, 78),
    JuzRange(18, 23, 1, 25, 20),
    JuzRange(19, 25, 21, 27, 55),
    JuzRange(20, 27, 56, 29, 45),
    JuzRange(21, 29, 46, 33, 30),
    JuzRange(22, 33, 31, 36, 27),
    JuzRange(23, 36, 28, 39, 31),
    JuzRange(24, 39, 32, 41, 46),
    JuzRange(25, 41, 47, 45, 37),
    JuzRange(26, 46, 1, 51, 30),
    JuzRange(27, 51, 31, 57, 29),
    JuzRange(28, 58, 1, 66, 12),
    JuzRange(29, 67, 1, 77, 50),
    JuzRange(30, 78, 1, 114, 6),
)


def get_juz_range(juz_number: int) -> JuzRange:
    if not 1 <= juz_number <= 30:
        raise ValueError(f"juz_number must be between 1 and 30, got {juz_number}")
    return JUZ_RANGES[juz_number - 1]


def juz_filename(juz_number: int) -> str:
    get_juz_range(juz_number)
    return f"juz_{juz_number:02d}.brf"


def extract_juz_slices(
    juz_number: int,
    cache_dir: Path = Path("data/raw"),
    offline_sample: bool = False,
) -> list[Surah]:
    juz_range = get_juz_range(juz_number)
    slices: list[Surah] = []
    for surah_num in range(juz_range.start_surah, juz_range.end_surah + 1):
        surah = fetch_surah(
            surah_num,
            cache_dir=cache_dir,
            offline_sample=offline_sample,
        )
        min_ayah = juz_range.start_ayah if surah_num == juz_range.start_surah else 1
        max_ayah = (
            juz_range.end_ayah if surah_num == juz_range.end_surah else None
        )
        verses = [
            verse
            for verse in surah.verses
            if verse.ayah >= min_ayah and (max_ayah is None or verse.ayah <= max_ayah)
        ]
        slices.append(
            Surah(
                surah_number=surah.surah_number,
                surah_name=surah.surah_name,
                verses=verses,
            )
        )
    return slices
