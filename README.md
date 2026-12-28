# pnp_map initiative display for Thermalright TRCC

This foreground script listens for `Initiative` WebSocket updates from
`pnp_map` and sends the current initiative image to one Thermalright LCD using
the `trcc-min` library (the `thermalright-trcc-linux` submodule, a stripped fork
of TRCC that only sends images).

At launch it sends a `#f5f5be` screen with the text `medival token game`. It
downloads the image only after an `Initiative` update. Other WebSocket message
types are ignored. If the WebSocket disconnects, it reconnects automatically.

## Requirements

- `pnp_map` is already running on `127.0.0.1:8001`.
- A supported Thermalright LCD is connected, and the udev rule from the
  submodule (`thermalright-trcc-linux/packaging/udev/70-trcc-lcd.rules`) is
  installed. SCSI panels also need the `sg` module
  (`thermalright-trcc-linux/packaging/modprobe/trcc-sg.conf`).
- Python 3.10 or newer.

Clone with the submodule and install the dependencies (this also installs
`trcc-min` from the submodule):

```bash
git clone --recurse-submodules git@github.com:Hygdrasil/initiative_bar.git
cd initiative_bar
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

Start the bridge:

```bash
python initiative_display.py
```

The bridge automatically selects the only connected LCD. If it finds more than
one, pass the desired key explicitly, for example
`python initiative_display.py 0402:3922` (`python -c "import trcc; print(trcc.list_devices())"`
lists them). Press Ctrl+C to stop the bridge.
The endpoints default to `ws://127.0.0.1:8001/api/ws` and
`http://127.0.0.1:8001/api/initiative/image`; `--ws-url` and `--image-url` can
override them. `--background` changes the startup color and `--rotation`
(0, 90, 180 or 270) turns the picture clockwise for a sideways-mounted LCD.

The bridge starts no pnp_map server, HTTP server, or extra background service.
It holds the LCD open itself and re-sends the current picture in a background
thread, because the panels drop an image once frames stop arriving. Only one
program can hold the LCD at a time, so close TRCC (GUI or daemon) first.

## License

Copyright (C) 2026 Kai Winzker

This program is free software: you can redistribute it and/or modify it under
the terms of the GNU General Public License as published by the Free Software
Foundation, either version 3 of the License, or (at your option) any later
version. It comes without any warranty. See `LICENSE`.

It uses `trcc-min` (the `thermalright-trcc-linux` submodule), which is also
GPL-3.0-or-later.
