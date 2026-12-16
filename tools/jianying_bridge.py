# -*- coding: utf-8 -*-
"""JianyingPro Automation Bridge (CLI + Python API + Stdio MCP Server).

Targets the local JianyingPro 11.9.2 workspace via `pyJianYingDraft`:
- App launcher : D:\\00_windows\\00_software\\JianyingPro\\JianyingPro.exe
- Draft folder : D:\\00_windows\\00_software\\JianyingPro Drafts
- Registry JSON: C:\\Users\\13737\\AppData\\Local\\JianyingPro\\User Data\\Projects\\com.lveditor.draft\\root_meta_info.json

Capabilities & Boundaries (verified on JianyingPro 11.9.2.14929):
- Plaintext multi-track draft creation (`create_multitrack_draft`) is natively recognized and indexed by JianyingPro 11.9.2.
- `JianyingPro 6.0+` encrypts drafts saved by the desktop app, so existing encrypted drafts cannot be edited via plain JSON without downgrading to 5.9; creating fresh editable multi-track drafts from rendered video/voice/BGM/SRT works cleanly out of the box.
- UIA one-click silent export (`JianyingController`) only supports Jianying <= 6.x; on 11.9.2 you open the draft in JianyingPro for final tweaks & click Export (or use FFmpeg directly for silent background export).
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import traceback
from typing import Any, Dict, List, Optional

from PIL import Image
import pyJianYingDraft as draft
from pyJianYingDraft import (
    ClipSettings,
    TextBorder,
    TextStyle,
    TrackSpec,
    TrackType,
    trange_seconds,
)

DEFAULT_JIANYING_EXE = Path(r"D:\00_windows\00_software\JianyingPro\JianyingPro.exe")
DEFAULT_DRAFT_ROOT = Path(r"D:\00_windows\00_software\JianyingPro Drafts")
DEFAULT_ROOT_META = Path(
    r"C:\Users\13737\AppData\Local\JianyingPro\User Data\Projects\com.lveditor.draft\root_meta_info.json"
)


def list_drafts(draft_root: Path = DEFAULT_DRAFT_ROOT) -> List[Dict[str, Any]]:
    """List drafts registered in Jianying's root_meta_info.json or present in draft_root."""
    items: List[Dict[str, Any]] = []
    if DEFAULT_ROOT_META.exists():
        data = json.loads(DEFAULT_ROOT_META.read_text(encoding="utf-8"))
        for entry in data.get("all_draft_store", []):
            if entry.get("tm_draft_removed", 0) != 0:
                continue
            items.append({
                "name": entry.get("draft_name", ""),
                "path": entry.get("draft_fold_path", ""),
                "duration_sec": round(entry.get("tm_duration", 0) / 1_000_000.0, 2),
                "size_mb": round(entry.get("draft_timeline_materials_size", 0) / (1024 * 1024), 2),
                "modified_us": entry.get("tm_draft_modified", 0),
            })
        return items

    if draft_root.exists():
        for sub in sorted(draft_root.iterdir()):
            if sub.is_dir() and sub.name != ".recycle_bin":
                items.append({"name": sub.name, "path": str(sub)})
    return items


def create_multitrack_draft(
    draft_name: str,
    video_path: str,
    voice_path: Optional[str] = None,
    bgm_path: Optional[str] = None,
    srt_path: Optional[str] = None,
    cover_path: Optional[str] = None,
    width: int = 1080,
    height: int = 1440,
    fps: int = 30,
    bgm_volume: float = 0.16,
    mute_video: Optional[bool] = None,
    subtitle_y: float = -0.84,
    allow_replace: bool = True,
    draft_root: Path = DEFAULT_DRAFT_ROOT,
) -> Dict[str, Any]:
    """Create an editable multi-track JianyingPro draft directly in draft_root."""
    v_file = Path(video_path)
    if not v_file.exists():
        raise FileNotFoundError(f"Video not found: {v_file}")

    df = draft.DraftFolder(str(draft_root))
    script = df.create_draft(draft_name, width, height, fps=fps, allow_replace=allow_replace)

    track_specs: List[TrackSpec] = []
    if voice_path:
        track_specs.append(TrackSpec(TrackType.audio, "voice"))
    if bgm_path:
        track_specs.append(TrackSpec(TrackType.audio, "bgm"))
    track_specs.append(TrackSpec(TrackType.video, "main_video"))
    script.append_tracks(track_specs)

    v_mat = draft.VideoMaterial(str(v_file))
    dur_s = v_mat.duration / 1_000_000.0
    if mute_video is None:
        mute_video = bool(voice_path)
    v_seg = draft.VideoSegment(v_mat, trange_seconds(0, duration=dur_s), volume=0.0 if mute_video else 1.0)
    script.add_segment(v_seg, "main_video")

    tracks_created = ["main_video"]

    if voice_path:
        a_file = Path(voice_path)
        if not a_file.exists():
            raise FileNotFoundError(f"Voice audio not found: {a_file}")
        a_mat = draft.AudioMaterial(str(a_file))
        a_dur = min(dur_s, a_mat.duration / 1_000_000.0)
        a_seg = draft.AudioSegment(a_mat, trange_seconds(0, duration=a_dur), volume=1.0)
        script.add_segment(a_seg, "voice")
        tracks_created.append("voice")

    if bgm_path:
        b_file = Path(bgm_path)
        if not b_file.exists():
            raise FileNotFoundError(f"BGM audio not found: {b_file}")
        b_mat = draft.AudioMaterial(str(b_file))
        b_dur = min(dur_s, b_mat.duration / 1_000_000.0)
        b_seg = draft.AudioSegment(
            b_mat,
            trange_seconds(0, duration=b_dur),
            source_timerange=trange_seconds(0, duration=b_dur),
            volume=bgm_volume,
        )
        b_seg.add_fade("0.4s", "1.2s")
        script.add_segment(b_seg, "bgm")
        tracks_created.append("bgm")

    srt_count = 0
    if srt_path:
        s_file = Path(srt_path)
        if not s_file.exists():
            raise FileNotFoundError(f"SRT file not found: {s_file}")
        script.import_srt(
            str(s_file),
            "caption",
            text_style=TextStyle(size=7.0, color=(1.0, 1.0, 1.0), align=1, auto_wrapping=False),
            clip_settings=ClipSettings(transform_y=subtitle_y),
        )
        tracks_created.append("caption")
        # Patch clean dark pill-like border on all imported text segments via TextSegment attributes
        for seg in script.tracks["caption"].segments:
            srt_count += 1
            if getattr(seg, "border", None) is None:
                seg.border = TextBorder(alpha=0.85, color=(0.05, 0.09, 0.14), width=35.0)

    script.save()

    out_dir = draft_root / draft_name

    # Optionally write draft_cover.jpg & enrich draft_meta_info.json
    cover_written = ""
    if cover_path and Path(cover_path).exists():
        cov_dst = out_dir / "draft_cover.jpg"
        Image.open(cover_path).convert("RGB").save(cov_dst, quality=92)
        cover_written = str(cov_dst)

    meta_path = out_dir / "draft_meta_info.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["draft_name"] = draft_name
        meta["draft_root_path"] = str(draft_root)
        meta["draft_fold_path"] = str(out_dir).replace("\\", "/")
        if cover_written:
            meta["draft_cover"] = "draft_cover.jpg"
        meta["tm_duration"] = int(round(dur_s * 1_000_000))
        meta_path.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")

    return {
        "status": "ok",
        "draft_name": draft_name,
        "draft_dir": str(out_dir),
        "resolution": f"{width}x{height}",
        "fps": fps,
        "duration_sec": round(dur_s, 3),
        "tracks": tracks_created,
        "subtitle_cues": srt_count,
        "cover": cover_written or None,
    }


def launch_jianying(exe_path: Path = DEFAULT_JIANYING_EXE) -> Dict[str, Any]:
    """Launch JianyingPro desktop application."""
    if not exe_path.exists():
        raise FileNotFoundError(f"JianyingPro.exe not found: {exe_path}")
    proc = subprocess.Popen([str(exe_path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return {"status": "launched", "exe": str(exe_path), "launcher_pid": proc.pid}


# ======================== Minimal Stdio MCP Server ======================== #

MCP_TOOLS = [
    {
        "name": "jianying_list_drafts",
        "description": "List existing JianyingPro drafts registered in local JianyingPro Drafts workspace.",
        "inputSchema": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "jianying_create_multitrack_draft",
        "description": (
            "Create a fresh editable multi-track draft in D:\\00_windows\\00_software\\JianyingPro Drafts "
            "(video + voice + BGM + SRT subtitles + cover) readable by JianyingPro 11.9.2."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "draft_name": {"type": "string", "description": "Folder/title name of the new Jianying draft"},
                "video_path": {"type": "string", "description": "Absolute path to video file (mp4/mov)"},
                "voice_path": {"type": "string", "description": "Optional voiceover audio path (wav/mp3)"},
                "bgm_path": {"type": "string", "description": "Optional BGM audio path (wav/mp3)"},
                "srt_path": {"type": "string", "description": "Optional aligned SRT file to import onto native text track"},
                "cover_path": {"type": "string", "description": "Optional cover image path (png/jpg)"},
                "width": {"type": "integer", "default": 1080},
                "height": {"type": "integer", "default": 1440},
                "fps": {"type": "integer", "default": 30},
                "bgm_volume": {"type": "number", "default": 0.16},
                "subtitle_y": {"type": "number", "default": -0.84},
            },
            "required": ["draft_name", "video_path"],
        },
    },
    {
        "name": "jianying_launch",
        "description": "Open local JianyingPro desktop client to inspect or export generated drafts.",
        "inputSchema": {"type": "object", "properties": {}, "required": []},
    },
]


def _handle_mcp_request(req: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    method = req.get("method", "")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "notifications/initialized" or req_id is None:
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": params.get("protocolVersion", "2024-11-05"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "jianying-bridge", "version": "1.0.0"},
            },
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS}}
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            if name == "jianying_list_drafts":
                res = list_drafts()
            elif name == "jianying_create_multitrack_draft":
                res = create_multitrack_draft(**args)
            elif name == "jianying_launch":
                res = launch_jianying()
            else:
                return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Unknown tool: {name}"}}
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": json.dumps(res, ensure_ascii=False, indent=2)}]},
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "isError": True,
                    "content": [{"type": "text", "text": f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}"}],
                },
            }
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Unsupported method: {method}"}}


def run_mcp_stdio() -> None:
    while True:
        line = sys.stdin.readline()
        if not line:
            break
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = _handle_mcp_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


def main():
    parser = argparse.ArgumentParser(description="JianyingPro Automation Bridge & MCP Server")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list-drafts")
    sub.add_parser("launch")
    sub.add_parser("mcp")

    p_push = sub.add_parser("push-draft")
    p_push.add_argument("--name", required=True)
    p_push.add_argument("--video", required=True)
    p_push.add_argument("--voice")
    p_push.add_argument("--bgm")
    p_push.add_argument("--srt")
    p_push.add_argument("--cover")
    p_push.add_argument("--width", type=int, default=1080)
    p_push.add_argument("--height", type=int, default=1440)
    p_push.add_argument("--fps", type=int, default=30)
    p_push.add_argument("--bgm-volume", type=float, default=0.16)
    p_push.add_argument("--subtitle-y", type=float, default=-0.84)

    args = parser.parse_args()
    if args.cmd == "mcp":
        run_mcp_stdio()
    elif args.cmd == "list-drafts":
        print(json.dumps(list_drafts(), ensure_ascii=False, indent=2))
    elif args.cmd == "launch":
        print(json.dumps(launch_jianying(), ensure_ascii=False, indent=2))
    elif args.cmd == "push-draft":
        res = create_multitrack_draft(
            draft_name=args.name,
            video_path=args.video,
            voice_path=args.voice,
            bgm_path=args.bgm,
            srt_path=args.srt,
            cover_path=args.cover,
            width=args.width,
            height=args.height,
            fps=args.fps,
            bgm_volume=args.bgm_volume,
            subtitle_y=args.subtitle_y,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
