"""The bench's steps on the emulated board: a good board passes them all, and the faults of ../../../bringup/test_bringup.py are found there too."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "bringup"))
import test_bringup                                                     # noqa: E402
from test_bringup import *                                              # noqa: F401,F403,E402

del test_a_crossed_wire_is_found                                        # noqa: F821  the wires themselves are crossed in test_wiring.py
