# Custom Storage Engine (LSM-Tree in Python)

A zero-dependency key-value storage engine built from scratch in Python to explore database internals: binary record framing, write-ahead logging (WAL), crash recovery, sorted MemTables, immutable SSTables, Bloom filters, sparse block indexes, and compaction.

---

## Architecture & Read/Write Path

```text
Write Path:  put(k, v) / delete(k)
               │
               ├──▶ wal.py (append + flush + os.fsync to store.wal)
               ├──▶ memtable.py (sorted in-memory write buffer)
               └──▶ [when full] sstable.py (flush sorted file + reset WAL)
                                     │
                                     └──▶ [when >= 4 SSTables] compaction.py
                                          (merge, drop stale keys & tombstones)

Read Path:   get(k)
               │
               ├──▶ 1. MemTable (RAM — newest writes & tombstones)
               └──▶ 2. SSTables (newest → oldest)
                         ├──▶ Bloom filter (RAM — skip file on definite miss)
                         ├──▶ Sparse index (RAM — binary search block offset)
                         └──▶ Disk seek + short sequential block scan
