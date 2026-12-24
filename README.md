# Assistive Robot for Finding Everyday Items

*Where did I leave my keys?*

Our group is exploring how a robot could help people with memory difficulties find everyday objects while keeping information about their home on the device. This repository contains my first software prototype for that project.

**Working today** — A person types an item and a location. The program remembers the latest entry in a local SQLite database. It says **last seen** because someone could have moved the item since then.

**Research question** — Can a camera suggest an item name accurately enough to reduce typing while still letting the person decide what gets saved?

## Try the prototype

Run these commands in the project folder with Python 3. No hardware, internet connection or extra packages are needed.

```console
$ python3 item_finder.py keys --seen "on the kitchen table"
keys — last seen: on the kitchen table

$ python3 item_finder.py keys
keys — last seen: on the kitchen table

$ python3 item_finder.py keys --seen "by the front door"
keys — last seen: by the front door
```

[The program](item_finder.py) stores one location per item in `items.db`. Git ignores this file. Anyone with access to the file can read it, so use sample locations for demos.

## What I tested

Run `python3 -m unittest -v` to repeat the [checks](test_item_finder.py) in a temporary folder. Each command starts a fresh Python process.

| Check | Observed result |
| --- | --- |
| Save 10 items, update 5 using uppercase names, then look up all 10 | All 5 updated items returned the new location. The other 5 kept their original location. |
| Look up an item before saving it | The program reported that it had no location on record. |

These checks cover storage and retrieval. How useful the reminders are to people with memory difficulties is still an open question.

## Next experiment · Camera-assisted entry

The first hardware experiment will use a stationary camera. Keeping the robot still lets us test recognition before adding motion.

1. Photograph five everyday objects in two lighting conditions against two backgrounds, for 20 staged images.
2. Run a model locally on a Raspberry Pi. For each image, compare its first suggestion with the known object name and count corrections or missing suggestions.
3. Compare the keystrokes needed to accept or correct those suggestions with typing the same names manually. Keep location entry manual in both cases.

The proposed interface would ask for confirmation before saving a label and discard the image afterward. Camera input, AI recognition and motor control are still planned.
