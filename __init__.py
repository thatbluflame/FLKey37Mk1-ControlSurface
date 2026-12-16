# Novation FLkey 37 / 49 / 61 (MK1) - Ableton Live 12 control surface.
#
# In Live: Settings > Link, Tempo & MIDI
#   Control Surface: FLKey
#   Input:  MIDIIN2 (FLkey MIDI)     <- the DAW port, NOT "FLkey MIDI"
#   Output: MIDIOUT2 (FLkey MIDI)
#   MIDI Ports: "FLkey MIDI" In -> Track ON;  "MIDIIN2 (FLkey MIDI)" In -> Track ON + Remote ON
from __future__ import absolute_import, print_function, unicode_literals

from _Framework.Capabilities import (CONTROLLER_ID_KEY, NOTES_CC, PORTS_KEY, REMOTE, SCRIPT, SYNC,
                                     controller_id, inport, outport)

from .flkey import FLkey


def get_capabilities():
    return {
        CONTROLLER_ID_KEY: controller_id(vendor_id=0x1235, product_ids=[0x0102, 0x0103, 0x0104, 0x013D],
                                         model_name=['FLkey MIDI', 'FLkey 37', 'FLkey 49', 'FLkey 61']),
        PORTS_KEY: [
            inport(props=[NOTES_CC, REMOTE]),
            inport(props=[NOTES_CC, SCRIPT, REMOTE]),
            outport(props=[NOTES_CC, SYNC, REMOTE]),
            outport(props=[NOTES_CC, SCRIPT, REMOTE]),
        ],
    }


def create_instance(c_instance):
    return FLkey(c_instance)
