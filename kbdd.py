#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Launcher for kb-dd-distill CLI."""
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from kbdd.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
