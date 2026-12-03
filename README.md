# Apple Photos MCP

Let Claude look through your Apple Photos library. This is a small, **read-only** connector (an [MCP](https://modelcontextprotocol.io) server) that runs on your Mac and lets Claude Desktop search your photos, see who's in them and look at the pictures themselves.

Ask Claude things like:

- "What did we do last Saturday? Show me the best photo."
- "Find photos of Sam from Thanksgiving week."
- "Which photos from our lake trip are favorites?"
- "Write captions for the photos in my Lake Trip album."

## What you need

- A Mac with the Photos app and your library on it (iCloud Photos is fine).
- [Claude Desktop](https://claude.ai/download), or another app that supports local MCP servers.
- About 10 minutes.

## Install (4 steps)

### 1. Get the code

Open Terminal. Install [uv](https://docs.astral.sh/uv/) if you don't have it:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Then download and set up the connector:

```bash
git clone https://github.com/Fraiday-Labs/apple-photos-mcp.git ~/Projects/apple-photos-mcp
```

```bash
cd ~/Projects/apple-photos-mcp && uv sync --extra mac
```

### 2. Let it read your Photos library

macOS needs your permission. Print the program that needs access:

```bash
.venv/bin/python -c "import os, sys; print(os.path.realpath(sys.executable))"
```

Open **System Settings > Privacy & Security > Full Disk Access**, click **+**, press **Cmd+Shift+G**, paste the path it printed and add it.

### 3. Add it to Claude Desktop

```bash
uv run python scripts/install_claude_desktop.py --install
```

This backs up your Claude Desktop settings and adds the connector without touching anything else. Then quit Claude Desktop completely (**Cmd+Q**) and open it again.

### 4. Try it

Start a new chat and ask: **"Use apple-photos to show me what I photographed yesterday."** Approve the tools when Claude asks.

The first question can take 1 to 3 minutes while your library loads. After that it's quick.

## What Claude can do with it

| Tool | What it does |
|---|---|
| `get_library_info` | Counts of photos, videos and albums |
| `list_albums` | Every album name |
| `search_photos` | Photos between two dates (up to 31 days), optionally by album or person |
| `get_photo_metadata` | When it was taken, place name, people, albums, favorite, whether you took it |
| `get_photo_image` | The photo itself, resized, with location and camera data removed |

There is no tool that changes, moves or deletes anything. Your library is never modified.

## Privacy

These filters run on your Mac before Claude sees anything:

- Screenshots, screen recordings, videos, hidden photos and deleted photos are never shown.
- Photos Apple labels as documents, receipts or handwriting are skipped, unless people are in them.
- Shared albums and "Shared with You" photos are off unless you turn them on.
- GPS coordinates, street addresses and file paths never leave your Mac. Places show up as names like "Zion National Park", or your own nicknames like "at home".
- People's names come only from your own tags in Photos > People.

Any photo Claude looks at is sent to Claude, the same as attaching it to a chat yourself.

## Optional settings

It works with no settings. To change something, copy the example file and edit it:

```bash
mkdir -p ~/.config/apple-photos-mcp && cp config.example.yaml ~/.config/apple-photos-mcp/config.yaml
```

The handy ones:

- `my_devices: ["iPhone 16 Pro"]` marks which photos you took yourself. (In Photos, open a photo and press Cmd+I to see the phone model.)
- `source_album: "Family"` limits Claude to one album.
- `include_shared: true` includes shared albums.

**Saved places:** to have photos at home show up as "at home", copy the places example and add your spots. These coordinates stay on your Mac.

```bash
cp places.example.yaml ~/.config/apple-photos-mcp/places.yaml
```

Restart Claude Desktop after changing settings.

## Troubleshooting

- **"The Photos library is still loading":** wait a minute and ask again. Big libraries take longer.
- **Nothing found, or permission errors:** Full Disk Access is missing or was given to a different Python. Redo step 2. Updating Python can change the path.
- **A photo won't load:** it's probably only in iCloud. The connector downloads it, but a slow connection can take longer than the 120-second limit (`download_timeout_s` in settings).
- **Still stuck:** Claude Desktop > Settings > Developer shows the connector's log.

## For developers

```bash
uv sync && uv run ruff check . && uv run pytest
```

Tests use a fake photo library (`tests/fixtures/fake_library.json`), so they run anywhere with no real photos.

## License

MIT. Built by [Fraiday Labs](https://github.com/Fraiday-Labs). Reads the Photos database with [OSXPhotos](https://github.com/RhetTbull/osxphotos).
