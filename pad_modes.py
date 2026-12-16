# Pad modes. Pad index 0-7 = top row (left->right), 8-15 = bottom row.
from __future__ import absolute_import, print_function, unicode_literals

import Live

from . import colors, consts, settings

NOTE_NAMES = ('C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B')
WHITE_KEYS = (0, 2, 4, 5, 7, 9, 11)

FALLBACK_SCALES = {
    'Major': (0, 2, 4, 5, 7, 9, 11),
    'Minor': (0, 2, 3, 5, 7, 8, 10),
    'Dorian': (0, 2, 3, 5, 7, 9, 10),
    'Mixolydian': (0, 2, 4, 5, 7, 9, 10),
    'Lydian': (0, 2, 4, 6, 7, 9, 11),
    'Phrygian': (0, 1, 3, 5, 7, 8, 10),
    'Locrian': (0, 1, 3, 5, 6, 8, 10),
    'Harmonic Minor': (0, 2, 3, 5, 7, 8, 11),
    'Minor Pentatonic': (0, 3, 5, 7, 10),
    'Major Pentatonic': (0, 2, 4, 7, 9),
}


def note_name(pitch):
    return '%s%d' % (NOTE_NAMES[pitch % 12], pitch // 12 - 2)


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def is_armed(track):
    try:
        return track.can_be_armed and (track.arm or getattr(track, 'implicit_arm', False))
    except Exception:
        return False


class PadMode(object):
    name = ''
    owns_pads = True

    def __init__(self, host):
        self.h = host

    def song(self):
        return self.h.song()

    def enter(self):
        pass

    def exit(self):
        pass

    def update(self):
        pass

    def render(self):
        return [colors.OFF] * 16

    def on_pad(self, index, velocity):
        pass

    def on_page(self, direction, shift):
        pass

    def captures_pots(self):
        return False

    def pot_edit(self, index, delta):
        return False

    def pot_edit_names(self):
        return [''] * 8


class DeviceOwnedMode(PadMode):
    """Scale Chord / User Chord / Custom: the keyboard drives the pads itself."""
    owns_pads = False

    def __init__(self, host, name):
        super(DeviceOwnedMode, self).__init__(host)
        self.name = name


# ----------------------------------------------------------------- Session --
class SessionMode(PadMode):
    name = 'Session'

    def render(self):
        h = self.h
        tracks = h.window_tracks()
        out = []
        for row in (0, 1):
            scene_index = h.scene_offset + row
            for col in range(8):
                out.append(self._slot_color(tracks[col], scene_index))
        return out

    def _slot_color(self, track, scene_index):
        h = self.h
        if track is None:
            return colors.OFF
        slots = track.clip_slots
        if scene_index >= len(slots):
            return colors.OFF
        slot = slots[scene_index]
        if slot.has_clip:
            clip = slot.clip
            color = clip.color
            if clip.is_recording:
                return h.breath(0xFF0000)
            if clip.is_triggered:
                return h.blink(colors.from_live(color), colors.OFF)
            if clip.is_playing:
                return h.breath(color)
            return colors.from_live(color, 0.4)
        if slot.is_triggered:
            return h.blink(colors.RED if is_armed(track) else colors.GREEN, colors.OFF)
        if getattr(slot, 'controls_other_clips', False):
            if slot.is_playing:
                return h.breath(track.color)
            return colors.from_live(track.color, 0.15)
        if is_armed(track):
            return colors.DIM_RED
        return colors.OFF

    def on_pad(self, index, velocity):
        if velocity == 0:
            return
        h = self.h
        song = self.song()
        track = h.window_tracks()[index % 8]
        scene_index = h.scene_offset + index // 8
        if track is None or scene_index >= len(track.clip_slots):
            return
        slot = track.clip_slots[scene_index]
        if slot.has_clip or is_armed(track) or getattr(slot, 'controls_other_clips', False):
            slot.fire()
        else:
            track.stop_all_clips()
        if settings.DEBUG_MIDI:
            try:
                h.log('session fire: track=%s scene=%d has_clip=%s triggered=%s playing_slot=%s' % (
                    track.name, scene_index + 1, slot.has_clip, slot.is_triggered,
                    track.playing_slot_index + 1))
            except Exception:
                pass
        if settings.SELECT_TRACK_ON_LAUNCH:
            try:
                song.view.selected_track = track
                song.view.selected_scene = song.scenes[scene_index]
            except Exception:
                pass

    def on_page(self, direction, shift):
        self.h.move_scenes(direction * (2 if shift else 1))


# ------------------------------------------------------------------ Scenes --
LOWER_FUNCTIONS = ('stop', 'mute', 'solo', 'arm', 'select')


class ScenesMode(PadMode):
    """Top row: launch 8 scenes. Bottom row: stop / mute / solo / arm / select."""
    name = 'Scenes'

    def __init__(self, host):
        super(ScenesMode, self).__init__(host)
        self.lower = 0

    def render(self):
        h = self.h
        song = self.song()
        scenes = song.scenes
        tracks = list(song.visible_tracks)
        playing = set()
        for t in tracks:
            try:
                if t.playing_slot_index >= 0:
                    playing.add(t.playing_slot_index)
            except Exception:
                pass
        out = []
        for col in range(8):
            s = h.scene_offset + col
            if s >= len(scenes):
                out.append(colors.OFF)
                continue
            scene = scenes[s]
            color = scene.color or 0x9A9A9A
            if scene.is_triggered:
                out.append(h.blink(colors.GREEN, colors.OFF))
            elif s in playing:
                out.append(h.breath(color))
            elif self._scene_empty(scene, s, tracks):
                out.append(colors.scaled(colors.DIM_WHITE, 0.4))
            else:
                out.append(colors.from_live(color, 0.45))
        window = h.window_tracks()
        func = LOWER_FUNCTIONS[self.lower]
        for col in range(8):
            out.append(self._lower_color(window[col], func))
        return out

    @staticmethod
    def _scene_empty(scene, index, tracks):
        try:
            return scene.is_empty
        except Exception:
            for t in tracks:
                try:
                    if t.clip_slots[index].has_clip:
                        return False
                except Exception:
                    pass
            return True

    def _lower_color(self, track, func):
        if track is None:
            return colors.OFF
        try:
            if func == 'stop':
                if track.fired_slot_index == -2:
                    return self.h.blink(colors.RED, colors.OFF)
                return colors.RED if track.playing_slot_index >= 0 else colors.DIM_RED
            if func == 'mute':
                return colors.DIM_YELLOW if track.mute else colors.YELLOW
            if func == 'solo':
                return colors.BLUE if track.solo else colors.DIM_BLUE
            if func == 'arm':
                if not track.can_be_armed:
                    return colors.OFF
                return colors.RED if track.arm else colors.DIM_RED
            if func == 'select':
                if track == self.song().view.selected_track:
                    return colors.WHITE
                return colors.from_live(track.color, 0.35)
        except Exception:
            pass
        return colors.OFF

    def on_pad(self, index, velocity):
        if velocity == 0:
            return
        h = self.h
        song = self.song()
        if index < 8:
            s = h.scene_offset + index
            if s < len(song.scenes):
                scene = song.scenes[s]
                scene.fire()
                try:
                    song.view.selected_scene = scene
                except Exception:
                    pass
            return
        track = h.window_tracks()[index - 8]
        if track is None:
            return
        func = LOWER_FUNCTIONS[self.lower]
        if func == 'stop':
            track.stop_all_clips()
        elif func == 'mute':
            track.mute = not track.mute
        elif func == 'solo':
            track.solo = not track.solo
        elif func == 'arm':
            if track.can_be_armed:
                track.arm = not track.arm
        elif func == 'select':
            song.view.selected_track = track

    def on_page(self, direction, shift):
        if shift:
            self.lower = (self.lower + direction) % len(LOWER_FUNCTIONS)
            self.h.notify('Lower row', LOWER_FUNCTIONS[self.lower].title())
        else:
            self.h.move_scenes(direction * 8)


# -------------------------------------------------------------- Instrument --
class InstrumentMode(PadMode):
    """Drum Rack pads when the track has one, otherwise melodic note pads.
    Pad presses are translated by Live straight to the track (no latency)."""
    name = 'Instrument'

    def __init__(self, host):
        super(InstrumentMode, self).__init__(host)
        self.base_note = settings.MELODIC_BASE_NOTE
        self._applied = None
        self._targets = [None] * 16
        self._drum = None

    def enter(self):
        self._applied = None
        self.update()

    def exit(self):
        self.h.restore_pad_translation(consts.PAD_LAYOUT_INSTRUMENT)
        self._applied = None

    # --- layout -----------------------------------------------------------
    def _scale(self):
        song = self.song()
        try:
            if not song.scale_mode:
                return None
        except Exception:
            return None
        try:
            intervals = tuple(song.scale_intervals)
            if intervals:
                return intervals
        except Exception:
            pass
        return FALLBACK_SCALES.get(getattr(song, 'scale_name', ''), None)

    def _root(self):
        try:
            return int(self.song().root_note) % 12
        except Exception:
            return 0

    def _compute_targets(self):
        track = self.song().view.selected_track
        drum = self.h.find_drum_rack(track)
        self._drum = drum
        targets = []
        if drum is not None:
            try:
                base = int(drum.view.drum_pads_scroll_position) * 4
            except Exception:
                base = 36
            for idx in range(16):
                col = idx % 8
                row_from_bottom = 1 - idx // 8
                if settings.DRUM_LAYOUT == 'linear':
                    note = base + row_from_bottom * 8 + col
                else:
                    half = col // 4
                    grid_row = half * 2 + row_from_bottom
                    note = base + grid_row * 4 + col % 4
                targets.append(note if 0 <= note <= 127 else None)
            return targets
        scale = self._scale()
        root = self._root()
        for idx in range(16):
            col = idx % 8
            row_from_bottom = 1 - idx // 8
            if scale:
                n = len(scale)
                degree = col + row_from_bottom * n
                start = (self.base_note // 12) * 12 + root
                if start > self.base_note + 6:
                    start -= 12
                note = start + 12 * (degree // n) + scale[degree % n]
            else:
                note = self.base_note + row_from_bottom * 8 + col
            targets.append(note if 0 <= note <= 127 else None)
        return targets

    def update(self):
        targets = self._compute_targets()
        self._targets = targets
        if targets != self._applied:
            self.h.apply_pad_translation(consts.PAD_LAYOUT_INSTRUMENT, targets)
            self._applied = targets

    # --- LEDs ---------------------------------------------------------------
    def render(self):
        out = []
        track = self.song().view.selected_track
        track_color = getattr(track, 'color', colors.DEFAULT_TRACK_COLOR)
        drum = self._drum
        if drum is not None:
            try:
                pads = drum.drum_pads
                selected = drum.view.selected_drum_pad
            except Exception:
                pads, selected = None, None
            for note in self._targets:
                if note is None or pads is None:
                    out.append(colors.OFF)
                    continue
                pad = pads[note]
                if selected is not None and pad == selected:
                    out.append(colors.WHITE)
                elif len(pad.chains):
                    try:
                        c = pad.chains[0].color
                    except Exception:
                        c = track_color
                    out.append(colors.from_live(c, 0.25 if pad.mute else 0.85))
                else:
                    out.append(colors.scaled(colors.DIM_WHITE, 0.5))
            return out
        scale = self._scale()
        root = self._root()
        for note in self._targets:
            if note is None:
                out.append(colors.OFF)
                continue
            pc = note % 12
            if scale:
                if pc == root:
                    out.append(colors.from_live(track_color, 1.0))
                else:
                    out.append(colors.scaled(colors.WHITE, 0.18))
            else:
                if pc == 0:
                    out.append(colors.from_live(track_color, 1.0))
                elif pc in WHITE_KEYS:
                    out.append(colors.scaled(colors.WHITE, 0.18))
                else:
                    out.append(colors.scaled(colors.WHITE, 0.03))
        return out

    def on_page(self, direction, shift):
        if self._drum is not None:
            try:
                view = self._drum.view
                pos = clamp(int(view.drum_pads_scroll_position) + direction * (1 if shift else 4), 0, 28)
                view.drum_pads_scroll_position = pos
                self.h.notify('Drum pads', '%s - %s' % (note_name(pos * 4), note_name(pos * 4 + 15)))
            except Exception:
                pass
            return
        self.base_note = clamp(self.base_note + direction * (1 if shift else 12), 0, 112)
        self.h.notify('Pads from', note_name(self.base_note))


# --------------------------------------------------------------- Sequencer --
EDIT_NAMES = ('Pitch', 'Velocity', 'Release Vel', 'Length', 'Chance', 'Vel Range', 'Mute', 'Nudge')


class SequencerMode(PadMode):
    """16-step sequencer for the selected clip. Hold step(s) + turn pots to edit:
    1 Pitch  2 Velocity  3 Release velocity  4 Length
    5 Probability  6 Velocity range  7 Mute  8 Nudge"""
    name = 'Sequencer'

    def __init__(self, host):
        super(SequencerMode, self).__init__(host)
        self.page = 0
        self.pitch = settings.SEQ_DEFAULT_PITCH
        self.held = {}
        self._pitch_acc = 0

    @property
    def step(self):
        return float(settings.SEQ_STEP_LENGTH)

    def exit(self):
        self.held.clear()

    def captures_pots(self):
        return bool(self.held)

    def pot_edit_names(self):
        return list(EDIT_NAMES)

    # --- target clip ----------------------------------------------------------
    def _target(self, create=False):
        song = self.song()
        track = song.view.selected_track
        try:
            if track is None or not track.has_midi_input:
                return track, None
        except Exception:
            return track, None
        slot = song.view.highlighted_clip_slot
        clip = None
        try:
            if slot is not None and slot.has_clip and slot.clip.is_midi_clip:
                clip = slot.clip
            elif track.playing_slot_index >= 0:
                s = track.clip_slots[track.playing_slot_index]
                if s.has_clip and s.clip.is_midi_clip:
                    clip = s.clip
            if clip is None and create and slot is not None and not slot.has_clip:
                slot.create_clip(float(settings.SEQ_NEW_CLIP_LENGTH))
                clip = slot.clip
                self.page = 0
                self.h.notify('New clip', '%d beats' % int(settings.SEQ_NEW_CLIP_LENGTH))
        except Exception:
            clip = None
        return track, clip

    def _pitch_for(self, track):
        drum = self.h.find_drum_rack(track)
        if drum is not None:
            try:
                pad = drum.view.selected_drum_pad
                if pad is not None:
                    return pad.note, drum
            except Exception:
                pass
        return self.pitch, None

    def _page_start(self, clip):
        return clip.loop_start + self.page * 16 * self.step

    def _notes_by_step(self, clip, pitch):
        step = self.step
        start = self._page_start(clip)
        result = {}
        try:
            notes = clip.get_notes_extended(pitch, 1, start - step / 2.0, 16 * step)
        except Exception:
            return result
        for n in notes:
            idx = int(round((n.start_time - start) / step))
            if 0 <= idx < 16:
                result.setdefault(idx, []).append(n)
        return result

    def _num_pages(self, clip):
        length = max(self.step, clip.loop_end - clip.loop_start)
        pages = int((length - 1e-6) // (16 * self.step)) + 1
        return max(1, pages)

    # --- LEDs -------------------------------------------------------------------
    def render(self):
        h = self.h
        track, clip = self._target()
        if clip is None:
            try:
                fill = colors.scaled(colors.DIM_WHITE, 0.4) if track is not None and track.has_midi_input else colors.OFF
            except Exception:
                fill = colors.OFF
            return [fill] * 16
        pitch, _ = self._pitch_for(track)
        step = self.step
        if settings.SEQ_FOLLOW_PLAYHEAD and clip.is_playing and not self.held:
            pos = clip.playing_position - clip.loop_start
            self.page = clamp(int(pos // (16 * step)), 0, self._num_pages(clip) - 1)
        start = self._page_start(clip)
        notes = self._notes_by_step(clip, pitch)
        playhead = -1
        if clip.is_playing:
            playhead = int((clip.playing_position - start) // step)
        color = clip.color
        out = []
        for i in range(16):
            t = start + i * step
            if i in self.held:
                out.append(colors.WHITE)
            elif i == playhead:
                out.append(colors.RED if clip.is_recording else colors.scaled(colors.WHITE, 0.7))
            elif i in notes:
                muted = all(n.mute for n in notes[i])
                out.append(colors.from_live(color, 0.2 if muted else 1.0))
            elif t < clip.loop_end - 1e-6:
                beat_start = (i % 4 == 0)
                out.append(colors.from_live(color, 0.1 if beat_start else 0.04))
            else:
                out.append(colors.OFF)
        return out

    # --- input ------------------------------------------------------------------
    def on_pad(self, index, velocity):
        if velocity == 0:
            info = self.held.pop(index, None)
            if info and not info['created'] and not info['edited']:
                self._remove(info)
            if not self.held:
                self.h.refresh_pot_capture()
            return
        track, clip = self._target(create=True)
        if clip is None:
            self.h.notify('Select a MIDI', 'track or clip')
            return
        pitch, _ = self._pitch_for(track)
        step = self.step
        t = self._page_start(clip) + index * step
        if t >= clip.loop_end - 1e-6:
            self._extend(clip, self._page_start(clip) + 16 * step)
        existing = self._notes_by_step(clip, pitch).get(index)
        info = {'clip': clip, 'pitch': pitch, 'time': t, 'created': False, 'edited': False, 'ids': []}
        if existing:
            info['ids'] = [n.note_id for n in existing]
        else:
            vel = settings.SEQ_DEFAULT_VELOCITY
            spec = Live.Clip.MidiNoteSpecification(pitch=pitch, start_time=t,
                                                   duration=float(settings.SEQ_NOTE_LENGTH),
                                                   velocity=vel, mute=False)
            ids = clip.add_new_notes((spec,))
            try:
                info['ids'] = list(ids)
            except Exception:
                info['ids'] = []
            info['created'] = True
        self.held[index] = info
        self.h.refresh_pot_capture()

    def _extend(self, clip, new_end):
        try:
            if new_end > clip.end_marker:
                clip.end_marker = new_end
            clip.loop_end = new_end
            self.h.notify('Clip length', '%g bars' % ((new_end - clip.loop_start) / 4.0))
        except Exception:
            pass

    def _remove(self, info):
        clip = info['clip']
        try:
            if info['ids']:
                clip.remove_notes_by_id(info['ids'])
                return
        except Exception:
            pass
        try:
            step = self.step
            clip.remove_notes_extended(info['pitch'], 1, info['time'] - step / 2.0, step)
        except Exception:
            pass

    def _held_notes(self):
        infos = list(self.held.values())
        if not infos:
            return None, []
        clip = infos[0]['clip']
        ids = []
        for info in infos:
            ids.extend(info['ids'])
        try:
            return clip, clip.get_notes_by_id(ids)
        except Exception:
            pass
        try:
            all_notes = clip.get_notes_extended(0, 128, clip.loop_start - 1.0, clip.loop_end - clip.loop_start + 2.0)
            wanted = set(ids)
            return clip, [n for n in all_notes if n.note_id in wanted]
        except Exception:
            return clip, []

    def pot_edit(self, index, delta):
        if not self.held or delta == 0:
            return False
        clip, notes = self._held_notes()
        if clip is None or not len(notes):
            return True
        step = self.step
        grid_for = {}
        for info in self.held.values():
            for i in info['ids']:
                grid_for[i] = info['time']
        text = ''
        if index == 0:
            self._pitch_acc += delta
            semis = int(self._pitch_acc / 2)
            if semis == 0:
                return True
            self._pitch_acc -= semis * 2
            if self.h.find_drum_rack(self.song().view.selected_track) is not None:
                return True
        for n in notes:
            if index == 0:
                n.pitch = clamp(n.pitch + semis, 0, 127)
                text = note_name(n.pitch)
            elif index == 1:
                n.velocity = clamp(n.velocity + delta, 1, 127)
                text = '%d' % int(n.velocity)
            elif index == 2:
                n.release_velocity = clamp(n.release_velocity + delta, 0, 127)
                text = '%d' % int(n.release_velocity)
            elif index == 3:
                n.duration = max(1.0 / 64, n.duration + delta * step / 8.0)
                text = '%.2f steps' % (n.duration / step)
            elif index == 4:
                n.probability = clamp(n.probability + delta / 100.0, 0.0, 1.0)
                text = '%d%%' % int(round(n.probability * 100))
            elif index == 5:
                n.velocity_deviation = clamp(n.velocity_deviation + delta, -127, 127)
                text = '%+d' % int(n.velocity_deviation)
            elif index == 6:
                n.mute = delta > 0
                text = 'Muted' if n.mute else 'On'
            elif index == 7:
                grid = grid_for.get(n.note_id, n.start_time)
                n.start_time = clamp(n.start_time + delta * step / 24.0, grid - step * 0.49, grid + step * 0.49)
                text = '%+d%%' % int(round((n.start_time - grid) / step * 100))
        try:
            clip.apply_note_modifications(notes)
        except Exception as e:
            self.h.log('note edit failed: %s' % e)
        if index == 0 and len(notes):
            self.pitch = notes[0].pitch
            for info in self.held.values():
                info['pitch'] = self.pitch
        for info in self.held.values():
            info['edited'] = True
        self.h.show_pot_edit(index, EDIT_NAMES[index], text)
        return True

    def on_page(self, direction, shift):
        track, clip = self._target()
        if shift:
            pitch, drum = self._pitch_for(track)
            if drum is not None:
                try:
                    note = clamp(pitch + direction, 0, 127)
                    drum.view.selected_drum_pad = drum.drum_pads[note]
                    pad = drum.drum_pads[note]
                    self.h.notify('Drum pad', pad.name or note_name(note))
                except Exception:
                    pass
            else:
                self.pitch = clamp(self.pitch + direction, 0, 127)
                self.h.notify('Step note', note_name(self.pitch))
            return
        if clip is None:
            return
        pages = self._num_pages(clip)
        self.page = clamp(self.page + direction, 0, pages)   # one extra page = extend the clip
        label = 'Page %d/%d' % (self.page + 1, pages)
        if self.page >= pages:
            label = 'Page %d (new)' % (self.page + 1)
        self.h.notify('Sequencer', label)
