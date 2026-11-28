"""Read-only PE utilities: headers, sections, imports, address mapping.

Stdlib only. Nothing here writes: parsing takes bytes or a path and returns
plain dicts. Addresses are reported as (VA, file offset) pairs; VA is
image_base + RVA.

Canonical use from the repo root:

    python3 tools/exe/pe.py --imports <exe>
    python3 tools/exe/pe.py --find-import <exe> USER32.dll SetWindowsHookExA
"""

import struct
import sys

# Data-directory indices we care about.
DIR_IMPORTS = 1
DIR_EXPORTS = 0

# x86 opcodes that take an absolute (disp32) address operand in flat mode.
# Key: opcode prefix byte -> how many bytes precede the disp32.
MEM_REF_OPS = {
    b"\xff\x15": 2,   # call  dword ptr [addr]
    b"\xff\x1d": 2,   # call  far  [addr]
    b"\xff\x25": 2,   # jmp   far  [addr]
    b"\x8b": 1,       # mov   r32, [addr]      (modrm reg selects the register)
    b"\x89": 1,       # mov   [addr], r32
    b"\xa1": 1,       # mov   eax, [addr]
    b"\xa3": 1,       # mov   [addr], eax
    b"\x80\x3d": 2,   # cmp   byte [addr], imm8
    b"\x81\x3d": 2,   # cmp   dword [addr], imm32
    b"\x3b": 1,       # cmp   r32, [addr]
    b"\x38": 1,       # cmp   byte [addr], r8
    b"\x68": 1,       # push  imm32 (the address as a value: hook procedure)
    b"\xc7\x05": 2,   # mov   dword [addr], imm32
    b"\xf7\x3d": 2,   # test  dword [addr], imm32
    b"\x0f\xb7": 2,   # movzx r32, word [addr]
    b"\x0f\xb6": 2,   # movzx r32, byte [addr]
}


def parse(data, path="<bytes>"):
    """Parse a PE image from bytes. Returns a dict: image_base, sections,
    imports, data directories. Raises ValueError on a non-PE buffer."""
    if data[:2] != b"MZ":
        raise ValueError("not an MZ image: %s" % path)
    pe_off = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe_off:pe_off + 4] != b"PE\0\0":
        raise ValueError("no PE signature at 0x%x: %s" % (pe_off, path))
    coff = pe_off + 4
    machine, nsec, _ts, _symtab, _nsyms, size_opt, chars = struct.unpack_from(
        "<HHIIIHH", data, coff)
    opt_off = coff + 20
    magic = struct.unpack_from("<H", data, opt_off)[0]
    # PE32 (magic 0x10b) carries ImageBase as a u32 at +28, PE32+ as a u64 at
    # +24. The data-directory table position is not hardcoded: MSVC6 puts
    # NumberOfRvaAndSizes at +92, the spec says +84, so the table is located by
    # validating candidates against the section table.
    if magic == 0x10B:
        image_base = struct.unpack_from("<I", data, opt_off + 28)[0]
    elif magic == 0x20B:
        image_base = struct.unpack_from("<Q", data, opt_off + 24)[0]
    else:
        raise ValueError("unhandled optional header magic 0x%x: %s" % (magic, path))

    sections = []
    sec_off = opt_off + size_opt
    for i in range(nsec):
        base = sec_off + i * 40
        name = data[base:base + 8].rstrip(b"\0").decode("latin-1")
        vsize, va, raw_size, raw_off = struct.unpack_from("<IIII", data, base + 8)
        sections.append({"name": name, "va": image_base + va, "vsize": vsize,
                         "raw_off": raw_off, "raw_size": raw_size,
                         "end_va": image_base + va + max(vsize, raw_size)})
    n_dirs_off, dirs = find_dirs(data, opt_off, size_opt, image_base, sections, path)
    return {"path": path, "data": data, "image_base": image_base, "machine": machine,
            "sections": sections, "dirs": dirs}


def find_dirs(data, opt_off, size_opt, image_base, sections, path):
    """Locate NumberOfRvaAndSizes and the data-directory table. Candidates are
    every 4-byte-aligned u32 in the optional header that is a plausible count;
    a candidate scores by the resource directory pointing at .rsrc, by the
    import directory size being a whole number of descriptors, and by every
    directory entry mapping to file bytes. The best candidate wins; unplaced
    table is an error, not a silent default."""
    rsrc = next((s for s in sections if s["name"] == ".rsrc"), None)
    best = None
    for o in range(opt_off + 80, opt_off + size_opt - 16 * 8, 4):
        n = struct.unpack_from("<I", data, o)[0]
        if not 2 <= n <= 16:
            continue
        score = 0
        ok = True
        for i in range(n):
            rva, size = struct.unpack_from("<II", data, o + 4 + i * 8)
            if rva == 0:
                continue
            if not (0 < rva < 0x8000000):
                ok = False
                break
            hit = any(s["va"] - image_base <= rva < s["end_va"] - image_base
                      for s in sections)
            if not hit:
                ok = False
                break
            if i == 2 and rsrc is not None and rva == rsrc["va"] - image_base and size <= rsrc["raw_size"]:
                score += 2
            if i == 1 and size % 20 == 0:
                score += 1
        if not ok:
            continue
        if best is None or score > best[2]:
            best = (o, n, score)
    if best is None:
        raise ValueError("data-directory table not located in %s" % path)
    o, n, score = best
    dirs = [struct.unpack_from("<II", data, o + 4 + i * 8) for i in range(n)]
    return o, dirs


def va_to_offset(pe, va):
    """File offset for a VA, or None if the VA is not backed by file bytes."""
    for s in pe["sections"]:
        if s["va"] <= va < s["end_va"] and s["raw_size"] > 0:
            delta = va - s["va"]
            if delta < s["raw_size"]:
                return s["raw_off"] + delta
    return None


def rva_to_offset(pe, rva):
    return va_to_offset(pe, pe["image_base"] + rva)


def parse_imports(pe):
    """List imported DLLs and functions: name, hint, ordinal, ILT RVA, IAT RVA."""
    data = pe["data"]
    rva, size = pe["dirs"][DIR_IMPORTS] if DIR_IMPORTS < len(pe["dirs"]) else (0, 0)
    off = rva_to_offset(pe, rva)
    out = []
    if off is None:
        return out
    pos = off
    while True:
        ent = data[pos:pos + 20]
        if len(ent) < 20:
            break
        orig, ts, chain, name_rva, first_thunk = struct.unpack("<IIIII", ent)
        if orig == 0 and name_rva == 0:
            break
        name_off = rva_to_offset(pe, name_rva)
        name = b""
        if name_off is not None:
            end = data.find(b"\0", name_off)
            name = data[name_off:end].decode("latin-1")
        funcs = []
        ilt_rva = orig if orig else first_thunk
        iat_rva = first_thunk
        k = 0
        while True:
            th_off = rva_to_offset(pe, ilt_rva + k * 4)
            if th_off is None:
                break
            thunk = struct.unpack_from("<I", data, th_off)[0]
            if thunk == 0:
                break
            by_ordinal = bool(thunk & 0x80000000)
            fname = None
            if not by_ordinal:
                noff = rva_to_offset(pe, (thunk & 0x7FFFFFFF) + 2)
                if noff is not None:
                    end = data.find(b"\0", noff)
                    fname = data[noff:end].decode("latin-1")
            funcs.append({"name": fname, "ordinal": (thunk & 0xFFFF) if by_ordinal else None,
                          "ilt_rva": ilt_rva + k * 4, "iat_rva": iat_rva + k * 4})
            k += 1
        out.append({"dll": name, "functions": funcs})
        pos += 20
    return out


def find_import(pe, dll, func):
    """Return (iat_va, ilt_va, hint context) for one imported function, or None."""
    for mod in parse_imports(pe):
        if mod["dll"].lower() == dll.lower():
            for f in mod["functions"]:
                if f["name"] == func:
                    return {"dll": mod["dll"], "func": func,
                            "iat_va": pe["image_base"] + f["iat_rva"],
                            "ilt_va": pe["image_base"] + f["ilt_rva"]}
    return None


def scan_refs(pe, va):
    """Find code sites that reference an absolute address (IAT slot / data VA).
    Returns (site_va, file_offset, opcode) tuples. Scans every section with file
    bytes; a hit inside data is reported as such by the caller."""
    data = pe["data"]
    needle = struct.pack("<I", va)
    hits = []
    for s in pe["sections"]:
        if s["raw_size"] == 0:
            continue
        blob = data[s["raw_off"]:s["raw_off"] + s["raw_size"]]
        start = 0
        while True:
            i = blob.find(needle, start)
            if i < 0:
                break
            opcode = None
            for pref, span in MEM_REF_OPS.items():
                if i >= span and blob[i - span:i] == pref:
                    opcode = pref.hex()
                    break
            hits.append({"va": s["va"] + i, "offset": s["raw_off"] + i,
                         "section": s["name"], "opcode": opcode,
                         "kind": "code" if opcode else "data"})
            start = i + 1
    return hits


def dump_bytes(pe, offset, length):
    return pe["data"][offset:offset + length].hex()


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(description="read-only PE inspection")
    ap.add_argument("path")
    ap.add_argument("--imports", action="store_true")
    ap.add_argument("--find-import", nargs=2, metavar=("DLL", "FUNC"))
    ap.add_argument("--refs-for", type=lambda x: int(x, 16), metavar="VA")
    args = ap.parse_args(argv)
    with open(args.path, "rb") as fh:
        data = fh.read()
    pe = parse(data, args.path)
    if args.imports:
        for mod in parse_imports(pe):
            print("%s: %s" % (mod["dll"], ", ".join(f["name"] or ("ordinal %d" % f["ordinal"])
                                                    for f in mod["functions"])))
        return 0
    if args.find_import:
        found = find_import(pe, args.find_import[0], args.find_import[1])
        print(found)
        return 0 if found else 1
    if args.refs_for is not None:
        for h in scan_refs(pe, args.refs_for):
            print("site 0x%x  off 0x%x  [%s] opcode %s  bytes %s"
                  % (h["va"], h["offset"], h["section"], h["opcode"],
                     dump_bytes(pe, h["offset"] - 4, 12)))
        return 0
    print("image_base 0x%x, %d sections, %d dirs"
          % (pe["image_base"], len(pe["sections"]), len(pe["dirs"])))
    for s in pe["sections"]:
        print("  %-8s va 0x%x size %d raw 0x%x" % (s["name"], s["va"], s["raw_size"], s["raw_off"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
