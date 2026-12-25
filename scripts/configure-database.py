#!/usr/bin/env python3
"""Extend existing installer configuration without rotating database credentials."""
import os
import secrets
import stat
import tempfile
import fcntl
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"

def main():
    os.umask(0o077)
    lock_fd = os.open(ROOT / ".env.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(lock_fd, "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        fd = os.open(ENV, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "r", encoding="utf-8") as source:
            if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                raise RuntimeError(".env must be a regular file")
            original = source.read()
        values = {}
        for line in original.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            key, sep, value = line.partition("=")
            if not sep or not key.isidentifier() or key in values:
                raise RuntimeError("Unexpected or duplicate environment entry")
            values[key] = value
        defaults = {"POSTGRES_DB": "vendor_portal", "POSTGRES_USER": "vendor_portal"}
        additions = []
        for key, value in defaults.items():
            if key not in values:
                additions.append(f"{key}={value}")
            elif not values[key].strip():
                raise RuntimeError(f"{key} is empty")
        if "POSTGRES_PASSWORD" not in values:
            additions.append("POSTGRES_PASSWORD=" + secrets.token_hex(32))
        elif not values["POSTGRES_PASSWORD"].strip():
            raise RuntimeError("Existing database password is empty; refusing rotation")
        if not additions:
            os.chmod(ENV, 0o600)
            print("Database configuration already present; credentials preserved.")
            return
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=ROOT,
                                             prefix=".env.tmp.", delete=False) as target:
                temp_path = Path(target.name)
                target.write(original.rstrip("\n") + "\n" + "\n".join(additions) + "\n")
                target.flush()
                os.fsync(target.fileno())
            os.replace(temp_path, ENV)
            dir_fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)
        print("Database configuration saved; credentials not displayed.")

if __name__ == "__main__":
    main()
