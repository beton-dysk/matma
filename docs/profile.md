# Student profile: Bayesian skill mastery

`app/services/profile.py` answers two questions about one student:

1. Does the student know a category (area) of matura podstawowa?
2. When a task fails, is it the *main skill* of the task (e.g. arithmetic sequences) or a *sub skill* used on the way (e.g. factoring out) that needs work?

The model is per student. The pure functions (`initial_mastery`, `update`, `learn`, `replay`, `build_profile`, `expected_success`) take plain data; `student_profile(db, content, student_id)` is the database wrapper. It replays **all** attempts of the student in order on every call: cheap for one student, so nothing is stored (no migration; `migrations/001_init.sql` suffices). Compute the profile once per request and pass it around.

## State

`P(mastered)` per skill id, with independent skills. Skill ids come from `content/skills/`.

**Prior** (before any attempt), from the tutor checklist status:

| Status | Prior |
|---|---|
| `ok` | 0.9 |
| `learning` | 0.5 |
| `gap` | 0.1 |
| `unknown` | 0.3, nudged by the prerequisites |

An `unknown` skill with prerequisites starts at `0.3 × (1 − 0.5 × (1 − s))`, where `s = min(1, mean(prior of its prerequisites) / 0.9)`. Strong prerequisites keep 0.3; entirely weak ones halve it. Prerequisites are resolved in topological order, so the nudge propagates along chains. A checked skill ignores its prerequisites.

## Evidence: noisy-AND (DINA)

An attempt row has a problem snapshot (`main_skills`, `sub_skills`, `format`, `choices`; see `docs/architecture.md`), `correct`, `mistake_id` and `hints_used`. Old snapshots only have `skills`, which then all count as main skills. Snapshots with no skills are ignored.

A `parts` task (CKE 11.1, 11.2, ...) is not one observation: every **answered** part is its own observation with the skills of that part (the problem's skills when the part has none), the correctness of that part, the hints of the attempt and the guess rate of the part's format. Skipped parts give no evidence. The part correctness is recomputed from the stored snapshot and raw answer (`attempts_from_row`). `matching` and `proof` stay one observation, correct only for full marks; a tutor review of a proof updates `attempt.correct`.

The task *requires* all its skills (main and sub). With `slip` and `guess`:

- `P(correct | all required skills mastered) = 1 − slip`, with slip 0.1 (0.2 when hints were used);
- `P(correct | at least one unmastered) = guess`, with guess `1 / number of choices` for `choice` (0.25 without choices), 0.5 for `true_false`, 0.05 for `open` and anything else.

The update is **exact**: the joint over the task's skills is enumerated (2^n states, independent priors), weighted by the likelihood, and the marginals are kept. A bigger guess rate makes a wrong answer less informative: a failure in a choice task lowers mastery less than the same failure in an open task.

At most 8 skills are enumerated (`MAX_JOINT`). A longer task merges the overflow skills into one group "all mastered" (prior = product). The group is exact; its members are recovered from `P(skill) = P(group) + (1 − P(group)) · x`.

### Mistake evidence

When a wrong answer matches a registered mistake (`mistakes.register(id, name, *skills)`) whose skill is in the task, the likelihood is multiplied by

- 0.5 if at least one skill of the mistake is unmastered,
- 0.05 otherwise.

This is how a sub skill gets the blame instead of the main skill: for a prior of 0.7 for both, failing with the "added exponents" mistake (a sub skill) leaves the main skill near 0.65 and drops the sub skill below 0.2. Without a mistake the failure is spread, the weaker skill taking more of it. Correct answers and mistakes of skills outside the task add no evidence.

### Learning

After each attempt a BKT transition applies to the involved skills: `p ← p + (1 − p) · 0.1`. Forgetting is not modelled.

## Blame and `to_improve`

A failed attempt hands out one unit of **blame** among its skills, in proportion to how much each skill's mastery fell. The profile keeps, per skill: mastery, attempts it took part in (`evidence`), failed attempts it took part in, and total blame (split into blame as a main and as a sub skill).

`to_improve` lists skills with blame ≥ 0.5, at least 2 failed attempts and mastery < 0.7, ranked by `(1 − mastery) × blame`. Each item has:

- `role`: `sub` when the skill was blamed more as a sub skill, else `main`;
- `mains`: for a sub skill, the main skills of the tasks it was blamed in;
- `main_fine`: a sub skill whose main skills all have mastery ≥ 0.6. The tutor page flags it: practise the sub skill itself (e.g. factoring out), not the main topic (e.g. sequences).

## Categories

A category is an entry of `content/cke/categories.yaml` (a mapping layer above the skill areas: `func` is split into `func_props`, `func_linear`, `func_quadratic` and `func_other`; the primary-school `sp.*` skills belong to the category of their topic). Its mastery is the mean over its skills in the `matura-basic` path (basic scope) **weighted by evidence**; without evidence it is the mean prior. The page shows the ~90% margin (`1.64 × sd` of the weighted mean, treating skills as independent). A category with fewer than 5 attempts is shown as "za mało danych".

## Task types

The cross-cutting types `proof`, `optimization`, `word_problem` and `graph_reading` (same file) are aggregated from the attempts: an attempt has the types of its family (`family_id` of the snapshot, looked up in `content/cke/families.yaml`; none for a family outside the catalog). The mastery of a type is the mean over the skills of its attempts, weighted by how many of those attempts each skill took part in, with the same ~90% margin and the same "za mało danych" threshold. A type without attempts shows "brak prób". `Profile.types` holds them.

## Where it is used

- **Tutor page** `/uczniowie/{id}/profil`: categories and task types with bars (the type links to `/generator?uczen=ID&typ=TYPE`), `to_improve` with a link to the generator focused on the skill (`/generator?uczen=ID&umiejetnosc=SKILL`: the families practising it come first), per skill details.
- **Student portal** `/u/{token}/profil`: strengths (mastery ≥ 0.8 after ≥ 2 attempts), up to 3 weaknesses and the categories and task types with enough data.
- **Training** (`app/services/training.py`): each family of the chapter gets the expected success `P = Π mastery(required skills) · (1 − slip) + (1 − Π) · guess`, averaged over its formats. Its weight is `1 / (|P − 0.7| + 0.15)`, doubled when a main or sub skill is in `to_improve`, and divided by `1 + 0.5 · |difficulty − level|`. The family is drawn randomly by these weights; recently seen problems are still avoided.
- **Status suggestions** (`app/services/results.py`): `ok` when mastery ≥ 0.85 after ≥ 3 attempts, `gap` when mastery ≤ 0.25 after ≥ 4 attempts. A dismissed suggestion returns only after 3 more attempts on the skill still satisfy the rule. The tutor accepts or dismisses; statuses never change automatically.

## Parameters

All constants are at the top of `profile.py`, `training.py` and `results.py`.
