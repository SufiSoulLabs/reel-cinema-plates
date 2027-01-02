"""Give WanGP the official LTX-2.5 files instead of its author's copy.

WanGP downloads LTX-2.5 from its author's page, already cut into parts. Lightricks' own page is locked until the account holder accepts the terms.
On 2 January 2027 the decoder, enlarger and layout add-on there were byte-identical to the official files, and the cut parts held the same pieces
(names, types, sizes) as the official compact (int8) files. So: download from Lightricks, check each fingerprint, cut the same parts here.

Two steps, so the Hugging Face key never leaves the workspace. The links stop working after about an hour:

    python scripts/official_ltx.py links links.json            # where the key is (HF_TOKEN, or a proxy that adds it)
    python official_ltx.py build links.json /path/to/wangp     # on the GPU machine, before its first film; about 42 GB comes down

`links.json` opens locked files while it lasts: never commit or share it. Small settings files for the text reader still come from WanGP.
"""
from __future__ import annotations

import hashlib
import json
import os
import struct
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

MAIN, LAYOUT = "Lightricks/LTX-2.5", "Lightricks/LTX-2.5-22b-IC-LoRA-Layout-To-Render"
INT8 = {"quantization_format": "int8_convrot", "convrot_format": "comfy_quant_v1"}
NET = "model.diffusion_model."

WHOLE = {        # official file -> where WanGP looks for it, unchanged
    (MAIN, "vae/ltx-2.5-video-vae-conv-bf16.safetensors"): "ckpts/ltx-2.5-22b_video_vae_bf16.safetensors",
    (MAIN, "vae/ltx-2.5-video-vae-bf16.safetensors"): "ckpts/ltx-2.5-22b_diffusion_video_vae_bf16.safetensors",
    (MAIN, "latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors"): "ckpts/ltx-2.5-spatial-upscaler-x2-1.0_bf16.safetensors",
    (MAIN, "latent_upscale_models/ltx-2.5-latent-temporal-upscaler-x2-bf16-1.0.safetensors"): "ckpts/ltx-2.5-temporal-upscaler-x2-1.0_bf16.safetensors",
    (LAYOUT, "ltx-2.5-22b-ic-lora-layout-to-render-1.0.safetensors"): "loras/ltx2/ltx-2.5-22b-ic-lora-layout-to-render-1.0.safetensors",
}
CUT = {          # official file -> parts: (first letters of the pieces to keep, letters to leave out, extra labels)
    (MAIN, "diffusion_models/ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors"): {
        "ckpts/ltx-2.5-22b-distilled_diffusion_model_int8_convrot.safetensors": ((NET,), (NET + "audio_embeddings_connector.", NET + "video_embeddings_connector."), INT8),
        "ckpts/ltx-2.5-22b_audio_embeddings_connector_int8_convrot.safetensors": ((NET + "audio_embeddings_connector.",), (), INT8),
        "ckpts/ltx-2.5-22b_video_embeddings_connector_int8_convrot.safetensors": ((NET + "video_embeddings_connector.",), (), INT8),
    },
    (MAIN, "text_encoders/gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors"): {
        "ckpts/gemma4-12b-ltx-v1/gemma4-12b-ltx-v1_int8_convrot.safetensors": (("model.",), (), INT8),
        "ckpts/ltx-2.5-22b_text_embedding_projection_bf16.safetensors": (("text_embedding_projection.",), (), {}),
    },
    (MAIN, "vae/ltx-2.5-audio-vae-bf16.safetensors"): {
        "ckpts/ltx-2.5-22b_audio_vae_bf16.safetensors": (("audio_vae.",), (), {}),
        "ckpts/ltx-2.5-22b_vocoder_bf16.safetensors": (("vocoder.",), (), {}),
    },
}


def wanted(names: list[str], keep: tuple[str, ...], leave: tuple[str, ...]) -> list[str]:
    return [n for n in names if n != "__metadata__" and n.startswith(keep) and not (leave and n.startswith(leave))]


def cut(source: Path, out: Path, keep: tuple[str, ...], leave: tuple[str, ...] = (), labels: dict[str, str] | None = None) -> int:
    """Copy the chosen pieces of a safetensors file into a new one, byte for byte. Returns how many."""
    with source.open("rb") as f:
        size = struct.unpack("<Q", f.read(8))[0]
        head = json.loads(f.read(size))
        names = sorted(wanted(list(head), keep, leave), key=lambda n: head[n]["data_offsets"][0])
        if not names:
            raise ValueError(f"nothing in {source.name} starts with {keep}")
        new, at = {"__metadata__": {**head.get("__metadata__", {}), **(labels or {})}}, 0
        for n in names:
            a, b = head[n]["data_offsets"]
            new[n] = {**head[n], "data_offsets": [at, at + b - a]}
            at += b - a
        text = json.dumps(new).encode()
        text += b" " * (-len(text) % 8)
        out.parent.mkdir(parents=True, exist_ok=True)
        part = out.with_suffix(".part")
        with part.open("wb") as g:
            g.write(struct.pack("<Q", len(text)) + text)
            for n in names:
                a, b = head[n]["data_offsets"]
                f.seek(8 + size + a)
                left = b - a
                while left:
                    block = f.read(min(left, 1 << 24))
                    if not block:
                        raise EOFError(f"{source.name} is shorter than its own list says")
                    g.write(block)
                    left -= len(block)
        part.replace(out)
    return len(names)


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # type: ignore[no-untyped-def]
        return None


def links(out: Path) -> None:
    key = {"Authorization": f"Bearer {os.environ['HF_TOKEN']}"} if os.environ.get("HF_TOKEN") else {}
    prints = {}
    for repo in (MAIN, LAYOUT):
        with urllib.request.urlopen(urllib.request.Request(f"https://huggingface.co/api/models/{repo}/tree/main?recursive=true", headers=key), timeout=60) as r:
            prints.update({(repo, f["path"]): (f["lfs"]["oid"], f["size"]) for f in json.load(r) if f.get("lfs")})
    rows = []
    for repo, path in [*WHOLE, *CUT]:
        try:
            urllib.request.build_opener(_Stay).open(urllib.request.Request(f"https://huggingface.co/{repo}/resolve/main/{path}", headers=key, method="HEAD"), timeout=60)
            raise RuntimeError(f"no link came back for {path}")
        except urllib.error.HTTPError as e:
            if e.code not in (301, 302, 307, 308):
                raise RuntimeError(f"{path}: the page answered {e.code}. Has this account accepted the terms at https://huggingface.co/{repo} ?") from None
            url = e.headers["Location"]
        oid, size = prints[(repo, path)]
        rows.append({"repo": repo, "path": path, "url": url, "sha256": oid, "size": size})
    out.write_text(json.dumps(rows))
    out.chmod(0o600)
    print(f"{len(rows)} links, {sum(r['size'] for r in rows) / 1e9:.0f} GB")


def fetch(row: dict, to: Path) -> Path:
    to.parent.mkdir(parents=True, exist_ok=True)
    part, h = to.with_suffix(".down"), hashlib.sha256()
    with urllib.request.urlopen(row["url"], timeout=120) as r, part.open("wb") as f:
        while block := r.read(1 << 24):
            f.write(block)
            h.update(block)
    if h.hexdigest() != row["sha256"]:
        part.unlink()
        raise RuntimeError(f"{row['path']}: fingerprint does not match the official one")
    part.replace(to)
    return to


def build(table: Path, wangp: Path) -> None:
    rows, t = {(r["repo"], r["path"]): r for r in json.loads(table.read_text())}, time.time()

    def one(job: tuple[str, str]) -> None:
        if job in WHOLE:
            if not (wangp / WHOLE[job]).exists():
                fetch(rows[job], wangp / WHOLE[job])
        elif not all((wangp / p).exists() for p in CUT[job]):
            big = fetch(rows[job], wangp / "ckpts" / "_official" / Path(job[1]).name)
            for name, (keep, leave, labels) in CUT[job].items():
                print(name, cut(big, wangp / name, keep, leave, labels), "pieces", flush=True)
            big.unlink()
        print(f"OK {job[1]} {time.time() - t:.0f} s", flush=True)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, [*CUT, *WHOLE]))
    print("OFFICIAL FILES READY", flush=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["links"] and len(sys.argv) == 3:
        links(Path(sys.argv[2]))
    elif sys.argv[1:2] == ["build"] and len(sys.argv) == 4:
        build(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        sys.exit(__doc__)
