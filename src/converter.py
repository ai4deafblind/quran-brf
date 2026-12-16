from __future__ import annotations

import os
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

VALID_WAQF_MODES = ("lpmq", "inline", "strip")

ARABIC_TABLES = "en-us-brf.dis,ar-ar-g1.utb"
ARABIC_LPMQ_TABLES = "en-us-brf.dis,quran-id-lpmq.utb"
INDONESIAN_TABLES = "en-us-brf.dis,id-id-g1.ctb"
INDONESIAN_FALLBACK_TABLES = "en-us-brf.dis,en-ueb-g1.ctb"

_WAQF_INLINE_MAP = {
    "\u06d6": " (صلى) ",
    "\u06d7": " (قلى) ",
    "\u06d8": " (م) ",
    "\u06d9": " (لا) ",
    "\u06da": " (ج) ",
    "\u06db": " (معانقة) ",
    "\u06e9": " (سجدة) ",
}
_WAQF_INLINE_TRANS = str.maketrans(_WAQF_INLINE_MAP)

# Maps Uthmani/Kemenag codepoints missing from Liblouis ar-ar-g1.utb to their
# canonical Arabic equivalents (or empty string for non-phonetic waqf/annotation marks).
_ARABIC_CHAR_MAP = str.maketrans(
    {
        "\u0672": "\u0627",  # alef with wavy hamza above -> alef
        "\u0673": "\u0627",  # alef with wavy hamza below -> alef
        "\u06CC": "\u064A",  # Farsi yeh -> Arabic yeh
        "\u06A9": "\u0643",  # keheh -> Arabic kaf
        "\u06C1": "\u0647",  # heh goal -> Arabic heh
        "\u0640": "",  # tatweel
        "\u0653": "",  # maddah above
        "\u0654": "",  # hamza above
        "\u0655": "",  # hamza below
        "\u0656": "\u0650",  # subscript alef -> kasrah
        "\u0657": "\u064F",  # inverted damma -> dammah
        "\u0674": "",  # high hamza
        "\u06D5": "",  # Kemenag saktah/waqf ae mark
        "\u06DD": "",  # end of ayah
        "\u06DE": "",  # start of rub el hizb
        "\uFD3E": "",  # ornate left parenthesis
        "\uFD3F": "",  # ornate right parenthesis
        "\u200C": "",  # zero-width non-joiner
        "\u200D": "",  # zero-width joiner
        "\u200E": "",  # left-to-right mark
        "\u200F": "",  # right-to-left mark
        "\uFEFF": "",  # BOM
    }
)

# In non-LPMQ modes, ar-ar-g1.utb lacks U+0670 and U+0671; map them to plain alef.
_ARABIC_ALEF_VARIANT_MAP = str.maketrans(
    {
        "\u0670": "\u0627",  # superscript alef -> alef
        "\u0671": "\u0627",  # alif wasla -> alef
    }
)

_ARABIC_STRIP_RE = re.compile(
    r"[\u0610-\u061A\u0658-\u065F\u06D6-\u06ED\u08D3-\u08FF]"
)
_ARABIC_LPMQ_STRIP_RE = re.compile(
    r"[\u0610-\u061A\u0658-\u065F\u06DC-\u06E8\u06EA-\u06ED\u08D3-\u08FF]"
)
_LPMQ_WAQF_SPACE_RE = re.compile(r"([\u06D6-\u06DB\u06E9])")
_CONTRACTION_FATHAH_RE = re.compile(r"\u064E(?=[\u0627\u0649])")
_CONTRACTION_KASRAH_RE = re.compile(r"\u0650\u064A\u0652")
_CONTRACTION_DAMMAH_RE = re.compile(r"\u064F\u0648\u0652")
_HEX_ESCAPE_RE = re.compile(r"\\X[0-9A-Fa-f]{4,}")
_WHITESPACE_RE = re.compile(r"\s+")

_INDONESIAN_PUNCT_MAP = str.maketrans(
    {
        "\u2018": "'",  # left single quotation mark
        "\u2019": "'",  # right single quotation mark
        "\u02BB": "'",  # modifier letter turned comma (ʻ)
        "\u02BC": "'",  # modifier letter apostrophe
        "\u201C": '"',  # left double quotation mark
        "\u201D": '"',  # right double quotation mark
        "\u2013": "-",  # en dash
        "\u2014": "-",  # em dash
        "\u2026": "...",  # ellipsis
    }
)


def normalize_arabic_for_braille(
    text: str,
    waqf_mode: str = "lpmq",
    lpmq_contractive_mad: bool = False,
) -> str:
    if waqf_mode not in VALID_WAQF_MODES:
        raise ValueError(
            f"Invalid waqf_mode {waqf_mode!r}; expected one of {VALID_WAQF_MODES}"
        )
    cleaned = text.translate(_ARABIC_CHAR_MAP)
    if waqf_mode == "lpmq":
        cleaned = _ARABIC_LPMQ_STRIP_RE.sub("", cleaned)
        cleaned = _LPMQ_WAQF_SPACE_RE.sub(r" \1 ", cleaned)
    else:
        cleaned = cleaned.translate(_ARABIC_ALEF_VARIANT_MAP)
        if waqf_mode == "inline":
            # Expand waqf/sajdah marks before _ARABIC_STRIP_RE removes U+06D6..U+06ED.
            cleaned = cleaned.translate(_WAQF_INLINE_TRANS)
        cleaned = _ARABIC_STRIP_RE.sub("", cleaned)

    if lpmq_contractive_mad:
        cleaned = _CONTRACTION_FATHAH_RE.sub("", cleaned)
        cleaned = _CONTRACTION_KASRAH_RE.sub("\u064A", cleaned)
        cleaned = _CONTRACTION_DAMMAH_RE.sub("\u0648", cleaned)

    return _WHITESPACE_RE.sub(" ", cleaned).strip()


def normalize_indonesian_for_braille(text: str) -> str:
    # Decompose Latin diacritics (e.g. Rūḥ -> Ruh) so Grade 1 Braille outputs clean ASCII.
    replaced = text.translate(_INDONESIAN_PUNCT_MAP)
    decomposed = unicodedata.normalize("NFKD", replaced)
    ascii_only = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return _WHITESPACE_RE.sub(" ", ascii_only).strip()


def _validate_brf_ascii(text: str, source_label: str) -> str:
    normalized = text.upper()
    if _HEX_ESCAPE_RE.search(normalized):
        raise ValueError(
            f"Untranslated Liblouis hex escape in {source_label} output: {normalized!r}"
        )
    for ch in normalized:
        code = ord(ch)
        if not (0x20 <= code <= 0x5F):
            raise ValueError(
                f"Non-BRF ASCII character {ch!r} (U+{code:04X}) in {source_label} output"
            )
    return normalized


class BrailleConverter:
    def __init__(
        self,
        liblouis_bin: str | Path | None = None,
        table_paths: list[Path] | None = None,
        waqf_mode: str = "lpmq",
        lpmq_contractive_mad: bool = False,
    ) -> None:
        if waqf_mode not in VALID_WAQF_MODES:
            raise ValueError(
                f"Invalid waqf_mode {waqf_mode!r}; expected one of {VALID_WAQF_MODES}"
            )
        self.waqf_mode = waqf_mode
        self.lpmq_contractive_mad = lpmq_contractive_mad
        self._tablepath = self._build_tablepath(table_paths)
        self._louis = self._try_import_louis()
        self._bin_path: str | None = None
        if self._louis is None:
            self._bin_path = self._discover_binary(liblouis_bin)

    @property
    def backend(self) -> str:
        return "python-louis" if self._louis is not None else "lou_translate"

    def _build_tablepath(self, extra_paths: list[Path] | None) -> str:
        candidates: list[str] = []
        existing = os.environ.get("LOUIS_TABLEPATH", "")
        if existing:
            # Liblouis uses comma-separated directories in LOUIS_TABLEPATH.
            candidates.extend(p.strip() for p in existing.split(",") if p.strip())

        default_dirs = [
            PROJECT_ROOT / "tables",
            PROJECT_ROOT / "tools" / "liblouis" / "share" / "liblouis" / "tables",
        ]
        if extra_paths:
            default_dirs = list(extra_paths) + default_dirs

        for directory in default_dirs:
            resolved = str(directory.resolve())
            if directory.is_dir() and resolved not in candidates:
                candidates.append(resolved)

        return ",".join(candidates)

    def _try_import_louis(self):
        if self._tablepath:
            os.environ["LOUIS_TABLEPATH"] = self._tablepath
        try:
            import louis  # type: ignore[import-not-found]

            return louis
        except Exception:  # noqa: BLE001
            return None

    def _discover_binary(self, explicit_bin: str | Path | None) -> str:
        candidates: list[str] = []
        if explicit_bin is not None:
            candidates.append(str(explicit_bin))

        env_bin = os.environ.get("LIBLOUIS_BIN")
        if env_bin:
            candidates.append(env_bin)

        which_bin = shutil.which("lou_translate")
        if which_bin:
            candidates.append(which_bin)

        local_candidates = [
            PROJECT_ROOT / "tools" / "liblouis" / "bin" / "lou_translate.exe",
            PROJECT_ROOT / "tools" / "liblouis" / "bin" / "lou_translate",
        ]
        candidates.extend(str(p) for p in local_candidates)

        for candidate in candidates:
            if candidate and Path(candidate).is_file():
                return candidate

        raise FileNotFoundError(
            "Neither Python 'louis' binding nor 'lou_translate' binary was found. "
            "Install liblouis or set LIBLOUIS_BIN."
        )

    def _chunk_text(self, text: str, max_chars: int = 400) -> list[str]:
        if len(text) <= max_chars:
            return [text]
        chunks: list[str] = []
        current = ""
        for word in text.split(" "):
            if not word:
                continue
            if not current:
                current = word
            elif len(current) + 1 + len(word) <= max_chars:
                current = f"{current} {word}"
            else:
                chunks.append(current)
                current = word
        if current:
            chunks.append(current)
        return chunks

    def _translate_raw(self, text: str, tables: str) -> str:
        if not text:
            return ""
        chunks = self._chunk_text(text)
        if len(chunks) > 1:
            return " ".join(self._translate_raw(chunk, tables) for chunk in chunks)
        if self._louis is not None:
            table_list = [t.strip() for t in tables.split(",") if t.strip()]
            return str(self._louis.translateString(table_list, text))

        assert self._bin_path is not None
        env = os.environ.copy()
        if self._tablepath:
            env["LOUIS_TABLEPATH"] = self._tablepath

        proc = subprocess.run(
            [self._bin_path, tables],
            input=(text + "\n").encode("utf-8"),
            capture_output=True,
            env=env,
            check=False,
        )
        if proc.returncode != 0:
            stderr = proc.stderr.decode("utf-8", errors="replace").strip()
            raise RuntimeError(
                f"lou_translate failed for tables '{tables}' (rc={proc.returncode}): {stderr}"
            )
        return proc.stdout.decode("utf-8", errors="strict").rstrip("\r\n")

    def _translate_raw_batch(self, texts: list[str], tables: str) -> list[str]:
        if not texts:
            return []

        all_chunks: list[str] = []
        chunk_counts: list[int] = []
        for text in texts:
            if not text:
                chunk_counts.append(0)
                continue
            chunks = [c for c in self._chunk_text(text, max_chars=400) if c]
            chunk_counts.append(len(chunks))
            all_chunks.extend(chunks)

        if not all_chunks:
            return [""] * len(texts)

        if self._louis is not None:
            table_list = [t.strip() for t in tables.split(",") if t.strip()]
            out_lines = [
                str(self._louis.translateString(table_list, chunk))
                for chunk in all_chunks
            ]
        else:
            assert self._bin_path is not None
            env = os.environ.copy()
            if self._tablepath:
                env["LOUIS_TABLEPATH"] = self._tablepath

            payload = ("\n".join(all_chunks) + "\n").encode("utf-8")
            proc = subprocess.run(
                [self._bin_path, tables],
                input=payload,
                capture_output=True,
                env=env,
                check=False,
            )
            if proc.returncode != 0:
                stderr = proc.stderr.decode("utf-8", errors="replace").strip()
                raise RuntimeError(
                    f"lou_translate failed for tables '{tables}' (rc={proc.returncode}): {stderr}"
                )
            out_lines = proc.stdout.decode("utf-8", errors="strict").splitlines()
            if len(out_lines) != len(all_chunks):
                out_lines = [self._translate_raw(chunk, tables) for chunk in all_chunks]

        results: list[str] = []
        idx = 0
        for count in chunk_counts:
            if count == 0:
                results.append("")
            else:
                results.append(" ".join(out_lines[idx : idx + count]))
                idx += count
        return results

    def translate_arabic(
        self,
        text: str,
        waqf_mode: str | None = None,
        lpmq_contractive_mad: bool | None = None,
    ) -> str:
        mode = self.waqf_mode if waqf_mode is None else waqf_mode
        contractive = (
            self.lpmq_contractive_mad
            if lpmq_contractive_mad is None
            else lpmq_contractive_mad
        )
        normalized = normalize_arabic_for_braille(
            text, waqf_mode=mode, lpmq_contractive_mad=contractive
        )
        if not normalized:
            return ""
        tables = ARABIC_LPMQ_TABLES if mode == "lpmq" else ARABIC_TABLES
        brf = self._translate_raw(normalized, tables)
        return _validate_brf_ascii(brf, "arabic")

    def translate_arabic_batch(
        self,
        texts: list[str],
        waqf_mode: str | None = None,
        lpmq_contractive_mad: bool | None = None,
    ) -> list[str]:
        mode = self.waqf_mode if waqf_mode is None else waqf_mode
        contractive = (
            self.lpmq_contractive_mad
            if lpmq_contractive_mad is None
            else lpmq_contractive_mad
        )
        normalized = [
            normalize_arabic_for_braille(
                text, waqf_mode=mode, lpmq_contractive_mad=contractive
            )
            for text in texts
        ]
        tables = ARABIC_LPMQ_TABLES if mode == "lpmq" else ARABIC_TABLES
        raw_outputs = self._translate_raw_batch(normalized, tables)
        return [_validate_brf_ascii(out, "arabic") for out in raw_outputs]

    def translate_indonesian(self, text: str) -> str:
        cleaned = normalize_indonesian_for_braille(text)
        if not cleaned:
            return ""
        try:
            brf = self._translate_raw(cleaned, INDONESIAN_TABLES)
        except Exception:  # noqa: BLE001
            brf = self._translate_raw(cleaned, INDONESIAN_FALLBACK_TABLES)
        return _validate_brf_ascii(brf, "indonesian")

    def translate_indonesian_batch(self, texts: list[str]) -> list[str]:
        cleaned = [normalize_indonesian_for_braille(text) for text in texts]
        try:
            raw_outputs = self._translate_raw_batch(cleaned, INDONESIAN_TABLES)
        except Exception:  # noqa: BLE001
            raw_outputs = self._translate_raw_batch(cleaned, INDONESIAN_FALLBACK_TABLES)
        return [_validate_brf_ascii(out, "indonesian") for out in raw_outputs]
