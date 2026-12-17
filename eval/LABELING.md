# Labeling rule

Written before labeling. Applied by Claude (Opus 5.5) to all pooled rows (`judge_labels.csv`). 

**The question for each row:** is this job a good fit for this person?
Relevance is one-directional (resume → job), not text similarity.

| Label | Meaning |
|---|---|
| **2** | Same job family, same seniority level, and the person holds every license/certification the job requires |
| **1** | Same job family and licenses held, but seniority is **one** level off |
| **0** | Anything else: different job family, seniority two or more levels off, or a required license/certification missing |

**Seniority ladder:** intern/new grad → junior (0–2 yrs) → mid (2–5) → senior (5–8) → staff/principal/director

**Not considered:** location, salary, remote vs on-site. Neither system receives that information, so judging it would penalize both for input they never had.

**Judgment calls** (decided once, applied to every similar row):
- A role needing skills the resume lacks is a different family, even if related: backend resume → full-stack job = 0 unless the posting is clearly backend-focused; full-stack resume → backend job can be 2.
- **J1 Level:** the title's level wins. Unleveled titles use the minimum years required: 0–1 junior, 2–4 mid, 5–7 senior, 8+ staff. Unleveled with no years stated → mid.
- **J2 Boundary:** exactly 5 years of experience → senior.
- **J3 Family = the resume's target role** (header/summary), not every past title. E.g. the ML engineer's past "Data Scientist" title doesn't make data-science jobs relevant; the nurse moving into data analytics gets 0 for RN jobs.
- **J4 Specialization:** a specialty the resume doesn't show is a different family (operations research, computer vision, GPU/TPU performance, firmware security, demand-gen vs lifecycle marketing).
- **J5 Management:** roles requiring people leadership the resume doesn't show → 0.
- **J6 Full-stack:** for backend-only or frontend-only resumes → 0 unless the posting is clearly backend- or frontend-leaning.
- **J7 Nursing:** RN specialties are one family unless the posting requires specific experience (e.g. "must have OR circulating experience" → 0). Charge nurse = one level up. PICU counted as ICU (resume has PALS); uncertain.
- **J8 Kitchen ladder:** commis/apprentice/cook/line cook = junior; chef de partie = mid; sous/junior sous/senior sous/2nd chef = senior; head/executive/deputy head = one above. When title and posting text disagree, the posting text wins.
- **J9 Trucking:** stated experience minimums that the resume meets = same level. Owner-operator-only postings → 0 (requires owning/leasing a truck as a business); postings that also accept company drivers → judged normally.

**Process:** read the resume in `eval/resumes/` first, then its rows. Labeling is blind: don't open `eval/out/pool_key.json`.

**Reported metrics:** strict precision@10 (only 2 counts as relevant) and lenient precision@10 (1 or 2 counts).
