# Watchline · AI Cybersecurity Assistant

A defensive audit-log workbench for a fictional financial operations team. Review linked identity events, inspect unusual export sizes, and prepare evidence-linked incident notes in one local session.

[Polish quick start](START_PL.md) · [Synthetic audit trail](watchline/demo.jsonl) · [Detection logic](watchline/engine.py)

## Run

Extract the ZIP on Windows and double-click **start_windows.bat**. On Linux or macOS with Python 3.12–3.14 run from the project root:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m watchline
```

Open the loopback address printed in the terminal if needed. Stop with Ctrl+C. WATCHLINE_HEADLESS=1 suppresses browser launch. WATCHLINE_PORT selects a fixed port. For Docker use `docker build -t watchline:demo .`, then `docker run --rm -p 127.0.0.1:8080:8080 watchline:demo` and open http://127.0.0.1:8080.

## Review a case

The sample contains 31 lines, 30 unique events and 12 accounts. Five cases share some evidence. A case is a prompt for investigation and does not establish a breach.

1. Open ROLE-EV-027. Inspect four failures, one successful sign-in and a later role grant on the same device. The related AUTH case remains independently reviewable.
2. Select **Incident brief** and create a local summary. Check the event references against **Evidence**.
3. Enter a note and set the decision to **Escalate** or **Expected**. These labels only affect the local report. No notification is sent.
4. Inspect SIZE-EV-028. Compare the 16,384 KiB export with the nearest three earlier exports from user-07.
5. Export the report before reloading. JSON includes all cases regardless of filter, supporting events, review notes, decisions and any generated drafts. It does not contain every unflagged event. The report is separate from the JSONL import format.

## Detection model

| Rule | Condition | Priority |
|---|---|---|
| AUTH | Success after at least three failures in the preceding five minutes on the same account and device | Medium |
| ROLE | Role grant within ten minutes of an AUTH success on the same account and device | High |
| CHANGE | Other role grant requiring routine review | Low |
| SIZE | Export exceeds the previous maximum and the third-neighbor log distance is at least two | Medium |

Watchline sorts events by UTC timestamp and preserves file order for ties. A successful sign-in consumes prior failures and replaces the previous sign-in context. Session end clears both. AUTH evidence displays at most five failures. The same event can support more than one case.

SIZE uses a one-dimensional k-nearest-neighbor novelty score. The rolling reference set contains the last 30 earlier exports on the account, across devices, with a minimum of eight. Distance is the absolute difference in log₂ sizes. The score is the third smallest distance. Thresholds are illustrative and uncalibrated. A large scheduled export can be legitimate. Cold starts, missing events and a shifting baseline can hide anomalies.

## Input and local processing

GET /demo returns a sample file. POST /analyze accepts raw UTF-8 JSON Lines, up to 1.5 MB and 2,000 nonblank records. Each record requires id, timestamp, account, device and action. Identifiers use 1–48 ASCII letters, digits, periods, underscores or hyphens. Use UTC timestamps such as 2026-01-07T09:30:00Z. Supported actions are login_failed, login_success, session_end, role_granted and export. Only exports take a positive integer size_kib. Other actions default to zero. Extra fields and conflicting IDs reject the batch. Identical repeats count once.

Use fictional identifiers and synthetic records only. The server processes uploads in memory. The UI keeps reviews in the open tab. No authentication, permanent audit trail, production connectors or automated remediation are included. Keep the service on loopback. Reports may contain sensitive information if you supply it.

## Optional model summaries

POST /draft/{case_id} recomputes the case from the same raw input. Default summaries use a deterministic template. To use Ollama, have a local model installed and set WATCHLINE_MODEL to its exact name before launch. The app sends only the selected case, including its evidence, to the local Ollama endpoint on port 11434 when a draft is requested. Use a locally hosted model. No model is downloaded by the app. A Docker container has a separate loopback interface, so use the native launcher for this option.

Generated references must be a subset of case evidence and include the triggering event. Invalid references or connection failures fall back to a template. Reference checks cannot verify the truth of generated prose. The model has no tools and cannot update decisions.

## Tests

Run `python -m unittest -v`. The suite covers ordering, time boundaries, device isolation, session reset, duplicate handling, anomaly scoring, input validation, HTTP, reference validation and model fallback. Model responses are mocked. GitHub Actions also builds the Docker image and exercises the demo endpoint.
