"""Checks that must pass before anything privileged happens."""

import contextlib
import fcntl
import os
import re
import stat
from pathlib import Path

from . import sysfs
from .sysfs import EXIT_BUSY, EXIT_PERMISSION, CliError, read

# CVE-2026-138829. Kernels whose hp_bioscfg is known to size the empty-password field correctly.
# Ubuntu 7.0.0-45 carries the fix; the 7.0.0-44 and -56 binaries were inspected.
# Anything not listed here is treated as unsafe.
_FIXED_UBUNTU = re.compile(r"7\.0\.0-(\d+)-generic")
_FIRST_FIXED_ABI = 45


def kernel_release():
    return os.uname().release


def ubuntu_signature():
    """Set by Ubuntu kernels only, e.g. 'Ubuntu 7.0.0-56.56-generic 7.0.14'."""
    return read(sysfs.PROC / "version_signature")


def _verified(release):
    match = _FIXED_UBUNTU.fullmatch(release)
    if not match or int(match.group(1)) < _FIRST_FIXED_ABI:
        return False
    # The release string alone can be chosen by whoever builds a kernel.
    signature = (ubuntu_signature() or "").split()
    abi = match.group(1)
    return (len(signature) >= 2 and signature[0] == "Ubuntu"
            and re.fullmatch(rf"7\.0\.0-{abi}\.\d+-generic", signature[1]) is not None)


def write_block_reason():
    """Why firmware writes are refused on this kernel, or None if they are allowed.

    The overflow happens whenever the driver holds no password, which is also
    the case with a BIOS password set but not supplied, so no password state
    makes an unfixed kernel safe.
    """
    release = kernel_release()
    if _verified(release):
        return None
    return (f"kernel {release} is not known to be free of an hp_bioscfg heap overflow "
            "(CVE-2026-138829). Only Ubuntu 7.0.0-45-generic or newer 7.0.0 kernels are verified.")


def _root_owned(path):
    info = os.lstat(path)
    mode = info.st_mode
    if stat.S_ISLNK(mode) or info.st_uid != 0 or mode & stat.S_IWOTH:
        return False
    return not (mode & stat.S_IWGRP and info.st_gid != 0)


def untrusted_code_path(files):
    """First path among the files and their parents that a non-root user could change."""
    for file in files:
        resolved = Path(file).resolve()
        for path in (resolved, *resolved.parents):
            if not _root_owned(path):
                return path
    return None


def require_trusted_code():
    """As root, refuse to change anything when running code a user can edit."""
    if os.geteuid() != 0:
        return
    bad = untrusted_code_path(Path(__file__).parent.glob("*.py"))
    if bad:
        raise CliError(f"refusing to write as root from user-writable code ({bad}).\n"
                       "Install with 'sh install.sh', then run "
                       "'sudo /usr/local/libexec/hp-battery-control ...'.", EXIT_PERMISSION)


@contextlib.contextmanager
def exclusive():
    """One firmware operation at a time. The lock file is readable by its owner
    only, so other users cannot hold the lock."""
    try:
        sysfs.STATE.mkdir(parents=True, exist_ok=True)
        if os.geteuid() == 0 and not _root_owned(sysfs.STATE):
            raise CliError(f"{sysfs.STATE} is not a root-owned directory", EXIT_PERMISSION)
        # The unprivileged status command has to read the saved state.
        with contextlib.suppress(PermissionError):
            sysfs.STATE.chmod(0o755)
        fd = os.open(sysfs.STATE / "lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    except PermissionError as exc:
        raise CliError("permission denied: run with sudo", EXIT_PERMISSION) from exc
    except OSError as exc:
        raise CliError(f"cannot use {sysfs.STATE}: {exc}") from exc
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise CliError("another battery-control operation is in progress", EXIT_BUSY) from exc
        yield
    finally:
        os.close(fd)


def boot_id():
    return read(sysfs.PROC / "sys/kernel/random/boot_id")
