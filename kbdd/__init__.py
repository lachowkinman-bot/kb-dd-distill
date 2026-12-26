# -*- coding: utf-8 -*-
"""kb-dd-distill: self-contained knowledge-base due-diligence and distillation toolkit."""
import sys

sys.dont_write_bytecode = True
from .common import read_version

__all__ = ["read_version"]
__version__ = read_version()
