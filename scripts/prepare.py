#!/usr/bin/env python3
"""Build and execute the native Go dataset preparation engine.

The Go engine (scripts/prepare_go/main.go) is the primary preparation
implementation. It supports full corpus preparation and change-set incremental
preparation (--changed PATH ...). A Go toolchain is required on first run; the
compiled binary is cached under .build/ and rebuilt when main.go changes.
"""
from __future__ import annotations
import os, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'scripts'/'prepare_go'
BIN=ROOT/'.build'/'prepare-go'
MODE='faithful'
def ensure_binary():
    if BIN.exists() and BIN.stat().st_mtime_ns >= max((SRC/'main.go').stat().st_mtime_ns,(SRC/'go.mod').stat().st_mtime_ns):
        return
    BIN.parent.mkdir(parents=True,exist_ok=True)
    subprocess.run(['go','build','-o',str(BIN),'.'],cwd=SRC,check=True)
if __name__=='__main__':
    ensure_binary()
    os.execv(str(BIN),[str(BIN),'--root',str(ROOT),'--mode',MODE,*sys.argv[1:]])
