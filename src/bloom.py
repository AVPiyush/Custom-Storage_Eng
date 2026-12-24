import hashlib
import math


class BloomFilter:
    def __init__(self, expected_items: int = 100, false_positive_rate: float = 0.01) -> None:
        if expected_items <= 0:
            expected_items = 1

        # Optimal bit-array size (m) and number of hash functions (k)
        self.num_bits = max(8, int(-expected_items * math.log(false_positive_rate) / (math.log(2) ** 2)))
        self.num_hashes = max(1, int((self.num_bits / expected_items) * math.log(2)))
        self._bits = bytearray((self.num_bits + 7) // 8)

    def _hashes(self, key: str) -> list[int]:
        """Generates `num_hashes` bit indices using double hashing over SHA-256."""
        digest = hashlib.sha256(key.encode("utf-8")).digest()
        h1 = int.from_bytes(digest[:8], "big")
        h2 = int.from_bytes(digest[8:16], "big") or 1
        return [(h1 + i * h2) % self.num_bits for i in range(self.num_hashes)]

    def add(self, key: str) -> None:
        for bit_index in self._hashes(key):
            byte_i, bit_i = divmod(bit_index, 8)
            self._bits[byte_i] |= 1 << bit_i

    def might_contain(self, key: str) -> bool:
        """Returns False if `key` is DEFINITELY absent; True if it MAY be present."""
        for bit_index in self._hashes(key):
            byte_i, bit_i = divmod(bit_index, 8)
            if not (self._bits[byte_i] & (1 << bit_i)):
                return False
        return True
