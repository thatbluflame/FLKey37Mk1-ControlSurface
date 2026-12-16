# ---------------------------------------------------------------------------
#  FLkey for Ableton Live - user settings
#
#  Edit the values below, save, then reload the script in Live
#  (Settings > Link, Tempo & MIDI: set Control Surface to None, then back to
#  FLKey - or just restart Live).
# ---------------------------------------------------------------------------

# Make the selected track play from the keyboard automatically (like Push).
# Uses Live's "implicit arm", so your real Arm buttons are left alone.
AUTO_ARM = True

# Copy the FLkey's Scale (Shift + Scale) into Live 12's Scale settings
# (root, scale name, Scale Mode on/off) so clips and MIDI devices follow it.
SYNC_SCALE_TO_LIVE = True

# Send Live's Scale (root, scale, Scale Mode) to the FLkey, so the Scale button
# lights and the keys play in key when you open a project that uses a scale.
# Only Live scales the FLkey also has are sent: Major, Minor, Dorian,
# Mixolydian, Phrygian, Harmonic Minor, Major/Minor Pentatonic.
SYNC_SCALE_TO_KEYBOARD = True

# Send Live's tempo to the keyboard so Note Repeat and the arp follow it.
SEND_TEMPO_TO_KEYBOARD = True

# What the two "Channel" pot modes do in Live. Choose from:
#   'sends'  - one send for 8 tracks; Preset up/down picks the send (A, B, C...)
#   'track'  - the selected track: Volume, Pan, Send A, B, C, D, E, F
#   'send_a', 'send_b' - one fixed send for 8 tracks
#   'device' - same as Plugin
CHANNEL_VOLUME_POTS = 'sends'
CHANNEL_PAN_POTS = 'track'

# Pad and pot modes selected when Live starts. Pads: 'session', 'scenes',
# 'instrument', 'sequencer'. Pots: 'device', 'volume', 'pan', 'channel_volume',
# 'channel_pan'.
START_PAD_MODE = 'session'
START_POT_MODE = 'device'

# Play button: True = Play toggles start/stop. False = Play only starts.
PLAY_TOGGLES = True

# Record button: 'auto' = Session record in Session View, Arrangement record
# in Arrangement View. Or force 'session' / 'arrangement'.
RECORD_BUTTON = 'auto'

# Selecting a clip pad also selects its track (so the keyboard follows).
SELECT_TRACK_ON_LAUNCH = True

# When the selected track leaves the 8-track window, slide the window along.
WINDOW_FOLLOWS_SELECTION = True

# Drum pads in Instrument mode:
#   'linear' - low to high: bottom row = first 8 drum pads (C1 on the
#              bottom-left pad), top row = the next 8.
#   'split'  - Live's 4x4 grid split into two 4x2 halves (left half = bottom
#              two rows, right half = top two rows), like FPC.
DRUM_LAYOUT = 'linear'

# Lowest note for melodic pads in Instrument mode (60 = C3).
MELODIC_BASE_NOTE = 60

# Step sequencer
SEQ_STEP_LENGTH = 0.25          # beats per step (0.25 = 1/16)
SEQ_DEFAULT_VELOCITY = 100
SEQ_NOTE_LENGTH = 0.25          # beats; length of a newly entered step
SEQ_NEW_CLIP_LENGTH = 4.0       # beats; clip created when you press a step on an empty slot
SEQ_FOLLOW_PLAYHEAD = False     # page follows the playhead while playing
SEQ_DEFAULT_PITCH = 60          # melodic tracks (drum tracks use the selected drum pad)

# Hold-to-repeat for the arrow buttons (in 100 ms ticks).
REPEAT_DELAY_TICKS = 4

# Write every MIDI message the script receives into Live's Log.txt (debug).
DEBUG_MIDI = False
