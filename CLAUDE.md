# CLAUDE.md

Guidance for Claude (Claude Code) working in this repository.

## What this is

A portable workspace for editing **Adobe Premiere Pro** projects via the
**Premiere MCP server** (`mcp__premiere__*` tools). Claude performs the edits by
calling MCP tools against a Premiere instance running a bridge panel. See
[README.md](./README.md) for setup and architecture.

Keep everything **machine-independent**: no absolute `/Users/...` paths in
scripts or docs; use repo-relative paths and CLI arguments.

## Directory conventions

- `source/` — input videos and graphic assets. Git-ignored (bring your own).
- `rendered/` — exported videos. Always export here. Git-ignored.
- `scripts/` — portable Python 3 helpers (stdlib only). New scripts go here and
  must default to repo-relative paths (derive the repo root from `__file__`).

## Working with the Premiere MCP — operational notes

These are quirks confirmed while using this server. Treat them as load-bearing.

### Connection
- **The bridge must be running** (Premiere open + project loaded, MCP Bridge
  panel open, Temp Directory set, Start Bridge clicked) or **every tool times
  out** ("Bridge response timeout"). The expected temp-dir path is printed in
  the error — read it from there.
- The bridge **serializes** operations, so large batches of tool calls are safe
  to send together (they queue), but expect the occasional transient
  `Unexpected end of JSON input` — just retry that one call.
- The temp-dir UUID can rotate if Premiere/the panel restarts; tools timing out
  mid-session usually means the bridge needs restarting.

### Clips, stills, and trimming
- **Still images default to 5s** when added, and there's no MCP call to change
  the default still duration.
- **`trim_clip` only shortens**, and is **unreliable on stills** (it reports
  source in/out in an odd ~3600s space and often no-ops). To shorten a still,
  `split_clip` at the desired length then `remove_from_timeline` the remainder.
  To make a still span a long duration, tiling (many 5s instances back-to-back)
  works; `speed_change` rejects very small multipliers ("Illegal Parameter type").
- **`move_clip` does NOT move linked audio.** After moving a video clip, move its
  audio counterpart to the same start time, or A/V desyncs. (Razoring then
  moving video and audio by the same amount keeps them in sync.)
- `razor_timeline_at_time` cuts all tracks by default; pass
  `videoTrackIndices` / `audioTrackIndices` to limit it (e.g. cut only V1/A1 and
  leave an overlay track untouched).
- When adding image overlays, pass `linkAudio: false` so Premiere doesn't drop a
  silent audio counterpart onto your audio tracks.

### Things the API can't do
- **`delete_track` is unsupported** ("tracks.deleteTrack is not a function").
  To clear a track, remove its clips individually (`remove_from_timeline`).
- **Captions can't be read or written** via scripting
  (`read_sequence_captions` returns empty even when captions exist). Parse the
  source `.srt` directly if you need cue timing.
- Moving/reorganizing media that's linked in the project requires
  `relink_media` (and the bridge) — moving the file alone makes it offline.

### Verification
- **`export_frame` is the right tool to *see* the result, but it can return a
  stale, cached frame** on rapid/repeated exports (it kept serving the same
  frame regardless of `time`). Mitigate by spacing exports out and using fresh
  timecodes; **treat clip data (`get_clip_at_position`, `list_sequence_tracks`,
  `get_active_sequence`) as the source of truth** for structure.
- `export_frame` writes to `outputPath`; confirm the actual filename on disk (it
  has appended the format extension, producing e.g. `name.png.png`).
- Exported frames are scratch — write them to a `frames/` dir (git-ignored), not
  the repo root, and clean them up.

## Editing workflow expectations

1. Confirm the active sequence and its settings before editing.
2. When a request contradicts what's actually in the timeline (e.g. a watermark
   isn't where the user thinks), **stop and surface it** rather than guessing.
3. Make irreversible-ish structural edits (ripple deletes, track removal) only
   after verifying clip IDs and positions; verify again afterward.
4. Export to `rendered/`. Save the project when a task is complete.
