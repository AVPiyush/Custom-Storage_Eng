from pathlib import Path

from src.codec import OP_DELETE, OP_PUT, encode_record, read_next_record
from storage_engine.memtable import Entry


class SSTable:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    @classmethod
    def write_from_entries(cls, path: str | Path, entries: list[Entry]) -> "SSTable":
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)

        # Ensure ascending key order before writing
        ordered = sorted(entries, key=lambda e: e.key)
        with open(target, "wb") as f:
            for entry in ordered:
                if entry.value is None:
                    raw = encode_record(OP_DELETE, entry.key, None)
                else:
                    raw = encode_record(OP_PUT, entry.key, entry.value)
                f.write(raw)
            f.flush()

        return cls(target)

    def get(self, key: str) -> tuple[bool, str | None]:
        """Searches this sorted SSTable for `key`.

        Returns (found, value):
        - (False, None): not in this SSTable.
        - (True, None): found tombstone (deleted).
        - (True, val): found live value.
        """
        if not self.path.exists():
            return (False, None)

        with open(self.path, "rb") as f:
            while True:
                rec = read_next_record(f)
                if rec is None:
                    break
                if rec.key == key:
                    if rec.op == OP_DELETE:
                        return (True, None)
                    return (True, rec.value)
                # Since keys are sorted ascending, passing `key` means it isn't here
                if rec.key > key:
                    break

        return (False, None)
