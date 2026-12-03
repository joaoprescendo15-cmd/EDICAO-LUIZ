"""A heavy tool's turn on the processor or the graphics card, from inside Python (tools/run_locked.py has the rules):

    from heavy import heavy, hold_until_exit
    with heavy("gpu"):          # "cpu", "gpu", "cpu+gpu"; no argument: the tool's part in tools/heavy_steps.json
        ...
    hold_until_exit("gpu")      # a script with no main(): hold the turn until the process ends

Standard library only.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run_locked import hold_until_exit, turn as heavy  # noqa: E402,F401
