# Apple Photos MCP

A read-only [MCP](https://modelcontextprotocol.io) server that lets Claude Desktop (or any MCP client) browse and look at your Apple Photos library, right on your Mac.

Ask things like:

- "What did we do last Saturday? Show me the best photo."
- "Find photos of Sam from Thanksgiving week."
- "Which photos from our Zion trip are favorites?"
- "Write captions for the photos in my Lake Trip album."

## What it can and can't do

| Tool | What it does |
|---|---|
| `get_library_info` | Photo, video and album counts, your timezone |
| `list_albums` | Every album name |
| `search_photos` | Photos between two dates (up to 31 days), optionally by album or tagged person |
| `get_photo_metadata` | Time, place name, tagged people, albums, favorite, taken on your phone or not |
| `get_photo_image` | The photo itself, resized, with GPS and camera data stripped |

**Read-only by design.** There is no tool that changes, moves, deletes or edits anything in your library.

**Privacy filters run on your Mac before anything is shared:**

- Screenshots, screen recordings, videos, hidden photos and trash are never returned.
- Photos Apple labels as documents, receipts or handwriting are hidden, unless they also show people.
- Shared albums and "Shared with You" are off unless you turn them on.
- No GPS coordinates, street addresses or file paths ever leave the server. Places come through as names ("Zion National Park", or your own saved places like "at home").
- Images are re-encoded with all EXIF data removed.
- People names come only from your own Apple Photos People tags.

Photos you do look at are sent to whatever AI assistant you connect, the same as attaching them to a chat.

## Requirements

- A Mac with the Photos app (tested on macOS 26 Tahoe, Apple silicon)
- Python 3.12+ and [uv](https://docs.astral.sh/uv/)
- Claude Desktop, or another MCP client that supports local (stdio) servers

## Setup

There are 4 steps.

**1. Get the code and install it**

```bash
git clone https://github.com/Fraiday-Labs/apple-photos-mc.git
cd apple-photos-mc
uv sync --extra mac
```

**2. Give Python access to your Photos library**

The server reads the Photos database directly (with [OSXPhotos](https://github.com/RhetTbull/osxphotos)), which needs Full Disk Access. Find the exact program to allow:

```bash
.venv/bin/python -c "import os, sys; print(os.path.realpath(sys.executable))"
```

Open System Settings > Privacy & Security > Full Disk Access, click +, press Cmd+Shift+G, paste that path and add it. The first time a photo has to come down from iCloud, macOS may also ask for Photos access: allow it.

**3. Connect it to Claude Desktop**

```bash
uv run python scripts/install_claude_desktop.py --install
```

This backs up your Claude Desktop config and adds an `apple-photos` server, leaving everything else alone. Quit Claude Desktop (Cmd+Q) and reopen it.

**4. Try it**

In a new chat: "Use apple-photos to show me what I photographed yesterday." The first request after Claude Desktop starts can take 1 to 3 minutes while the library loads; after that it's quick.

## Optional settings

Everything works with no config. To change something, copy `config.example.yaml` to `~/.config/apple-photos-mcp/config.yaml` and edit it. Useful ones:

- `my_devices: ["iPhone 16 Pro"]` marks photos taken on your own phone (`taken_by_me`). Find your model in Photos: open a photo, press Cmd+I.
- `source_album: "Family"` limits everything to one album.
- `include_shared: true` includes shared albums.

**Saved places:** copy `places.example.yaml` to `~/.config/apple-photos-mcp/places.yaml` and add spots like home or school. Photos taken there are described as "at home" instead of a street or neighborhood name. Coordinates in this file never leave your Mac.

## Troubleshooting

- **"The Photos library is still loading"**: wait a minute and ask again. Big libraries take longer.
- **Nothing found / permission errors**: Full Disk Access is missing, or was granted to a different Python. Rerun the command in step 2 and check that exact path is allowed. Python updates (for example through Homebrew) change the path.
- **A photo won't load**: it's probably only in iCloud ("Optimize Mac Storage"). The server downloads it; slow connections can hit the 120-second limit (`download_timeout_s`).
- **Logs**: Claude Desktop > Settings > Developer shows the server's log.

## Development

```bash
uv sync
uv run ruff check . && uv run pytest
```

Tests use a fake library (`tests/fixtures/fake_library.json`); no real photos are ever needed or committed.

## License

MIT. Built by Fraiday Labs. Photo database access by [OSXPhotos](https://github.com/RhetTbull/osxphotos).
