from dataclasses import dataclass


@dataclass(frozen=True)
class Entry:
    key: str
    value: str | None  # None represents a DELETE tombstone


class MemTable:
    def __init__(self, max_entries: int = 100) -> None:
        self.max_entries = max_entries
        self._data: dict[str, str | None] = {}

    def put(self, key: str, value: str) -> None:
        self._data[key] = value

    def delete(self, key: str) -> None:
        # Store None as a tombstone so a delete shadows older SSTable values
        self._data[key] = None

    def get(self, key: str) -> tuple[bool, str | None]:
        """Returns (found, value).

        - (False, None): key is not present in this MemTable.
        - (True, None): key was explicitly deleted (tombstone) in this MemTable.
        - (True, val): key has live value `val` in this MemTable.
        """
        if key not in self._data:
            return (False, None)
        return (True, self._data[key])

    def is_full(self) -> bool:
        return len(self._data) >= self.max_entries

    def sorted_entries(self) -> list[Entry]:
        return [Entry(key=k, value=self._data[k]) for k in sorted(self._data.keys())]

    def __len__(self) -> int:
        return len(self._data)
