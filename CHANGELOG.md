# Changelog

## Unreleased

- TikTok, Reddit and Medium publish automatically once connected, and remain manual handoffs until then. Substack stays manual because it has no publishing API.
- Provider settings can be saved, encrypted, from Accounts without editing `.env` or restarting.
- X access renews automatically, so posts scheduled more than two hours ahead no longer need a reconnect.
- `desk/install.sh` installs or updates QFold on an Ubuntu 24.04 server with HTTPS and both services.
- Daily encrypted database backups to a private Supabase bucket, with a restore command that never republishes by itself.
- Failed deliveries have **Edit and try again**, which copies them to a new draft.
- Tidier interface: even channel buttons, clearer Planner spacing, fewer text and corner sizes, larger small text and fewer arrows.
- Compose and Planner each use the whole page. Write one shared caption, adjust it per channel in tabs, and see a live preview while typing.
- Simpler upload area with a light animation. On phones, Compose lists only the chosen channels and spaces out each step.
- Posts more than 30 minutes late are held for the owner instead of going out all at once.
- The website warns when the worker has stopped.
- Agents still cannot publish to TikTok directly.

New connectors were tested with mocked provider responses only. Live delivery is unverified.

## 0.1.0 · 2026-12-14

First public QFold Core release: self-hosted single-owner dashboard, background queue, local dry run, and manual handoff. Includes original synthetic fixtures and excludes the campaign archive. See [verification](docs/VERIFICATION.md) for actual results and what remains untested.
