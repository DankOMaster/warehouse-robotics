# Images

Every image in this repository comes from the software simulator running the current code. None of them shows hardware, and the numbers on screen are simulation output, not measurements.

| File | What it shows | Provenance |
|---|---|---|
| `fleet-view-3d.gif` | The 3D fleet view (`/twin`) while six generated orders run: robots picking, transporting and delivering. 8 s, 960 px wide, 10 frames per second, 10x simulator speed. | Facility `facilities/warehouse_ai2.yaml` (32 nodes), 6 simulated robots, no authentication (development mode). Captured 2026-12-22 at commit `2af398f`. |
| `fleet-view-3d.png` | The same page at 1440x900 with four orders completed (83.2% route efficiency, traction and standby energy shown separately). | Same setup, 5x simulator speed. Captured 2026-12-22 at commit `2af398f`. |
| `control-room-2d.png` | The 2D control room (`/`) with three active routes and the order queue. | Same setup, 4x simulator speed. Captured 2026-12-22 at commit `2af398f`. |

The "SIMULATION" badge on the control room and the "Seed Demo" button are what the pages show when the server runs with `--sim`.

## Capturing again

Use a clean checkout of `main` and the Python and Node versions from CI and `frontend/package-lock.json`.

1. Start the server: `python tools/serve_fleet_api.py --sim --facility facilities/warehouse_ai2.yaml --robots 6 --port 8099`.
2. Reset and set the speed: `POST /api/v1/v2/sim/reset {"robot_count": 6}`, then `POST /api/v1/sim/control {"action": "set_speed", "speed": 5}`. The 3D page offers 1x, 2x, 5x and 10x; the control room offers 0.5x, 1x, 2x and 4x, and shows a blank box for any other value.
3. Queue orders with `POST /api/v1/v2/tasks/generate {"count": 8}` and wait until several have completed, so the figures on screen are real.
4. Capture `/twin` and `/` at 1440x900 with Playwright's `page.screenshot`. For the animation, record `/twin` with `recordVideo` and cut it with `ffmpeg`: `-vf "fps=10,scale=960:-1:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=96:stats_mode=diff[p];[s1][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle"`.
5. Reduce the PNGs to 256 colors (the difference is under 0.2% of pixels) and update the table above with the commit and date.

## Rules for new images

- Say what produced it: simulator or hardware, facility, commit and date.
- No "LIVE" indicator on simulator output, and no overlapping or clipped labels in the frame.
- Keep each file under about 2 MB.
