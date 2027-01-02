import json
import struct

import pytest

from scripts.official_ltx import CUT, cut, wanted


def _write(path, pieces, labels):
    head, body = {"__metadata__": labels}, b""
    for k, v in pieces.items():
        head[k] = {"dtype": "U8", "shape": [len(v)], "data_offsets": [len(body), len(body) + len(v)]}
        body += v
    text = json.dumps(head).encode()
    path.write_bytes(struct.pack("<Q", len(text)) + text + body)


def _read(path):
    raw = path.read_bytes()
    n = struct.unpack("<Q", raw[:8])[0]
    head = json.loads(raw[8:8 + n])
    return {k: raw[8 + n + v["data_offsets"][0]:8 + n + v["data_offsets"][1]] for k, v in head.items() if k != "__metadata__"}, head["__metadata__"]


def test_cut_copies_the_chosen_pieces_byte_for_byte(tmp_path):
    _write(tmp_path / "a", {"net.x": b"12345", "net.audio.y": b"678", "net.z": b"90"}, {"license": "L"})
    assert cut(tmp_path / "a", tmp_path / "b", ("net.",), ("net.audio.",), {"made": "here"}) == 2
    pieces, labels = _read(tmp_path / "b")
    assert pieces == {"net.x": b"12345", "net.z": b"90"} and labels == {"license": "L", "made": "here"}


def test_cut_refuses_an_empty_part(tmp_path):
    _write(tmp_path / "a", {"x": b"1"}, {})
    with pytest.raises(ValueError):
        cut(tmp_path / "a", tmp_path / "b", ("nothing.",))


def test_no_piece_lands_in_two_parts():
    names = ["model.diffusion_model.a", "model.diffusion_model.audio_embeddings_connector.b", "model.diffusion_model.video_embeddings_connector.c",
             "text_embedding_projection.d", "model.layers.e", "audio_vae.f", "vocoder.g"]
    for parts in CUT.values():
        taken = [n for keep, leave, _ in parts.values() for n in wanted([n for n in names if n.startswith(tuple(k for k, _, _ in parts.values() for k in k))], keep, leave)]
        assert len(taken) == len(set(taken))
