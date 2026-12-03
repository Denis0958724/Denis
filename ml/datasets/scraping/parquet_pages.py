"""Read one value of one row from a remote Parquet file with HTTP Range requests (owner: claude-h7w2, T-064).

CommonCatalog keeps images inside Parquet files on Hugging Face (row groups of ~135 rows, ~130 MB of
images each). The files have a page index, so a single image can be read with three small requests:
the file footer (once per file), the offset index of the image column in one row group (once per row
group), and the data page that holds the row. Pyarrow does not expose the page index offsets, so the
footer and page headers are decoded here (Thrift compact protocol, the subset Parquet uses).

All requests go through _common.Fetcher rate limits (1.5 s per host) and robots checks.
"""
from __future__ import annotations

import io
import struct
import urllib.request
from dataclasses import dataclass

from _common import UA, Blocked, Fetcher, log

# ---------------- Thrift compact protocol (read only) ----------------


class _R:
    def __init__(self, b: bytes, pos: int = 0) -> None:
        self.b, self.p = b, pos

    def byte(self) -> int:
        v = self.b[self.p]
        self.p += 1
        return v

    def varint(self) -> int:
        shift = result = 0
        while True:
            x = self.byte()
            result |= (x & 0x7F) << shift
            if not x & 0x80:
                return result
            shift += 7

    def zigzag(self) -> int:
        n = self.varint()
        return (n >> 1) ^ -(n & 1)

    def binary(self) -> bytes:
        n = self.varint()
        v = self.b[self.p:self.p + n]
        self.p += n
        return v

    def value(self, t: int):
        if t == 1:
            return True
        if t == 2:
            return False
        if t == 3:
            v = self.byte()
            return v - 256 if v > 127 else v
        if t in (4, 5, 6):
            return self.zigzag()
        if t == 7:
            v = struct.unpack_from("<d", self.b, self.p)[0]
            self.p += 8
            return v
        if t == 8:
            return self.binary()
        if t in (9, 10):
            h = self.byte()
            size, et = h >> 4, h & 0x0F
            if size == 15:
                size = self.varint()
            if et in (1, 2):  # booleans inside a list are one byte each
                return [self.byte() == 1 for _ in range(size)]
            return [self.value(et) for _ in range(size)]
        if t == 11:
            size = self.varint()
            if size == 0:
                return {}
            kv = self.byte()
            return {self.value(kv >> 4): self.value(kv & 0x0F) for _ in range(size)}
        if t == 12:
            return self.struct()
        raise ValueError(f"unknown thrift type {t}")

    def struct(self) -> dict:
        out, fid = {}, 0
        while True:
            h = self.byte()
            if h == 0:
                return out
            t = h & 0x0F
            delta = h >> 4
            fid = fid + delta if delta else self.zigzag()
            out[fid] = self.value(t)


# ---------------- Parquet structures ----------------

CODECS = {0: None, 1: "snappy", 2: "gzip", 4: "brotli", 6: "zstd", 7: "lz4_raw"}


@dataclass
class Column:
    path: tuple[str, ...]
    max_def: int
    max_rep: int


@dataclass
class FileInfo:
    url: str
    size: int
    columns: list[Column]
    row_groups: list[dict]  # thrift RowGroup dicts


def _leaf_columns(schema: list[dict]) -> list[Column]:
    """Walk the flattened schema (depth-first) and compute path and max levels of each leaf."""
    out: list[Column] = []
    pos = 1

    def walk(n_children: int, path: tuple, d: int, r: int) -> None:
        nonlocal pos
        for _ in range(n_children):
            el = schema[pos]
            pos += 1
            name = el[4].decode("utf-8")
            rep = el.get(3, 0)  # 0 required, 1 optional, 2 repeated
            nd, nr = d + (1 if rep in (1, 2) else 0), r + (1 if rep == 2 else 0)
            if el.get(5):
                walk(el[5], path + (name,), nd, nr)
            else:
                out.append(Column(path + (name,), nd, nr))

    walk(schema[0].get(5, 0), (), 0, 0)
    return out


class RemoteParquet:
    def __init__(self, fetcher: Fetcher) -> None:
        self.f = fetcher
        self._files: dict[str, FileInfo] = {}
        self._oi: dict[tuple[str, int, int], list[dict]] = {}
        self.requests = 0

    def _range(self, url: str, start: int | None, end: int | None) -> tuple[bytes, int]:
        """GET bytes=start-end (inclusive); start None means suffix of `end` bytes. Returns (body, total size)."""
        if not self.f.robots_ok(url):
            raise Blocked(url)
        host = urllib.request.urlparse(url).netloc
        self.f._wait(host)
        rng = f"bytes=-{end}" if start is None else f"bytes={start}-{end}"
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Range": rng})
        self.requests += 1
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                body = r.read()
                cr = r.headers.get("Content-Range", "")
                total = int(cr.rsplit("/", 1)[1]) if "/" in cr else len(body)
                if r.status != 206:
                    raise IOError(f"range not honoured: {r.status}")
                return body, total
        finally:
            self.f._mark(host)

    def file(self, url: str) -> FileInfo:
        if url in self._files:
            return self._files[url]
        tail, size = self._range(url, None, 300_000)
        if tail[-4:] != b"PAR1":
            raise IOError("not a parquet file")
        flen = struct.unpack("<I", tail[-8:-4])[0]
        if flen + 8 > len(tail):
            tail, size = self._range(url, None, flen + 8)
        footer = tail[-8 - flen:-8]
        md = _R(footer).struct()
        info = FileInfo(url, size, _leaf_columns(md[2]), md[4])
        self._files[url] = info
        return info

    def _offset_index(self, info: FileInfo, rg: int, ci: int) -> list[dict]:
        key = (info.url, rg, ci)
        if key not in self._oi:
            cc = info.row_groups[rg][1][ci]
            off, ln = cc.get(4), cc.get(5)
            if off is None:
                raise IOError("no offset index")
            body, _ = self._range(info.url, off, off + ln - 1)
            self._oi[key] = _R(body).struct()[1]
        return self._oi[key]

    def _dictionary(self, info: FileInfo, rg: int, ci: int, codec: str | None, ptype: int) -> list:
        key = (info.url, rg, ci, "dict")
        if key not in self._oi:
            meta = info.row_groups[rg][1][ci][3]
            off, end = meta.get(11), meta[9]
            if off is None:
                raise IOError("dictionary encoding without dictionary page")
            body, _ = self._range(info.url, off, end - 1)
            r = _R(body)
            h = r.struct()
            raw = _decompress(body[r.p:r.p + h[3]], codec, h[2])
            self._oi[key] = _plain_values(raw, ptype, h[7][1])
        return self._oi[key]

    def read_value(self, url: str, column: tuple[str, ...], row: int):
        """Return the value of `column` at file row `row`: bytes for BYTE_ARRAY, int for INT32/INT64,
        None if the value is null."""
        info = self.file(url)
        ci = next(i for i, c in enumerate(info.columns) if c.path == column)
        col = info.columns[ci]
        start = 0
        for rg, g in enumerate(info.row_groups):
            if row < start + g[3]:
                break
            start += g[3]
        else:
            raise IndexError(f"row {row} beyond file")
        rel = row - start
        locs = self._offset_index(info, rg, ci)
        page = max((p for p in locs if p[3] <= rel), key=lambda p: p[3])
        body, _ = self._range(url, page[1], page[1] + page[2] - 1)
        meta = info.row_groups[rg][1][ci][3]
        codec = CODECS.get(meta.get(4, 0), "unknown")
        ptype = meta[1]
        defs, encoding, values = _page_values(body, codec, col)
        i = rel - page[3]
        if i >= len(defs) or defs[i] != col.max_def:
            return None
        k = sum(1 for d in defs[:i] if d == col.max_def)
        if encoding == 0:
            return _plain_values(values, ptype, k + 1)[k]
        if encoding in (2, 8):
            n_present = sum(1 for d in defs if d == col.max_def)
            idx = _rle_hybrid(values[1:], values[0], n_present)[k]
            return self._dictionary(info, rg, ci, codec, ptype)[idx]
        raise IOError(f"unsupported value encoding {encoding}")


def _rle_hybrid(buf: bytes, bit_width: int, count: int) -> list[int]:
    out: list[int] = []
    r = _R(buf)
    byte_w = (bit_width + 7) // 8
    while len(out) < count and r.p < len(buf):
        h = r.varint()
        if h & 1:  # bit-packed groups of 8
            n = (h >> 1) * 8
            nbytes = (h >> 1) * bit_width
            bits = int.from_bytes(buf[r.p:r.p + nbytes], "little")
            r.p += nbytes
            mask = (1 << bit_width) - 1
            out.extend((bits >> (i * bit_width)) & mask for i in range(n))
        else:
            n = h >> 1
            v = int.from_bytes(buf[r.p:r.p + byte_w], "little")
            r.p += byte_w
            out.extend([v] * n)
    return out[:count]


def _decompress(data: bytes, codec: str | None, size: int) -> bytes:
    if codec is None:
        return data
    import pyarrow as pa

    return pa.decompress(data, decompressed_size=size, codec=codec).to_pybytes()


def _plain_values(raw: bytes, ptype: int, count: int) -> list:
    """First `count` PLAIN values: BYTE_ARRAY (6) as bytes, INT32 (1) and INT64 (2) as int."""
    out: list = []
    p = 0
    for _ in range(count):
        if ptype == 6:
            ln = struct.unpack_from("<I", raw, p)[0]
            out.append(bytes(raw[p + 4:p + 4 + ln]))
            p += 4 + ln
        elif ptype == 2:
            out.append(struct.unpack_from("<q", raw, p)[0])
            p += 8
        elif ptype == 1:
            out.append(struct.unpack_from("<i", raw, p)[0])
            p += 4
        else:
            raise IOError(f"unsupported physical type {ptype}")
    return out


def _page_values(page: bytes, codec: str | None, col: Column) -> tuple[list[int], int, bytes]:
    """Decode a data page: (definition levels per row, value encoding, value bytes)."""
    r = _R(page)
    h = r.struct()
    data = page[r.p:]
    ptype = h[1]
    bw = col.max_def.bit_length()
    if ptype == 0:  # DATA_PAGE (v1)
        dph = h[5]
        n = dph[1]
        enc = dph[2]
        raw = _decompress(data, codec, h[2])
        p = 0
        if col.max_rep > 0:
            raise IOError("repeated columns not supported")
        defs = [col.max_def] * n
        if col.max_def > 0:
            ln = struct.unpack_from("<I", raw, p)[0]
            defs = _rle_hybrid(raw[p + 4:p + 4 + ln], bw, n)
            p += 4 + ln
        values = raw[p:]
    elif ptype == 3:  # DATA_PAGE_V2
        dph = h[8]
        n = dph[1]
        enc = dph[4]
        dl, rl = dph[5], dph[6]
        if rl:
            raise IOError("repeated columns not supported")
        defs = _rle_hybrid(data[:dl], bw, n) if col.max_def > 0 else [col.max_def] * n
        rest = data[rl + dl:]
        values = _decompress(rest, codec, h[2] - rl - dl) if dph.get(7, True) else rest
    else:
        raise IOError(f"unexpected page type {ptype}")
    return defs, enc, values


if __name__ == "__main__":  # manual check: python parquet_pages.py URL ROW
    import hashlib
    import sys

    f = Fetcher(delay=1.5)
    rp = RemoteParquet(f)
    url, row = sys.argv[1], int(sys.argv[2])
    info = rp.file(url)
    log(f"columns: {[c.path for c in info.columns][:6]}..., row groups {len(info.row_groups)}")
    v = rp.read_value(url, ("jpg",), row)
    print(len(v) if v else None, hashlib.sha256(v).hexdigest() if v else "", v[:4] if v else b"", rp.requests)
    if v:
        from PIL import Image
        print(Image.open(io.BytesIO(v)).size)
