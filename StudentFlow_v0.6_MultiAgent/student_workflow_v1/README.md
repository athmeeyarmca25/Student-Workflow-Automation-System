# StudentFlow v0.6 — Multi-Agent AI Student Workflow System

StudentFlow converts college PDF notices into editable student tasks. v0.6 adds a three-agent AI pipeline while preserving the v0.5 Flask application and rule-based fallback.

## Three AI agents
1. **Notice Understanding Agent** — summarizes the notice context, audience, and activity signals.
2. **Task Extraction Agent** — extracts structured academic tasks, deadlines (only when unambiguous), subject, type, instructions, and evidence.
3. **Verification & Prioritization Agent** — checks grounding, flags issues, and recommends priority. Students still review and confirm tasks.

## Setup (Windows / VS Code)
1. Install Python (3.11+ recommended).
2. Extract this ZIP and open the `student_workflow_v1` folder in VS Code.
3. Open Terminal → New Terminal.
4. Run: `python -m pip install -r requirements.txt`
5. Copy `.env.example` to a new file named `.env`.
6. Open `.env` and replace the placeholder with your OpenAI API key. Keep this file private; do not share it or commit it.
7. Run: `python app.py`
8. Open `http://127.0.0.1:5000`.

## AI configuration
The AI pipeline uses the OpenAI Responses API via the official SDK. `OPENAI_MODEL` is configurable in `.env` (default `gpt-4.1-mini`). API usage is billed separately from ChatGPT subscriptions. If the key is absent or AI processing fails, StudentFlow automatically falls back to the existing rule-based extractor and clearly displays a message.

## Features retained from v0.5
- PDF upload and text extraction (PyMuPDF)
- Rule-based fallback extraction
- Editable Review & Confirm workflow
- Select / deselect tasks
- Duplicate detection at confirmation
- Dashboard and manual task entry
- Completion toggling and deadline priority

## Limitations and responsible use
- AI results may be wrong. Verify tasks, dates, subjects and evidence before confirming.
- Scanned/image PDFs require OCR (not included).
- The API sends notice text to the configured AI provider for processing; do not upload confidential notices without permission.
- This prototype does not autonomously create tasks; student confirmation remains required.

## Testing
Run: `python -m unittest test_extraction.py test_review_workflow.py`
The existing tests validate the rule-based extraction and review workflow. The AI pipeline requires an API key and should be tested with sample notices separately.
