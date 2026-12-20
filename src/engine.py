from storage_engine.codec import OP_DELETE, OP_PUT
from storage_engine.wal import WriteAheadLog


class StorageEngine:
    def __init__(self, log_path: str = "data/store.log") -> None:
        self.wal = WriteAheadLog(log_path)
        # Maps key -> byte offset in log; None means deleted (tombstone)
        self._offsets: dict[str, int | None] = {}
        self._recover()

    def _recover(self) -> None:
        for rec in self.wal.replay():
            if rec.op == OP_PUT:
                self._offsets[rec.key] = rec.offset
            elif rec.op == OP_DELETE:
                self._offsets[rec.key] = None
    def put(self, key: str, value: str) -> None:
        offset = self.wal.append_put(key, value)
        self._offsets[key] = offset
    def get(self, key: str) -> str | None:
        offset = self._offsets.get(key)
        if offset is None:
            return None
        rec = self.wal.read_at(offset)
        return rec.value if rec is not None else None
    def delete(self, key: str) -> None:
        if key in self._offsets and self._offsets[key] is not None:
            self.wal.append_delete(key)
            self._offsets[key] = None
    def close(self) -> None:
        self.wal.close()

    def __enter__(self) -> "StorageEngine":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
