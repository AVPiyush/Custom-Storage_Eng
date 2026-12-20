from dataclasses import dataclass
import struct
from typing import BinaryIO

HEADER = struct.Struct("!BII")
OP_PUT = 1
OP_DELETE = 2

@dataclass(frozen=True)
class Record:
    op: int
    key: str
    value: str | None
    offset: int

def encode_record(op: int, key: str, value: str | None = None) -> bytes:
    key_b = key.encode("utf-8")
    if op == OP_DELETE:
        val_b = b""
    elif op == OP_PUT and value is not None:
        val_b = value.encode("utf-8")
    else:
        raise ValueError(f"Invalid op/value combination: op={op}, value={value!r}")

    return HEADER.pack(op, len(key_b), len(val_b)) + key_b + val_b
def read_next_record(stream: BinaryIO) -> Record | None:
    offset = stream.tell()
    header_bytes = stream.read(HEADER.size)
    if len(header_bytes) < HEADER.size:
        return None

    op, key_len, val_len = HEADER.unpack(header_bytes)
    payload = stream.read(key_len + val_len)
    if len(payload) < key_len + val_len:
        return None

    key = payload[:key_len].decode("utf-8")
    value = None if op == OP_DELETE else payload[key_len : key_len + val_len].decode("utf-8")
    return Record(op=op, key=key, value=value, offset=offset)

