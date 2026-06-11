# Premiere Pro MCP Editing Workspace

A portable workspace for editing **Adobe Premiere Pro** projects through Claude
(Claude Code) using the **Premiere MCP server**. Claude drives Premiere
programmatically — importing media, cutting, adding overlays/titles, color,
audio, and exporting — by calling `mcp__premiere__*` tools.

Nothing here is tied to one machine: paths are repo-relative, the helper
scripts use only the Python standard library, and media lives in ignored
folders so anyone can clone this and use it with their own project.

## How it works

```
Claude Code  ⇄  Premiere MCP server  ⇄  MCP Bridge panel (CEP/UXP)  ⇄  Premiere Pro
```

- Claude calls MCP tools (`mcp__premiere__get_active_sequence`, `add_to_timeline`, …).
- The MCP server forwards each call to a **bridge panel** running inside Premiere.
- The bridge executes it against the open project and returns the result.
- Calls round-trip through a temp directory. **If the bridge isn't running, every
  tool times out** with a "Bridge response timeout" error.

## Prerequisites

- Adobe Premiere Pro, with a project open.
- The Premiere MCP server and its bridge panel installed.
- Claude Code with the `premiere` MCP server configured.
- Python 3 (standard library only) for the helper scripts.

## One-time: configure the MCP server in Claude

Add the server to your Claude MCP configuration. Example `.mcp.json`:

```json
{
  "mcpServers": {
    "premiere": {
      "command": "<server-command>",
      "args": ["<server-args>"]
    }
  }
}
```

Use the exact `command`/`args` from your Premiere MCP server's documentation,
then confirm it's connected with `/mcp` in Claude Code.

## Every session: start the bridge

1. Open **Premiere Pro** and the project you want to edit.
2. Open the **MCP Bridge** panel
   (`Window → Extensions` for a CEP panel, or `Window → UXP Plugins` for UXP).
3. Set the panel's **Temp Directory** to the path the server expects. The exact
   path appears in any tool's timeout error, e.g.
   `/tmp/premiere-bridge-<uuid>` — copy it from there.
4. Click **Start Bridge**.
5. In Claude, sanity-check with a read-only request like *"get the active sequence."*

> The bridge's temp-dir UUID can change between sessions (e.g. if Premiere or the
> panel restarts). If tools suddenly time out mid-session, re-check the Temp
> Directory and click Start Bridge again.

## Repo layout

```
.
├── CLAUDE.md     # guidance for Claude: conventions + hard-won Premiere MCP quirks
├── README.md     # this file
├── source/       # put source videos & graphic assets here (git-ignored)
├── rendered/     # exported / rendered videos land here (git-ignored)
└── scripts/      # portable Python helpers (stdlib only)
    ├── make_corner_matte.py   # generate a transparent matte to cover corner logos
    └── scan_corners.py        # locate burned-in logos/watermarks in exported frames
```

## Typical workflow

1. Drop your source video(s)/assets into `source/`.
2. Open the project in Premiere and start the bridge (above).
3. Ask Claude for edits, e.g.:
   - *"Import `source/MyVideo.mp4` and tell me about the active sequence."*
   - *"Cut the first 8 seconds and add `source/intro.png` for 2s at the start."*
   - *"Find the corner watermark and cover it with a black matte."*
   - *"Export the active sequence to `rendered/final.mp4` as H.264."*
4. Exports go to `rendered/`.

## Helper scripts

Both are pure-stdlib Python 3 and write/read repo-relative paths by default.

**`make_corner_matte.py`** — build a transparent PNG with opaque-black boxes to
cover corner logos on black-background footage:

```bash
# Four corners at 15% x 10% of 1080p, written to ../source/
python3 scripts/make_corner_matte.py

# Only top-right + bottom-left, explicit pixel boxes (x1,y1,x2,y2):
python3 scripts/make_corner_matte.py \
  --rect 1628,0,1920,188 --rect 0,938,336,1080 --out source/matte.png
```

**`scan_corners.py`** — decode exported frames and report the bounding box of
bright (logo/watermark) pixels, so you know the exact box to cover:

```bash
# Default corner windows across some exported frames:
python3 scripts/scan_corners.py frames/*.png

# Whole-frame scan with a custom brightness threshold:
python3 scripts/scan_corners.py --region full:0,0,1920,1080 --thresh 40 shot.png
```

## Gotchas

The full, detailed list lives in [CLAUDE.md](./CLAUDE.md). Highlights:

- **Bridge must be running**, or every tool times out.
- **Still images default to 5s.** `trim_clip` only *shortens* and is unreliable
  on stills — to trim a still, `split_clip` then `remove_from_timeline`.
- **`move_clip` does not move linked audio** — move the audio clip to the same
  time too, or video/audio desync.
- **`export_frame` can return a stale cached frame** on rapid repeats. Treat clip
  data (`get_clip_at_position`, `list_sequence_tracks`) as the source of truth.
- **`delete_track` is unsupported** — remove clips individually instead.
- **Captions can't be read/written via scripting** — parse the `.srt` directly.
