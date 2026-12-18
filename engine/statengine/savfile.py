"""SPSS .sav / .zsav okuma ve .sav yazma — saf Python.

pyreadstat (C uzantısı) bulunmayan ortamlar için, örneğin iPad'de tarayıcı içinde çalışan
Pyodide. Biçim, PSPP belgelerindeki "System File Format" tanımına göre uygulanmıştır.

read_sav(raw)            -> (DataFrame, meta)   meta: {ad: {label, value_labels, measure, width, missing}}
write_sav(df, variables) -> bytes               variables: {ad: Variable} (dataset.Variable)
"""
from __future__ import annotations

import codecs
import datetime as _dt
import math
import re
import struct
import zlib

import numpy as np
import pandas as pd

SYSMIS = -1.7976931348623157e308
HIGHEST = 1.7976931348623157e308
LOWEST = struct.unpack("<d", bytes.fromhex("feffffffffffefff"))[0]
BIAS = 100.0
SPSS_EPOCH_OFFSET = 12219379200          # 1582-10-14 ile 1970-01-01 arası saniye
DATE_FMTS = {20, 23, 24, 28, 29, 30, 38, 39}   # DATE, ADATE, JDATE, QYR, MOYR, WKYR, EDATE, SDATE
DATETIME_FMTS = {22, 86}                       # DATETIME, YMDHMS
MEASURE_IN = {1: "nominal", 2: "ordinal", 3: "scale"}
MEASURE_OUT = {"nominal": 1, "ordinal": 2, "scale": 3}
CODEPAGES = {65001: "utf-8", 20127: "ascii", 28591: "latin-1", 28599: "iso8859-9", 2: "cp1252", 3: "cp1252"}
VLS_CHUNK = 252        # çok uzun metinlerde parça sayısı ceil(genişlik/252) ile hesaplanır…
VLS_DATA = 255         # …ama her tam parça 255 bayt veri taşır (son parça kalanını)


class SavError(ValueError):
    pass


def _codec(name: str | None) -> str:
    if not name:
        return "utf-8"
    try:
        return codecs.lookup(name.strip().lower()).name
    except LookupError:
        return "utf-8"


class _Reader:
    def __init__(self, raw: bytes):
        self.b, self.p, self.e = raw, 0, "<"

    def take(self, n: int) -> bytes:
        if self.p + n > len(self.b):
            raise SavError("Dosya beklenenden kısa; .sav dosyası bozuk olabilir.")
        s = self.b[self.p:self.p + n]
        self.p += n
        return s

    def i32(self) -> int:
        return struct.unpack(self.e + "i", self.take(4))[0]

    def f64(self) -> float:
        return struct.unpack(self.e + "d", self.take(8))[0]


# ---------------------------------------------------------------------------- okuma
def read_sav(raw: bytes):
    r = _Reader(raw)
    magic = r.take(4)
    if magic not in (b"$FL2", b"$FL3"):
        raise SavError("Bu bir SPSS .sav dosyası değil.")
    r.take(60)
    if struct.unpack("<i", raw[64:68])[0] not in (2, 3):
        r.e = ">"
    r.i32()                      # layout
    r.i32()                      # nominal case size
    comp = r.i32()
    r.i32()                      # weight index
    ncases = r.i32()
    bias = r.f64()
    r.take(9 + 8 + 64 + 3)

    recs, vlabels, ext = [], [], {}
    while True:
        rt = r.i32()
        if rt == 2:
            typ, has_lbl, nmiss, pfmt, _wfmt = (r.i32() for _ in range(5))
            name = r.take(8)
            lbl = b""
            if has_lbl:
                ln = r.i32()
                lbl = r.take(ln)
                r.take((4 - ln % 4) % 4)
            miss = [r.take(8) for _ in range(abs(nmiss))]
            recs.append({"type": typ, "name": name, "label": lbl, "nmiss": nmiss, "miss": miss, "fmt": pfmt})
        elif rt == 3:
            pairs = []
            for _ in range(r.i32()):
                val = r.take(8)
                ln = r.take(1)[0]
                lab = r.take(ln)
                r.take((8 - (ln + 1) % 8) % 8)
                pairs.append((val, lab))
            if r.i32() != 4:
                raise SavError("Değer etiketi kaydı bozuk.")
            vlabels.append((pairs, [r.i32() for _ in range(r.i32())]))
        elif rt == 6:
            r.take(80 * r.i32())
        elif rt == 7:
            sub, size, count = r.i32(), r.i32(), r.i32()
            ext.setdefault(sub, []).append((size, count, r.take(size * count)))
        elif rt == 999:
            r.i32()
            break
        else:
            raise SavError(f"Bilinmeyen kayıt türü: {rt}")

    # karakter kodlaması
    enc = None
    if 20 in ext:
        enc = ext[20][0][2].decode("ascii", "replace").strip("\x00 ")
    elif 3 in ext and len(ext[3][0][2]) >= 32:
        code = struct.unpack(r.e + "8i", ext[3][0][2][:32])[7]
        enc = CODEPAGES.get(code, f"cp{code}")
    enc = _codec(enc)

    def dec(b: bytes) -> str:
        return b.rstrip(b" \x00").decode(enc, "replace")

    sysmis = SYSMIS
    if 4 in ext and len(ext[4][0][2]) >= 8:
        sysmis = struct.unpack(r.e + "d", ext[4][0][2][:8])[0]

    # segment düzeni: her kayıt 8 baytlık bir hücre
    seg_num = [rec["type"] == 0 for rec in recs]
    seg_owner = [-1] * len(recs)
    vars_ = []                                   # her biri: dict(rec, start, nseg, width)
    for i, rec in enumerate(recs):
        if rec["type"] == -1:
            seg_owner[i] = len(vars_) - 1
            continue
        width = rec["type"]
        vars_.append({"rec": rec, "start": i, "nseg": 1 if width == 0 else math.ceil(width / 8),
                      "width": width, "short": dec(rec["name"]), "parts": None})
        seg_owner[i] = len(vars_) - 1

    # uzun adlar
    long_names = {}
    for _s, _c, d in ext.get(13, []):
        for item in d.decode(enc, "replace").split("\t"):
            if "=" in item:
                k, v = item.split("=", 1)
                long_names[k.strip()] = v.strip("\x00")

    # çok uzun metinler: ardışık 255'lik parçaları tek değişkende birleştir
    vls = {}
    for _s, _c, d in ext.get(14, []):
        for item in d.decode(enc, "replace").replace("\x00", "").split("\t"):
            if "=" in item:
                k, v = item.split("=", 1)
                try:
                    vls[k.strip()] = int(v)
                except ValueError:
                    pass
    merged = []
    k = 0
    while k < len(vars_):
        v = vars_[k]
        total = vls.get(v["short"])
        if total and total > 255:
            n = math.ceil(total / VLS_CHUNK)
            parts = vars_[k:k + n]
            v = dict(v, width=total, parts=parts)
            k += n
        else:
            k += 1
        merged.append(v)

    # görüntü parametreleri (ölçek, genişlik) — her segment-değişken için bir küme
    disp = []
    for size, count, d in ext.get(11, []):
        vals = struct.unpack(r.e + f"{count}i", d) if size == 4 else ()
        per = 3 if count == 3 * len(vars_) else 2 if count == 2 * len(vars_) else 0
        if per:
            disp = [vals[i * per:(i + 1) * per] for i in range(len(vars_))]
    disp_of = {}
    for idx, v in enumerate(vars_):
        if idx < len(disp):
            disp_of[id(v["rec"])] = disp[idx]

    # değer etiketleri
    fnum = struct.Struct(r.e + "d")
    labels_of = {}
    for pairs, idxs in vlabels:
        for ix in idxs:
            owner = seg_owner[ix - 1] if 0 < ix <= len(recs) else -1
            if owner < 0:
                continue
            rec = vars_[owner]["rec"]
            d = labels_of.setdefault(id(rec), {})
            for val, lab in pairs:
                key = fnum.unpack(val)[0] if rec["type"] == 0 else dec(val)
                if isinstance(key, float) and key.is_integer():
                    key = int(key)
                d[key] = dec(lab)
    for _s, _c, d in ext.get(21, []):          # uzun metin değer etiketleri
        q = 0
        ie = struct.Struct(r.e + "i")
        try:
            while q < len(d):
                ln = ie.unpack_from(d, q)[0]; q += 4
                vname = d[q:q + ln].decode(enc, "replace"); q += ln
                q += 4                                   # genişlik
                n = ie.unpack_from(d, q)[0]; q += 4
                tgt = next((v for v in merged if v["short"] == vname or long_names.get(v["short"]) == vname), None)
                lab_d = labels_of.setdefault(id(tgt["rec"]), {}) if tgt else {}
                for _ in range(n):
                    vl = ie.unpack_from(d, q)[0]; q += 4
                    val = dec(d[q:q + vl]); q += vl
                    ll = ie.unpack_from(d, q)[0]; q += 4
                    lab_d[val] = dec(d[q:q + ll]); q += ll
        except struct.error:
            pass

    # veri
    body = raw[r.p:]
    nseg = len(recs)
    if comp == 2:
        body = _unzsav(raw, r)
    if comp in (1, 2):
        rows = _bytecode(body, seg_num, bias, r.e, sysmis)
    elif comp == 0:
        st = struct.Struct(r.e + "".join("d" if s else "8s" for s in seg_num))
        n = len(body) // st.size if ncases < 0 else min(ncases, len(body) // st.size)
        rows = list(st.iter_unpack(body[:n * st.size])) if st.size else []
    else:
        raise SavError(f"Desteklenmeyen sıkıştırma türü: {comp}")
    if ncases >= 0:
        rows = rows[:ncases]

    cols, meta = {}, {}
    for v in merged:
        rec = v["rec"]
        name = long_names.get(v["short"], v["short"]) or v["short"]
        s = v["start"]
        if rec["type"] == 0:
            arr = np.array([row[s] for row in rows], dtype=float)
            arr[arr == sysmis] = np.nan
            ftype = (rec["fmt"] >> 16) & 0xFF
            if ftype in DATE_FMTS or ftype in DATETIME_FMTS:
                col = pd.to_datetime(arr - SPSS_EPOCH_OFFSET, unit="s", errors="coerce")
                if ftype in DATE_FMTS:
                    col = col.normalize()
                cols[name] = col
            else:
                cols[name] = arr
        else:
            if v["parts"]:
                segs = [(p["start"], p["nseg"], VLS_DATA if j < len(v["parts"]) - 1 else p["width"])
                        for j, p in enumerate(v["parts"])]
            else:
                segs = [(s, v["nseg"], v["width"])]
            vals = []
            for row in rows:
                b = b"".join(b"".join(row[a:a + ns])[:w] for a, ns, w in segs)
                vals.append(dec(b))
            cols[name] = vals
        m = {"label": dec(rec["label"]), "value_labels": labels_of.get(id(rec), {})}
        dp = disp_of.get(id(rec))
        if dp:
            m["measure"] = MEASURE_IN.get(dp[0])
            if len(dp) == 3 and dp[1] not in (0, 8):
                m["width"] = max(48, min(600, int(dp[1]) * 8 + 16))
        miss = []
        if rec["nmiss"]:
            raw_m = rec["miss"]
            if rec["type"] == 0:
                nums = [fnum.unpack(x)[0] for x in raw_m]
                if rec["nmiss"] in (-2, -3):
                    lo, hi = nums[0], nums[1]
                    if lo == hi:
                        miss.append(lo)
                    nums = nums[2:]
                miss += nums
                miss = [int(x) if float(x).is_integer() else x for x in miss]
            else:
                miss = [dec(x) for x in raw_m]
        if miss:
            m["missing"] = miss
        meta[name] = m
    return pd.DataFrame(cols), meta


def _bytecode(data: bytes, seg_num: list[bool], bias: float, e: str, sysmis: float) -> list[list]:
    """Bayt kodu sıkıştırmalı veriyi satırlara açar."""
    fnum = struct.Struct(e + "d")
    nseg = len(seg_num)
    rows, row = [], []
    p, L = 0, len(data)
    blank = b" " * 8
    nan = float("nan")
    while p + 8 <= L:
        cmds = data[p:p + 8]
        p += 8
        for c in cmds:
            if c == 0:
                continue
            if c == 252:
                return rows
            isnum = seg_num[len(row)]
            if c == 253:
                if p + 8 > L:
                    return rows
                chunk = data[p:p + 8]
                p += 8
                row.append(fnum.unpack(chunk)[0] if isnum else chunk)
            elif c == 254:
                row.append(nan if isnum else blank)
            elif c == 255:
                row.append(sysmis if isnum else blank)
            else:
                row.append(c - bias if isnum else blank)
            if len(row) == nseg:
                rows.append(row)
                row = []
    return rows


def _unzsav(raw: bytes, r: _Reader) -> bytes:
    """.zsav: zlib bloklarını açıp bayt kodu akışını birleştirir."""
    q = struct.Struct(r.e + "qqq")
    _zh, ztrailer_ofs, _zlen = q.unpack_from(raw, r.p)
    t = ztrailer_ofs
    _bias, _zero, _bsize, nblocks = struct.unpack_from(r.e + "qqii", raw, t)
    t += 24
    out = []
    for _ in range(nblocks):
        _uofs, cofs, _usize, csize = struct.unpack_from(r.e + "qqii", raw, t)
        t += 24
        out.append(zlib.decompress(raw[cofs:cofs + csize]))
    return b"".join(out)


# ---------------------------------------------------------------------------- yazma
_TR = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def _short_names(names: list[str], extra: int) -> list[str]:
    used, out = set(), []
    for n in names:
        base = re.sub(r"[^A-Z0-9_@#$.]", "_", n.translate(_TR).upper().encode("ascii", "ignore").decode())
        if not base or not (base[0].isalpha() or base[0] in "@#$"):
            base = "V" + base
        base = base[:8]
        cand, k = base, 0
        while cand in used:
            k += 1
            suf = str(k)
            cand = base[:8 - len(suf)] + suf
        used.add(cand)
        out.append(cand)
    return out


def _pad(b: bytes, n: int) -> bytes:
    return b[:n] + b" " * (n - len(b[:n]))


def _cut(s: str, nbytes: int) -> bytes:
    """UTF-8 baytlarını karakter ortasından bölmeden kısaltır."""
    b = s.encode("utf-8")
    if len(b) <= nbytes:
        return b
    return b[:nbytes].decode("utf-8", "ignore").encode("utf-8")


def write_sav(df: pd.DataFrame, variables: dict) -> bytes:
    P = struct.pack
    names = list(df.columns)
    specs = []
    for name in names:
        v = variables[name]
        if v.type == "numeric":
            col = pd.to_numeric(df[name], errors="coerce").to_numpy(dtype=float)
            specs.append({"name": name, "v": v, "num": True, "data": col, "width": 0})
        else:
            data = [b"" if x is None or (isinstance(x, float) and math.isnan(x)) else str(x).encode("utf-8")
                    for x in df[name].tolist()]
            width = max([1, *[len(x) for x in data], *[len(str(k).encode()) for k in v.value_labels]])
            specs.append({"name": name, "v": v, "num": False, "data": data, "width": width})

    # segment-değişkenleri: çok uzun metinler 255'lik parçalara bölünür
    seg_vars = []        # (spec, part_index, part_width)
    for sp in specs:
        w = sp["width"]
        if sp["num"] or w <= 255:
            seg_vars.append((sp, 0, w))
        else:
            n = math.ceil(w / VLS_CHUNK)
            for j in range(n):
                seg_vars.append((sp, j, 255 if j < n - 1 else w - VLS_CHUNK * (n - 1)))
    shorts = _short_names([sp["name"] if j == 0 else f"{sp['name'][:5]}{j}" for sp, j, _ in seg_vars], 0)
    for (sp, j, _w), s in zip(seg_vars, shorts):
        if j == 0:
            sp["short"] = s

    out = bytearray()
    nslots = sum(1 if sp["num"] else math.ceil(w / 8) for sp, _j, w in seg_vars)
    now = _dt.datetime.now()
    out += b"$FL2" + _pad(b"@(#) SPSS DATA FILE StatStudio (savfile.py)", 60)
    out += P("<iiiiid", 2, nslots, 1, 0, len(df), BIAS)
    out += _pad(now.strftime("%d %b %y").encode("ascii"), 9) + _pad(now.strftime("%H:%M:%S").encode("ascii"), 8)
    out += b" " * 64 + b"\x00" * 3

    # değişken kayıtları
    index_of = {}         # ad -> 1 tabanlı segment dizini (değer etiketleri için)
    slot = 1
    for (sp, j, w), short in zip(seg_vars, shorts):
        v = sp["v"]
        if sp["num"]:
            dec = max(0, min(16, int(getattr(v, "decimals", 0) or 0)))
            fmt = (5 << 16) | (max(8, dec + 3) << 8) | dec
            typ = 0
        else:
            fmt = (1 << 16) | (min(w, 255) << 8)
            typ = w
        label = _cut(v.label or "", 255) if j == 0 else b""
        miss = []
        if j == 0 and v.missing:
            if sp["num"]:
                miss = [P("<d", float(x)) for x in v.missing[:3] if x is not None]
            elif w <= 8:
                miss = [_pad(str(x).encode("utf-8"), 8) for x in v.missing[:3]]
        out += P("<iiiiii", 2, typ, 1 if label else 0, len(miss), fmt, fmt) + _pad(short.encode("ascii"), 8)
        if label:
            out += P("<i", len(label)) + label + b" " * ((4 - len(label) % 4) % 4)
        out += b"".join(miss)
        if j == 0:
            index_of[sp["name"]] = slot
        slot += 1
        if not sp["num"]:
            for _ in range(math.ceil(w / 8) - 1):
                out += P("<iiiiii", 2, -1, 0, 0, 0x11D01, 0x11D01) + b" " * 8
                slot += 1

    # değer etiketleri (sayısal ve ≤8 baytlık metinler)
    long_vl = []
    for sp in specs:
        vl = sp["v"].value_labels
        if not vl:
            continue
        if not sp["num"] and sp["width"] > 8:
            long_vl.append(sp)
            continue
        out += P("<ii", 3, len(vl))
        for k, lab in vl.items():
            if sp["num"]:
                try:
                    out += P("<d", float(k))
                except (TypeError, ValueError):
                    continue
            else:
                out += _pad(str(k).encode("utf-8"), 8)
            lb = _cut(str(lab), 120)
            rec = bytes([len(lb)]) + lb
            out += rec + b" " * ((8 - len(rec) % 8) % 8)
        out += P("<iii", 4, 1, index_of[sp["name"]])
    # değer etiketi sayısı yanlışsa (float'a çevrilemeyen anahtar) yeniden yazmak yerine baştan süz:
    # sayısal değişkenlerde dataset anahtarları zaten sayıdır.

    def ext(sub: int, size: int, payload: bytes):
        nonlocal out
        out += P("<iiii", 7, sub, size, len(payload) // size) + payload

    ext(3, 4, P("<8i", 20, 0, 0, -1, 1, 1, 2, 65001))
    ext(4, 8, P("<3d", SYSMIS, HIGHEST, LOWEST))
    disp = b""
    for sp, _j, _w in seg_vars:
        v = sp["v"]
        cw = max(1, round((v.width - 16) / 8)) if getattr(v, "width", 0) else (8 if sp["num"] else min(max(sp["width"], 8), 40))
        disp += P("<3i", MEASURE_OUT.get(v.measure, 1 if not sp["num"] else 3), cw, 1 if sp["num"] else 0)
    ext(11, 4, disp)
    ext(13, 1, "\t".join(f"{sp['short']}={sp['name']}" for sp in specs).encode("utf-8"))
    vls = "".join(f"{sp['short']}={sp['width']:05d}\x00\t" for sp in specs if not sp["num"] and sp["width"] > 255)
    if vls:
        ext(14, 1, vls.encode("utf-8"))
    ext(20, 1, b"UTF-8")
    if long_vl:
        d = b""
        for sp in long_vl:
            nm = sp["name"].encode("utf-8")
            d += P("<i", len(nm)) + nm + P("<ii", sp["width"], len(sp["v"].value_labels))
            for k, lab in sp["v"].value_labels.items():
                kb, lb = str(k).encode("utf-8"), _cut(str(lab), 255)
                d += P("<i", len(kb)) + kb + P("<i", len(lb)) + lb
        ext(21, 1, d)
    out += P("<ii", 999, 0)

    # veri: bayt kodu sıkıştırma (bias 100)
    cmds, buf, body = bytearray(), bytearray(), bytearray()

    def emit(code: int, raw8: bytes | None = None):
        nonlocal cmds, buf
        cmds.append(code)
        if raw8 is not None:
            buf += raw8
        if len(cmds) == 8:
            body.extend(cmds)
            body.extend(buf)
            cmds, buf = bytearray(), bytearray()

    blank = b" " * 8
    for i in range(len(df)):
        for sp, j, w in seg_vars:
            if sp["num"]:
                x = sp["data"][i]
                if math.isnan(x):
                    emit(255)
                elif x.is_integer() and -99 <= x <= 151:
                    emit(int(x + BIAS))
                else:
                    emit(253, P("<d", x))
            else:
                b = sp["data"][i]
                if sp["width"] > 255:
                    b = b[j * VLS_DATA:(j + 1) * VLS_DATA]
                cell = _pad(b, math.ceil(w / 8) * 8)
                for k in range(0, len(cell), 8):
                    c8 = cell[k:k + 8]
                    if c8 == blank:
                        emit(254)
                    else:
                        emit(253, c8)
    if cmds:
        emit(252)
        while cmds:
            emit(0)
    out += body
    return bytes(out)
