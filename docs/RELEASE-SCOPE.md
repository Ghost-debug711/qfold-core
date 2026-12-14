# Release scope

Source origin: public QFold runtime tree at c9306871a4a9968cc1ab82aecb7c4710d4810854. The candidate keeps Python application code, tests, local launchers, migrations, templates and style/script files. It does not include Git history, production data or credentials, campaign films, music, client media, screenshots, walkthroughs, or the original campaign-build tooling.

- **Core license:** MIT, copyright 2026 Onun Kebe, for the original software, documentation, and synthetic fixtures included in this package. See [LICENSE](../LICENSE) and [NOTICE](../NOTICE.md).
- **Fonts:** bundled DM Sans and Manrope files retain their respective OFL notices in `desk/static/`; they are outside the proposed MIT scope.
- **Dependencies:** only package pins are distributed, not installed wheel files. They retain their upstream licenses.
- **Media:** all included MP4/JPG/WebP demo files were generated from scratch with `tools/generate_demo_media.py` (Pillow and FFmpeg, no external media). Names are kept for existing preview/test compatibility; the files replace, not relicense, the existing campaign media.
- **No Cloud gate:** no signup, paid tier, or hosted service is needed for the local demo and dry-run tests. Optional real provider use, production deployment, and hosted Cloud are outside this candidate.

The campaign archive remains separate. Do not apply a blanket license to that archive. See [Verification](VERIFICATION.md) for tested release scope.
