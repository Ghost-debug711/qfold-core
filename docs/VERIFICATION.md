# Candidate verification

Tested with Python 3.12.16, pytest 9.2.0 and FFmpeg 7.1.6 on Linux. The packaged dry-run tests passed: **38 passed in 9.10 seconds**. No provider keys or Cloud account were used. Python IPv4/IPv6 socket connects were denied during the tests.

Both portable HTML files were regenerated successfully. The first test run with replacements exposed that the tour clip was too small for the existing multi-destination fixture. The generator now makes that vertical clip at 720 × 1280 and over 75 KB. The final full suite passed without changing the test or weakening its validation.

## Browser and background worker

Retested the same runtime and media from a fresh, checksum-verified extract using Google Chrome for Testing Headless Shell 151.0.7922.34 on Linux.

- The browser suite passed all three cases (desktop, mobile-width, and offline portable demo) in 14.38 seconds.
- The separate Gunicorn and worker smoke test exited successfully. At 390 px, with the browser in New York time, it verified Lagos scheduling. The test made the jobs due, closed the browser tab, and checked that the worker left two simulated deliveries in temporary SQLite.
- The optional Gunicorn control server logged a permission warning. It did not prevent the website or background worker test from completing.

This is a dry-run release, not proof of live provider publishing, a real phone test, or external project adoption. Runtime source and fixture files are byte-identical to the private candidate that was tested.
