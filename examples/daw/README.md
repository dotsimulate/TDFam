# DAW: an example family

A small DAW made from TouchDesigner operators. It is a demo of what a TDXFam_create family can do, not a
replacement for a real DAW.

## Build it

The family is not stored as a `.tox`. A script builds it from the files in this folder. In a project whose
folder is this repository, run in the textport:

```python
exec(open(project.folder + '/scripts/migrations/daw_example.py', encoding='utf-8').read())
```

The first run copies the development family of the project in memory, so the example runs the family code
you are working on. That copy has file sync, developer overrides and automatic registry checks disabled. The
original stays linked. A project without the development family uses `modules/release/TDXFam_create.tox`.

Wait for the line `ready`. The package `DAW` is then in the root of the project, and the family `DAW` in the OP
Create dialog. Run the script again after editing a
file in `src/`, and with `REBUILD = True` after changing a manifest or a network in the script. Operators that
are already placed are updated through the family, as in any other family.

`DAW_FAM` keeps the family code it was made with. After a change to the family itself, run the script with
`FRESH_FAMILY = True`. It makes the package again in the same place, and stops before that if a master was changed
or added in the project.

### The package

Everything of the family is in one Base COMP, `DAW`. It has the shape that **New Family** of the studio makes, so the
studio finds all of it from the family.

| In `DAW` | What it is |
|---|---|
| `DAW_FAM` | The family. Its `Package COMP` parameter points at `DAW`. |
| `operators` | The masters. They do not cook. |
| `TDXFam_Info` | `family_info`, `settings` and the tables of groups, labels and systems. |
| `daw_callbacks` | The callbacks, from `family_callbacks.py`. |
| `daw_plugins` | The list of VST3 plugins, from `src/plugins.py`. |
| `attachables` | Two plain COMPs that the demo session wires to the hosts. |

A project that was built before the package has `DAW_FAM` alone in the root. The next run of the script makes the
package in its place. Placed operators stay as they are.

The script is only how this example gets its first masters, so that the repository holds them as text. After that, work
on them as described in [Change an operator](#change-an-operator). A master you changed in the project is kept when the
script runs again, and so are operators you added. To go back to the version of the script, add the name to `OVERWRITE`
in the script.

The metronome is a file-based operator. Its `.tox` is saved only when the script runs in TouchDesigner 2023, so
that it loads in every supported build.

## Try it

1. Open the OP Create dialog, choose **DAW**, then `<Demo Session>`.
2. Press **Play** on the engine. `ctrl.shift.o` opens the mixer.
3. To record, press **Record** on a track or a clip. The engine goes to the start, records one pass of the loop and
   continues to play it. The button says how long that is, and counts while it records. To record several at once, arm
   each and press **Record** on the engine.
4. To edit notes, press **Edit Notes** on a clip.
5. Each operator has a strip in the mixer with its most used parameters. Strips scroll when they have more. Click a
   name marked with `...` to open all parameters of that operator in a window of its own.

Or start without the demo: place any operator of the family, and the first one brings an engine along.

## What the menu and the shortcuts do

An entry of the OP Create dialog with angle brackets in its label places nothing. It does something:

| Entry | Does | The dialog |
|---|---|---|
| `<Demo Session>` | Places and wires a session | closes |
| `<Instrument...>` | Lists the built-in synth and the VST3 instruments of this computer, and places the one you choose | closes |
| `<Play / Stop>`, `<Record>`, `<Metronome On / Off>` | The transport of the engine | stays open |
| `<Tap Tempo>` | Click it on the beat. From the second click on, the engine takes that tempo | stays open |
| `<Mute All>`, `<Unmute All>` | Every track | stays open |
| `<Panic>` | Stops hanging notes on every VST Host | stays open |

The entries of the group Transport keep the dialog open, so it works as a small transport: open it, type `tap`, and
click the entry in time. The status bar says what happened.

Placing does two more things, once the operator is in the network:

- **Engine.** If the project has no engine, one is placed above the new operator. Set `auto_engine` to `0` in the
  settings of the family to turn this off.
- **Track names.** A new track that is wired to something takes its name: after `synth_bass` it is `track_bass`,
  after `synth1` it is `track_synth1`. A track you named yourself keeps its name.

Shortcuts work on the selected operators:

| Shortcut | On | Does |
|---|---|---|
| `ctrl.shift.o` | any operator | Opens the mixer. The strip of that operator comes first, with its name in colour |
| `ctrl.shift.p`, `ctrl.shift.r` | Engine | Play, Record |
| `ctrl.shift.r`, `ctrl.shift.m` | Track, Note Clip | Arm, Mute |
| `ctrl.alt.s` | Track | Solo: mutes every other track. Again, and all play |
| `ctrl.shift.e` | Note Clip, VST Host | Opens the piano roll, or the window of the plugin |
| `ctrl.shift.i` | VST Host | Lists the plugins, to choose another one |

### The list of VST3 plugins

`<Instrument...>` and `ctrl.shift.i` show the plugins found in the VST3 folder of TouchDesigner and in the VST3 folders
of the system and the user. More folders go into `vst3_folders` in the settings of the family, separated by `;`.

- The plugins you chose last are at the top. With more than 30 plugins, those in a vendor folder are in a list of
  their own, which opens from an entry like `Kilohearts  >`.
- A plugin is left out only when it says that it is an effect. Most do not say what they are, so effects are in the
  list too. They load, but make no sound from notes.
- The list is kept in a file, so the folders are read only once: `%LOCALAPPDATA%/TDXFam/DAW/vst3_plugins.json` on
  Windows, `~/Library/Caches/TDXFam/DAW/vst3_plugins.json` on macOS. It belongs to the computer, not to a project.
- The folders are read again when one of them changed. A plugin added inside a vendor folder does not change the
  folder above it: use **Rescan VST3 Folders**, at the end of the list or in the menu of the family. Here, 252 plugins
  took 84 ms.

The code is `src/plugins.py`, the DAT `daw_plugins` in the package.

## Operators

| Operator | What it does |
|---|---|
| Engine | Clock, metronome, recording, master mix and mixer window. Only one can exist. |
| Notes In | Notes from MIDI, the computer keyboard or a button. |
| Note Clip | A looping clip with a piano roll. Records the notes that are played into it. |
| Note Logic | Transpose, scale, chance, every N loops, and "only while another operator plays / is silent". |
| Synth | 8 voices: oscillator, envelope, filter. |
| VST Host | Plays the notes on a VST3 instrument. Starts with one that comes with TouchDesigner. |
| Synth Host | Plays the notes on your own CHOP network. |
| Audio In | Sound from a microphone or audio interface. |
| FX Chain | Low-pass, high-pass, drive, echo and squash, in any order and number. |
| FX Host | Uses your own CHOP network as an effect. |
| Track | Fader, pan and mute. Records its input to a file and plays the take in time. |
| Audio Out | Plays what is wired to it on a device of your choice. |
| Metronome | Clicks on the beat. File-based. |
| `<Demo Session>`, `<Instrument...>`, `<Play / Stop>` and the others in angle brackets | Menu entries that do something instead of placing an operator. See [What the menu and the shortcuts do](#what-the-menu-and-the-shortcuts-do). |

Wire them from left to right: notes, logic, instrument, effects, track. Tracks need no wire to the engine.

Notes travel as a CHOP with 128 channels, `n0` to `n127`. The value is the velocity, 0 is off.

## Tempo, length and the timeline

- **Length**: a recording is as long as the loop, which is `Bars` on the engine. Tracks and clips show it as
  `Record Length`, the engine as `Loop Length`, and the mixer on each **Record** button, for example `2 bars, 4.0 s`. A track
  also shows the `Take Length` of what it plays. To record something longer, raise `Bars` first. To end early, press **Stop**.
- **Tempo**: `BPM` is the tempo of the TouchDesigner timeline. Change it on either side. A new engine takes over the tempo
  that the project has.
- **Lock to Timeline**: normally the engine has its own clock. Locked, play, position and loop are those of the timeline:
  - The range of the timeline is the loop. Change `Bars` or the tempo and the range follows, and the end of the timeline too
    when it is too short. Change the range and `Bars` follows, rounded to a whole number.
  - **Play** and **Stop** run and pause the timeline, and with it everything else in the project that follows it.
  - While the timeline is paused, TouchDesigner does not run callbacks. A recording you ask for then starts when you
    press **Play**.
- **Metronome** on the engine clicks on each beat, higher on the first of a bar. It goes only to the audio device, so it is
  not in the output of the engine and not in takes, unless a microphone hears it. The Metronome operator does the same as a
  separate operator with its own output.

## Edit notes

A Note Clip is its own editor: its panel is a piano roll. Open it with **Edit Notes**, on the clip or in its mixer strip,
or turn on the viewer of the operator and use it right in the network.

| Mouse | Does |
|---|---|
| Click on an empty place | Adds a note, with the length of the last one you changed |
| Drag a note | Moves it in time and pitch |
| Drag the end of a note | Changes its length |
| Right-click a note | Deletes it |
| Wheel over a note | Changes its velocity |
| Wheel elsewhere | Scrolls through the pitches |
| Click a key on the left | Plays it |

With **Monitor** on, the button at the top right, you hear the keys you click and the notes you place or move. A Note Logic
after the clip still transposes them, but never holds them back. Turn it off to edit in silence.

Notes snap to `Quantize`, and `Length` sets the length of the clip in beats. The table `notes` inside the clip holds the
notes, and scripts can use `AddNote(start, length, note, velocity)`, `Notes()` and `Clear()`.

## Change an operator

The masters live beside the family, in `DAW/operators`, and do not cook. You do not work on them there. Work on a
placed operator, in a network that plays, and make it the new master when you like it. The studio, `TDXFam_studio`, does
this. Point its `Family` parameter at `DAW` or at `DAW/DAW_FAM` and press `Open`, or call it from Python:

```python
studio = op('/TDXFam_studio')
copy = studio.EditCopy('synth')          # places a copy in the open network
# ... wire it up, play, change its insides and parameters ...
studio.Compare(copy)['differences']      # what is different from the master
studio.Promote(copy)                     # the copy becomes the master
studio.RestorePrevious('synth')          # the master from before the last Promote
```

1. **Start from a copy.** `EditCopy` remembers which master the copy came from. Any placed operator works too, such as one
   in the demo session.
2. **Change it while it plays.** The operators inside, code, parameters and their ranges are all yours to change.
3. **Compare**, to see what will change.
4. **Promote.** Insides, parameter definitions and code come from the copy. The master keeps its starting values and
   its manifest, so the notes and the knob positions of your jam do not end up in it. To take a value as well, pass the
   `id` that `Compare` gives for it: `Promote(copy, take=['parameter::Cutoff'])`.
5. **Update the other copies** through the family, as for any new version of an operator.

You can also drag an operator from the network editor onto the studio window. A placed operator opens there, compared with
its master. Any other COMP opens as a new operator to add. Dropping alone changes nothing in the family: you still press
**Promote to master** or **Add**.

The studio also has an icon in the main menu bar, left of FAM. Click it to open the studio, or drop things on it. A
**parameter** dropped on either one opens its operator at that parameter. There you write its help and choose if placed
copies keep its value when they are stubbed or updated.

A **new operator** starts as any COMP in an open network. `studio.AddOperator(my_comp, 'my_type')` makes it a master, and
the COMP stays where it is as its first copy. For a strip in the mixer, give it an `Engine` parameter and a `daw` block in
its manifest, as described in [How operators subscribe to the engine](#how-operators-subscribe-to-the-engine).

Promote does not raise the version. That happens when you release. It also changes only the project that is open, so do it
in the project you release from.

## Audio devices and routing

```
Audio In --> Track --> (engine: master mix, Volume, limiter) --> device of the engine
               |
               +-----> Audio Out --> any other device
```

- **Master mix**: the engine plays every track on the device chosen on the engine. Its CHOP output has the same mix.
- **Record a microphone or an instrument**: wire an Audio In to a Track, choose the device, turn on `Active` and
  press **Record** on the track. Set `Source` of the track to `Take` and the input is recorded but not heard, so a
  microphone makes no feedback. The demo session has such a pair, `audio_in` and `track_voice`.
- **Send something elsewhere**: wire it to an Audio Out, for headphones, a second output or another program. Turn off
  `To Master` on a track to hear it only there. Wire the engine to an Audio Out to play the mix on a second device.
- **Interfaces with many channels**: set `Driver` to ASIO. On Audio In, set `Format` to Multi-Channel and name the
  channels in `Inputs`. On Audio Out, name them in `Outputs`.
- **Delay**: audio devices add delay, so a take that you played along to the loop starts late. Make `Buffer` shorter on
  the engine and on Audio In, then set `Take Offset` on the track to what is left. In one test through a virtual audio
  cable it was about 0.4 seconds with the default buffers and about 0.12 with 0.04 and 0.03.

A device that is missing on another computer falls back to the default one.

## Attach your own CHOP network

Any COMP with a CHOP input and a CHOP output can be a synth or an effect. It needs nothing from this family. Wire it
between the second output and the second input of a host:

```
notes --> Synth Host --> FX Host --> Track
            |    ^        |   ^
            v    |        v   |
       your oscillators  your effect
```

It looks like a loop, but it is none: inside the host, what is sent out does not depend on what comes back. It
adds no delay. A single CHOP or a chain of operators works too.

**Synth Host** sends what its `Send` parameter says:

| Send | Channels | For |
|---|---|---|
| Pitch | `pitch1` to `pitch8`, in octaves from middle C | Oscillators. This is the input of an Audio Oscillator CHOP. |
| Pitch, Gate, Velocity | The same, with `gate1-8` and `velocity1-8` | Networks with their own envelopes |
| Notes | `n0` to `n127` | Networks that handle notes themselves |

With `Envelope` on, the host shapes the sound, so plain oscillators play like a synth. Return 8 channels and each
voice gets its own envelope. Return one or two, already mixed, and the loudest voice shapes all of it. Turn
`Envelope` off when your network has its own.

**FX Host** sends its input and mixes what comes back with `Mix`. With nothing attached, the input passes.

In the mixer, the attached COMP gets its own section in the strip of the host: its name, which opens its parameter
window, and below it all of its number, toggle, menu and pulse parameters. With several COMPs in a chain, each one has
a section. Custom parameters stay on your COMP, so stubs and updates of the host do not touch them. The demo session
attaches two such COMPs, `detuned_pair` and `ring_mod`.

## How operators subscribe to the engine

Each operator has an `Engine` parameter, and that parameter is the subscription. By default it is the expression
`getattr(op, 'DAW', None)`: the engine sets the global shortcut `DAW`, so every operator finds it wherever it sits, also
when the engine is placed after it, and nothing searches the project. Clearing the parameter unsubscribes, Reset to Default
subscribes again. The operator describes its place in the mixer in its own manifest:

```json
"daw": {"role": "track", "strip": ["Volume", "Pan", "Mute"]}
```

- `strip` names the parameters that the engine draws as controls, also as patterns: `Fx*` shows every block of a sequence.
  A read-only parameter is shown as text when it is named in full.
- `role` says what the operator is. The engine mixes the `out1` of every `track`, unless its `Master` parameter is off.
- `attached` is only for hosts: the number of the input that takes the sound back. The COMPs wired to it add
  their sections to the strip.
- A CHOP named `view` inside the operator, if there is one, feeds the display of the strip.

The engine knows nothing else about its operators, so a new one gets a mixer strip without any UI code.

## Where each feature is used

| Feature | Used for |
|---|---|
| Embedded and file-based operators | All operators, and the Metronome |
| `group_mapping`, label replacements, custom sort | `family_config.json` |
| Settings of your own | `auto_engine` and `vst3_folders` in `family_config.json`, read with `Config['settings']` |
| Manifest sidecar file, `op_group` | Metronome |
| `OpInfo`: summary, search words, filter flag, color, pop-up menu | `manifests/` |
| `ParRetain` | Arm and Record are never restored, so nothing records by surprise |
| `StateRetain` | The notes of a clip survive stubs and updates |
| `Shortcuts` to a parameter | Play, record, arm, mute, piano roll, plugin window |
| `Shortcuts` to a callback | Mixer with the strip of the selected operator first, solo, the list of plugins |
| `family_info`: documentation link and family menu | `family_info.json`: demo session, stop the engine, rescan the plugins |
| `PlaceOp` on the family | The demo session, the instrument you choose and the engine that comes along are placed by code |
| `FindOps` on the registry | The engine finds the operators that were placed before it |

Hooks in `family_callbacks.py`:

| Hook | Used for |
|---|---|
| `onPreInstall`, `onPostUninstall` | A message |
| `onPostInstall` | Subscribes operators that were placed earlier |
| `onPreUninstall` | Stops the engine, but not the timeline it may be locked to |
| `onPlaceOp` | Refuses a second engine, and runs the menu entries that place nothing. `None` keeps the dialog open, `False` closes it |
| `onPostPlaceOp` | Places an engine if there is none, and names a new track after what it is wired to |
| `onPreStub`, `onPreReplace`, `onPreUpdate` | Refuse while the engine records |
| `onPostStub` | A message |
| `onCaptureChildrenParams` | Leaves out what is rebuilt anyway |
| `onCaptureExtraInfo`, `onPostReplace`, `onPostUpdate` | Carry the sound of a VST plugin along |
| `onPreserveSpecialParams` | Resets the `Engine` parameter of a restored operator whose engine is gone |
| `onDeployManifest` | Warns when a `daw` block names a parameter that does not exist |

## Limits

- Notes are timed per frame, so at 60 fps they can be up to 17 ms off.
- A take is audio and does not follow a change of tempo.
- The loop always has 4 beats per bar.
- Recording stops at the end of the loop, so a take from an audio device misses the last moment, as long as the delay.
- Recording covers one pass of the loop. Takes are written to `daw_takes` in the project folder.
