# pnp_map initiative display for Thermalright TRCC

This foreground script listens for `Initiative` WebSocket updates from
`pnp_map` and sends the current initiative image to one Thermalright LCD using
TRCC's existing `display send-image` command.

At launch it sends a `#f5f5be` screen with the text `medival token game`. It
downloads the image only after an `Initiative` update. Other WebSocket message
types are ignored. If the WebSocket disconnects, it reconnects automatically.

## Requirements

- `pnp_map` is already running on `127.0.0.1:8001`.
- Thermalright TRCC Linux is installed and the LCD is connected.
- Python 3.10 or newer.

Install the bridge's Python dependencies:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

Find the LCD key and start the bridge:

```bash
trcc detect
python initiative_display.py
```

The bridge automatically selects the only connected LCD. If TRCC finds more
than one, pass the desired key explicitly, for example
`python initiative_display.py 0402:3922`. Press Ctrl+C to stop the bridge.
The endpoints default to `ws://127.0.0.1:8001/api/ws` and
`http://127.0.0.1:8001/api/initiative/image`; `--ws-url` and `--image-url` can
override them. `--background` changes the startup color, and `--trcc` selects
the TRCC executable when it is not named `trcc` on `PATH`.

The bridge starts no pnp_map server, HTTP server, or extra background service.
TRCC's normal command path manages the LCD and may start its shared TRCC App
when needed.
