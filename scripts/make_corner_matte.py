#!/usr/bin/env python3
"""Generate a transparent PNG matte with opaque-black rectangles.

Used to cover corner watermarks/logos on footage that has a black background
(the black boxes blend into the backdrop). Pure stdlib (zlib + struct) — no
third-party packages required, so it runs anywhere Python 3 is installed.

Examples:
  # Four corners, 15% x 10% of a 1080p frame (default), written to ../source/
  python3 make_corner_matte.py

  # Only top-right and bottom-left, explicit boxes (x1,y1,x2,y2):
  python3 make_corner_matte.py --rect 1628,0,1920,188 --rect 0,938,336,1080

  # Custom resolution and output path:
  python3 make_corner_matte.py --width 3840 --height 2160 --out /tmp/matte.png
"""
import argparse
import os
import struct
import zlib

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_OUT = os.path.join(REPO_ROOT, "source", "corner_watermark_matte.png")


def parse_rect(s):
    parts = [int(p) for p in s.split(",")]
    if len(parts) != 4:
        raise argparse.ArgumentTypeError("rect must be x1,y1,x2,y2")
    return tuple(parts)


def default_corner_rects(w, h, frac_w, frac_h, corners):
    rw, rh = int(w * frac_w), int(h * frac_h)
    boxes = {
        "tl": (0, 0, rw, rh),
        "tr": (w - rw, 0, w, rh),
        "bl": (0, h - rh, rw, h),
        "br": (w - rw, h - rh, w, h),
    }
    return [boxes[c] for c in corners]


def build_png(w, h, rects):
    black = b"\x00\x00\x00\xff"   # opaque black RGBA
    clear = b"\x00\x00\x00\x00"   # fully transparent RGBA
    clear_row = clear * w
    row_has_rect = [any(y1 <= y < y2 for (_, y1, _, y2) in rects) for y in range(h)]

    raw = bytearray()
    for y in range(h):
        raw.append(0)  # filter type: none
        if not row_has_rect[y]:
            raw += clear_row
            continue
        row = bytearray()
        for x in range(w):
            inside = any(x1 <= x < x2 and y1 <= y < y2 for (x1, y1, x2, y2) in rects)
            row += black if inside else clear
        raw += row

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff))

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))  # 8-bit RGBA
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    return png


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--out", default=DEFAULT_OUT, help="output PNG path")
    ap.add_argument("--rect", type=parse_rect, action="append", default=[],
                    help="explicit box x1,y1,x2,y2 (repeatable); overrides --corners")
    ap.add_argument("--corners", default="tl,tr,bl,br",
                    help="comma list of corners when no --rect given (tl,tr,bl,br)")
    ap.add_argument("--frac-w", type=float, default=0.15, help="corner width fraction")
    ap.add_argument("--frac-h", type=float, default=0.10, help="corner height fraction")
    args = ap.parse_args()

    rects = args.rect or default_corner_rects(
        args.width, args.height, args.frac_w, args.frac_h,
        [c.strip() for c in args.corners.split(",") if c.strip()])

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "wb") as f:
        f.write(build_png(args.width, args.height, rects))
    print(f"wrote {args.out} ({args.width}x{args.height}, {len(rects)} box(es): {rects})")


if __name__ == "__main__":
    main()
