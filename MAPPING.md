# FLkey 37 for Ableton Live 12: control map

The script is built from Novation's own FLkey protocol (taken from their official FL Studio
script), so every button sends what the hardware really sends. Older Launchkey-based scripts
had several buttons swapped. For example, Quantise acted as "Capture", and Undo acted as "Click".

## Setup (do this once)

Live → **Settings → Link, Tempo & MIDI**

| Control Surface | Input | Output |
|---|---|---|
| **FLKey** | **MIDIIN2 (FLkey MIDI)** | **MIDIOUT2 (FLkey MIDI)** |

The script needs the **DAW port** (`MIDIIN2/MIDIOUT2`). Don't pick `FLkey MIDI` here: the
keyboard never sends its buttons on that port.

MIDI Ports list:
- `In: FLkey MIDI`: **Track ON** (the keys).
- `In: MIDIIN2 (FLkey MIDI)`: **Track ON** and **Remote ON**. Track must be on for Instrument-mode pads to play.
- `Out: MIDIOUT2 (FLkey MIDI)`: **Sync ON**. Note Repeat locks to Live's MIDI clock through this port (FL Studio's "Send master sync").

Track input on your instrument tracks: **All Ins** (the default).

After editing any script file, including `settings.py`, **quit and reopen Live**. Switching the Control Surface off and on doesn't reload changed files.

---

## Pad modes (hold **Shift**, then press a pad on the **bottom** row)

| FLkey pad mode | In Live |
|---|---|
| **Channel Rack** | **Session clip launcher.** 8 tracks × 2 scenes, shown by the coloured box Live draws around them. Pads show clip colours. Playing clips pulse with the beat, triggered clips flash, and recording clips pulse red. Empty slots on an armed track are dim red (press to record). Pressing an empty slot on an unarmed track stops that track. |
| **Patterns** (pad 9, no label on the 37) | **Scenes + tracks.** Top row launches 8 scenes. Bottom row does Stop / Mute / Solo / Arm / Select for the 8 tracks. **Shift + Page ◄►** picks which. |
| **Instrument** | **Drum Rack:** 16 pads in their chain colours, low to high: bottom row = first 8 drum pads (C1 on the bottom-left pad), top row = the next 8. The selected pad is white. (`DRUM_LAYOUT = 'split'` in settings.py gives the old FPC-style layout.) **Melodic tracks:** note pads. If Live 12's Scale Mode is on, the pads stay in key: bottom row = one octave of the scale, top row = an octave up, root note in the track colour. Notes go straight to the track with no script processing, so there's no added latency, and velocity is kept. |
| **Sequencer** | **16-step sequencer** for the selected clip. Drum tracks sequence the selected drum pad. Melodic tracks sequence one note (see Shift + Page). Pressing a step on an empty slot creates a 1-bar clip. Paging past the end extends the clip. The playhead step is white. |
| Scale Chord / User Chord / Custom | Handled by the keyboard itself, untouched. |

**Sequencer step editing**, like FL's graph editor: hold one or more steps and turn a pot.

| Pot | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| Edits | Pitch | Velocity | Release vel. | Length | Probability | Velocity range | Mute | Nudge |

Tap a lit step to delete it. If you edited it while holding, it stays.

## Pot modes (hold **Shift**, then press a pad on the **top** row)

| FLkey pot mode | In Live |
|---|---|
| **Plugin** | **Selected device**, 8 parameters per bank (Live's own "best-of" banks; Rack macros first). The blue hand follows. The screen shows parameter name and value. |
| **Mixer Volume** | Volume of the 8 tracks in the session box |
| **Mixer Pan** | Pan of the 8 tracks |
| **Channel Volume** | **Sends**: one send across the 8 tracks. **Preset ▲▼** picks Send A / B / C… |
| **Channel Pan** | **Selected track**: Volume, Pan, Sends A–F |
| Custom | Left alone, so your Components mappings and MIDI-learn work |

Pots follow Live's **Takeover Mode** (Settings → Link, Tempo & MIDI). Set it to *Pickup* or
*Value Scaling* to avoid jumps. You can change what the two Channel modes do in `settings.py`.

---

## Buttons

| Button | Press | With **Shift** |
|---|---|---|
| **Channel Rack ▲ / ▼** | Previous / next track. The keyboard follows (auto-arm), so the selected track always plays. Hold to scroll. | Previous / next **device** on the track |
| **Mixer ◄ / ►** | Move the 8-track window (session box) by 8 | Move by 1 |
| **Page ◄ / ►** | Session: scenes up/down · Patterns: 8 scenes · Instrument: octave (drums: 16 pads) · Sequencer: step page | Session: by 2 · Patterns: lower-row function · Instrument: semitone (drums: 4 pads) · Sequencer: step note / drum pad |
| **Preset ▲ / ▼** | Plugin pots: **parameter bank** · Sends pots: **which send** · other pot modes: scenes up/down | ▲ **Lock** pots to this device · ▼ Device **on/off** |
| **Play** | Start / stop | Continue from where it stopped |
| **Stop** | Stop. Pressed again, it jumps to the start. | **Stop all clips** |
| **Record** | Session View: Session Record · Arrangement View: Arrangement Record | Automation Arm |
| **Score Log** | **Capture MIDI** (Live's version of Score Log) | Switch Session ↔ Arrangement |
| **Quantise** | Quantise the selected MIDI clip (to your Record Quantization, or 1/16 if that's off) | **Loop** on/off |
| **Metronome** | Click on/off | **Tap tempo** |
| **Undo** | Undo | **Duplicate clip loop** (doubles it) |
| **Redo** | Redo | Re-enable automation |

Button lights: ▲▼ are bright when you can move in that direction. Preset ▲▼ are bright when
there's another bank / send / scene that way.

## Also automatic

- **Scale sync, both ways:** set a scale on the FLkey (Shift + Scale) and Live 12's root, scale and
  Scale Mode follow. Open a project or change Live's Scale and it is sent to the FLkey: the Scale
  button lights and the keys play in key. Only the FLkey's 8 scales are sent.
- **Tempo** is sent to the keyboard, so Note Repeat follows Live.
- **Screen:** track names, device and bank names, parameter values, and every action you take.
- FLkey 49/61 (not tested on hardware): faders = 8 track volumes + master. Fader buttons = Mute,
  with Solo/Mute cycling them through Mute → Solo → Arm → Select.

## Troubleshooting

- Nothing responds: check that Input/Output are the **MIDIIN2 / MIDIOUT2** ports.
- Instrument pads light but make no sound: turn **Track ON** for `MIDIIN2 (FLkey MIDI)`.
- Pads launch clips late, only on the beat, or need several taps: **Note Repeat is on**. The FLkey then
  holds every pad press until the next repeat step (it affects clip launching too). Press Note Repeat
  so its light goes off.
- Errors go to Live's `Log.txt` (`%APPDATA%\Ableton\Live 12.x\Preferences\Log.txt`), with lines
  starting `FLkey:`. Set `DEBUG_MIDI = True` in `settings.py` to log unmapped messages, every pad
  press, and how long the script's updates take.
