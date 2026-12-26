# Phase 1 assistive robot — independent QA report

**Result:** PASS for the local software-only demonstration. No release-blocking defect found in the tested scope. This is not a hardware, live computer-vision, accessibility user-study, or medical validation.

**Environment:** Python 3.12.16, cloud Linux, temporary SQLite database, actual app process listening on loopback, no production or personal records used.

## Reproduction and results

| Check | Reproduction | Result |
|---|---|---|
| Automated regression suite | From project folder: `python -B -m unittest discover -v` | **12/12 passed**, including both original CLI tests. |
| Independent integration test | `python -B qa_phase1_independent.py .` (from the project folder, with the included QA harness; starts the app twice with an isolated temporary DB and exercises actual HTTP forms) | **25/25 checks passed**. |
| Legacy compatibility | Compared pre/post SHA-256 of `item_finder.py` and `test_item_finder.py`; ran CLI subprocess tests | Both original files byte-identical; legacy storage and exact outputs retained. |

To reproduce representative acceptance checks manually:

1. Run `python demo_app.py --db qa-sample.sqlite3 --port 8000`; open `http://127.0.0.1:8000/`. The page identifies the simulation and denies real-time knowledge.
2. Simulate house keys. Verify no record appears before confirmation. Edit the location to "desk drawer" and confirm. Search for `HOUSE KEYS`; verify the corrected last-confirmed location and timestamp.
3. Generate another keys suggestion and reject it. Generate the low-confidence scenario; confirm is unavailable. The previously saved location remains unchanged. Select the no-detection scenario; no record is added.
4. Save wallet manually, stop and restart the app with the same database, and search in uppercase. The wallet persists. Forget it and check that lookup returns no confirmed record.
5. Run the regression suite to verify automatic checks of low-confidence and invalid input, old observations, escaping, and request security.

## Additional independently verified behavior

- Candidate not written before explicit confirmation; edit, reject and replay protection.
- Low confidence cannot be saved by forging the POST; empty/no-detection scene leaves data unchanged.
- Unknown items, whitespace/case variations, manual records, UTC timestamps and restart persistence.
- Newer observations cannot be overwritten by older pending candidates.
- Invalid input (blank, control characters, overlong text, invalid scene; model-level NaN/infinite/out-of-range/non-numeric scores) rejected without mutation.
- HTML injection escaped; invalid CSRF, cross-origin request and unexpected Host rejected.
- Loopback-only app, no remote asset URLs, no-cache and restrictive CSP; per-item forgetting verified.

## Limitations and remaining validation

The simulated output is a fixed demonstration fixture, not actual object recognition. No physical camera, Raspberry Pi, embedded controller, microphone, speaker, motor driver, obstacle detection, movement or real electrical interfaces were exercised. Hardware setup, user accessibility evaluation, camera accuracy, and supervised physical safety testing are separate future gates. Manual timestamps reflect when the record was entered; a manually supplied location is not sensor-confirmed. Use fictional sample data and keep the local database private.

No release-blocking failure occurred in either test run.
