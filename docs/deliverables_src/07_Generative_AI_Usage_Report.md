# 1. Summary and responsibility statement

Generative AI was used **extensively** in this project: an AI coding agent
produced the large majority of the source code, documentation, figures and
deliverables, starting from a detailed instruction written by the team. This
report states precisely what was done, how the outputs were verified, which
errors were found, and what remains the team's responsibility.

* **AI is an assistance tool.** The team remains responsible for the final
  implementation, for every claim made in the deliverables and for the
  answers given during the evaluation.
* **Source of this report.** It is compiled from `docs/DEVELOPMENT_LOG.md`, a
  log written *during* the development session (entries 1–10). No prompt,
  tool or verification activity is listed here unless it actually happened.
* **Disclosure.** This report itself was drafted by the same AI agent from that
  log; the team must review it (§ 9) before submission.

# 2. Generative AI tools used

| Tool | Provider | Version / model | Interface | Used for |
|---|---|---|---|---|
| Claude Code | Anthropic | Claude Sonnet 5.5 (`claude-sonnet-5-5`) | VS Code extension, agentic mode (reads/writes files, runs commands) | Everything listed in § 3 |

**No other generative AI tool** (ChatGPT, Copilot, Gemini, image generators…)
was used in the recorded session. The application itself contains **no**
generative AI: the chat assistant is deterministic and rule-based.

Non-AI tools driven by the agent: Python 3.14, Node.js 26 (portable download,
checksum verified), pytest, Vitest, TypeScript, Vite, Docker, `pdftotext`,
Microsoft Edge (headless screenshots and HTML→PDF), Microsoft PowerPoint (PPTX→PDF
export), Matplotlib, python-pptx, PyMuPDF.

# 3. Tasks assisted by AI

| AI Tool | Task | Example Prompt | AI Contribution | Human Verification |
|---|---|---|---|---|
| Claude Code | Reading IEA ch. 6 and the Accenture report; research analyses | Master instruction § 2: "Read the COMPLETE Chapter 6 … Cite the document title and page number … Do not invent statistics" | Extracted text with `pdftotext`, read both documents fully, wrote the three `docs/research` files with page citations | Automated: page offset checked (printed = PDF − 1). **Team: verify every citation against the PDFs (§ 9).** |
| Claude Code | Architecture and technology choices | Master instruction § 4 (stack) and § 12 (structure) | Designed the layered FastAPI/React architecture and data model | Team review required |
| Claude Code | Synthetic data generator and cleaning | § 5 Module A: "Generate at least 100 simulated consumers, 30 days …" | Wrote generator, cleaning rules, CSV import | 11 data tests; AI inspection of removed readings (found a bug, § 6) |
| Claude Code | Features, K-Means, labels | § 5 Module B: "Labels must be derived from actual cluster characteristics" | Wrote features, k-selection rule, Hungarian label assignment, ARI validation | 10 ML tests; checks on seeds 42 and 7 |
| Claude Code | No-wire recommendation engine, baselines | § 5 Module C: "Distinguish between energy reduction and load shifting" | 11 rules, savings formulas, baselines (comparable days, adjustment, control group) | 17 DR tests; screenshot review (found staggering error, § 6) |
| Claude Code | Campaigns, tariffs, impact, chat | § 5 Modules D–G | Targeting, simulation, measurement, 5 tariffs, chat intents | 11 tariff + 26 API tests; web vs CLI consistency check |
| Claude Code | REST API, security, Docker | § 4, § 11 | 31 endpoints, API key, validation, Dockerfile/Compose | API tests incl. 401/404/422; Docker run → healthy |
| Claude Code | React dashboard (9 pages) | § 6 "Create a professional, modern energy-management dashboard" | All frontend code; palette validated with a colour-vision script | 8 Vitest tests; headless screenshots inspected |
| Claude Code | Tests | § 10 "Never report tests as successful unless they have actually been executed" | 75 pytest + 8 Vitest tests | Executed in the session and on a fresh clone |
| Claude Code | Documentation and deliverables | § 9 Deliverables 1–7 | README, guides, technical report, demo script, team plan, presentation, this report, figures | Commands of the installation guide executed on a fresh clone; **team review required** |

# 4. The prompt(s)

The whole session was driven by **one instruction written by the team**, the
"MASTER PROJECT INSTRUCTION: DEMAND RESPONSE (DR) SOLUTION" (≈ 15 sections:
context, document study, objectives, architecture, seven functional modules,
UI, case studies, team organisation, seven deliverables, testing, security,
repository structure, workflow, quality expectations, way of working). Key
excerpts actually used:

* "Do not stop at generating a plan or a prototype screenshot. Build the actual
  working solution and produce ALL required deliverables."
* "Do not invent statistics or case studies … Cite the document title and page
  number whenever using a specific finding."
* "Do not count shifted energy as total energy savings."
* "Use configurable illustrative prices rather than claiming they represent
  official Tunisian electricity tariffs."
* "Never claim that a tool was used if it was not. Never invent prompts or
  validation activities. Maintain an actual development log."

There were **no further prompts** in the recorded session: subsequent decisions
(e.g. clustering rule, colour palette, bug fixes) were taken autonomously by the
agent, as the instruction requested ("Do not ask me to approve every minor
technical decision. Make reasonable engineering decisions, document them").

# 5. AI-generated versus team-written content

| Artefact | Origin |
|---|---|
| Project brief / master instruction | Written by the team |
| Choice of references (IEA, Accenture) and of the project topic | Course / team |
| All backend and frontend source code, tests, Docker files | AI-generated (Claude Code) |
| `docs/research/*`, `docs/TEAM_WORK_DISTRIBUTION.md`, `docs/LIVE_DEMO_SCRIPT.md`, `README.md` | AI-generated |
| `docs/DEVELOPMENT_LOG.md` | AI-written during the session (factual log) |
| Diagrams, charts, screenshots, presentation, PDF documents | AI-generated with scripts in `scripts/` |
| Team member names | Provided by the team |
| Role assignment, human review records (§ 9), GitHub URL | **To be completed by the team** |

Any modification the team makes after this session must be added to the
development log and reflected here.

# 6. Verification, errors and incorrect AI outputs

## 6.1 Verification procedures actually performed
1. **Automated tests** written and executed: 75 backend tests (data, ML, DR,
   tariffs, API), 8 frontend tests; TypeScript type checking; production build.
2. **Fresh-clone validation**: every command of the installation guide run on a
   new clone (all passed; two documentation issues fixed).
3. **Consistency check**: web application and command-line pipeline produce
   identical campaign results.
4. **Visual inspection**: screenshots of all pages captured with headless Edge
   and inspected by the agent.
5. **Colour accessibility**: chart palettes checked with a colour-vision
   validator script.
6. **Source check**: citations taken from text extracted page by page; page
   offset of the IEA PDF verified.

## 6.2 Errors made by the AI and found during the session

| # | Error / incorrect output | How it was detected | Correction |
|---|---|---|---|
| 1 | Clustering picked k = 8 on an almost flat silhouette curve | Agent's own result inspection | Documented parsimony rule (k = 6) |
| 2 | Greedy labelling gave a residential cluster the label "Continuous baseload consumers" | Result inspection | Hungarian assignment, rule weights revised |
| 3 | Unjustified "× 1.5" factor in the first flexibility formula | Self-review before testing | Removed; formula documented |
| 4 | Restaurants received no recommendation | Per-archetype test run | "Back-of-house" rule added |
| 5 | Runtime error (pandas `where` with a row mask) | Smoke test | Fixed |
| 6 | Staggering rule reported energy as "shifted" although energy-neutral (would inflate totals) | Screenshot review | Fixed + regression test |
| 7 | Accessibility bug: navigation label on the wrong element | Frontend test failure | Fixed in the component |
| 8 | Test-setup error (no automatic cleanup) | Frontend test failure | Config fixed |
| 9 | Empty charts in screenshots (animations) | Visual inspection | Animations disabled |
| 10 | Test not matching the documented k-selection fallback | Test failure | Test corrected (code was right) |
| 11 | **Cleaning removed 5 legitimate EV-charging readings** | Agent checked each removed value while writing the report | Rule changed + regression test; all results and documents regenerated |
| 12 | Event-day choice differed between CLI and web UI | Consistency check | Shared function |
| 13 | `.env.example` relative DB path; Vite `localhost` vs `127.0.0.1` | Fresh-clone validation | Fixed / documented |
| 14 | One intermittent frontend test timeout | Repeated runs | Timeouts increased; reported, not hidden |

## 6.3 Possible hallucinations and how they were controlled
* **Statistics and case studies.** Only figures printed in the PDFs' text are
  quoted, with page numbers; figure values that could not be read reliably from
  the PDF text (e.g. shares in IEA Fig. 6.3) are explicitly *not* quoted. A
  remaining risk is a mis-attributed number or page: hence the mandatory team
  citation check (§ 9).
* **Behavioural parameters** (participation probabilities, flexible fractions)
  are **not** from the sources; they are labelled as illustrative assumptions
  everywhere.
* **CO₂**: the agent deliberately did *not* derive a grid emission factor from
  the IEA's coal→nuclear example (p.157), which would have been a misuse.
* **Tariffs**: illustrative EUR values; no claim about Tunisian or other real
  tariffs.
* **No real-world savings** are claimed: all results are labelled simulated.

# 7. Limitations of AI-generated content
* The agent can be confidently wrong; six of the fourteen errors above would not
  have been visible without targeted checks.
* Tests written by the same agent that wrote the code can share its blind spots
  (error 11 was not caught by the original tests).
* Text extraction from PDFs loses figure content and layout.
* The design choices (assumption values, label rules, UI) reflect the agent's
  judgement; they must be understood and defended by the team.
* Large volumes of generated text can hide inaccuracies: reviewers should focus
  on numbers, citations and claims of verification.

# 8. Measures taken to ensure accuracy and responsibility
* Factual development log maintained throughout the session.
* Every number in the documents comes from a script output (pipeline,
  screenshots, test runs) and was regenerated after each correction.
* Explicit labels: synthetic data, illustrative prices, simulated results.
* Honest reporting of failures (including the intermittent test).
* Final decisions on submission content remain with the team (§ 9).

# 9. Team review record (to be completed by the team before submission)

The following human checks are **required**; they were *not* performed by the
AI and must not be reported as done until a team member has done them.

| Check | Responsible member | Date | Result / comments |
|---|---|---|---|
| Every IEA/Accenture citation and page number checked against the PDFs | | | |
| Application installed and run by each member | | | |
| Tests executed by a team member | | | |
| Demo rehearsed (including fallback) | | | |
| Assumptions in `core/domain.py` understood and accepted | | | |
| Presentation and documents reviewed (numbers, wording) | | | |
| Roles assigned in `TEAM_WORK_DISTRIBUTION.md`, GitHub URL added | | | |
