# StudentFlow v0.4 Test Checklist

## Test notice
Upload `sample_notice_v04.pdf`. This is designed to contain nine actionable activities plus non-task boilerplate.

## Expected candidates
1. Software Testing Assignment — 2026-12-04
2. Blockchain Seminar Presentation — 2026-12-08
3. Cloud Computing Lab / Practical — 3 days after test date
4. Design and Analysis of Algorithms Assignment — 2026-12-05 (DD/MM/YYYY interpretation)
5. Software Testing Project / Demonstration — tomorrow
6. Data Science Report — 2 days after test date
7. Advanced Java Examination — 2026-12-11
8. Web Technologies Project / Demonstration — next Monday
9. Artificial Intelligence Quiz — 2026-12-09

## Expected precision checks
- The notice heading must not be detected as a task.
- The explanatory paragraph must not be detected as a task.
- “Students should prepare accordingly” must not create a separate task.
- “Notice heading and informational lines are not tasks” must not create a task.
- Wrapped continuation lines should stay attached to the numbered item.

## Run
1. Stop the Flask server (`Ctrl+C`).
2. Back up the current project folder and database.
3. Replace project code files with v0.4 files, but preserve your existing `tasks.db` if you want to keep your tasks.
4. Run `python app.py`, open `http://127.0.0.1:5000`, upload the notice and review candidates.
5. Confirm only after checking each extracted date.

This parser is rule-based. Confidence is a heuristic score, not a calibrated probability. Relative dates depend on the day the test is run.
