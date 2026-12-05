# Steering Ladder: Unemployment Dashboard

> Work top-down, one rung at a time. Each rung must follow from the one above it. Keep each rung to 1–3 sentences.

## 1. Problem
_What's wrong or missing, and for whom?_

Headline economic and unemployment metrics (like U-3) measure narrow labor-market activity rather than human economic well-being, hiding people who stop searching, are underemployed, work low-quality jobs, or are unsheltered and unrepresented in household surveys. For everyday people trying to understand the true state of unemployment, there is no clear, outcomes-focused view that separates real economic security and meaningful opportunity from flattering averages and convenient economic metrics. Without bringing public employment, hiring, income, affordability, and homelessness data together honestly—with their limitations visible—a declining unemployment rate can easily be mistaken for improving lives and an improving job market.

## 2. Vision
_What does the world look like once it's solved?_

Everyday people can look at a single, trustworthy place and immediately see whether people are actually finding meaningful work, affording basic needs, and living with financial stability—without being misled by a single headline rate. Politicians and corporations can no longer hide behind a rosy headline unemployment rate while millions want work, are stuck in underpaid or under-skilled jobs, or fall off the map entirely. Everyday people aren't gaslit by "the economy is great" narratives that clash with their lived reality, and public pressure and policy actually target real human outcomes—meaningful work, financial stability, and basic security—instead of gaming convenient metrics.

## 3. Mission
_What do we do so that, once done, the vision is real?_

Build and run an automated, public-facing economic well-being dashboard that replaces the single headline unemployment rate with an honest picture of real joblessness, underemployment, actual hiring—including factors such as homelessness and affordability, etc. By combining public datasets with their definitions, revisions, and coverage gaps kept explicitly visible, we give everyday people a clear, trustworthy view of whether society is actually doing well—not just whether economic activity looks good on paper.

## 4. Strategy
_The guiding policy: the approach we take and the approaches we explicitly don't. (Becomes `CLAUDE.md`.)_

- **We do:**
  - Measure economic well-being (outcomes) over economic activity (outputs) at the US national level—centering on everyone who wants a job (kept separate from immediate availability), underemployment, actual hiring vs. openings, real income/affordability, and separate homelessness data, while keeping official stats (like U-3) as a reference baseline.
  - Design a simple, minimal, editorial-quality UI organized around human questions—pleasant, calm, and effortless to read—showing counts alongside rates, distributions alongside averages, historical revisions, and explicit source definitions/coverage limitations at each series' native frequency and `observation_date` (using the latest stored observation for annual/quarterly data).
  - Run a low-maintenance, monthly automated static pipeline (Python + repo-committed DuckDB + GitHub Actions + Astro + static hosting), separating raw archived data from transformed tables, preserving revision history, and validating incoming data so failures are surfaced rather than shipped silently.
- **We don't:**
  - Let a single headline statistic (like U-3), advertised "ghost" openings, or low-quality employment masquerade as a healthy economy, or force-fit skill mismatch without a clean public US series.
  - Build a cluttered "cockpit" wall of charts, a dry government-style portal, or a generic AI/shadcn admin template—and never sacrifice readability for visual density.
  - Silently overwrite agency revisions, blend incompatible datasets or mixed cadences in calculations (like adding HUD homelessness counts into CPS survey numbers), or claim causation without evidence.
  - Use Streamlit, heavyweight infrastructure (Snowflake, Airflow, always-on servers), agent frameworks, or workflows that require recurring manual work.

## 5. Plan
_The ordered steps that carry out the strategy._

1. [Step 1]
2. [Step 2]
3. [Step 3]

## 6. State
_Where things actually stand right now, based on evidence (code, metrics, test results), not assumption._

[1–3 sentences]

---

## Understanding Test
_An ASCII diagram explaining the whole ladder so a 5-year-old would understand it. If it can't be drawn simply, simplify the ladder._

```text
[Problem] --> [Mission] --> [Vision]
                 |
            [Strategy] (how we play / how we don't)
                 |
              [Plan]   (step 1 -> step 2 -> ...)
                 |
              [State]  (where we are right now)
```

## Audit & Misalignments
_Check the whole ladder: where does the Plan not serve the Strategy? Where does State show drift from the Plan?_

- [None / list any gaps or drift]
