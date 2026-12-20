from storage_engine import StorageEngine


def test_put_get_overwrite_and_delete(tmp_path):
    log_file = tmp_path / "test.log"
    with StorageEngine(str(log_file)) as eng:
        eng.put("user:1", "Alice")
        eng.put("user:2", "Bob")
        assert eng.get("user:1") == "Alice"

        eng.put("user:1", "Alicia")
        assert eng.get("user:1") == "Alicia"

        eng.delete("user:2")
        assert eng.get("user:2") is None
        assert eng.get("missing") is None


def test_recovery_across_reopen_and_truncated_tail(tmp_path):
    log_file = tmp_path / "recover.log"
    with StorageEngine(str(log_file)) as eng:
        eng.put("k1", "v1")
        eng.put("k2", "v2")
        eng.delete("k1")

    # Simulate a partial/cut-off write appended at the end of the file
    with open(log_file, "ab") as f:
        f.write(b"\x01\x00\x00\x00\x05corru")

    with StorageEngine(str(log_file)) as eng:
        assert eng.get("k1") is None
        assert eng.get("k2") == "v2"
