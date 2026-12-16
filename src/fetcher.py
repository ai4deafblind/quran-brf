from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import requests

EQURAN_URL = "https://equran.id/api/v2/surat/{surah_number}"
ALQURAN_CLOUD_URL = (
    "https://api.alquran.cloud/v1/surah/{surah_number}/editions/quran-uthmani,id.indonesian"
)
DEFAULT_TIMEOUT = 15


@dataclass(frozen=True)
class Verse:
    ayah: int
    ar: str
    id: str


@dataclass(frozen=True)
class Surah:
    surah_number: int
    surah_name: str
    verses: list[Verse]

    def to_dict(self) -> dict[str, Any]:
        return {
            "surah_number": self.surah_number,
            "surah_name": self.surah_name,
            "verses": [
                {"ayah": verse.ayah, "ar": verse.ar, "id": verse.id}
                for verse in self.verses
            ],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Surah:
        return cls(
            surah_number=int(data["surah_number"]),
            surah_name=str(data["surah_name"]),
            verses=[
                Verse(
                    ayah=int(item["ayah"]),
                    ar=str(item["ar"]),
                    id=str(item["id"]),
                )
                for item in data["verses"]
            ],
        )


OFFLINE_AL_FATIHAH = Surah(
    surah_number=1,
    surah_name="Al-Fatihah",
    verses=[
        Verse(
            ayah=1,
            ar="بِسْمِ اللّٰهِ الرَّحْمٰنِ الرَّحِيْمِ",
            id="Dengan nama Allah Yang Maha Pengasih lagi Maha Penyayang.",
        ),
        Verse(
            ayah=2,
            ar="اَلْحَمْدُ لِلّٰهِ رَبِّ الْعٰلَمِيْنَۙ",
            id="Segala puji bagi Allah, Tuhan semesta alam",
        ),
        Verse(
            ayah=3,
            ar="الرَّحْمٰنِ الرَّحِيْمِۙ",
            id="Yang Maha Pengasih lagi Maha Penyayang,",
        ),
        Verse(
            ayah=4,
            ar="مٰلِكِ يَوْمِ الدِّيْنِۗ",
            id="Pemilik hari Pembalasan.",
        ),
        Verse(
            ayah=5,
            ar="اِيَّاكَ نَعْبُدُ وَاِيَّاكَ نَسْتَعِيْنُۗ",
            id="Hanya kepada Engkaulah kami menyembah dan hanya kepada Engkaulah kami memohon pertolongan.",
        ),
        Verse(
            ayah=6,
            ar="اِهْدِنَا الصِّرَاطَ الْمُسْتَقِيْمَۙ",
            id="Bimbinglah kami ke jalan yang lurus,",
        ),
        Verse(
            ayah=7,
            ar="صِرَاطَ الَّذِيْنَ اَنْعَمْتَ عَلَيْهِمْ ەۙ غَيْرِ الْمَغْضُوْبِ عَلَيْهِمْ وَلَا الضَّاۤلِّيْنَ ࣖ",
            id="(yaitu) jalan orang-orang yang telah Engkau beri nikmat, bukan (jalan) mereka yang dimurkai dan bukan (pula jalan) orang-orang yang sesat.",
        ),
    ],
)


def surah_filename(surah: Surah) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", surah.surah_name.lower()).strip("_")
    return f"{surah.surah_number:03d}_{slug}.brf"


def _fetch_from_equran(surah_number: int, timeout: int = DEFAULT_TIMEOUT) -> Surah:
    url = EQURAN_URL.format(surah_number=surah_number)
    response = requests.get(url, timeout=timeout)
    response.raise_for_status()
    payload = response.json()
    data = payload["data"]
    verses = [
        Verse(
            ayah=int(item["nomorAyat"]),
            ar=str(item["teksArab"]).strip(),
            id=str(item["teksIndonesia"]).strip(),
        )
        for item in data["ayat"]
    ]
    return Surah(
        surah_number=int(data["nomor"]),
        surah_name=str(data["namaLatin"]).strip(),
        verses=verses,
    )


def _fetch_from_alquran_cloud(surah_number: int, timeout: int = DEFAULT_TIMEOUT) -> Surah:
    url = ALQURAN_CLOUD_URL.format(surah_number=surah_number)
    response = requests.get(url, timeout=timeout)
    response.raise_for_status()
    payload = response.json()
    editions = payload["data"]
    if len(editions) < 2:
        raise ValueError(f"Unexpected alquran.cloud response for surah {surah_number}")
    ar_edition, id_edition = editions[0], editions[1]
    verses = [
        Verse(
            ayah=int(ar_item["numberInSurah"]),
            ar=str(ar_item["text"]).strip(),
            id=str(id_item["text"]).strip(),
        )
        for ar_item, id_item in zip(ar_edition["ayahs"], id_edition["ayahs"], strict=True)
    ]
    return Surah(
        surah_number=int(ar_edition["number"]),
        surah_name=str(ar_edition["englishName"]).strip(),
        verses=verses,
    )


def fetch_surah(
    surah_number: int,
    cache_dir: Path = Path("data/raw"),
    offline_sample: bool = False,
) -> Surah:
    if not 1 <= surah_number <= 114:
        raise ValueError(f"surah_number must be between 1 and 114, got {surah_number}")

    cache_path = cache_dir / f"surah_{surah_number:03d}.json"
    if cache_path.exists():
        raw = json.loads(cache_path.read_text(encoding="utf-8"))
        return Surah.from_dict(raw)

    if offline_sample:
        if surah_number != 1:
            raise ValueError(
                f"Offline sample is only available for Surah 1 (Al-Fatihah), got {surah_number}"
            )
        return OFFLINE_AL_FATIHAH

    errors: list[str] = []
    surah: Surah | None = None
    for fetcher in (_fetch_from_equran, _fetch_from_alquran_cloud):
        try:
            surah = fetcher(surah_number)
            break
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{fetcher.__name__}: {exc}")

    if surah is None:
        raise RuntimeError(
            f"Failed to fetch surah {surah_number} from all sources: {'; '.join(errors)}"
        )

    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(
        json.dumps(surah.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return surah
