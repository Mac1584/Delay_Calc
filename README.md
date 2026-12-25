# Video Delay Calculator v1.0

Inwood Tech Web Tools · **Beta**

Responsive static site for comparing two one-way video contribution paths. No front-end build or dependency installation is required.

## What's new in 1.0

- Shared endpoint and frame rate panel; unlink endpoints for independent paths.
- Side-by-side path settings, live total delay, common-scale stage bars, comparative difference, and a stage data table.
- Frame equivalents at 23.976, 24, 25, 29.97, 30, 50, 59.94, and 60 fps (exact rational values for fractional NTSC rates). CSV records the selected rate and full-precision calculations.
- GEO-versus-fiber example, with original defaults preserved by Reset all.
- Original model, presets, equations, source references, geocoder, override controls, and CSV columns retained. The model's defaults version remains 1.0.0; its physics are unchanged.

## Deploy

GitHub Pages deploys from `main` at repository root. Keep `shared/` and all relative assets intact. Serve over HTTP locally (JavaScript modules require it). Address lookup uses the existing public Worker in `config.js`; the Worker must allow the site's origin. It does not allow localhost by default. Coordinates and manually entered distances remain fully usable without a network connection. Never put an API key in this repository. All delays are planning estimates; validate against real equipment and networks.

## Reusable regression battery

15 deterministic browser tests cover baseline and satellite, internet, fiber, and microwave estimates; codec delays; geographic units and coordinates; independent and linked endpoints; custom values; frame rates and CSV; copy/reset; invalid input; simulated address lookup; and responsive accessibility checks.

From the repository root with Python 3.10 or newer:

```sh
pip install playwright
python -m playwright install chromium
python tests/regression.py
```

The script starts its own temporary local web server, reports each case, and exits nonzero if any test fails. To run against production: `python tests/regression.py --url https://mac1584.github.io/Delay_Calc/`. Set `CHROMIUM_EXECUTABLE` to use preinstalled Chromium. The address test uses deterministic mocked responses rather than sending test addresses to the real geocoding service; independently smoke-test the live Worker when needed.
