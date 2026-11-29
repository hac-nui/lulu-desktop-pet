"""One normal desktop instance per Windows profile, using an OS-owned file lock."""

from __future__ import annotations

import errno
import os
from pathlib import Path
from typing import BinaryIO

if os.name == "nt":
    import msvcrt
else:
    import fcntl

from lulu_pet.preferences import default_preferences_path


class DesktopInstance:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path if path is not None else default_preferences_path().with_name("run.lock")
        self.stream: BinaryIO | None = None

    def request_restore(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with self.path.with_suffix(".restore").open("xb") as stream:
                stream.write(b"restore\n")
        except FileExistsError:
            pass

    def consume_restore(self) -> bool:
        try:
            self.path.with_suffix(".restore").unlink()
            return True
        except FileNotFoundError:
            return False

    def acquire(self) -> bool:
        if self.stream is not None:
            return True
        self.path.parent.mkdir(parents=True, exist_ok=True)
        stream = self.path.open("a+b")
        stream.seek(0, os.SEEK_END)
        if stream.tell() == 0:
            stream.write(b"\0")
            stream.flush()
        stream.seek(0)
        try:
            if os.name == "nt":
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            stream.close()
            if error.errno in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                return False
            raise
        self.stream = stream
        return True

    def close(self) -> None:
        if self.stream is not None:
            stream, self.stream = self.stream, None
            try:
                stream.seek(0)
                if os.name == "nt":
                    msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
            finally:
                stream.close()
