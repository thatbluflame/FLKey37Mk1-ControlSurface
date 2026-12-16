# Colour helpers. A colour "spec" is a hashable tuple:
#   ('rgb', r, g, b)  r/g/b 0-127
#   ('pal', index)    Novation palette, static
#   ('pulse', index)  Novation palette, pulsing (hardware)
from __future__ import absolute_import, print_function, unicode_literals

from . import consts

GAMMA = 2.25

OFF = ('pal', consts.PAL_OFF)
WHITE = ('rgb', 127, 127, 127)
DIM_WHITE = ('rgb', 14, 14, 14)
RED = ('rgb', 127, 0, 0)
DIM_RED = ('rgb', 22, 0, 0)
GREEN = ('rgb', 0, 127, 0)
DIM_GREEN = ('rgb', 0, 20, 0)
AMBER = ('rgb', 127, 60, 0)
DIM_AMBER = ('rgb', 20, 9, 0)
BLUE = ('rgb', 0, 50, 127)
DIM_BLUE = ('rgb', 0, 8, 22)
YELLOW = ('rgb', 127, 110, 0)
DIM_YELLOW = ('rgb', 20, 17, 0)
CYAN = ('rgb', 0, 110, 127)
PURPLE = ('rgb', 80, 0, 127)

DEFAULT_TRACK_COLOR = 0xFF8000


def _gamma(r, g, b):
    peak = max(r, g, b)
    if peak == 0:
        return 0, 0, 0
    r2 = 128.0 * ((r / 128.0) ** GAMMA)
    g2 = 128.0 * ((g / 128.0) ** GAMMA)
    b2 = 128.0 * ((b / 128.0) ** GAMMA)
    peak2 = max(r2, g2, b2) or 1.0
    k = peak / peak2
    return r2 * k, g2 * k, b2 * k


def from_live(color, brightness=1.0):
    """Live colour int (0xRRGGBB) -> rgb spec, with optional brightness 0..1."""
    if color is None:
        color = DEFAULT_TRACK_COLOR
    try:
        color = int(color)
    except Exception:
        color = DEFAULT_TRACK_COLOR
    r = ((color >> 16) & 0xFF) // 2
    g = ((color >> 8) & 0xFF) // 2
    b = (color & 0xFF) // 2
    r, g, b = _gamma(r, g, b)
    # quantise brightness so the LEDs don't get flooded with tiny changes
    brightness = max(0.0, min(1.0, round(brightness * 16.0) / 16.0))
    return scaled(('rgb', int(round(r)), int(round(g)), int(round(b))), brightness)


def scaled(spec, brightness):
    if spec[0] != 'rgb':
        return spec
    _, r, g, b = spec
    r = int(r * brightness)
    g = int(g * brightness)
    b = int(b * brightness)
    if brightness > 0 and max(r, g, b) == 0 and max(spec[1:]) > 0:
        # keep very dim colours visible
        peak = max(spec[1:])
        r = 1 if spec[1] == peak else 0
        g = 1 if spec[2] == peak else 0
        b = 1 if spec[3] == peak else 0
    return ('rgb', min(127, r), min(127, g), min(127, b))


def sysex_entry(target, index, spec):
    """Bytes for one LED update inside the LED sysex."""
    kind = spec[0]
    if kind == 'rgb':
        return (target | consts.LED_RGB, index, spec[1], spec[2], spec[3])
    if kind == 'pulse':
        return (target | consts.LED_PULSE, index, spec[1])
    return (target | consts.LED_STATIC, index, spec[1])
