# Assistive Robot for Finding Everyday Items

**Montclair State University · Robotics competition · Software prototype**

Our team is designing a robot to help people with memory difficulties find everyday items at home. I started with a small piece of that problem: if someone asks where they left their keys, what can the robot honestly tell them?

The prototype keeps the most recent location someone entered for each item. It says **last seen** because the keys may have moved since then. For now, the person enters both the item and its location. The program runs offline using Python and SQLite.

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
