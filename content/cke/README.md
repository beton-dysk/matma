# CKE task corpus

Official exam tasks of the Polish matura in mathematics, basic level (formula 2023), transcribed with
their keys. The app pivots to these tasks: later work turns each task *family* into a generator.
The texts are public exam materials published by CKE (cke.gov.pl); every exam file lists its source URLs.

## Layout

- `exams/<year>-<month>.yaml`: every task of one sheet, in CKE numbering (subtasks like `12.1`).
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

Only the standard `100` sheets (version A) are used, not the adapted `660` ones.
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
