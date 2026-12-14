# QFold Core

A self-hosted, single-owner workspace for preparing and scheduling social posts with separate outcomes by destination. Original Core software and synthetic demo fixtures are available under the [MIT license](LICENSE). Read the [license scope and third-party notices](NOTICE.md).

## Run the portable demo

Use Python 3.12 on Linux. From this directory:

```sh
cd desk
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python preview.py
```

Open the generated `QFold.html` from the package root. Choose **Try this post**, edit each channel's caption, save a time, and confirm the simulated schedule. The clips and stills here are original synthetic demonstration cards, not recordings of a live delivery or the original campaign. The portable page does not run the background worker.

For the authenticated app and worker, also install FFmpeg/FFprobe and follow [the local setup guide](desk/README.md). Use a new owner passphrase and temporary data. Leave provider credentials blank when evaluating the dry run. There is no QFold Cloud login, deployment, or billing.

## Reproduce the dry-run tests

From `desk`, install pytest into the same virtual environment, then run:

```sh
.venv/bin/python -m pip install pytest
.venv/bin/python -m pytest -q test_desk.py
```

The test suite uses temporary data and mocks provider responses. Live delivery is unverified. Physical-browser and separate-process checks are a distinct gate.

See [package and license scope](docs/RELEASE-SCOPE.md).

## Project maintenance

See [contributing](CONTRIBUTING.md), [roadmap](ROADMAP.md), [security](SECURITY.md), [changelog](CHANGELOG.md), and [verification](docs/VERIFICATION.md). Releases document their tested scope. Do not treat simulated results as actual platform deliveries.
