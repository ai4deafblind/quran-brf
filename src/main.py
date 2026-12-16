from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src.converter import VALID_WAQF_MODES, BrailleConverter
from src.fetcher import fetch_surah, surah_filename
from src.formatter import VALID_MODES, format_juz, format_surah
from src.juz import extract_juz_slices, juz_filename


def _parse_range(value: str) -> list[int]:
    parts = value.split("-")
    if len(parts) != 2:
        raise argparse.ArgumentTypeError(
            f"Range must be formatted as START-END (e.g. 78-114), got {value!r}"
        )
    try:
        start, end = int(parts[0]), int(parts[1])
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"Range bounds must be integers: {value!r}") from exc
    if not (1 <= start <= end <= 114):
        raise argparse.ArgumentTypeError(
            f"Range must satisfy 1 <= start <= end <= 114, got {start}-{end}"
        )
    return list(range(start, end + 1))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m src.main",
        description="Generate Orbit Reader 20 ASCII Braille (.brf) files for the Al-Qur'an.",
    )
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--surah", type=int, help="Single surah number (1-114).")
    target.add_argument(
        "--range",
        dest="surah_range",
        type=_parse_range,
        help="Inclusive surah range, e.g. 78-114.",
    )
    target.add_argument(
        "--all",
        action="store_true",
        help="Generate all 114 surahs.",
    )
    target.add_argument("--juz", type=int, help="Single juz number (1-30).")
    target.add_argument(
        "--all-juz",
        action="store_true",
        help="Generate all 30 juz.",
    )

    parser.add_argument(
        "--mode",
        choices=VALID_MODES,
        default="bilingual",
        help="Output mode: bilingual (default), ar, or id.",
    )
    parser.add_argument(
        "--waqf-mode",
        choices=VALID_WAQF_MODES,
        default="lpmq",
        help="Quranic waqf/sajdah handling: lpmq single-cell symbols (default), inline readable markers, or strip.",
    )
    parser.add_argument(
        "--lpmq-contractive-mad",
        action="store_true",
        default=False,
        help="Omit short vowels (fathah/kasrah/dammah) before matching mad letters per LPMQ Mushaf Braille convention.",
    )
    parser.add_argument(
        "--width",
        type=int,
        default=20,
        help="Maximum Braille cells per line (default: 20 for Orbit Reader 20).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        help="Explicit output .brf file path (valid only with --surah or --juz).",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Output directory (default: output/per_surah or output/per_juz).",
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path("data/raw"),
        help="Directory for cached surah JSON files (default: data/raw).",
    )
    parser.add_argument(
        "--offline-sample",
        action="store_true",
        help="Use built-in offline Al-Fatihah sample without hitting the network.",
    )
    return parser


def _write_brf(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as handle:
        handle.write(content.encode("ascii"))


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.width < 1:
        parser.error("--width must be >= 1")

    is_juz_mode = args.juz is not None or args.all_juz
    out_dir = (
        args.out_dir
        if args.out_dir is not None
        else Path("output/per_juz" if is_juz_mode else "output/per_surah")
    )

    if is_juz_mode:
        if args.juz is not None:
            if not 1 <= args.juz <= 30:
                parser.error("--juz must be between 1 and 30")
            juz_numbers = [args.juz]
        else:
            if args.out is not None:
                parser.error("--out can only be used with --surah or --juz")
            juz_numbers = list(range(1, 31))

        converter = BrailleConverter(
            waqf_mode=args.waqf_mode,
            lpmq_contractive_mad=args.lpmq_contractive_mad,
        )
        for juz_num in juz_numbers:
            slices = extract_juz_slices(
                juz_num,
                cache_dir=args.cache_dir,
                offline_sample=args.offline_sample,
            )
            brf = format_juz(juz_num, slices, converter, mode=args.mode, width=args.width)
            destination = args.out if args.out is not None else out_dir / juz_filename(juz_num)
            _write_brf(destination, brf)
            total_verses = sum(len(s.verses) for s in slices)
            print(
                f"Wrote {destination} ({len(slices)} surahs, {total_verses} ayat, backend={converter.backend})"
            )
        return 0

    if args.surah is not None:
        if not 1 <= args.surah <= 114:
            parser.error("--surah must be between 1 and 114")
        surah_numbers = [args.surah]
    elif args.surah_range is not None:
        if args.out is not None:
            parser.error("--out can only be used with --surah or --juz")
        surah_numbers = args.surah_range
    else:
        if args.out is not None:
            parser.error("--out can only be used with --surah or --juz")
        surah_numbers = list(range(1, 115))

    converter = BrailleConverter(
        waqf_mode=args.waqf_mode,
        lpmq_contractive_mad=args.lpmq_contractive_mad,
    )
    for number in surah_numbers:
        surah = fetch_surah(
            number,
            cache_dir=args.cache_dir,
            offline_sample=args.offline_sample,
        )
        brf = format_surah(surah, converter, mode=args.mode, width=args.width)
        destination = args.out if args.out is not None else out_dir / surah_filename(surah)
        _write_brf(destination, brf)
        print(f"Wrote {destination} ({len(surah.verses)} ayat, backend={converter.backend})")

    return 0


if __name__ == "__main__":
    sys.exit(main())
