import asyncio
import base64
import io
import json
import os
import sys
from pathlib import Path

import pytest
from ids import P
from PIL import Image as PILImage

pytest.importorskip("mcp")

from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402
from mcp.server.fastmcp.exceptions import ToolError  # noqa: E402

from apple_photos_mcp.photo_service import PhotoService  # noqa: E402
from apple_photos_mcp.server import build_server  # noqa: E402
from apple_photos_mcp.settings import load_settings  # noqa: E402

FIXTURE = Path(__file__).parent / "fixtures" / "fake_library.json"
HOME_PLACES = "places:\n  - {label: home, write_as: at home, lat: 39.7392, lon: -104.9903}\n"


@pytest.fixture
def server(provider, tmp_path):
    (tmp_path / "config.yaml").write_text("my_devices: [iPhone 16 Pro]\n")
    (tmp_path / "places.yaml").write_text(HOME_PLACES)
    return build_server(PhotoService(provider, load_settings(tmp_path / "config.yaml")))


def call(server, name, args=None):
    """Return (content, structured). Image tools return content only."""
    result = asyncio.run(server.call_tool(name, args or {}))
    if isinstance(result, tuple):
        return result
    return result, None


def test_exposes_exactly_five_read_only_tools(server):
    tools = asyncio.run(server.list_tools())
    assert {t.name for t in tools} == {
        "get_library_info",
        "list_albums",
        "search_photos",
        "get_photo_metadata",
        "get_photo_image",
    }
    assert all(t.annotations.readOnlyHint for t in tools)


def test_search_day_returns_only_eligible(server):
    _, out = call(server, "search_photos", {"start_date": "2026-11-28"})
    ids = [p["photo_id"] for p in out["photos"]]
    assert out["total"] == len(ids) == 6
    for excluded in [P(5), P(6), P(7), P(8), P(10)]:  # screenshot, doc, hidden, video, shared
        assert excluded not in ids
    assert P(3) not in ids and P(4) not in ids  # other days


def test_search_output_has_no_coordinates(server):
    _, out = call(server, "search_photos", {"start_date": "2026-11-28"})
    text = json.dumps(out)
    assert "39.73" not in text and "104.99" not in text and "latitude" not in text


def test_search_uses_saved_places_and_authorship(server):
    _, out = call(server, "search_photos", {"start_date": "2026-11-28"})
    by_id = {p["photo_id"]: p for p in out["photos"]}
    assert by_id[P(1)]["place"] == "at home"
    assert by_id[P(1)]["taken_by_me"] is True
    assert by_id[P(9)]["taken_by_me"] is False  # Pixel
    assert by_id[P(12)]["place"] == "Zion National Park"
    assert by_id[P(1)]["place_source"] == "saved"
    assert by_id[P(12)]["place_source"] == "apple"
    assert by_id[P(2)]["place_source"] == "none" and by_id[P(2)]["place"] is None


def test_search_pagination(server):
    _, first = call(server, "search_photos", {"start_date": "2026-11-28", "limit": 4})
    _, second = call(server, "search_photos", {"start_date": "2026-11-28", "limit": 4, "offset": 4})
    assert first["next_offset"] == 4 and second["next_offset"] is None
    assert len(first["photos"]) + len(second["photos"]) == first["total"]


def test_search_person_and_album_filters(server):
    _, out = call(server, "search_photos", {"start_date": "2026-11-28", "person": "Riley"})
    assert {p["photo_id"] for p in out["photos"]} == {P(1), P(13)}
    _, out = call(server, "search_photos", {"start_date": "2026-11-28", "album": "Lake Trip"})
    assert [p["photo_id"] for p in out["photos"]] == [P(12)]


@pytest.mark.parametrize(
    "args",
    [
        {"start_date": "yesterday"},
        {"start_date": "2026-11-28", "end_date": "2026-11-01"},
        {"start_date": "2026-01-01", "end_date": "2026-03-01"},
        {"start_date": "2026-11-28", "limit": 500},
        {"start_date": "2026-11-28", "album": "No Such Album"},
    ],
)
def test_search_rejects_bad_input(server, args):
    with pytest.raises(ToolError):
        call(server, "search_photos", args)


def test_get_photo_image_returns_normalized_jpeg(server):
    content, _ = call(server, "get_photo_image", {"photo_id": P(1)})
    (img,) = content
    assert img.type == "image" and img.mimeType == "image/jpeg"
    with PILImage.open(io.BytesIO(base64.b64decode(img.data))) as im:
        assert max(im.size) <= 1568
        assert len(im.getexif()) == 0


@pytest.mark.parametrize("photo_id", [P(5), P(6), P(7), P(10), P(99)])
def test_excluded_or_unknown_photos_cannot_be_fetched(server, photo_id):
    for tool in ["get_photo_image", "get_photo_metadata"]:
        with pytest.raises(ToolError, match="No available photo"):
            call(server, tool, {"photo_id": photo_id})


@pytest.mark.parametrize("photo_id", ["../../etc/passwd", "/Users/x/a.jpg", "p01", ""])
def test_paths_and_garbage_ids_rejected(server, photo_id):
    with pytest.raises(ToolError, match="UUID"):
        call(server, "get_photo_image", {"photo_id": photo_id})


def test_stdio_end_to_end():
    """Launch the server as a subprocess over stdio, the way Claude Desktop does."""
    env = {
        **os.environ,
        "APPLE_PHOTOS_MCP_PROVIDER": "fake",
        "APPLE_PHOTOS_MCP_FAKE_LIBRARY": str(FIXTURE),
        "APPLE_PHOTOS_MCP_CONFIG": "/nonexistent/config.yaml",
    }
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "apple_photos_mcp.server"], env=env
    )

    async def run():
        async with stdio_client(params) as (read, write), ClientSession(read, write) as s:
            await s.initialize()
            res = await s.call_tool("search_photos", {"start_date": "2026-11-28"})
            assert not res.isError
            img = await s.call_tool("get_photo_image", {"photo_id": P(1)})
            assert img.content[0].type == "image"

    asyncio.run(asyncio.wait_for(run(), timeout=60))


def test_library_info_counts_main_library_only(server):
    _, out = call(server, "get_library_info")
    # 13 fixture assets: minus hidden (p07) and shared album (p10); p08 is the one video
    assert out["photo_count"] == 10 and out["video_count"] == 1
