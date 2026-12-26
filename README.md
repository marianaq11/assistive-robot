# Assistive Robot for Finding Everyday Items

**Montclair State University · Robotics competition · Software prototype**

Our team is designing a robot to help people with memory difficulties find everyday items at home. I started with a small piece of that problem: if someone asks where they left their keys, what can the robot honestly tell them?

The prototype keeps the most recent location someone entered for each item. It says **last seen** because the keys may have moved since then. For now, the person enters both the item and its location. The program runs offline using Python and SQLite.

## Phase 1: Local item-memory demo

This is an AI-assisted software prototype prepared for project-lead review and hands-on testing. See the [architecture](ARCHITECTURE.md) and [independent QA report](QA_REPORT.md).

The software-only prototype now includes a browser interface and a simulated camera pipeline. It lets someone review a possible item detection, edit or reject it, confirm a last-seen location, enter a location manually, and retrieve the latest confirmed record later. It is designed around a local SQLite database and separate input adapter, so future verified camera and microphone interfaces can be added without replacing the memory workflow.

**No camera or machine-learning model runs in this milestone.** Scene names, suggested locations and confidence numbers are fixed examples to demonstrate the interaction. The system is not a safety monitor or medical device.

### Run on your computer

Install Python 3.10 or newer if needed. In a terminal in this project folder:

```console
python demo_app.py
```

On Windows, use `py demo_app.py` if `python` is unavailable. On macOS/Linux, use `python3 demo_app.py` if needed. Open **http://127.0.0.1:8000** in a browser. No package installation, internet connection, camera, or robot board is required. Press Ctrl+C in the terminal to stop.

If port 8000 is already in use, start with `python demo_app.py --port 8001` and open the URL printed in the terminal. To keep an isolated sample database, use `python demo_app.py --db workshop-demo.sqlite3`.

### Demonstration in four steps

1. Choose **House keys on kitchen table** and simulate the observation. A fixed 95% example score appears; the item is not saved yet.
2. Review and, if needed, edit the item name and location; then select **Confirm and save sample**.
3. Search for `HOUSE KEYS`. The result is case-insensitive and shows the last confirmed location, observation timestamp (UTC) and source. It does not claim the keys are still there.
4. Try **Low-confidence keys suggestion**. The 38% example is too uncertain to save. Reject it: the previous record stays unchanged. Use manual entry if you know a new location. A no-object scenario also makes no change.

Close and reopen the app to verify that the same data is still there. To remove a record, use **Remove this local record** in the saved list.

### Design and storage

| File | Job |
| --- | --- |
| `robot_memory.py` | Defines a detector adapter, candidate observation, deterministic simulator and persistent confirmed-item memory. |
| `demo_app.py` | Local browser interface. The server listens on loopback only and checks local form requests. |
| `test_robot_memory.py` | Validation, stale-candidate protection, manual entry, lookup and persistence tests. |
| `test_demo_app.py` | End-to-end HTTP tests against the real application entry point and a temporary database. |
| `item_finder.py` | Original standalone command-line prototype, unchanged. |

The browser demo uses its own `demo_items.db`, separate from the original command-line app's `items.db`. It does not migrate or delete existing CLI records; timestamps are not invented for old data. Both default databases and conventional `.sqlite3` test databases are ignored by Git. Do not put real patient data or arbitrary local database files in version control. The demo keeps one latest confirmed observation per normalized item name, with source and UTC timestamps. Manual records use the entry time, not a verified actual sighting time; simulated records use the sample generation time. Pending simulated candidates stay in memory only, expire after ten minutes, and require explicit acceptance. Candidates below the example 70% threshold never save; this threshold is illustrative, not empirically calibrated. No image or audio is stored. Records are plaintext and can be seen by anyone with file access.

### Before connecting hardware

The intended architecture uses a Raspberry Pi for local recognition and memory, with separately verified hardware interfaces for camera, audio, and embedded control. No component-specific wiring or motor commands are provided in this milestone.

The logical detector adapter returns a list of candidate `Observation` objects with a label, human-provided location, confidence, observation time, and provenance; a future adapter should not write directly to the store. The Phase 1 simulator uses a scenario key rather than a camera frame. The implementation deliberately accepts only simulated and manual sources for now. A genuine vision source requires explicit adapter/provenance changes plus tested camera capture and recognition. No wiring or motor commands are supplied in this milestone. Real recognition accuracy, camera compatibility, motion, accessibility with actual users, and physical safety remain unverified. Follow mentor-approved lab procedures and use a stationary, supervised test when hardware work begins.

### Test the complete software prototype

```console
python -m unittest -v
```

Tests use temporary storage and run the local web server as a subprocess; they do not operate physical hardware or use your saved demo data. The original two CLI tests remain part of the suite.

## Try it

From the project folder, run [item_finder.py](item_finder.py) with Python 3. No additional packages or robot hardware are required.

```console
$ python3 item_finder.py "house keys" --seen "kitchen table"
house keys — last seen: kitchen table

$ python3 item_finder.py "House keys" --seen "by the front door"
House keys — last seen: by the front door

$ python3 item_finder.py "house keys"
house keys — last seen: by the front door

$ python3 item_finder.py wallet
No location recorded for wallet yet.
```

Item names are case-insensitive. The second entry replaces the first, so the next lookup returns only the latest location.

### Local storage

The program creates `items.db` beside the script. Git ignores the file, but anyone who can read it can see the saved locations. Use sample data for demonstrations.

## What the tests cover

Run `python3 -m unittest -v` to repeat the [command-line tests](test_item_finder.py). Each test uses a temporary directory so it leaves your saved items alone.

- **Updates across restarts.** Save ten items, update five using uppercase names, then look up all ten in separate processes. Only the five updated locations should change.
- **Unknown items.** Look up an item in an empty database. The program should say it has no location on record.

These tests check storage and retrieval. Whether the reminders help people find their belongings is still an open question.

## Next experiment: Can a camera reduce typing?

A correct suggestion saves keystrokes. A wrong one can take longer to fix than typing the name from scratch. The first experiment will measure both outcomes with a stationary camera before we add motion.

| Step | Plan |
| --- | --- |
| Collect images | Photograph five objects under two lighting conditions against two backgrounds, for 20 images. |
| Check recognition | Run a model locally on a Raspberry Pi. Record whether its first suggestion is correct, incorrect, or missing for each image. |
| Compare effort | Count the keystrokes needed to accept, correct, or enter each label. Compare that with typing the same labels manually. Keep location entry identical in both trials. |

The proposed interface would ask the person to confirm the label before saving it and discard the image afterward. Camera input, recognition, and motor control are still in the design stage.
