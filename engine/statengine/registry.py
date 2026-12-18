"""Analiz prosedürleri kaydı."""
from __future__ import annotations

from typing import Callable

PROCS: dict[str, tuple[str, Callable]] = {}


def proc(pid: str, title: str):
    def deco(fn: Callable) -> Callable:
        PROCS[pid] = (title, fn)
        return fn

    return deco
