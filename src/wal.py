import os
from typing import Iterator

from .codec import OP_DELETE, OP_PUT, Record, encode_record, read_next_record


class WriteAheadLog:
    def __init__(self, path: str) -> None:
        parent = os.path.dirname(os.path.abspath(path))
        os.makedirs(parent, exist_ok=True)
        self.path = path
        self._file = open(self.path, "a+b")

    def append_put(self, key: str, value: str) -> int:
        return self._append(encode_record(OP_PUT, key, value))

    def append_delete(self, key: str) -> int:
        return self._append(encode_record(OP_DELETE, key, None))

    def _append(self, raw: bytes) -> int:
        self._file.seek(0, os.SEEK_END)
        offset = self._file.tell()
        self._file.write(raw)
        self._file.flush()
        os.fsync(self._file.fileno())
        return offset

    def read_at(self, offset: int) -> Record | None:
        self._file.seek(offset)
        return read_next_record(self._file)

    def replay(self) -> Iterator[Record]:
        self._file.seek(0)
        while True:
            rec = read_next_record(self._file)
            if rec is None:
                break
            yield rec

    def reset(self) -> None:
        """Clears the WAL after its contents have been safely flushed to an SSTable."""
        self._file.seek(0)
        self._file.truncate(0)
        self._file.flush()
        os.fsync(self._file.fileno())

    def close(self) -> None:
        if not self._file.closed:
            self._file.close()
