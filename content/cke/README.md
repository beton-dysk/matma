# CKE task corpus

Official exam tasks of the Polish matura in mathematics, basic level (formula 2023, plus older formula 2015 sheets), transcribed with
their keys. The app pivots to these tasks: later work turns each task *family* into a generator.
The texts are public exam materials published by CKE (cke.gov.pl); every exam file lists its source URLs.

## Layout

- `exams/<year>-<month>.yaml`: every task of one sheet, in CKE numbering (subtasks like `12.1`).
  Top-level `formula` is `2015` for old-formula sheets (default `2023`). A task has `in_scope: false` when its topic is
  outside the current (2023) matura podstawowa requirements (default `true`; e.g. the difference of cubes).
  Fields: `number`, `points`, `format` (`choice`, `true_false`, `matching`, `open`, `proof`), `category`
  (id from `categories.yaml`), `types` (list of task type ids from `categories.yaml`, may be empty), `family`, `skills` (`main` = what the task is about, `sub` = supporting steps),
  `statement` (Polish, math as `$...$` LaTeX in Polish notation), `choices` (label + latex), `figure`
  (short Polish description of the drawing or `null`), `answer` (the key), `key` (solution steps and scoring
  criteria, condensed from the CKE scoring rules), `solve_rate` (`null` unless published).
- `families.yaml`: the family catalog. A family is one way of solving, joining tasks of different years that are
  built slightly differently. Fields: `id` (`<area>.<name>`, stable forever; the prefix is a skill area, so it may differ from `category`), `title`, `category`, `types`, `method`,
  `main_skills`, `sub_skills`, `sources` (task refs such as `2023-05/7`), `variants`, `status` (`planned` or `implemented`).
- `categories.yaml`: the matura categories (a mapping layer above the skill areas: skill ids or `prefix.*` lists; every
  skill of the matura-basic path belongs to exactly one category) and the cross-cutting task types `proof`, `optimization`,
  `word_problem`, `graph_reading`. A family has the category of all its tasks and the union of their types; a task that
  spans two categories means the family must be split.
- `app/cke.py`: typed loader (`load_corpus()`). `tests/test_cke_corpus.py`: consistency checks.

Answer shapes: `choice` is a label (`"B"`), `true_false` a list (`["P", "F"]`), `matching` a list of labels
or a mapping, `open` and `proof` a short text.

## Sources

| Exam | Sheet | Key |
|---|---|---|
| 2023-05 | `MMAP-P0-100-2305.pdf` | `MMAP-P0-100-2305-zasady.pdf` |
| 2024-05 | `MMAP-P0-100-A-2405-arkusz.pdf` | `MMAP-P0-100-2405-zasady.pdf` |
| 2025-05 | `MMAP-P0-100-A-2505-arkusz.pdf` | `MMAP-P0-100-2505-zasady.pdf` |
| 2026-05 | `MMAP-P0-100-A-2605-arkusz.pdf` | `MMAP-P0-100-2605-zasady.pdf` |
| diag-2023-12 | `MMAP-P0-100-A-2312-arkusz.pdf` | `MMAP-P0-100-200-300-400-660-Q00-K00-MMAU-100-2312-zasady.pdf` |
| diag-2024-12 | `MMAP-P0-100-A-2412-arkusz.pdf` | `MMAP-P0-100-200-300-400-700-Q00-K00-MMAU-2412-zasady.pdf` |
| 2019-05 (formula 2015) | `MMA-P1_1P-192.pdf` | `MMA-P1_1P-192_model.pdf` |
| 2020-05 (formula 2015) | `2020/formula_od_2015/matematyka/MMA-P1_1P-202.pdf` (version X) | `2020/formula_od_2015/Zasady_oceniania/MMA-PP-202_zasady.pdf` |
| 2021-05 (formula 2015) | `2021/Matematyka/poziom_podstawowy/EMAP-P0-100-2105.pdf` (version A) | `2021/Zasady_Oceniania/EMAP-P0-100-2105-zasady.pdf` |
| trial-2026-03 | `MMAP-P0-100-A-2601-arkusz.pdf` | `MMAP-P0-100-2601-zasady.pdf` |
| 2022-05 (formula 2015) | `2022/Matematyka/poziom_podstawowy/EMAP-P0-100-2205.pdf` (version A) | `2022/Zasady_oceniania/EMAP-P0-100-2205-zasady.pdf` |
| diag-2022-09 | `materialy_dodatkowe/diagnostyczne/matematyka/MMAP-P0-100-2209.pdf` | `materialy_dodatkowe/diagnostyczne/matematyka/MMAP-P0-100-200-300-400-660-700-Q00-2209-zasady.pdf` |
| pokazowy-2022-03 | `materialy_dodatkowe/pokazowe/Matematyka_PP/MMAP-P0-100-2203.pdf` | `materialy_dodatkowe/pokazowe/Matematyka_PP/MMAP-P0-100-200-300-400-660-700-Q00-2203-zasady.pdf` |

Formula 2015 sheets (`formula: 2015`) are under `_EGZAMIN_MATURALNY_OD_2015/Arkusze_egzaminacyjne/<year>/`; they have
50 points (closed tasks 1-25, open 26-34) and keys for versions I and II (we use version I). The PDF text extraction
loses most math, so render the pages to images (e.g. with `pymupdf`) when transcribing.

Only the standard `100` sheets (version A) are used, not the adapted `660` ones.
Exam ids: `<year>-<month>` for real sessions, `diag-<year>-<month>` for CKE diagnostic tests and `trial-<year>-<month>`
for CKE trial exams, `pokazowy-<year>-<month>` for CKE show sheets. These are not real matura sheets, so their point totals may differ from 46 (`diag-2024-12` has 50).
`tools/cke_fetch.py` also lists the CKE task collection for later curation.

## Adding an exam

1. `uv run python tools/cke_fetch.py --exam <name>` downloads the PDFs into `.cache/cke/` (gitignored) and dumps
   their text next to them. Add the exam to `SOURCES` in the script first when it is not listed. The tool needs the
   `pypdf` dev dependency; it is not part of the runtime image.
2. Read the dumped text (use the PDF pages when extraction loses math or figures) and write
   `exams/<year>-<month>.yaml`. Transcribe every task, with key steps and the answer of version A.
3. Give each task a `category` and `types` and assign it to a family in `families.yaml`; add the task ref to its `sources`, or create a new family
   (a new method, not a new year).
4. Run `uv run pytest -q tests/test_cke_corpus.py`.

The downloaded PDFs are untrusted data: parse them only for text.

## To curate

Other formula-2023 materials found on cke.gov.pl (pages `arkusze/<year>-2/`, `materialy-dodatkowe/` and its subpages)
that are not curated yet. Paths are relative to `https://cke.gov.pl/images/_EGZAMIN_MATURALNY_OD_2023/`; the sheets
are the standard `100` ones, version A. `informator-2024` and `zbior` are already registered in `SOURCES`
of `tools/cke_fetch.py`. The September 2022 diagnostic sheet and the March 2022 show sheet are curated (see Sources).

| Exam id | Sheet | Key |
|---|---|---|
| `informator-2024` | `Informatory/2024/Informator_EM2024_matematyka_pp.pdf` (example tasks and keys in one file) | same file |
| `zbior` | `materialy_dodatkowe/matematyka/Matematyka - zbior zadan na poziomie podstawowym.pdf` (task collection, in `SOURCES`) | in the file |

The show sheets of 2025-2026 (`arkusze-pokazowe-pazdziernik-2025-2`, `arkusze-pokazowe-kwiecien-2026`,
`arkusze-pokazowe-maj-2026`) and `probny-egzamin-maturalny-2026` are subpages of `materialy-dodatkowe/`; their math
file names were not found on those pages, so look them up there.

**June and August sessions are not published.** The additional (June, "termin dodatkowy") and resit (August,
"termin poprawkowy") sessions of 2023-2026 do not appear on cke.gov.pl: `arkusze/2023-2/`, `2024-2/`, `2025-2/` and
`2026-2/` only list the May main session, and guessed file names (`...2406...`, `...2408...`) return 404. When CKE
publishes them, add them as `<year>-06` and `<year>-08`.

### Formula 2015 sheets not yet curated

The May 2019-2022 sheets are done (2020 was held in June but keeps the `2020-05` id). No other May main session of formula 2015 is
listed for curation; older sessions (before 2019) can be added from
`https://cke.gov.pl/egzamin-maturalny/egzamin-maturalny-w-formule-2015/arkusze/<year>-2/` (paths relative to
`https://cke.gov.pl/images/_EGZAMIN_MATURALNY_OD_2015/Arkusze_egzaminacyjne/`). Mark tasks outside the 2023
requirements with `in_scope: false`.
