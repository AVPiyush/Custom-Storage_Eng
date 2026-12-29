from pathlib import Path

from storage_engine.memtable import Entry
from storage_engine.sstable import SSTable


def compact_sstables(
    sstables: list[SSTable],
    output_path: str | Path,
) -> SSTable | None:
    """Merges SSTables (ordered newest-to-oldest) into one compacted SSTable.

    - Newer versions of a key overwrite older versions.
    - Tombstones (value=None) are dropped because no older SSTables remain.
    - Deletes the old SSTable files after the new compacted file is written.
    """
    if not sstables:
        return None

    # Merge oldest -> newest so newer entries win
    merged: dict[str, str | None] = {}
    for sst in reversed(sstables):
        for entry in sst.iter_entries():
            merged[entry.key] = entry.value

    # Drop tombstones (safe since we're compacting all SSTables together)
    live_entries = [
        Entry(key=k, value=v)
        for k, v in sorted(merged.items())
        if v is not None
    ]

    # Write the single new compacted SSTable first (safe if we crash before deleting old ones)
    compacted_sst: SSTable | None = None
    if live_entries:
        compacted_sst = SSTable.write_from_entries(output_path, live_entries)

    # Remove old SSTable files after the new one is safely on disk
    for old_sst in sstables:
        if old_sst.path.exists() and (compacted_sst is None or old_sst.path != compacted_sst.path):
            old_sst.path.unlink()

    return compacted_sst
