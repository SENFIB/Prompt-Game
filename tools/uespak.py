"""UE4 .pak (version 3, Days Gone / BendGame) reader + writer.

Format notes (verified against BendGame\Content\Paks\Lang\hr.pak):
  footer  : magic 0x5A6F12E1, int32 version=3, int64 index_offset, int64 index_size, sha1(index)[20]
  index   : FString mount_point, int32 entry_count, entry_count * (FString name, FPakEntry)
  FPakEntry: int64 offset, int64 size, int64 uncompressed_size, int32 method,
             sha1(data)[20], [blocks: int32 n + n*(int64 start,int64 end)], uint8 flags, uint32 block_size
  data    : every entry's data is prefixed with its own FPakEntry header.
"""
import struct, hashlib, io

FOOTER_MAGIC = 0x5A6F12E1
VERSION = 3

class Archive:
    def __init__(self, data):
        self.data = data
        self.mount = ''
        self.entries = []

    # ---------- primitives ----------
    @staticmethod
    def _read_fstring(buf, p):
        (n,) = struct.unpack_from('<i', buf, p); p += 4
        if n == 0:
            return '', p
        if n < 0:
            n = -n
            raw = buf[p:p + n * 2]
            return raw[:-2].decode('utf-16-le', 'replace'), p + n * 2
        raw = buf[p:p + n]
        return raw[:-1].decode('latin-1', 'replace'), p + n

    @staticmethod
    def _write_fstring(s):
        if not s:
            return struct.pack('<i', 0)
        if all(ord(c) < 128 for c in s):
            b = s.encode('latin-1') + b'\0'
            return struct.pack('<i', len(b)) + b
        b = s.encode('utf-16-le') + b'\0\0'
        return struct.pack('<i', -(len(b) // 2)) + b

    @classmethod
    def read(cls, path):
        data = open(path, 'rb').read()
        idx = data.rfind(struct.pack('<I', FOOTER_MAGIC))
        if idx < 0:
            raise ValueError('not a pak file (no footer): %s' % path)
        version, index_off, index_size = struct.unpack_from('<iqq', data, idx + 4)
        a = cls(data)
        a.version = version
        p = index_off
        a.mount, p = cls._read_fstring(data, p)
        (count,) = struct.unpack_from('<i', data, p); p += 4
        for _ in range(count):
            name, p = cls._read_fstring(data, p)
            off, size, usize = struct.unpack_from('<qqq', data, p); p += 24
            (method,) = struct.unpack_from('<i', data, p); p += 4
            h = data[p:p + 20]; p += 20
            blocks = []
            if method != 0:
                (nb,) = struct.unpack_from('<i', data, p); p += 4
                for _i in range(nb):
                    bs, be = struct.unpack_from('<qq', data, p); p += 16
                    blocks.append((bs, be))
            flags = data[p]; p += 1
            (bsize,) = struct.unpack_from('<I', data, p); p += 4
            a.entries.append(dict(name=name, off=off, size=size, usize=usize,
                                  method=method, hash=h, blocks=blocks,
                                  flags=flags, block_size=bsize))
        return a

    # ---------- payload access ----------
    def raw(self, e):
        return self.data[e['off']:e['off'] + e['size']]

    def header_size(self, e):
        n = 8 + 8 + 8 + 4 + 20 + (4 + 16 * len(e['blocks']) if e['method'] else 0) + 1 + 4
        return n

    def payload(self, e):
        """bytes of the *stored* (still compressed) file data, without the entry header"""
        hs = self.header_size(e)
        if e['method'] == 0:
            return self.data[e['off'] + hs:e['off'] + hs + e['size']]
        out = b''
        base = e['blocks'][0][0]
        for (bs, be) in e['blocks']:
            fo = e['off'] + hs + (bs - base)
            out += self.data[fo:be - bs + fo]
        return out


class Entry:
    """One file to be stored in a pak (always stored uncompressed -> engine-agnostic)."""
    def __init__(self, name, data):
        self.name = name
        self.data = data


def write_pak(path, mount_point, entries):
    """Write a UE4 version-3 pak with all files stored (method 0, unencrypted).

    Byte layout verified: re-serialising the index of the retail hr.pak with these
    routines reproduces it exactly.
    """
    entries = sorted(entries, key=lambda e: e.name.lower())
    body = io.BytesIO()
    records = []
    for e in entries:
        offset = body.tell()
        h = hashlib.sha1(e.data).digest()
        hdr = struct.pack('<qqq', offset, len(e.data), len(e.data))
        hdr += struct.pack('<i', 0) + h          # method 0 = stored
        hdr += struct.pack('<B', 0)              # flags
        hdr += struct.pack('<I', 0)              # block size
        assert len(hdr) == 53, len(hdr)
        body.write(hdr)
        body.write(e.data)
        records.append((e.name, offset, len(e.data), h))
    index_offset = body.tell()
    idx = io.BytesIO()
    idx.write(Archive._write_fstring(mount_point))
    idx.write(struct.pack('<i', len(records)))
    for name, offset, size, h in records:
        idx.write(Archive._write_fstring(name))
        idx.write(struct.pack('<qqq', offset, size, size))
        idx.write(struct.pack('<i', 0))
        idx.write(h)
        idx.write(struct.pack('<B', 0))
        idx.write(struct.pack('<I', 0))
    index_bytes = idx.getvalue()
    body.write(index_bytes)
    body.write(struct.pack('<I', FOOTER_MAGIC))
    body.write(struct.pack('<i', VERSION))
    body.write(struct.pack('<q', index_offset))
    body.write(struct.pack('<q', len(index_bytes)))
    body.write(hashlib.sha1(index_bytes).digest())
    open(path, 'wb').write(body.getvalue())
    return len(records)
