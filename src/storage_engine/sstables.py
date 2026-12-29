from bisect import bisect_right
from pathlib import Path

from storage_engine.bloom import BloomFilter
from storage_engine.codec import OP_DELETE, OP_PUT, encode_record, read_next_record
from storage_engine.memtable import Entry


class SSTable:
    def __init__(self, path: str | Path, sparse_interval: int = 16) -> None:
        self.path = Path(path)
        self.sparse_interval = sparse_interval
        self.bloom = BloomFilter(expected_items=100)
        self._sparse_index: list[tuple[str, int]] = []
        self._sparse_keys: list[str] = []

        if self.path.exists():
            self._build_metadata()

    def _build_metadata(self) -> None:
        """Builds Bloom filter and sparse block index by scanning this SSTable once on load."""
        keys_and_offsets: list[tuple[str, int]] = []
        with open(self.path, "rb") as f:
            while True:
                rec = read_next_record(f)
                if rec is None:
                    break
                keys_and_offsets.append((rec.key, rec.offset))

        self.bloom = BloomFilter(expected_items=max(1, len(keys_and_offsets)))
        self._sparse_index = []
        self._sparse_keys = []

        for idx, (key, offset) in enumerate(keys_and_offsets):
            self.bloom.add(key)
            if idx % self.sparse_interval == 0:
                self._sparse_index.append((key, offset))
                self._sparse_keys.append(key)

    @classmethod
    def write_from_entries(
        cls,
        path: str | Path,
        entries: list[Entry],
        sparse_interval: int = 16,
    ) -> "SSTable":
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)

        ordered = sorted(entries, key=lambda e: e.key)
        bloom = BloomFilter(expected_items=max(1, len(ordered)))
        sparse_index: list[tuple[str, int]] = []
        sparse_keys: list[str] = []

        with open(target, "wb") as f:
            for idx, entry in enumerate(ordered):
                offset = f.tell()
                bloom.add(entry.key)
                if idx % sparse_interval == 0:
                    sparse_index.append((entry.key, offset))
                    sparse_keys.append(entry.key)

                if entry.value is None:
                    raw = encode_record(OP_DELETE, entry.key, None)
                else:
                    raw = encode_record(OP_PUT, entry.key, entry.value)
                f.write(raw)
            f.flush()

        sst = cls.__new__(cls)
        sst.path = target
        sst.sparse_interval = sparse_interval
        sst.bloom = bloom
        sst._sparse_index = sparse_index
        sst._sparse_keys = sparse_keys
        return sst

    def _find_block_offset(self, key: str) -> int | None:
        """Returns the byte offset of the block that could contain `key`, or None if out of range."""
        if not self._sparse_keys:
            return None
        pos = bisect_right(self._sparse_keys, key) - 1
        if pos < 0:
            # `key` is smaller than the very first key in this SSTable
            return None
        return self._sparse_index[pos][1]

    def get(self, key: str) -> tuple[bool, str | None]:
        # 1. Bloom filter check (RAM only — skips disk I/O completely on misses)
        if not self.bloom.might_contain(key):
            return (False, None)

        # 2. Sparse index binary search (RAM only — finds the exact block offset)
        start_offset = self._find_block_offset(key)
        if start_offset is None or not self.path.exists():
            return (False, None)

        # 3. Single seek + short block scan on disk
        with open(self.path, "rb") as f:
            f.seek(start_offset)
            while True:
                rec = read_next_record(f)
                if rec is None:
                    break
                if rec.key == key:
                    if rec.op == OP_DELETE:
                        return (True, None)
                    return (True, rec.value)
                if rec.key > key:
                    break

        return (False, None)

    def iter_entries(self) -> list[Entry]:
        """Reads all entries in sorted order (used by compaction in the final step)."""
        entries: list[Entry] = []
        if not self.path.exists():
            return entries
        with open(self.path, "rb") as f:
            while True:
                rec = read_next_record(f)
                if rec is None:
                    break
                entries.append(Entry(key=rec.key, value=None if rec.op == OP_DELETE else rec.value))
        return entries
