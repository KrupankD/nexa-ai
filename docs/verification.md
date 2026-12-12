# Verification record

The backend tests ran on Python 3.12.16 against temporary SQLite databases. The frontend was built with Node 24.24.0 and Vite 6.4.6.

| Check | Observed result |
|---|---|
| `python -m pytest -q tests` | 15 passed in 1.51 s. Five validation subtests also passed. One deprecation warning originated in the installed AnyIO pytest plugin |
| `npm run build` | Production build succeeded. Vite emitted two JS bundles, CSS and the landing page |
| Chromium against built frontend and local FastAPI | Opened guest workspace, selected document Q&A, sent a question, received the no-document reply, submitted feedback, opened analytics and verified the recorded vote; no page errors during the flow |
| FAISS and citation pipeline | Uploaded the included two-page PDF, selected the calibration passage on page 2, persisted the citation and included the previous turn in the follow-up prompt. Model HTTP calls used controlled fixture responses |
| CSV arithmetic | The four-row sample returned a mean order count of 17 |
| Live model evaluation | Attempted with the default local provider. No Ollama service was listening. No live relevance, correctness, faithfulness, retrieval quality or latency scores are reported |
| Deployment | Docker, GitHub Actions, Vercel and Render configuration are included. No hosted release or container deployment was exercised here |

The browser screenshots were captured from the built application. The analytics image contains a single test vote and a deterministic response. Those values illustrate the interface and do not constitute a user study.

To obtain real results, configure a reachable provider and run `python -m evaluation.run` from the repository root. Use the six expected answers and rubric in the README to review the generated results. For user satisfaction, collect votes from actual users and report both the percentage and number of votes.
