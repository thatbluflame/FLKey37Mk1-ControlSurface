# FLkey (MK1: 37 / 49 / 61) DAW-mode protocol.
#
# Every value here comes from Novation's own FL Studio integration script for
# the FLkey range (script/product_defs/flkey_product_defs.py and the LED /
# screen writers), not from guesswork. Channels are 0-based: 0 = MIDI ch 1,
# 15 = MIDI ch 16.

# ---------------------------------------------------------------- DAW mode --
DAW_MODE_ON = (0x9F, 0x0C, 0x7F)
DAW_MODE_OFF = (0x9F, 0x0C, 0x00)

IDENTITY_REQUEST = (0xF0, 0x7E, 0x7F, 0x06, 0x01, 0xF7)
NOVATION_ID = (0x00, 0x20, 0x29)
MODEL_37 = 0x3D
MODEL_49 = 0x3E
MODEL_61 = 0x3F
MODELS_WITH_FADERS = (MODEL_49, MODEL_61)

SYSEX_HEADER = (0xF0, 0x00, 0x20, 0x29, 0x02, 0x11)   # 0x11 = FLkey product id
SYSEX_END = 0xF7

# ----------------------------------------------------------- layout select --
# Sent by the keyboard when you pick a mode with Shift + pad, and sent by us to
# force a mode. Status 0xBF (CC on ch 16).
CH16 = 15
CH1 = 0

CC_PAD_LAYOUT = 0x03
CC_POT_LAYOUT = 0x09
CC_FADER_LAYOUT = 0x0A

PAD_LAYOUT_CHANNEL_RACK = 2    # -> Session clip launcher
PAD_LAYOUT_SCALE_CHORD = 3     # handled inside the keyboard
PAD_LAYOUT_USER_CHORD = 4      # handled inside the keyboard
PAD_LAYOUT_CUSTOM = 5          # handled inside the keyboard
PAD_LAYOUT_INSTRUMENT = 9      # -> Drum Rack / melodic note pads
PAD_LAYOUT_SEQUENCER = 11      # -> step sequencer
PAD_LAYOUT_PATTERNS = 12       # -> scenes + track buttons (pad 9, unlabelled on the 37)

POT_LAYOUT_MIXER_VOLUME = 1
POT_LAYOUT_PLUGIN = 2
POT_LAYOUT_MIXER_PAN = 3
POT_LAYOUT_CHANNEL_VOLUME = 4
POT_LAYOUT_CHANNEL_PAN = 5
POT_LAYOUT_MOMENTARY = 10

FADER_LAYOUT_MIXER_VOLUME = 1
FADER_LAYOUT_PLUGIN = 2
FADER_LAYOUT_CHANNEL_VOLUME = 4

# Pad note numbers per layout. Index 0-7 = top row (left->right),
# index 8-15 = bottom row (left->right).
PAD_NOTES = {
    PAD_LAYOUT_CHANNEL_RACK: tuple(range(96, 104)) + tuple(range(112, 120)),
    PAD_LAYOUT_INSTRUMENT: tuple(range(64, 72)) + tuple(range(80, 88)),
    PAD_LAYOUT_SEQUENCER: tuple(range(32, 40)) + tuple(range(48, 56)),
    PAD_LAYOUT_PATTERNS: tuple(range(0, 8)) + tuple(range(16, 24)),
}

# Extra note sets per layout. Confirmed on a FLkey 37 (Dec 2026): in the
# Instrument layout the pads send these Launchkey-style drum notes on ch 1, not
# the 64-87 set listed in Novation's FL script. Both sets are handled and both
# get LED updates, so either firmware works.
PAD_NOTES_EXTRA = {
    PAD_LAYOUT_INSTRUMENT: (40, 41, 42, 43, 48, 49, 50, 51,
                            36, 37, 38, 39, 44, 45, 46, 47),
}


def pad_note_sets(layout):
    sets = []
    if layout in PAD_NOTES:
        sets.append(PAD_NOTES[layout])
    if layout in PAD_NOTES_EXTRA:
        sets.append(PAD_NOTES_EXTRA[layout])
    return sets


# ------------------------------------------------------------------ scale --
CC_SCALE_ENABLED = 0x0E
CC_SCALE_TYPE = 0x0F
CC_SCALE_ROOT = 0x10
SCALE_QUERIES = ((0xBF, 0x2E, 0x00), (0xBF, 0x2F, 0x00), (0xBF, 0x30, 0x00))
# FLkey scale index -> Live 12 scale name
FLKEY_SCALES = {
    0: 'Minor',
    1: 'Major',
    2: 'Dorian',
    3: 'Mixolydian',
    4: 'Phrygian',
    5: 'Harmonic Minor',
    6: 'Minor Pentatonic',
    7: 'Major Pentatonic',
}

# ------------------------------------------------------------ controls -----
POT_CCS = tuple(range(0x15, 0x1D))          # ch 16, absolute 0-127
FADER_CCS = tuple(range(0x35, 0x3D))        # ch 16 (49/61 only)
MASTER_FADER_CC = 0x3D
FADER_BUTTON_CCS = tuple(range(0x25, 0x2D))  # ch 16 (49/61 only)

# name: (channel, cc)
BUTTONS = {
    'shift': (CH1, 0x6C),
    'track_up': (CH1, 0x68),        # "Channel Rack" up
    'track_down': (CH1, 0x69),      # "Channel Rack" down
    'preset_up': (CH16, 0x6A),
    'preset_down': (CH16, 0x6B),
    'page_left': (CH16, 0x67),
    'page_right': (CH16, 0x66),
    'mixer_left': (CH16, 0x34),
    'mixer_right': (CH16, 0x33),
    'play': (CH16, 0x73),
    'stop': (CH16, 0x74),
    'record': (CH16, 0x75),
    'score_log': (CH16, 0x76),
    'quantise': (CH16, 0x4A),
    'metronome': (CH16, 0x4B),
    'undo': (CH16, 0x4C),
    'redo': (CH16, 0x4D),
    'tap_tempo': (CH16, 0x41),
    'solo_mute': (CH16, 0x2D),      # 49/61 only
}

# Buttons that have an LED we can drive (CC index for the LED sysex).
BUTTON_LEDS = {
    'track_up': 0x68,
    'track_down': 0x69,
    'preset_up': 0x6A,
    'preset_down': 0x6B,
    'solo_mute': 0x2D,
}

# ------------------------------------------------------------- LED sysex ---
# F0 00 20 29 02 11 01 [target|type, index, colour...]... F7
LED_COMMAND = 0x01
LED_TARGET_NOTE = 0x40
LED_TARGET_CC = 0x50
LED_STATIC = 0x00
LED_PULSE = 0x02
LED_RGB = 0x03

# Novation palette indices that are safe on FLkey
PAL_OFF = 0
PAL_DIM_WHITE = 1
PAL_WHITE = 3
PAL_RED = 5
PAL_DIM_RED = 7
PAL_GREEN = 21

# ------------------------------------------------------------ screen ---------
SCREEN_CLEAR = 0x06
SCREEN_PARAM_NAME = 0x07
SCREEN_PARAM_VALUE = 0x08
SCREEN_TEMP = 0x09
SCREEN_POT_OFFSET = 0x38
SCREEN_FADER_OFFSET = 0x50
SCREEN_WIDTH = 16

TEMPO_COMMAND = 0x0A
