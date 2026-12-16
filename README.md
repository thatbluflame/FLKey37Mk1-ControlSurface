# FLkey 37 MK1 control surface for Ableton Live 12

A MIDI Remote Script that makes the Novation **FLkey 37 (MK1)** a proper Ableton Live 12
controller: session clip launching, a 16-step sequencer with per-step editing, Drum Rack and
in-key melodic pads, device and mixer control on the pots, transport, and two-way scale sync.

It is built on the FLkey's own DAW protocol (the same messages it uses with FL Studio), so
every button, pad, pot and light does what its label says.

**The full control map is in [MAPPING.md](MAPPING.md).**

## Highlights

- **Session mode:** 8×2 clip grid in clip colours, with pulsing playing clips and flashing triggered clips.
  Record into empty slots on armed tracks.
- **Scenes mode:** launch scenes, plus Stop / Mute / Solo / Arm / Select for 8 tracks.
- **Instrument mode:** Drum Rack pads in chain colours (C1 on the bottom-left pad), or melodic pads
  that stay in key when Live's Scale Mode is on. Notes go straight to the track, with no added latency.
- **Sequencer:** 16 steps on the selected clip. Creates and extends clips. Hold a step and turn a pot
  to edit pitch, velocity, length, chance, nudge and more. The keyboard screen shows each value.
- **Pots:** selected device (with bank paging), track, volume, pan or sends. Uses Live's takeover mode.
- **Scale sync, both ways:** set a scale on the FLkey and Live follows; open a project with a scale and
  the FLkey's Scale button lights and the keys play in key.
- **Transport and editing:** play, stop, record, undo/redo, metronome, quantise, capture MIDI, tap tempo.
- **Auto-arm** the selected track, with Live's tempo shown on the keyboard.

## Install

1. Go to **[Releases](https://github.com/thatbluflame/FLKey37Mk1-ControlSurface/releases/latest)** and
   download **`FLKey.zip`**. (Not "Source code": that one has the wrong folder name.)
2. Unzip it. You get a folder called **`FLKey`**. Keep that name.
3. Move the `FLKey` folder into your User Library's Remote Scripts folder (create `Remote Scripts` if
   it doesn't exist):
   - Windows: `Documents\Ableton\User Library\Remote Scripts\FLKey`
   - macOS: `Music/Ableton/User Library/Remote Scripts/FLKey`

   Inside `FLKey` you should see `__init__.py` and `flkey.py` directly, not another folder.
4. Restart Live, then go to **Settings → Link, Tempo & MIDI**:

| Control Surface | Input | Output |
|---|---|---|
| **FLKey** | **MIDIIN2 (FLkey MIDI)** | **MIDIOUT2 (FLkey MIDI)** |

   In the MIDI Ports list, turn on:
   - `In: FLkey MIDI`: **Track**
   - `In: MIDIIN2 (FLkey MIDI)`: **Track** and **Remote** (Track is needed for the Instrument pads)
   - `Out: MIDIOUT2 (FLkey MIDI)`: **Sync** (needed for Note Repeat)

   On macOS the DAW port may be called `FLkey 37 DAW Port` or similar.

## Settings

Edit [settings.py](settings.py) to change auto-arm, scale sync, the drum pad layout, what the pots
control at startup, sequencer step and note lengths, and more. Each option is explained there.
After editing any script file, including `settings.py`, **quit and reopen Live**. Switching the Control Surface off and on doesn't reload changed files.

## Compatibility

Tested with Ableton Live 12.3 Suite on Windows and an FLkey 37 MK1. It should also work with the
FLkey 49 and 61 (MK1), but that hasn't been tested.

Note Repeat works on the pads only, as on the hardware. For repeats on the keys, use Live's
Arpeggiator with Style set to *Chord Trigger*.

## Credits

Inspired by [MeblIkea/FlKey_Control-Surface](https://github.com/MeblIkea/FlKey_Control-Surface),
which got the FLkey working in Live by adapting the Launchkey MK3 script. This project is a full
rewrite and contains none of that code.

Not affiliated with or endorsed by Novation, Focusrite, Image-Line or Ableton.
FLkey is a trademark of Focusrite Audio Engineering Ltd.

## License

[MIT](LICENSE)
