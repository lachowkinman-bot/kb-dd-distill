# -*- coding: utf-8 -*-
"""Synthetic helper for selftest only."""


def normalize(text: str) -> str:
    return " ".join((text or "").split())
