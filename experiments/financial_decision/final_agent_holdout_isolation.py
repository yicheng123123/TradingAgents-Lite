"""Linux filesystem allowlisting and per-cell SQLite budget RPC."""
import ctypes
import json
import os
from pathlib import Path
import platform
import struct

# Linux x86_64 Landlock syscall numbers and filesystem access flags.
READ = (1 << 2) | (1 << 3)
WRITE = (1 << 1) | sum(1 << bit for bit in range(4, 15))
EXECUTE = 1
FILE = EXECUTE | (1 << 1) | (1 << 2) | (1 << 14)
VERSION = 1
PATH_BENEATH = 1
NO_NEW_PRIVS = 38


def landlock_abi():
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise RuntimeError("The Holdout isolation implementation requires Linux x86_64")
    return _syscall(444, 0, 0, VERSION)


def _syscall(number, *args):
    libc = ctypes.CDLL(None, use_errno=True)
    libc.syscall.restype = ctypes.c_long
    result = libc.syscall(number, *args)
    if result < 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))
    return result


def isolate(read_paths, write_paths=(), execute_paths=()):
    """Apply a default-deny Landlock domain; restrictions survive subprocesses."""
    abi = landlock_abi()
    if abi < 3:
        raise RuntimeError("Landlock v3 or newer is required for truncation protection")
    handled = READ | WRITE | EXECUTE
    attr = ctypes.c_uint64(handled)
    ruleset = _syscall(444, ctypes.byref(attr), ctypes.sizeof(attr), 0)
    try:
        grants = {}
        for paths, access in ((read_paths, READ), (write_paths, READ | WRITE),
                              (execute_paths, READ | EXECUTE)):
            for path in paths:
                p = Path(path).resolve(strict=True)
                grants[p] = grants.get(p, 0) | access
        for path, access in grants.items():
            fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                allowed = access if path.is_dir() else access & FILE
                rule = ctypes.create_string_buffer(struct.pack("=Qi", allowed, fd))
                _syscall(445, ruleset, PATH_BENEATH, ctypes.byref(rule), 0)
            finally:
                os.close(fd)
        libc = ctypes.CDLL(None, use_errno=True)
        if libc.prctl(NO_NEW_PRIVS, 1, 0, 0, 0) != 0:
            error = ctypes.get_errno()
            raise OSError(error, os.strerror(error))
        _syscall(446, ruleset, 0)
    finally:
        os.close(ruleset)


def require_denied(path):
    try:
        fd = os.open(path, os.O_RDONLY)
    except PermissionError:
        return
    os.close(fd)
    raise RuntimeError("A forbidden scoring path is reachable inside the predictor")


def send(channel, message):
    channel.send_bytes(json.dumps(message, ensure_ascii=False, allow_nan=False).encode())


def receive(channel):
    return json.loads(channel.recv_bytes(64 * 1024 * 1024))
