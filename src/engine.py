from pathlib import Path

from .codec import OP_DELETE, OP_PUT
from storage_engine.memtable import MemTable
from storage_engine.sstables import SSTable  # or storage_engine.sstable depending on your filename
from .wal import WriteAheadLog
from storage_engine.compaction import compact_sstables



class StorageEngine:
    def __init__(
        self,
        data_dir: str = "data",
        memtable_max_entries: int = 100,
        ) -> None:
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.memtable_max_entries = memtable_max_entries

        # Kept for Milestone 3 crash safety (WAL before MemTable writes)
        self.wal = WriteAheadLog(str(self.data_dir / "store.wal"))
        self.memtable = MemTable(max_entries=memtable_max_entries)

        # Ordered newest-to-oldest: index 0 is the most recently flushed SSTable
        self.sstables: list[SSTable] = []
        self._next_sst_id = 1

        self._load_existing_sstables()
        self._recover_from_wal()

    def _load_existing_sstables(self) -> None:
        existing = sorted(self.data_dir.glob("sstable_*.sst"))
        if not existing:
            return
        for path in reversed(existing):
            self.sstables.append(SSTable(path))

        last_num = int(existing[-1].stem.split("_")[1])
        self._next_sst_id = last_num + 1

    def _recover_from_wal(self) -> None:
        # Replays any un-flushed WAL records into the MemTable on startup
        for rec in self.wal.replay():
            if rec.op == OP_PUT and rec.value is not None:
                self.memtable.put(rec.key, rec.value)
            elif rec.op == OP_DELETE:
                self.memtable.delete(rec.key)

    def compact(self) -> None:
        """Merges all existing SSTables into one clean SSTable and removes old files."""
        if len(self.sstables) <= 1:
            return

        output_path = self.data_dir / f"sstable_{self._next_sst_id:04d}.sst"
        self._next_sst_id += 1

        compacted = compact_sstables(self.sstables, output_path)
        self.sstables = [compacted] if compacted is not None else []

    def _maybe_flush(self) -> None:
        if not self.memtable.is_full():
            return

        sst_path = self.data_dir / f"sstable_{self._next_sst_id:04d}.sst"
        self._next_sst_id += 1

        new_sst = SSTable.write_from_entries(sst_path, self.memtable.sorted_entries())
        self.sstables.insert(0, new_sst)
        self.memtable = MemTable(max_entries=self.memtable_max_entries)
        self.wal.reset()

        # Simple compaction trigger once SSTable count grows past threshold
        if len(self.sstables) >= 4:
            self.compact()
            
    def put(self, key: str, value: str) -> None:
        self.wal.append_put(key, value)
        self.memtable.put(key, value)
        self._maybe_flush()

    def delete(self, key: str) -> None:
        self.wal.append_delete(key)
        self.memtable.delete(key)
        self._maybe_flush()

    def get(self, key: str) -> str | None:
        found, value = self.memtable.get(key)
        if found:
            return value

        for sst in self.sstables:
            found, value = sst.get(key)
            if found:
                return value

        return None

    def close(self) -> None:
        self.wal.close()

    def __enter__(self) -> "StorageEngine":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()
