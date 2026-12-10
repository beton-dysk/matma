"""Download official CKE exam PDFs into .cache/cke/ and dump their text for curation.

Dev-only tool (needs the `pypdf` dev dependency):

    uv run python tools/cke_fetch.py [--exam 2023-05 ...] [--no-text]

The PDFs are untrusted data: they are only parsed for text, never executed.
"""

from __future__ import annotations

import argparse
import sys
import urllib.request
from pathlib import Path

CACHE = Path(__file__).resolve().parent.parent / ".cache" / "cke"
USER_AGENT = "Mozilla/5.0 (compatible; matma-corpus-fetch)"

_BASE = "https://cke.gov.pl/images/_EGZAMIN_MATURALNY_OD_2023/Arkusze_egzaminacyjne"

_MD = "https://cke.gov.pl/images/_EGZAMIN_MATURALNY_OD_2023/materialy_dodatkowe"
_PR = "https://cke.gov.pl/images/_EGZAMIN_MATURALNY_OD_2015/Probny/2024/Matematyka/poziom_podstawowy"

_F15 = "https://cke.gov.pl/images/_EGZAMIN_MATURALNY_OD_2015/Arkusze_egzaminacyjne"

# name -> list of (file name, url). The May main sessions 2023-2026 and the diagnostic/trial sheets below are curated
# (2024-06 etc.: CKE does not publish June/August sheets of formula 2023; see content/cke/README.md).
SOURCES: dict[str, list[tuple[str, str]]] = {
    "2023-05": [
        ("arkusz.pdf", f"{_BASE}/2023/Matematyka/poziom_podstawowy/MMAP-P0-100-2305.pdf"),
        ("zasady.pdf", f"{_BASE}/2023/Matematyka/poziom_podstawowy/MMAP-P0-100-2305-zasady.pdf"),
    ],
    "2024-05": [
        ("arkusz.pdf", f"{_BASE}/2024/Matematyka/poziom_podstawowy/MMAP-P0-100-A-2405-arkusz.pdf"),
        ("zasady.pdf", f"{_BASE}/2024/Matematyka/poziom_podstawowy/MMAP-P0-100-2405-zasady.pdf"),
    ],
    "2025-05": [
        ("arkusz.pdf", f"{_BASE}/2025/Matematyka/poziom_podstawowy/MMAP-P0-100-A-2505-arkusz.pdf"),
        ("zasady.pdf", f"{_BASE}/2025/zasady_oceniania/MMAP-P0-100-2505-zasady.pdf"),
    ],
    "2026-05": [
        ("arkusz.pdf", f"{_BASE}/2026/Matematyka/poziom_podstawowy/MMAP-P0-100-A-2605-arkusz.pdf"),
        ("zasady.pdf", f"{_BASE}/2026/Matematyka/poziom_podstawowy/MMAP-P0-100-2605-zasady.pdf"),
    ],
    "2020-05": [
        ("arkusz.pdf", f"{_F15}/2020/formula_od_2015/matematyka/MMA-P1_1P-202.pdf"),
        ("zasady.pdf", f"{_F15}/2020/formula_od_2015/Zasady_oceniania/MMA-PP-202_zasady.pdf"),
    ],
    "2021-05": [
        ("arkusz.pdf", f"{_F15}/2021/Matematyka/poziom_podstawowy/EMAP-P0-100-2105.pdf"),
        ("zasady.pdf", f"{_F15}/2021/Zasady_Oceniania/EMAP-P0-100-2105-zasady.pdf"),
    ],
    "2022-05": [
        ("arkusz.pdf", f"{_F15}/2022/Matematyka/poziom_podstawowy/EMAP-P0-100-2205.pdf"),
        ("zasady.pdf", f"{_F15}/2022/Zasady_oceniania/EMAP-P0-100-2205-zasady.pdf"),
    ],
    "pokazowy-2022-03": [
        ("arkusz.pdf", f"{_MD}/pokazowe/Matematyka_PP/MMAP-P0-100-2203.pdf"),
        (
            "zasady.pdf",
            f"{_MD}/pokazowe/Matematyka_PP/MMAP-P0-100-200-300-400-660-700-Q00-2203-zasady.pdf",
        ),
    ],
    "diag-2022-09": [
        ("arkusz.pdf", f"{_MD}/diagnostyczne/matematyka/MMAP-P0-100-2209.pdf"),
        ("zasady.pdf", f"{_MD}/diagnostyczne/matematyka/MMAP-P0-100-200-300-400-660-700-Q00-2209-zasady.pdf"),
    ],
    "diag-2023-12": [
        ("arkusz.pdf", f"{_MD}/diagnostyczne_12_23/matematyka/MMAP-P0-100-A-2312-arkusz.pdf"),
        ("zasady.pdf", f"{_MD}/diagnostyczne_12_23/matematyka/MMAP-P0-100-200-300-400-660-Q00-K00-MMAU-100-2312-zasady.pdf"),
    ],
    "diag-2024-12": [
        ("arkusz.pdf", f"{_PR}/MMAP-P0-100-A-2412-arkusz.pdf"),
        ("zasady.pdf", f"{_PR}/MMAP-P0-100-200-300-400-700-Q00-K00-MMAU-2412-zasady.pdf"),
    ],
    "trial-2026-03": [
        ("arkusz.pdf", f"{_MD}/probny_egzamin/2026_marzec/Matematyka/MMAP-P0-100-A-2601-arkusz.pdf"),
        ("zasady.pdf", f"{_MD}/probny_egzamin/2026_marzec/Matematyka/MMAP-P0-100-2601-zasady.pdf"),
    ],
    "informator-2024": [
        (
            "informator.pdf",
            "https://cke.gov.pl/images/_EGZAMIN_MATURALNY_OD_2023/Informatory/2024/Informator_EM2024_matematyka_pp.pdf",
        ),
    ],
    "zbior": [
        (
            "zbior-zadan.pdf",
            "http://cke.gov.pl/images/_EGZAMIN_MATURALNY_OD_2023/materialy_dodatkowe/matematyka/"
            "Matematyka%20%E2%80%93%20zbior%20zadan%20na%20poziomie%20podstawowym.pdf",
        ),
    ],
}


def download(url: str, dest: Path) -> bool:
    if dest.exists() and dest.stat().st_size > 0:
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            dest.write_bytes(resp.read())
    except OSError as exc:
        print(f"  FAILED {url}: {exc}", file=sys.stderr)
        return False
    return True


def dump_text(pdf: Path) -> Path:
    from pypdf import PdfReader  # dev dependency, imported lazily

    out = pdf.with_suffix(".txt")
    reader = PdfReader(str(pdf))
    parts = [f"=== page {i} ===\n{page.extract_text() or ''}" for i, page in enumerate(reader.pages, 1)]
    out.write_text("\n".join(parts), encoding="utf-8")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--exam", action="append", choices=sorted(SOURCES), help="default: 2023-05 and 2024-05")
    parser.add_argument("--no-text", action="store_true", help="download only")
    args = parser.parse_args()

    failed = 0
    for exam in args.exam or ["2023-05", "2024-05"]:
        print(exam)
        for name, url in SOURCES[exam]:
            dest = CACHE / exam / name
            if not download(url, dest):
                failed += 1
                continue
            msg = f"  {dest.relative_to(CACHE.parent.parent)}"
            if not args.no_text:
                msg += f" -> {dump_text(dest).name}"
            print(msg)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
