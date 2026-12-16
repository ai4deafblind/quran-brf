from __future__ import annotations

from src.converter import BrailleConverter
from src.fetcher import Surah

VALID_MODES = ("bilingual", "ar", "id")


def wrap_brf_line(text: str, width: int = 20) -> list[str]:
    if width < 1:
        raise ValueError(f"width must be >= 1, got {width}")
    stripped = text.strip()
    if not stripped:
        return [""]

    lines: list[str] = []
    current = ""
    for token in stripped.split(" "):
        if not token:
            continue
        while len(token) > width:
            if current:
                lines.append(current)
                current = ""
            lines.append(token[:width])
            token = token[width:]

        if not current:
            current = token
        elif len(current) + 1 + len(token) <= width:
            current = f"{current} {token}"
        else:
            lines.append(current)
            current = token

    if current:
        lines.append(current)
    return lines


def validate_brf(content: str, width: int = 20) -> None:
    if "\n" in content.replace("\r\n", ""):
        raise ValueError("BRF content contains bare LF without CR")
    if "\r" in content.replace("\r\n", ""):
        raise ValueError("BRF content contains bare CR without LF")

    for line_no, line in enumerate(content.split("\r\n"), start=1):
        if len(line) > width:
            raise ValueError(
                f"BRF line {line_no} exceeds width {width} (len={len(line)}): {line!r}"
            )
        for ch in line:
            code = ord(ch)
            if not (0x20 <= code <= 0x5F):
                raise ValueError(
                    f"Invalid BRF byte {ch!r} (U+{code:04X}) on line {line_no}"
                )


def _validate_format_args(mode: str, width: int) -> None:
    if mode not in VALID_MODES:
        raise ValueError(f"mode must be one of {VALID_MODES}, got {mode!r}")
    if width < 1:
        raise ValueError(f"width must be >= 1, got {width}")


def format_surah(
    surah: Surah,
    converter: BrailleConverter,
    mode: str = "bilingual",
    width: int = 20,
) -> str:
    _validate_format_args(mode, width)

    include_ar = mode in ("bilingual", "ar")
    include_id = mode in ("bilingual", "id")
    n_verses = len(surah.verses)

    id_inputs: list[str] = [f"Surah {surah.surah_number} {surah.surah_name}"]
    id_inputs.extend(f"Ayat {verse.ayah}" for verse in surah.verses)
    if include_id:
        id_inputs.extend(verse.id for verse in surah.verses)

    id_outputs = converter.translate_indonesian_batch(id_inputs)
    ar_outputs = (
        converter.translate_arabic_batch([verse.ar for verse in surah.verses])
        if include_ar
        else []
    )

    lines: list[str] = []
    lines.extend(wrap_brf_line(id_outputs[0], width))
    lines.append("-" * width)

    markers = id_outputs[1 : 1 + n_verses]
    id_verses = id_outputs[1 + n_verses :]

    for index in range(n_verses):
        lines.extend(wrap_brf_line(markers[index], width))
        if include_ar:
            lines.extend(wrap_brf_line(ar_outputs[index], width))
        if include_id:
            lines.extend(wrap_brf_line(id_verses[index], width))
        if index < n_verses - 1:
            lines.append("")

    content = "\r\n".join(lines) + "\r\n"
    validate_brf(content, width=width)
    return content


def format_juz(
    juz_number: int,
    surah_slices: list[Surah],
    converter: BrailleConverter,
    mode: str = "bilingual",
    width: int = 20,
) -> str:
    _validate_format_args(mode, width)
    if not 1 <= juz_number <= 30:
        raise ValueError(f"juz_number must be between 1 and 30, got {juz_number}")

    include_ar = mode in ("bilingual", "ar")
    include_id = mode in ("bilingual", "id")

    id_inputs: list[str] = [f"Juz {juz_number}"]
    ar_inputs: list[str] = []
    for surah in surah_slices:
        id_inputs.append(f"Surah {surah.surah_number} {surah.surah_name}")
        for verse in surah.verses:
            id_inputs.append(f"Ayat {verse.ayah}")
            if include_id:
                id_inputs.append(verse.id)
            if include_ar:
                ar_inputs.append(verse.ar)

    id_outputs = converter.translate_indonesian_batch(id_inputs)
    ar_outputs = converter.translate_arabic_batch(ar_inputs) if include_ar else []

    lines: list[str] = []
    id_idx = 0
    ar_idx = 0

    lines.extend(wrap_brf_line(id_outputs[id_idx], width))
    id_idx += 1
    lines.append("-" * width)

    total_verses = sum(len(surah.verses) for surah in surah_slices)
    emitted_verses = 0

    for surah in surah_slices:
        lines.extend(wrap_brf_line(id_outputs[id_idx], width))
        id_idx += 1
        lines.append("-" * width)

        for _verse in surah.verses:
            lines.extend(wrap_brf_line(id_outputs[id_idx], width))
            id_idx += 1
            if include_ar:
                lines.extend(wrap_brf_line(ar_outputs[ar_idx], width))
                ar_idx += 1
            if include_id:
                lines.extend(wrap_brf_line(id_outputs[id_idx], width))
                id_idx += 1

            emitted_verses += 1
            if emitted_verses < total_verses:
                lines.append("")

    content = "\r\n".join(lines) + "\r\n"
    validate_brf(content, width=width)
    return content
