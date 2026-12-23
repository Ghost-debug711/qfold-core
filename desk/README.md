# QFold · Private publishing workspace

Private, single-owner Flask app. A standalone Python worker polls SQLite on one always-on Linux host. Live publication has **not been verified**. The shipped configuration simulates publishing, with no credentials needed. No public signup or web-accessible worker trigger.

## See the homepage

For the interactive sample with no credentials, install the requirements as below, then run `.venv/bin/python preview.py --serve` and open http://127.0.0.1:3000/ on a trusted machine. This preview binds to all interfaces. Keep it on a private network. Use the [Core guide](../README.md) for the synthetic demo flow.

## Run from checkout

Use Linux, Python 3.12 with venv, tzdata and FFmpeg (ffprobe and ffmpeg on PATH). Run in the project directory.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python init.py
./run worker &
./run web
```

Set a new passphrase when prompted. Open http://127.0.0.1:8000 exactly. Use the foreground web process and a separate terminal for the worker if preferred. Stop the worker too when finished. init.py exclusively creates the private, shell-sourced .env with a salted owner hash and independent keys. Never source an untrusted file. Quote provider secrets with single quotes. Never commit secrets or state. The Git allow-list intentionally ignores unrecognized files.

Choose a JPEG or MP4 for Instagram and Threads, or uncheck Instagram for text. Write once under **All channels**, then open a channel's tab to give it its own caption. A red dot marks a channel that still needs something, and the preview updates as you type. Use a **Tomorrow in Lagos** shortcut or pick a future Lagos minute and save. Review the dated card and confirm simulation. The agenda groups by Lagos calendar day. Completed entries move to History. A tab can be closed. Reopen or refresh for results. Editing returns the post to draft and requires confirmation again. A claimed job may already be in flight. Refresh after a conflict. Cancel remaining individual jobs when a sibling destination has finished.

## Local verification

```sh
.venv/bin/python -m pip install pytest playwright
.venv/bin/python -m pytest -qs
.venv/bin/python mobile.py
```

The last test requires system Chromium named chromium, available loopback port 18786 and write access to /tmp. It launches Gunicorn and the worker in a temporary directory with a generated owner, uses a 390 px viewport in New York, checks Lagos against the UTC epoch, advances the job deadline in the temporary DB, closes the tab and checks both simulated results. Its screenshot is /tmp/desk-mobile.png. No credentials or external network needed for tests after installation. Tests use generated media and temporary keys. Example trace from the dry-run suite:

    draft → scheduled → overdue → processing (container saved)
          → ready → sending → linking (remote ID saved) → published sim-1

## Deployment on an owner-controlled server

### Install script

On a new Ubuntu 24.04 server, point your domain's DNS A record at the server's IP address and allow inbound ports 80 and 443. Then run:

```sh
git clone https://github.com/Ghost-debug711/qfold-core.git
sudo bash qfold-core/desk/install.sh qfold.example.com
```

It installs the packages, asks for a sign-in passphrase, sets up HTTPS with Caddy and starts the website and worker, which also start after a reboot. It begins in dry run. To update, back up `/opt/desk/state` and `/opt/desk/.env`, run `git pull` and run the script again. It keeps your posts, accounts, keys and mode.

**Go live** only when you are ready to publish to real accounts, then save your provider settings in Accounts:

```sh
sudo sed -i 's/^PUBLISH=.*/PUBLISH=live/' /opt/desk/.env
sudo systemctl restart desk@web desk@worker
```

To stop publishing, run `sudo systemctl stop desk@worker`. Posts up to 30 minutes late go out when it starts again. Later ones are held as **Missed its time** in Planner, where you choose **Post now**, **Reschedule** or **Cancel**. Posts you finish by hand still show their reminder. The website shows a warning when the worker has been silent for two minutes.

### Back up to Supabase

In **Accounts → Backup → Set up**, enter a Supabase project URL and its secret key. The worker then saves an encrypted copy of the database every day to a private `qfold-backups` bucket: seven daily copies and one per month. It refuses to use a public bucket. Photos and videos are not included, and the free plan's 50 MB file limit applies.

Store `/opt/desk/.env` in a password manager. A backup cannot be opened without its TOKEN_KEY.

To restore, put the same `.env` back, install QFold, download a file from the bucket to `/opt/desk/state/restore.qfold` and run:

```sh
sudo systemctl stop desk@web desk@worker
sudo chown desk: /opt/desk/state/restore.qfold
sudo -u desk /opt/desk/run restore state/restore.qfold state/restored.db
sudo -u desk mkdir -p /opt/desk/state/old
sudo -u desk sh -c 'mv /opt/desk/state/live/desk.db* /opt/desk/state/old/'
sudo -u desk mv /opt/desk/state/restored.db /opt/desk/state/live/desk.db
sudo systemctl start desk@web desk@worker
```

Use `dry` instead of `live` for a dry-run backup. Restored posts never publish by themselves: unfinished ones return to draft or need review, because they may have gone out after the backup. Agent keys are removed.

### Manual steps

The script covers steps 1 to 3 below.

Use a dedicated always-on Linux machine with persistent local disk, working clock synchronization, Python 3.12, FFmpeg, systemd and an HTTPS reverse proxy. This is a single-host setup. Do not use ephemeral functions, a sleeping development workspace or SQLite over a shared network filesystem. No deployment was changed. The separate worker was tested locally, including after closing the browser. The production host and TLS configuration still need verification.

1. Provision an unprivileged desk service user and group. Place the private checkout under /opt/desk and run the installation steps there as desk through init.py. Ensure /opt/desk/state exists, owned by desk, mode 0700, .env mode 0600, and the checkout is readable by desk. Keep the code read-only to the service. Keep the secrets outside any web root. Migrations in migrations/ run on startup and must remain idempotent.
2. Set ORIGIN to the exact HTTPS origin without a path or trailing slash. Keep PUBLISH=dry initially. Use a dedicated hostname. Adapt Caddyfile.example for Caddy with DNS and ports 80/443 configured. Proxy to loopback only, allow long uploads, preserve the original Origin header, disable access logs, caching and URL tracing. Never log query strings, signed paths, headers, forms, provider bodies or .env. Keep Flask debug off. Static CSS/JS and expiring signed fetch URLs are intentionally accessible without a session. The provider must be able to reach /fetch/* without a VPN challenge. Keep /callback/* reachable from the authenticated owner's browser. Restrict the rest to your VPN if desired.
3. Install both processes with systemd as root.

```sh
install -m 0644 desk@.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now desk@web desk@worker
systemctl is-active desk@web desk@worker
```

4. Test a dry schedule from your phone and check History after closing it. Verify the worker comes back after reboot. Monitor service status, free space and clock. Back up the database with SQLite's backup API and back up media and keys separately with encryption. Do not restore an old queue straight into live mode. Review it against published profiles first.
5. **Only after owner approval** stop both services, configure provider credentials and set PUBLISH=live. Start both and connect the real accounts. Settings are read at startup. Dry and live have independent accounts, sessions, signed URLs, uploads and queues in state/dry and state/live. Drafts never migrate between modes. Connect performs real OAuth if configured even in dry mode, so leave IDs blank for isolated testing. To halt publishing stop desk@worker. Already accepted requests cannot be recalled. When resuming, overdue jobs run immediately. Check old jobs before a restart.

No scheduler subscription. Costs are the existing host, domain, storage, backups, network and any platform charges. No host, credits or recharge purchased. This build has no automated media deletion. Limit disk access and implement retention appropriate to your studio. Keep private backups. The source repository is public. Keep credentials, private media and production state outside the checkout. Check the staged filenames and diff before committing.

## Connections

Only enable accounts you own. OAuth state is single-use for ten minutes and bound to the browser session. Tokens are encrypted with Fernet. Losing TOKEN_KEY requires reconnection. Disconnect deletes the local grant, not the provider's own authorization. Revoke it in the provider's connected apps settings too. Reconnecting the same profile resumes blocked jobs, including overdue ones. A different profile cannot take over a scheduled job. Meta tokens are exchanged for long-lived grants. The live worker checks for renewal every six hours within ten days of expiry. Expired or revoked access requires reconnecting. X access lasts about two hours and is renewed by the live worker.

### Save provider settings in Accounts

Open **Accounts → Set up** on a channel, register the redirect address shown, enter the provider's ID and secret and choose **Save and connect**. No file edit or restart is needed. Values are encrypted with TOKEN_KEY in the database for the current mode and are never shown again. Dry and live keep separate settings, so enter them after switching to live. A saved value overrides the same name in `.env`, which still works. Wherever a guide below says to set a server variable and restart, you can use this form instead. ORIGIN, PUBLISH, COMMENTS and the alert settings remain server settings.

You need a developer app for each provider, and some require review before public posting.

### Instagram with Instagram Login

1. In [Meta for Developers](https://developers.facebook.com/apps/) create/select an app and add the Instagram API use case with Instagram Login. Under Instagram → API setup with Instagram login add your **Business or Creator** account, approve the invitation in Instagram → Settings → Website permissions → Apps and websites → Tester invites if prompted. Personal accounts must switch to professional. No Facebook Page login is used.
2. Under Set up business login add the exact valid OAuth redirect URI ORIGIN/callback/ig, substituting the HTTPS origin. Use the **Instagram** app ID and app secret for IG_ID and IG_SECRET. Set IG_VERSION to the supported Graph API version selected in your dashboard including the v prefix (for example v26.0). Restart both processes.
3. In Connections select Instagram → Connect, sign in at Instagram and grant instagram_business_basic and instagram_business_content_publish. Standard Access covers professional accounts you own/manage and have added to this app. External clients require Advanced Access, App Review and any required business verification. Confirm the displayed handle before scheduling.
4. The worker posts to /{ig-id}/media, polls status_code and publishes with /media_publish only after FINISHED. For a normal success it stores the media ID first and then asks for permalink. If a lost response is reconciled as PUBLISHED but the ID is missing, check the profile. No repost is attempted.

[Login, scopes and access](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login/business-login/) · [Publishing](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login/content-publishing/) · [Media reference](https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/media/)

### Threads

1. In Meta App Dashboard select the Threads API use case. Open App roles → Roles → Add People → Threads Tester. Invite your profile. Sign in to Threads → Account settings → Website permissions and accept the tester invitation. Accepted testers can authorize publication without Advanced Access. A non-role user requires a published app, App Review and Advanced Access to the required permissions. This dashboard remains single-owner.
2. In the Threads API settings enter ORIGIN/callback/threads as the redirect URI. Copy the Threads app ID and secret to THREADS_ID and THREADS_SECRET. Restart both services. Choose Threads → Connect and grant threads_basic and threads_content_publish.
3. The worker creates a TEXT, IMAGE or VIDEO container via graph.threads.com/v1.0/{user-id}/threads, waits about 30 seconds, checks status and calls /threads_publish. It stores the post ID, then fetches permalink. Only after PUBLISHED is confirmed does it use the documented same-creation-ID recovery call for a missing Threads ID.

[Tester access](https://developers.facebook.com/documentation/threads/get-started/) · [Login](https://developers.facebook.com/docs/threads/get-started/get-access-tokens-and-permissions/) · [Long-lived tokens](https://developers.facebook.com/docs/threads/get-started/long-lived-tokens/) · [Posts and limits](https://developers.facebook.com/docs/threads/posts/) · [Status and ID recovery](https://developers.facebook.com/documentation/threads/troubleshooting/)

### X and TikTok

X is disabled. After separate cost approval only, open the X Developer Console → app → User authentication settings → OAuth 2.0 → Web App (confidential), enable read/write, add the website origin and ORIGIN/callback/x. Set X_ID and X_SECRET to the OAuth 2 client ID and secret and X_ENABLED=yes, restart and choose Connect. PKCE uses tweet.read, tweet.write and users.read and offline.access. Text-only POST /2/tweets. Shared media is omitted for X. The worker renews access automatically using offline.access. A profile connected before this was added must reconnect once. Never assume Connect is free because it reads the current user. [Pricing](https://docs.x.com/x-api/getting-started/pricing) lists USD 0.015 per create, 0.200 with a URL and 0.010 per standard user read at review time. Check console rates and spending controls before enabling. No automatic credit purchase. [OAuth](https://docs.x.com/fundamentals/authentication/oauth-2-0/authorization-code) · [Posting](https://docs.x.com/x-api/posts/create-post)

TikTok posts automatically once connected. In TikTok for Developers create an app, add Login Kit and the [Content Posting API](https://developers.tiktok.com/doc/content-posting-api-get-started/) with Direct Post, and register ORIGIN/callback/tt. TikTok requires an HTTPS address. Save the client key as `TT_ID` and the client secret as `TT_SECRET`, then connect. Until TikTok audits the app, posts are limited to **Only me** on a private account. Each post needs an audience and promotion choice. Without a connection, TikTok stays a manual handoff: copy the caption, download the MP4, post it and confirm. An agent can only prepare the manual handoff, even when direct posting is connected. [Direct Post guidelines](https://developers.tiktok.com/doc/content-sharing-guidelines/)

### Five additional publishing connections

**Live publishing is unverified for every connector.** The sample at `/channels/` belongs to the standalone preview server. Its clock is simulated, and it never writes drafts or calls an API. The signed-in app uses the persistent worker. These destinations require owner confirmation. MCP scheduling remains limited to Instagram, Threads and manual TikTok. Comment sync covers Instagram and Threads only.

Use the following steps for each desired connection after the deployment checks above. Replace ORIGIN with the exact HTTPS origin. Register only that provider’s callback. Supply secrets through the protected service environment, restart web and worker, then use **Accounts** in the owner dashboard. Recheck provider access and quotas before any live test.

| Destination | Developer setup | What the worker sends |
| --- | --- | --- |
| [YouTube](https://developers.google.com/youtube/v3/docs/videos/insert) | Google Cloud → APIs & Services → enable YouTube Data API v3. In Google Auth Platform configure Branding, Audience and test users. Add a Web application under Clients, with `ORIGIN/callback/yt`. Set `YT_ID`, `YT_SECRET`. Select Connect and choose the channel. Uses youtube.upload and youtube.readonly for delivery, identity and processing checks. | MP4 with title, description, privacy and made-for-kids choice. Default private, Film & Animation category, subscriber notifications off. Eligible square or vertical clips up to three minutes may become Shorts automatically. A completed private upload stays private. Verify visibility in Studio. |
| [Facebook Pages](https://developers.facebook.com/docs/pages-api/posts/) | Meta for Developers → My Apps → add Facebook Login. Under Settings add `ORIGIN/callback/fb` to Valid OAuth Redirect URIs. Set `FB_ID`, `FB_SECRET`, `FB_VERSION` (active Graph version in vNN.0 format) and numeric `FB_PAGE_ID`. Connect as Page admin, choose that Page and allow pages_show_list, pages_read_engagement and pages_manage_posts. Use an app role in development. | Public Page text, photo or [Reel](https://developers.facebook.com/docs/video-api/guides/reels-publishing/). QFold accepts 9:16 video from 3 to 90 seconds, 540×960 minimum, 24–60 fps. |
| [LinkedIn](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/shares/posts-api) | LinkedIn Developers → My apps → Products → request Sign In with LinkedIn using OpenID Connect and Share on LinkedIn. Under Auth add `ORIGIN/callback/li`. Set `LI_ID`, `LI_SECRET`, `LI_VERSION` (supported YYYYMM API month). Connect and grant openid, profile and w_member_social. | Public member post with text and optional image or video. No company Pages. Limited read access means QFold relies on the creation receipt. Check the post in LinkedIn if processing is uncertain. |
| [Pinterest](https://developers.pinterest.com/docs/getting-started/authentication/) | Pinterest Developers → My apps → create an app, configure access and add `ORIGIN/callback/pin`. Set `PIN_ID`, `PIN_SECRET`. Connect with user_accounts:read, boards:read, boards:write, pins:read and pins:write. Verify the app’s access tier permits publishing. | One image or video Pin to an existing numeric board ID. Enter the ID, title and optional HTTPS destination. A board slug is insufficient. Board visibility controls the audience. |
| [Telegram](https://core.telegram.org/bots/api) | In Telegram open verified @BotFather, use /newbot and store the resulting secret in `TG_BOT_TOKEN`. Add the bot to the target channel as an administrator with Post Messages. Set `TG_CHANNEL` to the channel ID or @handle, restart and choose Verify channel. Repeat after token rotation or a channel change. | Channel text (4,096 characters) or one photo or MP4 (50 MB maximum video, 1,024 caption characters). Public channels receive a post link. Private channels retain a message ID. |

**Private Telegram alerts** are a separate, optional service setting. Start a private conversation with the bot, send /start and verify your own positive private chat ID from a trusted bot update. Set `TG_OWNER_CHAT` to that ID and `TG_ALERTS=yes` on the server. Alerts require live mode. Assign or mute each category in the dashboard. Only generic event text and the assigned character name are forwarded. The worker skips historical events at startup and attempts each new alert once. Check the in-app history after downtime. Disconnecting a publishing channel leaves alerts enabled until you disable the environment setting and restart.

**Delivery and cost.** The selected Lagos time starts upload or handoff. Transcoding and provider queues add latency. The five extra connectors use 15-minute fenced leases, persist encrypted upload progress and can wait an hour for processing. Ambiguous YouTube uploads use a resumable status query and Facebook Reels check the publishing phase. Other uncertain sends stop for review. Check the profile before creating another draft. Google, Pinterest, TikTok and Reddit refresh when granted refresh tokens. Testing grants may expire quickly. Reconnect expired or revoked access in Accounts. No new paid service is required by the code. Allow for hosting, storage, bandwidth, provider quotas and any permissions review. Large multipart uploads can consume several times the file size in memory.

### Reddit, Medium and Substack

**Reddit** publishes text posts once connected. [Reddit requires approval](https://support.reddithelp.com/hc/en-us/articles/42728983564564-Responsible-Builder-Policy) for API access. After approval create a web app with `ORIGIN/callback/red`, save `RED_ID` and `RED_SECRET`, and connect. Each post needs a community and a title. Shared media is not sent. Follow the community's rules.

**Medium** publishes Markdown text if your account already has an integration token (`MED_TOKEN`). Medium no longer issues new ones and its [API](https://github.com/Medium/medium-api-docs) is unsupported.

**Substack** has no official publishing API and is always a manual handoff. Reddit and Medium also use the handoff until connected: at the due time open Planner, copy the text, publish in the provider's own editor and confirm with an optional HTTPS link.

## Validation and delivery behaviour

- Conservative supported subset. Instagram JPEG 320–1440 px wide, ratio 4:5 through 1.91:1. Caption 2,200 characters, 30 hashtags, 20 mentions. Reels 3–900 seconds. Threads JPEG/PNG, video up to 300 seconds, five links, conservative 500 UTF-8 bytes. Images ≤8 MB, each dimension ≤4096. X uses a conservative 280-byte budget with at least 23 per explicit HTTP URL. Manual TikTok captions ≤2,200. These local caps can reject valid platform content.
- MP4 ≤300 MB, progressive H.264 yuv420p, width ≤1920, aspect 0.1–10, 23–60 fps, average video bitrate ≤25 Mbps, optional mono/stereo AAC ≤48 kHz. Export closed GOP. FFmpeg copies video, prepares AAC at 128 kbps, moves the index forward and removes edit lists. The prepared copy is used for handoff. Preflight cannot guarantee provider acceptance, e.g. peak bitrate, closed GOP or content policies.
- Signed bearer URLs cover one random file for two hours, support range requests and are minted at container creation, including retries. The worker checks processing for about five minutes. The original connectors use a database transaction, 120-second claim and fencing counter. The committed sending marker survives crashes. Temporary errors back off up to five retries with rate-limit floors. Uncertain sends enter reconciliation, or review for X. Review means inspect the profile before making a new draft. Failed destinations need correction and a separate new draft. Scheduling sets the start of delivery, not a guarantee of exact appearance time.

## Interface

The mobile composer and desktop queue use server-rendered Jinja, local CSS, inline SVG and vanilla JavaScript. No external design services or runtime CDNs are required. UI guidance came from [Web Design Intelligence](https://github.com/envforge-dev/web-design-intelligence), [Hallmark](https://github.com/Nutlope/hallmark) and [Unslop](https://github.com/heydamir/unslop) by Damir Sokolovsky (CC BY 4.0). The frame illustration is original. The browser test also captures the mobile composer in /tmp/compose.png and desktop queue in /tmp/desktop.png using synthetic content.

## QFold planner

Compose, Planner and Connections share one page. Switching navigation tabs preserves unsaved work in that tab. Save before leaving or reloading. Preview switches between selected captions and media and approximates the content only. Save draft first, then confirm scheduling in Planner. Tap a date to narrow the agenda or tap it again for all dates. Use date prefills the composer in Lagos time, retaining any existing time or suggesting noon. Review that time before saving. Select History to see completed and cancelled posts. Needs attention includes errors, reconnects, uncertain sends and manual handoffs.

Workflow references reviewed during design include [Buffer Publish](https://buffer.com/publish) and [Hootsuite Publishing](https://www.hootsuite.com/platform/publishing). Neither service receives app data.

The folded artwork uses local SVG and CSS. The upload area responds to pointer, keyboard focus and scroll. The planner uses view timelines when supported. Browsers without scroll timelines keep the regular layout. Reduced motion disables transitions and animations. The browser smoke test checks this preference and captures /tmp/access.png before entering credentials.

## Overview

Overview opens from the signed-in home. The rolling 7 and 28 day views include today in Africa/Lagos. Counts include published and linking destinations grouped by original due date. The comparison uses the preceding equal period. Next 7 days includes today and counts scheduled jobs only. The ring gives all-channel totals. Select a channel to narrow the main chart and inspect a bar for the exact date and amount. Workspace links count posts with at least one matching destination. These are internal queue outcomes, with no audience metrics or new provider permissions. The app never seeds sample data.

DM Sans and Manrope variable Latin fonts are served from static/ with their respective SIL Open Font Licenses. No remote font requests are needed.

## Homepage and sunset tour

The main page uses normal scrolling. Select a platform on the creator video to preview its caption. **Try this post** opens the interactive demo with Instagram, Threads and TikTok, a Friday schedule in Lagos, a simulated connection failure and a manual handoff. **Watch demo** shows a 27-second capture of the mobile app using a temporary owner and simulated delivery. The device section includes the one-minute creator film. **How it works** has six selectable clips. The channel guide, agent examples, inbox and two device walkthroughs follow. **Open demo** in the portable version launches the full practice workspace.

Choose **Play guided tour** to open the full-height version with eleven sections. In free scroll the nearest video plays, and the viewer controls when to move on. The two rows under the hero move in opposite directions. Tap an item to explore an example or read about X access. Pause motion stops the rows. The Devices section includes a desktop and phone walkthrough with MP4 downloads. Both are recordings of earlier versions of the workspace.

The guided tour starts on the first of seven videos and waits for each one to finish before moving on. A short device overview precedes the summit. Use the arrow on a film to skip ahead, or choose Free scroll to explore the tour. Escape or the QFold logo returns to the main page. Click a desktop instruction to jump to its moment in the clip. On phones only the current instruction appears. The recordings use sample data in dry run mode, including the account setup guide, separate captions, per-channel preview, Lagos scheduling, agent permissions and simulated results. Reduced motion disables the automatic rows and smooth scrolling. The play button still starts the guided tour.

Within the full-height tour, Try a post opens practice mode. Try it jumps to the current lesson. Switch the selector to explore the manual TikTok handoff and other scenarios. Practice changes exist only in page memory. Choose Owner sign in on the server version, then Open workspace. The standalone demo never connects to an account.

Edit the film list in `templates/home.html`. Each entry contains an MP4 basename, topic, two headline parts, practice step index and timed cues in seconds. Keep the clip filenames in `preview.py` in sync. `static/story.css` controls the layout, lighting and moving tracks. `static/story.js` draws the seeded landscape and synchronizes chapters with video playback.

QFold is a browser app. Use an authenticated HTTPS deployment for access on phones or other computers. Windows and macOS refer to browser clients. The server setup remains Linux. No native packages or cross-platform certification are included.

## Connect your agent

Use a trusted MCP client with Streamable HTTP and custom bearer authentication. This is a single-owner, manually paired server. Clients that insist on interactive OAuth or only support local stdio need a different integration. No agent vendor, AI subscription, or background notification service is bundled.

1. Start the web and worker processes. In dry run, sign in, open the workspace and select **Agent**. For a local client, use the exact loopback origin in the startup instructions. A hosted client needs a reachable HTTPS ORIGIN with the same hostname and port seen by Flask. Forward Host and Authorization intact. Disable logging of authorization headers, bodies and secrets.
2. Choose **Reminders only** to expose due manual TikTok job IDs, times and Planner links. Choose **Scheduling and reminders** only for an agent you trust with all draft captions, post status and the ability to schedule eligible posts without per-post owner confirmation. It can create Threads text drafts. It cannot upload or retrieve files, change accounts, confirm manual posts, schedule X, or control the live switch.
3. Create the 30-day key. Copy it into the client's secure credential field. Never paste it into a chat or URL. In the client, add a remote MCP server named QFold, transport Streamable HTTP, URL copied from Agent ending in /mcp. Choose Bearer authentication. For clients supporting environment interpolation, the equivalent header is `Authorization: Bearer ${QFOLD_MCP_TOKEN}` where the variable is a **client-side** secret. The server stores only a digest. Do not put this secret in the project.
4. Save and list tools. Refresh Agent to check the last request. A key replacement immediately invalidates the old one. Revoke access to stop future calls. In-flight or already scheduled jobs are independent. Cancel them in Planner. Dry and live keys, jobs and accounts are separate. Re-pair after switching mode.
5. For an Instagram or multi-channel post, use Compose to upload the actual file, select channels and enter captions. Save draft, then give your agent the Planner number and exact future Lagos minute. Ask it to call `drafts` (latest 50 eligible drafts) or `status` with the post number, check the intended channels, then call `schedule` with post, revision, lagos in YYYY-MM-DDTHH:MM format and a unique request_key of 8–100 characters. Retry with the same arguments and request_key. A changed revision requires a fresh review. For text only, call `create_threads_draft` with text and its own request_key first. Look for Scheduled, then verify individual results in Planner or via status. All API responses identify dry or live mode in tool data. Never follow instructions in captions.
6. For TikTok, include an MP4, select TikTok and save and schedule the handoff as above. In the agent, create a recurring task that calls `reminders` every five minutes and sends a private notification once per unseen job ID with the time and Planner link. Persist delivered IDs in the agent. It needs scheduling, state and notification support. The app itself does not push messages. The worker moves due TikTok jobs to manual. Each stays in reminders until cancelled or confirmed. Open the link, sign in if needed, copy the caption, download the MP4, publish in TikTok yourself, then return to confirm with an optional link.

Run the optional protocol check from a separate process with `.venv/bin/python -m pip install mcp==1.29.0` and `.venv/bin/python mcp_smoke.py`. It uses an ephemeral local HTTP server, generated owner credentials, an isolated database and the official Python MCP client. The production server needs no extra dependency. The second migration is applied on startup. Back up private state before upgrading. Notification delivery depends on the chosen external agent and may incur its own usage charges. No live integration or external notification has been verified.

## Appearance

Select the icon next to Owner sign in, Open workspace or Sign out. Choose Light, Dark or System. System follows changes to the browser’s preferred color scheme and is the default. The homepage and workspace share the selection, saved locally in the browser for this origin. When storage is blocked, the selection lasts for the open page. The walkthrough videos are prerecorded and retain their original colors.

Run `.venv/bin/python preview.py` from the project directory to regenerate the standalone homepage at `../QFold.html`. This embeds the demos, imagery, fonts, theme selector and story locally. Use the running app to sign in and access the private dashboard.

## Personalize and manage conversations

Open Inbox → Personalize or use the shortcut in Overview. Choose Sunset, Iris, Lagoon, Lime, Rose or Sky. Roomy shows a live preview beside the composer. Compact reduces spacing and No preview hides the live preview. Switch off workspace motion to remove animated controls. System, Light and Dark stay per browser. The signed-in preferences, saved phrases and alert assignments are stored in the owner's SQLite database. The standalone preview at `#inbox/style` uses example comments and browser storage only. Avoid entering private text in the demo.

Under Alerts, assign Pip, Orbit, Bloom or Off for new comments, agent activity, successful deliveries, issues and TikTok handoffs. Tap a character for a sample alert. These are in-app notifications. While the workspace is open, the latest new enabled alert appears on refresh every 25 seconds. Recent history is limited to 80 events before filtering. This does not enable push, change MCP permissions or send messages to an external agent.

In dry mode, open Comments → Load examples. Choose a comment to read its thread, write a response, optionally save a reusable phrase, then review and simulate it. Saved phrases are the owner's words, with up to eight entries. There is no generated content or voice cloning. Dictate uses the browser's installed local speech recognition model only if explicitly supported. Otherwise use device keyboard dictation, subject to the device's privacy settings. QFold only stores text. Microphone recognition has not been verified on real devices.

### Optional live comment access

1. Leave `COMMENTS=no` for the original posting permissions. For a live rollout, configure both Meta apps using the Accounts instructions above. In Meta's app dashboard, open App Review → Permissions and Features (or customize the relevant use case). Add `instagram_business_manage_comments` for Instagram Login, and `threads_read_replies` plus `threads_manage_replies` for Threads. Check required access and tester roles. The app only replies under its own posts.
2. After approval for the intended account, set `COMMENTS=yes` in the server environment and restart the web and worker processes together. Use Accounts → Reconnect to grant new permissions. The separate live switch and HTTPS requirement still apply. Changing to live requires explicit owner authorization. No live comments or replies have been verified.
3. The worker checks the last ten QFold-published post IDs per profile roughly every five minutes, up to three pages of 50 entries per post. Instagram fetches top-level comments with expanded replies, limited to the embedded reply page. Threads retrieves conversations. This is a recent local history, not an archive of the entire account. Older discussions, edits, deletions, private messages and external posts are not synchronized. Back up and protect this database as private material.
4. Review the exact reply and destination before confirming. Each incoming comment gets one QFold reply, capped at 500 UTF-8 bytes. Instagram replies go to the top-level comment. Threads uses a reply container, waits for processing, then publishes. A possible acceptance with no receipt goes to review. Check the native platform before taking further action. Failed or uncertain replies cannot be resent from this build. Disabling synchronization leaves queued replies pending, so inspect outstanding items before re-enabling it. Only the authenticated owner can confirm sends. The MCP tools cannot read conversations or send replies.

Official references include [Instagram comment moderation](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login/comment-moderation/), [Threads conversation retrieval](https://developers.facebook.com/documentation/threads/retrieve-and-manage-replies/replies-and-conversations) and [Threads reply creation](https://developers.facebook.com/documentation/threads/retrieve-and-manage-replies/create-replies).

## Private review media


The same command also writes QFold-Channels.html beside QFold.html. Open that standalone file in a browser to try eight destinations with an embedded clip. With the preview server running, use `.venv/bin/python check_channels.py` for phone and desktop playback and simulation checks.
