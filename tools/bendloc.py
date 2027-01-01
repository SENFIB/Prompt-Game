"""Days Gone (BendGame) 'Everything.locres' text table.

11,048 entries, flat list, no namespaces:
    u32 version (=1), u32 unknown (=0), u32 count, count * { FString key, u32 hash, FString value }
Numbers in the file are NOT part of this table (they live in the UI), so the writer keeps
the original hash so that any hash-based lookup keeps working.
"""
import struct

class LocTable:
    def __init__(self, version=1, unknown=0):
        self.version = version
        self.unknown = unknown
        self.entries = []          # list of [key, hash, value]

    @staticmethod
    def _rstr(buf, p):
        (n,) = struct.unpack_from('<i', buf, p); p += 4
        if n == 0:
            return '', p
        if n < 0:
            n = -n
            return buf[p:p + n * 2][:-2].decode('utf-16-le', 'replace'), p + n * 2
        return buf[p:p + n][:-1].decode('latin-1', 'replace'), p + n

    @staticmethod
    def _wstr(s):
        # the retail table stores every string as UTF-16 (negative length prefix);
        # mirroring that keeps the file byte-compatible with the engine's reader.
        if not s:
            return struct.pack('<i', 0)
        b = s.encode('utf-16-le') + b'\0\0'
        return struct.pack('<i', -(len(b) // 2)) + b

    @classmethod
    def read(cls, path):
        buf = open(path, 'rb').read()
        t = cls()
        t.version, t.unknown, count = struct.unpack_from('<III', buf, 0)
        p = 12
        for _ in range(count):
            k, p = cls._rstr(buf, p)
            (h,) = struct.unpack_from('<I', buf, p); p += 4
            v, p = cls._rstr(buf, p)
            t.entries.append([k, h, v])
        if p != len(buf):
            raise ValueError('trailing data: %d/%d' % (p, len(buf)))
        return t

    def write(self, path):
        out = bytearray(struct.pack('<III', self.version, self.unknown, len(self.entries)))
        for k, h, v in self.entries:
            out += self._wstr(k) + struct.pack('<I', h) + self._wstr(v)
        open(path, 'wb').write(bytes(out))
        return len(out)

    def as_dict(self):
        return {k: v for k, h, v in self.entries}
