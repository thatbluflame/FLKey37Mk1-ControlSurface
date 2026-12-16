# Novation FLkey (MK1) control surface for Ableton Live 12.
from __future__ import absolute_import, print_function, unicode_literals

import time
import traceback

import Live
from _Framework.ButtonElement import ButtonElement
from _Framework.ControlSurface import ControlSurface
from _Framework.EncoderElement import EncoderElement
from _Framework.InputControlElement import MIDI_CC_TYPE, MIDI_NOTE_TYPE

from . import colors, consts, settings
from .pad_modes import (DeviceOwnedMode, InstrumentMode, ScenesMode, SequencerMode,
                        SessionMode, clamp)

try:
    from _Generic.Devices import parameter_bank_names as _bank_names
    from _Generic.Devices import parameter_banks as _banks
except Exception:
    _banks = None
    _bank_names = None

PAD_LAYOUT_TO_MODE = {
    consts.PAD_LAYOUT_CHANNEL_RACK: 'session',
    consts.PAD_LAYOUT_PATTERNS: 'scenes',
    consts.PAD_LAYOUT_INSTRUMENT: 'instrument',
    consts.PAD_LAYOUT_SEQUENCER: 'sequencer',
    consts.PAD_LAYOUT_SCALE_CHORD: 'scale_chord',
    consts.PAD_LAYOUT_USER_CHORD: 'user_chord',
    consts.PAD_LAYOUT_CUSTOM: 'custom',
}
MODE_TO_PAD_LAYOUT = dict((v, k) for k, v in PAD_LAYOUT_TO_MODE.items())

POT_LAYOUT_TO_MODE = {
    consts.POT_LAYOUT_MIXER_VOLUME: 'volume',
    consts.POT_LAYOUT_PLUGIN: 'device',
    consts.POT_LAYOUT_MIXER_PAN: 'pan',
    consts.POT_LAYOUT_CHANNEL_VOLUME: 'channel_volume',
    consts.POT_LAYOUT_CHANNEL_PAN: 'channel_pan',
}
MODE_TO_POT_LAYOUT = dict((v, k) for k, v in POT_LAYOUT_TO_MODE.items())

POT_MODE_TITLES = {
    'device': 'Device', 'volume': 'Volume', 'pan': 'Pan', 'sends': 'Sends',
    'send_a': 'Send A', 'send_b': 'Send B', 'track': 'Track', 'custom': 'Custom',
}

REPEATABLE = ('track_up', 'track_down', 'mixer_left', 'mixer_right', 'page_left',
              'page_right', 'preset_up', 'preset_down')

QUANT_NAMES = {}
try:
    _RQ = Live.Song.RecordingQuantization
    QUANT_NAMES = {
        _RQ.rec_q_quarter: '1/4', _RQ.rec_q_eight: '1/8', _RQ.rec_q_eight_triplet: '1/8T',
        _RQ.rec_q_eight_eight_triplet: '1/8+T', _RQ.rec_q_sixtenth: '1/16',
        _RQ.rec_q_sixtenth_triplet: '1/16T', _RQ.rec_q_sixtenth_sixtenth_triplet: '1/16+T',
        _RQ.rec_q_thirtysecond: '1/32',
    }
except Exception:
    _RQ = None


def ascii_text(text, width=consts.SCREEN_WIDTH):
    try:
        text = '%s' % (text,)
    except Exception:
        text = ''
    out = []
    for ch in text:
        o = ord(ch)
        out.append(o if 32 <= o < 127 else ord('?'))
    return tuple(out[:width])


def liveobj_valid(obj):
    if obj is None:
        return False
    try:
        obj.name
        return True
    except Exception:
        return False


class FLkey(ControlSurface):

    def __init__(self, c_instance):
        super(FLkey, self).__init__(c_instance)
        self._model = consts.MODEL_37
        self._identified = False
        self._shift = False
        self._tick = 0
        self._held = {}
        self._led_cache = {}
        self._led_pending = {}
        self._errors_logged = set()
        self._last_metronome_tap = 0.0

        self.track_offset = 0
        self.scene_offset = 0
        self._last_highlight = None
        self._last_selected_track = None
        self._last_tempo = None

        self._pot_mode = settings.START_POT_MODE if settings.START_POT_MODE in MODE_TO_POT_LAYOUT else 'device'
        self._send_index = 0
        self._bank_index = 0
        self._bank_device = None
        self._locked_device = None
        self._pot_params = [None] * 8
        self._pot_titles = None
        self._param_listeners = []
        self._pots_captured = False
        self._pot_last = [None] * 8
        self._fader_params = [None] * 9
        self._fader_button_mode = 0
        self._num_banks = 1
        self._bank_cache = None
        self._suppress_pot_notify = False
        self._scale_state = None
        self._prof = {}
        self._prof_last = 0.0
        self._prof_prev_tick = None
        self._prof_gap_max = 0.0

        with self.component_guard():
            self._create_controls()

        self._modes = {
            'session': SessionMode(self),
            'scenes': ScenesMode(self),
            'instrument': InstrumentMode(self),
            'sequencer': SequencerMode(self),
            'scale_chord': DeviceOwnedMode(self, 'Scale Chord'),
            'user_chord': DeviceOwnedMode(self, 'User Chord'),
            'custom': DeviceOwnedMode(self, 'Custom'),
        }
        start = settings.START_PAD_MODE if settings.START_PAD_MODE in self._modes else 'session'
        self._pad_mode_name = start
        self._pad_mode = self._modes[start]
        self._pad_mode.enter()

        self.log('FLkey script loaded')
        self._init_device()

    # ------------------------------------------------------------------ util --
    def log(self, msg):
        self.log_message('FLkey: %s' % msg)

    def _log_error_once(self, where):
        text = traceback.format_exc()
        key = (where, text.strip().splitlines()[-1] if text else '')
        if key not in self._errors_logged:
            self._errors_logged.add(key)
            self.log('error in %s:\n%s' % (where, text))

    def _send(self, data):
        self._send_midi(tuple(data), False)

    def _send_sysex(self, body):
        self._send(consts.SYSEX_HEADER + tuple(body) + (consts.SYSEX_END,))

    # -------------------------------------------------------------- controls --
    def _create_controls(self):
        self._buttons = {}
        for name, (channel, cc) in consts.BUTTONS.items():
            button = ButtonElement(True, MIDI_CC_TYPE, channel, cc, name=name)
            button.add_value_listener(self._button_callback(name))
            self._buttons[name] = button

        self._layout_elements = []
        for cc, cb in ((consts.CC_PAD_LAYOUT, self._on_pad_layout),
                       (consts.CC_POT_LAYOUT, self._on_pot_layout),
                       (consts.CC_FADER_LAYOUT, self._on_fader_layout),
                       (consts.CC_SCALE_ENABLED, self._on_scale_enabled),
                       (consts.CC_SCALE_TYPE, self._on_scale_type),
                       (consts.CC_SCALE_ROOT, self._on_scale_root)):
            element = ButtonElement(False, MIDI_CC_TYPE, consts.CH16, cc)
            element.add_value_listener(cb)
            self._layout_elements.append(element)

        self._pots = []
        for i, cc in enumerate(consts.POT_CCS):
            enc = EncoderElement(MIDI_CC_TYPE, consts.CH16, cc, Live.MidiMap.MapMode.absolute, name='Pot_%d' % (i + 1))
            self._pots.append(enc)
        # raw pot values are only listened to while step-editing; the rest of
        # the time Live maps the pots natively (with its Takeover setting)
        self._pot_callbacks = [self._pot_callback(i) for i in range(8)]

        self._faders = []
        for i, cc in enumerate(consts.FADER_CCS + (consts.MASTER_FADER_CC,)):
            fader = EncoderElement(MIDI_CC_TYPE, consts.CH16, cc, Live.MidiMap.MapMode.absolute, name='Fader_%d' % (i + 1))
            self._faders.append(fader)

        self._fader_buttons = []
        for i, cc in enumerate(consts.FADER_BUTTON_CCS):
            button = ButtonElement(True, MIDI_CC_TYPE, consts.CH16, cc)
            button.add_value_listener(self._fader_button_callback(i))
            self._fader_buttons.append(button)

        # pads: one element per (channel, note). Some layouts reuse the same
        # notes (Instrument drum notes 36-39/48-51 = Sequencer notes), so an
        # element can belong to several layouts; presses go to whichever
        # layout is active. Instrument pads also get ch 10 copies.
        self._pads = {}
        self._pad_originals = {}
        self._pad_by_key = {}
        self._pad_targets = {}
        for layout in consts.PAD_NOTES:
            channels = (0, 9) if layout == consts.PAD_LAYOUT_INSTRUMENT else (0,)
            per_pad = [[] for _ in range(16)]
            for notes in consts.pad_note_sets(layout):
                for idx, note in enumerate(notes):
                    for ch in channels:
                        key = (ch, note)
                        pad = self._pad_by_key.get(key)
                        if pad is None:
                            pad = ButtonElement(True, MIDI_NOTE_TYPE, ch, note)
                            self._pad_by_key[key] = pad
                            self._pad_originals[id(pad)] = key
                            self._pad_targets[id(pad)] = []
                            pad.add_value_listener(self._pad_callback(id(pad)))
                        self._pad_targets[id(pad)].append((layout, idx))
                        per_pad[idx].append(pad)
            self._pads[layout] = per_pad

        self._debug_elements = []
        if settings.DEBUG_MIDI:
            used = set()
            for channel, cc in consts.BUTTONS.values():
                used.add((channel, cc))
            for cc in consts.POT_CCS + consts.FADER_CCS + consts.FADER_BUTTON_CCS + (
                    consts.MASTER_FADER_CC, consts.CC_PAD_LAYOUT, consts.CC_POT_LAYOUT, consts.CC_FADER_LAYOUT,
                    consts.CC_SCALE_ENABLED, consts.CC_SCALE_TYPE, consts.CC_SCALE_ROOT):
                used.add((consts.CH16, cc))
            for channel in (consts.CH1, consts.CH16):
                for cc in range(128):
                    if (channel, cc) in used:
                        continue
                    element = ButtonElement(False, MIDI_CC_TYPE, channel, cc)
                    element.add_value_listener(self._debug_callback(channel, cc))
                    self._debug_elements.append(element)

    def _button_callback(self, name):
        def callback(value):
            self._on_button(name, value)
        return callback

    def _pot_callback(self, index):
        def callback(value):
            self._on_pot(index, value)
        return callback

    def _pad_callback(self, pad_id):
        def callback(value):
            for layout, index in self._pad_targets.get(pad_id, ()):
                self._on_pad(layout, index, value)
        return callback

    def _fader_button_callback(self, index):
        def callback(value):
            self._on_fader_button(index, value)
        return callback

    def _debug_callback(self, channel, cc):
        def callback(value):
            self.log('unmapped CC ch%d cc%d (0x%02X) = %d' % (channel + 1, cc, cc, value))
        return callback

    # ---------------------------------------------------------- device init --
    def _init_device(self):
        self._send(consts.DAW_MODE_ON)
        self._send((0xBF, consts.CC_POT_LAYOUT, MODE_TO_POT_LAYOUT.get(self._pot_mode, consts.POT_LAYOUT_PLUGIN)))
        layout = MODE_TO_PAD_LAYOUT.get(self._pad_mode_name, consts.PAD_LAYOUT_CHANNEL_RACK)
        self._send((0xBF, consts.CC_PAD_LAYOUT, layout))
        self._send((0xBF, consts.CC_FADER_LAYOUT, consts.FADER_LAYOUT_MIXER_VOLUME))
        self._scale_state = None   # push Live's scale to the keyboard on the next tick
        self._send(consts.IDENTITY_REQUEST)
        self._led_cache = {}
        self._last_tempo = None
        self._pot_titles = None
        self._force_pot_refresh()
        self.notify('Ableton Live', 'FLkey connected')

    def handle_sysex(self, midi_bytes):
        try:
            if (len(midi_bytes) >= 9 and midi_bytes[1] == 0x7E and midi_bytes[3] == 0x06
                    and midi_bytes[4] == 0x02 and tuple(midi_bytes[5:8]) == consts.NOVATION_ID):
                model = midi_bytes[8]
                self._model = model
                if not self._identified:
                    self._identified = True
                    self.log('identified model byte 0x%02X' % model)
                    self._force_pot_refresh()
                return
        except Exception:
            self._log_error_once('handle_sysex')
        if settings.DEBUG_MIDI:
            self.log('sysex in: %s' % ' '.join('%02X' % b for b in midi_bytes))

    def refresh_state(self):
        super(FLkey, self).refresh_state()
        self._identified = False
        self._init_device()

    def disconnect(self):
        try:
            self._remove_param_listeners()
            self._modes['instrument'].exit()
            self._clear_implicit_arm()
            self._send_sysex((consts.SCREEN_CLEAR,))
            self._send(consts.DAW_MODE_OFF)
        except Exception:
            pass
        super(FLkey, self).disconnect()

    # --------------------------------------------------------------- display --
    def notify(self, line1, line2=''):
        self._send_sysex((consts.SCREEN_TEMP, 0x00) + ascii_text(line1))
        self._send_sysex((consts.SCREEN_TEMP, 0x01) + ascii_text(line2))
        try:
            self.show_message(('%s  %s' % (line1, line2)).strip())
        except Exception:
            pass

    def _screen_param(self, offset, index, name, value):
        self._send_sysex((consts.SCREEN_PARAM_NAME, offset + index) + ascii_text(name))
        self._send_sysex((consts.SCREEN_PARAM_VALUE, offset + index) + ascii_text(value))

    # ------------------------------------------------------------------- LEDs --
    def _set_led(self, target, index, spec):
        key = (target, index)
        if self._led_cache.get(key) != spec:
            self._led_pending[key] = spec

    def _flush_leds(self):
        if not self._led_pending:
            return
        items = list(self._led_pending.items())
        self._led_pending = {}
        for start in range(0, len(items), 16):
            body = [consts.LED_COMMAND]
            for (target, index), spec in items[start:start + 16]:
                body.extend(colors.sysex_entry(target, index, spec))
                self._led_cache[(target, index)] = spec
            self._send_sysex(body)

    def _clear_pad_cache(self):
        for key in list(self._led_cache.keys()):
            if key[0] == consts.LED_TARGET_NOTE:
                del self._led_cache[key]

    def _beat_phase(self):
        song = self.song()
        if song.is_playing:
            return song.current_song_time % 1.0
        return (self._tick % 10) / 10.0

    def breath(self, color):
        return colors.from_live(color, 1.0 - 0.7 * self._beat_phase())

    def blink(self, on_spec, off_spec):
        song = self.song()
        if song.is_playing:
            on = int(song.current_song_time * 4) % 2 == 0
        else:
            on = (self._tick // 2) % 2 == 0
        return on_spec if on else off_spec

    # --------------------------------------------------------------- helpers --
    def tracks(self):
        return list(self.song().visible_tracks)

    def window_tracks(self):
        tracks = self.tracks()
        return [tracks[self.track_offset + i] if self.track_offset + i < len(tracks) else None for i in range(8)]

    def move_scenes(self, delta):
        num = len(self.song().scenes)
        self.scene_offset = clamp(self.scene_offset + delta, 0, max(0, num - 1))
        self.notify('Scenes', '%d - %d' % (self.scene_offset + 1, self.scene_offset + 2))

    def move_tracks(self, delta, announce=True):
        num = len(self.tracks())
        new = clamp(self.track_offset + delta, 0, max(0, num - 8 if abs(delta) >= 8 else num - 1))
        if delta > 0 and abs(delta) >= 8 and new < self.track_offset:
            new = self.track_offset
        self.track_offset = new
        if announce:
            self.notify('Tracks', '%d - %d' % (new + 1, min(new + 8, max(num, 1))))

    def find_drum_rack(self, track):
        if track is None:
            return None
        try:
            for device in track.devices:
                if device.can_have_drum_pads:
                    return device
                if device.can_have_chains:
                    for chain in device.chains:
                        for sub in chain.devices:
                            if sub.can_have_drum_pads:
                                return sub
        except Exception:
            pass
        return None

    def _all_nav_tracks(self):
        song = self.song()
        return list(song.visible_tracks) + list(song.return_tracks) + [song.master_track]

    # ------------------------------------------------------- pad translation --
    def apply_pad_translation(self, layout, targets):
        for idx, elements in enumerate(self._pads.get(layout, [])):
            note = targets[idx] if idx < len(targets) else None
            for el in elements:
                ch, orig = self._pad_originals[id(el)]
                if note is None:
                    el.set_identifier(orig)
                    el.set_channel(ch)
                    el.suppress_script_forwarding = False
                else:
                    el.set_identifier(note)
                    el.set_channel(0)
                    el.suppress_script_forwarding = True
        self.request_rebuild_midi_map()

    def restore_pad_translation(self, layout):
        for elements in self._pads.get(layout, []):
            for el in elements:
                ch, orig = self._pad_originals[id(el)]
                el.set_identifier(orig)
                el.set_channel(ch)
                el.suppress_script_forwarding = False
        self.request_rebuild_midi_map()

    # -------------------------------------------------------------- pad modes --
    def _switch_pad_mode(self, name, announce=True):
        if name not in self._modes:
            return
        if name != self._pad_mode_name:
            try:
                self._pad_mode.exit()
            except Exception:
                self._log_error_once('pad mode exit')
            self._pad_mode_name = name
            self._pad_mode = self._modes[name]
            try:
                self._pad_mode.enter()
            except Exception:
                self._log_error_once('pad mode enter')
            self.refresh_pot_capture()
        self._clear_pad_cache()
        if announce:
            self.notify('Pads', self._pad_mode.name)

    def _on_pad_layout(self, value):
        mode = PAD_LAYOUT_TO_MODE.get(value, 'custom')
        self._switch_pad_mode(mode)

    def _on_pad(self, layout, index, value):
        if settings.DEBUG_MIDI:
            self.log('pad in: layout=%s pad=%d vel=%d mode=%s owns=%s shift=%s' % (
                layout, index + 1, value, self._pad_mode_name, self._pad_mode.owns_pads, self._shift))
        if MODE_TO_PAD_LAYOUT.get(self._pad_mode_name) != layout or not self._pad_mode.owns_pads:
            return
        try:
            self._pad_mode.on_pad(index, value)
        except Exception:
            self._log_error_once('pad')

    # ------------------------------------------------------------------- pots --
    def _effective_pot_mode(self):
        mode = self._pot_mode
        if mode == 'channel_volume':
            mode = settings.CHANNEL_VOLUME_POTS
        elif mode == 'channel_pan':
            mode = settings.CHANNEL_PAN_POTS
        return mode if mode in POT_MODE_TITLES else 'custom'

    def _on_pot_layout(self, value):
        if value == consts.POT_LAYOUT_MOMENTARY:
            return
        mode = POT_LAYOUT_TO_MODE.get(value, 'custom')
        self._pot_mode = mode
        self._force_pot_refresh()
        self._update_pots(announce=True)

    def _on_pot(self, index, value):
        last = self._pot_last[index]
        self._pot_last[index] = value
        if not self._pots_captured or last is None:
            return
        delta = value - last
        if abs(delta) > 32:
            return
        try:
            self._pad_mode.pot_edit(index, delta)
        except Exception:
            self._log_error_once('pot edit')

    def refresh_pot_capture(self):
        want = bool(self._pad_mode.captures_pots())
        if want == self._pots_captured:
            return
        self._pots_captured = want
        self._pot_last = [None] * 8
        if want:
            self._remove_param_listeners()
            names = self._pad_mode.pot_edit_names()
            for i, enc in enumerate(self._pots):
                enc.release_parameter()
                if not enc.value_has_listener(self._pot_callbacks[i]):
                    enc.add_value_listener(self._pot_callbacks[i])
                self._screen_param(consts.SCREEN_POT_OFFSET, i, names[i] if i < len(names) else '', '')
        else:
            for i, enc in enumerate(self._pots):
                if enc.value_has_listener(self._pot_callbacks[i]):
                    enc.remove_value_listener(self._pot_callbacks[i])
        self._force_pot_refresh()

    def show_pot_edit(self, index, name, value):
        """Write into the keyboard's own pot display, so turning a pot shows
        this text instead of the (released) device parameter."""
        self._screen_param(consts.SCREEN_POT_OFFSET, index, name, value)
        try:
            self.show_message('%s  %s' % (name, value))
        except Exception:
            pass

    def _force_pot_refresh(self):
        self._pot_params = None
        self._pot_titles = None
        self._pot_signature = None

    def current_device(self):
        if self._locked_device is not None:
            if liveobj_valid(self._locked_device):
                return self._locked_device
            self._locked_device = None
        track = self.song().view.selected_track
        try:
            device = track.view.selected_device
        except Exception:
            device = None
        if device is None:
            try:
                if len(track.devices):
                    device = track.devices[0]
            except Exception:
                device = None
        return device

    def _device_banks(self, device):
        banks, names = None, None
        if _banks is not None:
            try:
                banks = [list(b) for b in _banks(device)]
                names = list(_bank_names(device))
            except Exception:
                banks = None
        if not banks:
            params = list(device.parameters)[1:]
            banks = [params[i:i + 8] for i in range(0, max(len(params), 1), 8)] or [[]]
            names = ['Bank %d' % (i + 1) for i in range(len(banks))]
        banks = [(list(b) + [None] * 8)[:8] for b in banks]
        if not names or len(names) != len(banks):
            names = ['Bank %d' % (i + 1) for i in range(len(banks))]
        return banks, names

    def _return_name(self, index):
        try:
            return self.song().return_tracks[index].name
        except Exception:
            return 'Send %s' % chr(65 + index)

    def _compute_pot_assignment(self):
        """-> (params[8], names[8], title line 1, title line 2)"""
        mode = self._effective_pot_mode()
        song = self.song()
        none = [None] * 8
        if mode == 'custom':
            return none, [''] * 8, 'Pots', 'Custom'
        if mode == 'device':
            device = self.current_device()
            if device is None:
                return none, [''] * 8, 'Device', 'No device'
            if self._bank_device is None or not (self._bank_device == device):
                self._bank_device = device
                self._bank_index = 0
            cache = self._bank_cache
            if (cache is None or not (cache[0] == device) or cache[1] != len(device.parameters)
                    or self._tick - cache[2] > 20):
                banks, names = self._device_banks(device)
                self._bank_cache = (device, len(device.parameters), self._tick, banks, names)
            else:
                banks, names = cache[3], cache[4]
            self._num_banks = len(banks)
            self._bank_index = clamp(self._bank_index, 0, len(banks) - 1)
            params = banks[self._bank_index]
            title2 = names[self._bank_index] if len(banks) > 1 else ''
            lock = '*' if self._locked_device is not None else ''
            return params, [p.name if p is not None else '' for p in params], lock + device.name, title2
        if mode == 'track':
            track = song.view.selected_track
            mixer = track.mixer_device
            params = [mixer.volume, mixer.panning] + list(mixer.sends)[:6]
            params = (params + none)[:8]
            names = ['Volume', 'Pan'] + [self._return_name(i) for i in range(6)]
            return params, names, track.name, 'Volume Pan Sends'
        tracks = self.window_tracks()
        params, names = [], []
        send = {'send_a': 0, 'send_b': 1}.get(mode, self._send_index)
        for t in tracks:
            p = None
            if t is not None:
                mixer = t.mixer_device
                if mode == 'volume':
                    p = mixer.volume
                elif mode == 'pan':
                    p = mixer.panning
                else:
                    sends = list(mixer.sends)
                    p = sends[send] if send < len(sends) else None
            params.append(p)
            names.append(t.name if t is not None else '')
        if mode == 'volume':
            title = 'Volume'
        elif mode == 'pan':
            title = 'Pan'
        else:
            title = self._return_name(send)
        first = self.track_offset + 1
        return params, names, title, 'Tracks %d-%d' % (first, first + 7)

    def _remove_param_listeners(self):
        for param, cb in self._param_listeners:
            try:
                if param.value_has_listener(cb):
                    param.remove_value_listener(cb)
            except Exception:
                pass
        self._param_listeners = []

    def _param_value_callback(self, offset, index, param, name):
        def callback():
            try:
                self._send_sysex((consts.SCREEN_PARAM_VALUE, offset + index) + ascii_text(str(param)))
            except Exception:
                pass
        return callback

    @staticmethod
    def _same(a, b):
        if a is None or b is None or len(a) != len(b):
            return False
        for x, y in zip(a, b):
            if x is None or y is None:
                if not (x is None and y is None):
                    return False
            elif not (x == y):
                return False
        return True

    def _update_pots(self, announce=False):
        if self._pots_captured:
            return
        params, names, title1, title2 = self._compute_pot_assignment()
        changed = not self._same(params, self._pot_params)
        if changed:
            self._remove_param_listeners()
            for i, enc in enumerate(self._pots):
                p = params[i]
                if p is not None:
                    enc.connect_to(p)
                    cb = self._param_value_callback(consts.SCREEN_POT_OFFSET, i, p, names[i])
                    try:
                        p.add_value_listener(cb)
                        self._param_listeners.append((p, cb))
                    except Exception:
                        pass
                    self._screen_param(consts.SCREEN_POT_OFFSET, i, names[i], str(p))
                else:
                    enc.release_parameter()
                    self._screen_param(consts.SCREEN_POT_OFFSET, i, '', '')
            self._pot_params = params
        titles = (title1, title2)
        if announce or (changed and titles != self._pot_titles and self._pot_titles is not None
                        and not self._suppress_pot_notify):
            self.notify(title1, title2)
        self._pot_titles = titles
        try:
            if self._effective_pot_mode() == 'device':
                device = self.current_device()
                song = self.song()
                if device is not None and not (song.appointed_device == device):
                    song.appointed_device = device
        except Exception:
            pass

    # ----------------------------------------------------------- faders 49/61 --
    def _on_fader_layout(self, value):
        pass

    def _update_faders(self):
        if self._model not in consts.MODELS_WITH_FADERS:
            return
        params = [t.mixer_device.volume if t is not None else None for t in self.window_tracks()]
        params.append(self.song().master_track.mixer_device.volume)
        if self._same(params, self._fader_params):
            return
        for i, fader in enumerate(self._faders):
            p = params[i]
            if p is not None:
                fader.connect_to(p)
                name = 'Master' if i == 8 else self.window_tracks()[i].name
                self._screen_param(consts.SCREEN_FADER_OFFSET, i, name, str(p))
            else:
                fader.release_parameter()
        self._fader_params = params

    def _on_fader_button(self, index, value):
        if value == 0:
            return
        track = self.window_tracks()[index]
        if track is None:
            return
        mode = ('mute', 'solo', 'arm', 'select')[self._fader_button_mode]
        if mode == 'mute':
            track.mute = not track.mute
        elif mode == 'solo':
            track.solo = not track.solo
        elif mode == 'arm' and track.can_be_armed:
            track.arm = not track.arm
        elif mode == 'select':
            self.song().view.selected_track = track

    def _fader_button_leds(self):
        if self._model not in consts.MODELS_WITH_FADERS:
            return
        mode = ('mute', 'solo', 'arm', 'select')[self._fader_button_mode]
        selected = self.song().view.selected_track
        for i, track in enumerate(self.window_tracks()):
            spec = colors.OFF
            if track is not None:
                if mode == 'mute':
                    spec = colors.DIM_YELLOW if track.mute else colors.YELLOW
                elif mode == 'solo':
                    spec = colors.BLUE if track.solo else colors.DIM_BLUE
                elif mode == 'arm':
                    spec = (colors.RED if track.arm else colors.DIM_RED) if track.can_be_armed else colors.OFF
                else:
                    spec = colors.WHITE if track == selected else colors.from_live(track.color, 0.3)
            self._set_led(consts.LED_TARGET_CC, consts.FADER_BUTTON_CCS[i], spec)

    # ----------------------------------------------------------------- scale --
    def _live_scale(self):
        song = self.song()
        try:
            return (bool(song.scale_mode), song.scale_name, int(song.root_note) % 12)
        except Exception:
            return None

    def _on_scale_enabled(self, value):
        if settings.SYNC_SCALE_TO_LIVE:
            try:
                self.song().scale_mode = value != 0
            except Exception:
                pass
        self._scale_state = self._live_scale()

    def _on_scale_type(self, value):
        name = consts.FLKEY_SCALES.get(value)
        if settings.SYNC_SCALE_TO_LIVE and name:
            try:
                self.song().scale_name = name
            except Exception:
                self._log_error_once('scale name')
        self._scale_state = self._live_scale()

    def _on_scale_root(self, value):
        if settings.SYNC_SCALE_TO_LIVE:
            try:
                self.song().root_note = value % 12
            except Exception:
                pass
        self._scale_state = self._live_scale()

    def _push_scale_to_keyboard(self):
        """Live -> FLkey: lights the Scale button and puts the keys in key."""
        if not settings.SYNC_SCALE_TO_KEYBOARD:
            return
        state = self._live_scale()
        if state is None or state == self._scale_state:
            return
        self._scale_state = state
        enabled, name, root = state
        index = None
        for i, n in consts.FLKEY_SCALES.items():
            if n == name:
                index = i
        if index is not None:
            self._send((0xBF, consts.CC_SCALE_TYPE, index))
        self._send((0xBF, consts.CC_SCALE_ROOT, root))
        self._send((0xBF, consts.CC_SCALE_ENABLED, 127 if enabled else 0))
        if settings.DEBUG_MIDI:
            self.log('scale -> keyboard: %s' % (state,))

    # --------------------------------------------------------------- buttons --
    def _on_button(self, name, value):
        pressed = value > 0
        if name == 'shift':
            self._shift = pressed
            if not pressed:
                self._clear_pad_cache()
            return
        if pressed:
            self._held[name] = self._tick
        else:
            self._held.pop(name, None)
            return
        try:
            self._press(name, self._shift)
        except Exception:
            self._log_error_once('button %s' % name)

    def _press(self, name, shift):
        song = self.song()
        handler = getattr(self, '_btn_' + name, None)
        if handler is not None:
            handler(song, shift)

    # navigation
    def _select_track(self, delta):
        song = self.song()
        tracks = self._all_nav_tracks()
        current = song.view.selected_track
        idx = 0
        for i, t in enumerate(tracks):
            if t == current:
                idx = i
                break
        new = clamp(idx + delta, 0, len(tracks) - 1)
        if new != idx:
            song.view.selected_track = tracks[new]

    def _btn_track_up(self, song, shift):
        if shift:
            self._select_device(-1)
        else:
            self._select_track(-1)

    def _btn_track_down(self, song, shift):
        if shift:
            self._select_device(1)
        else:
            self._select_track(1)

    def _select_device(self, delta):
        song = self.song()
        track = song.view.selected_track
        devices = list(track.devices)
        if not devices:
            self.notify('Device', 'No devices')
            return
        current = track.view.selected_device
        idx = 0
        for i, d in enumerate(devices):
            if d == current:
                idx = i
                break
        new = clamp(idx + delta, 0, len(devices) - 1)
        song.view.select_device(devices[new])
        self._locked_device = None
        self.notify('Device %d/%d' % (new + 1, len(devices)), devices[new].name)

    def _btn_mixer_left(self, song, shift):
        self.move_tracks(-1 if shift else -8)

    def _btn_mixer_right(self, song, shift):
        self.move_tracks(1 if shift else 8)

    def _btn_page_left(self, song, shift):
        self._pad_mode.on_page(-1, shift)

    def _btn_page_right(self, song, shift):
        self._pad_mode.on_page(1, shift)

    def _btn_preset_up(self, song, shift):
        self._preset(-1, shift)

    def _btn_preset_down(self, song, shift):
        self._preset(1, shift)

    def _preset(self, direction, shift):
        mode = self._effective_pot_mode()
        if shift:
            if direction < 0:
                self._toggle_lock()
            else:
                self._toggle_device_on()
            return
        if mode == 'device':
            device = self.current_device()
            if device is None:
                self.notify('Device', 'No device')
                return
            banks, names = self._device_banks(device)
            new = clamp(self._bank_index + direction, 0, len(banks) - 1)
            self._bank_index = new
            self._update_pots()
            self.notify('Bank %d/%d' % (new + 1, len(banks)), names[new])
        elif mode == 'sends':
            num = len(self.song().return_tracks)
            if num == 0:
                self.notify('Sends', 'No return tracks')
                return
            self._send_index = clamp(self._send_index + direction, 0, num - 1)
            self._update_pots()
            self.notify('Pots: Send %s' % chr(65 + self._send_index), self._return_name(self._send_index))
        else:
            self.move_scenes(direction)

    def _toggle_lock(self):
        if self._locked_device is not None:
            self._locked_device = None
            self.notify('Device', 'Unlocked')
        else:
            device = self.current_device()
            if device is not None:
                self._locked_device = device
                self.notify('Locked to', device.name)
        self._force_pot_refresh()

    def _toggle_device_on(self):
        device = self.current_device()
        if device is None:
            return
        try:
            param = device.parameters[0]
            param.value = param.min if param.value > param.min else param.max
            self.notify(device.name, 'On' if param.value > param.min else 'Off')
        except Exception:
            pass

    # transport
    def _btn_play(self, song, shift):
        if shift:
            song.continue_playing()
            self.notify('Transport', 'Continue')
        elif song.is_playing and settings.PLAY_TOGGLES:
            song.stop_playing()
        else:
            song.start_playing()

    def _btn_stop(self, song, shift):
        if shift:
            song.stop_all_clips()
            self.notify('Stop', 'All clips')
        elif song.is_playing:
            song.stop_playing()
        else:
            song.current_song_time = 0.0

    def _btn_record(self, song, shift):
        if shift:
            song.session_automation_record = not song.session_automation_record
            self.notify('Automation arm', 'On' if song.session_automation_record else 'Off')
            return
        where = settings.RECORD_BUTTON
        if where == 'auto':
            where = 'session' if self.application().view.is_view_visible('Session') else 'arrangement'
        if where == 'session':
            song.session_record = not song.session_record
        else:
            song.record_mode = not song.record_mode

    def _btn_score_log(self, song, shift):
        if shift:
            view = self.application().view
            if view.is_view_visible('Session'):
                view.show_view('Arranger')
            else:
                view.show_view('Session')
            return
        try:
            if song.can_capture_midi:
                song.capture_midi()
                self.notify('Capture MIDI', 'Done')
            else:
                self.notify('Capture MIDI', 'Nothing to capture')
        except Exception:
            self.notify('Capture MIDI', 'Not available')

    def _btn_quantise(self, song, shift):
        if shift:
            song.loop = not song.loop
            self.notify('Loop', 'On' if song.loop else 'Off')
            return
        clip = self._focused_clip()
        if clip is None or not clip.is_midi_clip:
            self.notify('Quantise', 'Select a MIDI clip')
            return
        grid = song.midi_recording_quantization
        if _RQ is not None and grid == _RQ.rec_q_no_q:
            grid = _RQ.rec_q_sixtenth
        clip.quantize(grid, 1.0)
        self.notify('Quantised', QUANT_NAMES.get(grid, ''))

    def _btn_metronome(self, song, shift):
        if shift:
            self._last_metronome_tap = time.time()
            self._tap(song)
            return
        song.metronome = not song.metronome
        self.notify('Metronome', 'On' if song.metronome else 'Off')

    def _btn_tap_tempo(self, song, shift):
        if time.time() - self._last_metronome_tap > 0.08:
            self._tap(song)

    def _tap(self, song):
        song.tap_tempo()
        self.notify('Tap tempo', '%.1f BPM' % song.tempo)

    def _btn_undo(self, song, shift):
        if shift:
            clip = self._focused_clip()
            if clip is not None and clip.is_midi_clip:
                clip.duplicate_loop()
                self.notify('Clip loop', 'Duplicated')
            else:
                self.notify('Duplicate loop', 'Select a MIDI clip')
            return
        if song.can_undo:
            song.undo()
            self.notify('Undo')

    def _btn_redo(self, song, shift):
        if shift:
            song.re_enable_automation()
            self.notify('Automation', 'Re-enabled')
            return
        if song.can_redo:
            song.redo()
            self.notify('Redo')

    def _btn_solo_mute(self, song, shift):
        self._fader_button_mode = (self._fader_button_mode + 1) % 4
        self.notify('Fader buttons', ('Mute', 'Solo', 'Arm', 'Select')[self._fader_button_mode])

    def _focused_clip(self):
        song = self.song()
        clip = song.view.detail_clip
        if clip is None:
            slot = song.view.highlighted_clip_slot
            if slot is not None and slot.has_clip:
                clip = slot.clip
        return clip

    # --------------------------------------------------------------- auto-arm --
    def _update_implicit_arm(self, selected):
        if not settings.AUTO_ARM:
            return
        for track in self.song().tracks:
            try:
                want = track == selected and track.can_be_armed and track.has_midi_input
                if track.implicit_arm != want:
                    track.implicit_arm = want
            except Exception:
                pass

    def _clear_implicit_arm(self):
        if not settings.AUTO_ARM:
            return
        for track in self.song().tracks:
            try:
                if track.implicit_arm:
                    track.implicit_arm = False
            except Exception:
                pass

    # ------------------------------------------------------------------- tick --
    def update_display(self):
        start = time.perf_counter()
        super(FLkey, self).update_display()
        self._tick += 1
        self._prof_last = start
        try:
            self._update()
        except Exception:
            self._log_error_once('update')
        if settings.DEBUG_MIDI:
            self._mark('total', start)
            self._prof_report(start)

    # ---------------------------------------------------------- profiling --
    def _mark(self, name, since=None):
        """DEBUG_MIDI only: time spent since the previous mark."""
        if not settings.DEBUG_MIDI:
            return
        now = time.perf_counter()
        t0 = since if since is not None else self._prof_last
        stats = self._prof.setdefault(name, [0.0, 0.0, 0])
        d = (now - t0) * 1000.0
        stats[0] += d
        stats[1] = max(stats[1], d)
        stats[2] += 1
        if since is None:
            self._prof_last = now

    def _prof_report(self, start):
        if self._prof_prev_tick is not None:
            gap = (start - self._prof_prev_tick) * 1000.0
            self._prof_gap_max = max(self._prof_gap_max, gap)
        self._prof_prev_tick = start
        if self._tick % 50:
            return
        parts = ['%s avg %.1f max %.1f' % (k, v[0] / max(1, v[2]), v[1]) for k, v in sorted(self._prof.items())]
        self.log('timing ms (50 ticks): max gap between ticks %.0f | %s' % (self._prof_gap_max, ' | '.join(parts)))
        self._prof = {}
        self._prof_gap_max = 0.0

    def _update(self):
        song = self.song()

        # selection follow
        selected = song.view.selected_track
        if self._last_selected_track is None or not (selected == self._last_selected_track):
            self._last_selected_track = selected
            self._update_implicit_arm(selected)
            if settings.WINDOW_FOLLOWS_SELECTION:
                tracks = self.tracks()
                for i, t in enumerate(tracks):
                    if t == selected:
                        if i < self.track_offset or i >= self.track_offset + 8:
                            self.track_offset = max(0, min(i, max(0, len(tracks) - 8)))
                        break
            try:
                self.notify('Track', selected.name)
            except Exception:
                pass
            self._suppress_pot_notify = True
        else:
            self._suppress_pot_notify = False

        num_tracks = len(song.visible_tracks)
        self.track_offset = clamp(self.track_offset, 0, max(0, num_tracks - 1))
        self.scene_offset = clamp(self.scene_offset, 0, max(0, len(song.scenes) - 1))

        self._push_scale_to_keyboard()

        self._mark('selection')
        # tempo to keyboard
        if settings.SEND_TEMPO_TO_KEYBOARD:
            tempo = int(round(song.tempo))
            if tempo != self._last_tempo:
                self._last_tempo = tempo
                self._send_sysex((consts.TEMPO_COMMAND, (tempo >> 7) & 0x7F, tempo & 0x7F))

        self._mark('scale_tempo')
        # session ring
        highlight = (self.track_offset, self.scene_offset)
        if highlight != self._last_highlight:
            self._last_highlight = highlight
            try:
                self._c_instance.set_session_highlight(self.track_offset, self.scene_offset, 8, 2, False)
            except Exception:
                pass

        self._mark('session_ring')
        # hold-to-repeat
        for name, since in list(self._held.items()):
            if name in REPEATABLE and self._tick - since >= settings.REPEAT_DELAY_TICKS:
                try:
                    self._press(name, self._shift)
                except Exception:
                    self._log_error_once('repeat %s' % name)

        self._mark('repeat')
        # pads
        mode = self._pad_mode
        mode.update()
        if mode.owns_pads and not self._shift:
            layout = MODE_TO_PAD_LAYOUT.get(self._pad_mode_name)
            note_sets = consts.pad_note_sets(layout)
            if note_sets:
                specs = mode.render()
                for notes in note_sets:
                    for note, spec in zip(notes, specs):
                        self._set_led(consts.LED_TARGET_NOTE, note, spec)

        self._mark('pads')
        # pots & faders
        self.refresh_pot_capture()
        self._update_pots()
        self._update_faders()

        self._mark('pots_faders')
        # button LEDs
        self._button_leds()
        self._fader_button_leds()
        self._mark('button_leds')
        self._flush_leds()
        self._mark('flush')

    def _button_leds(self):
        song = self.song()
        tracks = self._all_nav_tracks()
        selected = song.view.selected_track
        first = len(tracks) > 0 and tracks[0] == selected
        last = len(tracks) > 0 and tracks[-1] == selected
        on, dim, off = ('pal', consts.PAL_WHITE), ('pal', consts.PAL_DIM_WHITE), colors.OFF
        self._set_led(consts.LED_TARGET_CC, consts.BUTTON_LEDS['track_up'], dim if first else on)
        self._set_led(consts.LED_TARGET_CC, consts.BUTTON_LEDS['track_down'], dim if last else on)
        up = down = dim
        mode = self._effective_pot_mode()
        if mode == 'device':
            device = self.current_device()
            if device is not None:
                num = self._num_banks
                up = on if self._bank_index > 0 else dim
                down = on if self._bank_index < num - 1 else dim
        elif mode == 'sends':
            num = len(song.return_tracks)
            up = on if self._send_index > 0 else dim
            down = on if self._send_index < num - 1 else dim
        else:
            up = on if self.scene_offset > 0 else dim
            down = on if self.scene_offset < len(song.scenes) - 1 else dim
        self._set_led(consts.LED_TARGET_CC, consts.BUTTON_LEDS['preset_up'], up)
        self._set_led(consts.LED_TARGET_CC, consts.BUTTON_LEDS['preset_down'], down)
        if self._model in consts.MODELS_WITH_FADERS:
            self._set_led(consts.LED_TARGET_CC, consts.BUTTON_LEDS['solo_mute'], on)
