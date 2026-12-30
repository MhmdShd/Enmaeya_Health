# Filtering rules: Health

A report must pass every rule below. If one rule clearly fails, remove it. If a rule can't be decided, mark the report yellow for a person to check.

## 1. Date

- Keep reports published in 2018 or later.
- Use the publication date, not years mentioned in the title or text. "Agenda 2030" and "Vision 2040" are not dates.
- If there is no clear date, mark it yellow.

## 2. Language

- Keep reports in Arabic, English or both.
- Remove reports in any other language.

## 3. Geography

- **Keep:** global reports and reports with no country focus.
- **Keep:** anything about the MENA region or a MENA country.
- **Keep:** anything about low- and middle-income countries.
- **Other high-income countries, or Europe:** keep only if the report offers something other countries can use, such as a method, toolkit, framework, comparison or clear lessons.

Examples:

- *Health at a Glance: Latin America and the Caribbean*: keep.
- *A New Benchmark for Mental Health Systems*: keep, because other countries can use it.
- A health system review of one high-income country, or a Europe-only report with no wider lessons: remove.

## 4. Document type

**Keep**

- Reports, policy studies and policy briefs
- Statistical reports and series
- Evaluations
- Toolkits, guidelines and frameworks

**Remove**

- Newsletters, agendas and meeting minutes
- Press releases, speeches, factsheets and brochures
- Board decisions, templates, terms of reference and concept notes
- Event and webinar pages
- Situation reports and other regular operational updates
- Journal articles, conference papers, blogs and commentary

Extra checks for health sources:

- Remove situation reports, flash updates, health cluster bulletins, dashboards and maps, such as WHO's *Emergency in Ukraine: external situation report #17*.
- Remove population movement and displacement updates that come out weekly or monthly.
- Remove journal articles. File names such as `fpubh-13-1653111` or `1-s2.0-S2772707626000597-main` are usually journal articles.
- Remove single chapters and info sheets when the full report is available.

## 5. Sector: Health

**Belongs here**

- Health systems, hospitals, health workers and primary care
- Health financing and health insurance
- Infectious diseases, vaccines and pandemics
- Chronic diseases, such as cancer, diabetes and heart disease
- Mental health
- Maternal, newborn, child and reproductive health
- Nutrition and malnutrition
- Medicines and medical technology, including AI in health
- Health in crises and conflict
- Health effects of pollution, climate and heat, when the focus is on patients or health services

**Belongs in another sector**

- Economic effects of COVID-19 or conflict, jobs, trade and poverty: Economics
- Food prices and farm trade: Economics
- Water, energy, climate and pollution with no health focus: Environment
- Schools and training, including education in crises: Education
- Displacement, migration, security, human rights, gender and general humanitarian aid with no health focus: not health, so mark yellow

A good report in the wrong sector is moved, not removed. If a topic fits two sectors, use the report's main subject.

Mentioning COVID-19 or a crisis does not make a report a health report. The main subject must be people's health or health services.

## 6. Clean-up

- Remove exact duplicate files.
- Remove files with no readable text.
- If a report also has a summary or short version, keep the full report.
- Never delete permanently. Move removed files to a `to_delete` folder.

## For a single-year list (such as 2026)

- Keep reports published that year.
- Leave out reports about an earlier year. For example, a "2025 Annual Report" published in 2026 does not go in the 2026 list.
- Reports using older health data still count if they were published that year and are not about one earlier year.

## Notes for the automatic review

These notes were added for `review.py`. They say how to apply the rules above to a list of titles and
descriptions. Edit them like any other rule.

- **Date:** already checked by the program. Do not judge it.
- **Clean-up and single-year list:** these are about the files, not this list. Do not apply them.
- **Language:** judge the language of the report from its title. An English page about a report does not
  prove that the report is in English when the title is in another language.
- **Missing document type:** normal for OECD, HRW, IOM and UNDP. It is not a reason for "unclear": treat the
  publication as a report unless the title, description or link shows it is something on the remove list.
- **Working papers** from OECD, the World Bank and ESCWA count as policy studies.
- **ReliefWeb types:** "News and Press Release", "Situation Report", "Infographic", "Map" and "Appeal" are on the
  remove list. "Analysis", "Assessment", "Manual and Guideline" and "Evaluation and Lessons Learned" pass.
- **WHO types:** "Governing bodies documentation" fails, like board decisions. "Meeting report" is unclear, unless
  the title or description shows guidance or findings that stand on their own.
- **EMPHNET "Research"** lists journal papers: they fail. EMPHNET annual reports are reports.
- **Caritas and Amel** mostly publish stories and news: they fail, unless the text shows a report.
- **Summaries and short versions** of a longer report: unclear, so a person can check that the full report is in
  the list. A policy brief that stands on its own passes.
