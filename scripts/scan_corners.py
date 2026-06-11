#!/usr/bin/env python3
"""Find bright (logo / watermark) pixel regions in exported video frames.

Decodes PNG frames with a pure-stdlib decoder (filter types 0-4, 8-bit
RGB/RGBA) and reports, per frame and per region, the bounding box of pixels
brighter than a threshold. Handy for locating burned-in logos so you know the
exact pixel box to cover with a matte (see make_corner_matte.py).

Examples:
  # Scan default corner windows (tuned for 1080p) across some frames:
  python3 scan_corners.py frames/*.png

  # Scan the whole frame with a custom brightness threshold:
  python3 scan_corners.py --region full:0,0,1920,1080 --thresh 40 shot.png
"""
import argparse
import glob
import os
import struct
import zlib


def decode(path):
    data = open(path, "rb").read()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f"{path}: not a PNG"
    pos, idat, w, h, ct = 8, bytearray(), None, None, None
    while pos < len(data):
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        tag = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + ln]
        if tag == b"IHDR":
            w, h, _, ct = struct.unpack(">IIBB", chunk[:10])
        elif tag == b"IDAT":
            idat += chunk
        elif tag == b"IEND":
            break
        pos += 12 + ln
    ch = {0: 1, 2: 3, 4: 2, 6: 4}[ct]
    stride = w * ch
    raw = zlib.decompress(bytes(idat))
    out, prev, i = bytearray(), bytearray(stride), 0

    def paeth(a, b, c):
        p = a + b - c
        pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
        return a if pa <= pb and pa <= pc else (b if pb <= pc else c)

    for _ in range(h):
        ft = raw[i]; i += 1
        line = bytearray(raw[i:i + stride]); i += stride
        if ft == 1:
            for x in range(ch, stride):
                line[x] = (line[x] + line[x - ch]) & 255
        elif ft == 2:
            for x in range(stride):
                line[x] = (line[x] + prev[x]) & 255
        elif ft == 3:
            for x in range(stride):
                a = line[x - ch] if x >= ch else 0
                line[x] = (line[x] + ((a + prev[x]) >> 1)) & 255
        elif ft == 4:
            for x in range(stride):
                a = line[x - ch] if x >= ch else 0
                c = prev[x - ch] if x >= ch else 0
                line[x] = (line[x] + paeth(a, prev[x], c)) & 255
        out += line
        prev = line
    return w, h, ch, stride, out


def bbox(out, stride, ch, thresh, x0, x1, y0, y1):
    minx = miny = 10 ** 9
    maxx = maxy = -1
    for y in range(y0, y1):
        base = y * stride
        for x in range(x0, x1):
            o = base + x * ch
            lum = max(out[o], out[o + 1] if ch >= 3 else out[o],
                      out[o + 2] if ch >= 3 else out[o])
            if lum > thresh:
                minx, maxx = min(minx, x), max(maxx, x)
                miny, maxy = min(miny, y), max(maxy, y)
    return None if maxx < 0 else (minx, miny, maxx + 1, maxy + 1)


def parse_region(s, w, h):
    name, coords = s.split(":")
    x0, x1, y0, y1 = (int(v) for v in coords.split(","))
    return name, (x0, x1, y0, y1)


def default_regions(w, h):
    # Corner windows scaled to the frame (exclude a centred subject).
    return [
        ("TR", (int(w * 0.78), w, 0, int(h * 0.24))),
        ("BL", (0, int(w * 0.22), int(h * 0.80), h)),
    ]


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("frames", nargs="+", help="PNG frame paths or globs")
    ap.add_argument("--thresh", type=int, default=40, help="brightness threshold 0-255")
    ap.add_argument("--region", action="append", default=[],
                    help="NAME:x0,x1,y0,y1 (repeatable); default = TR & BL corners")
    args = ap.parse_args()

    paths = []
    for pat in args.frames:
        paths.extend(sorted(glob.glob(pat)) or [pat])

    for path in paths:
        if not os.path.exists(path):
            print(f"{path}: missing")
            continue
        w, h, ch, stride, out = decode(path)
        regions = [parse_region(r, w, h) for r in args.region] or default_regions(w, h)
        results = " ".join(
            f"{name}={bbox(out, stride, ch, args.thresh, *box)}"
            for name, box in regions)
        print(f"{os.path.basename(path)} ({w}x{h}): {results}")


if __name__ == "__main__":
    main()
