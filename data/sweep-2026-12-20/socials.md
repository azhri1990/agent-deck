
## Unblock probe (2026-12-20, measured from this device)
Verified working alternates for previously blocked channels:
- Reddit (direct 403) -> Arctic Shift: api.arctic-shift.photon-reddit.com/api/posts/search?subreddit=<sub>&limit=25 (200, real posts). PullPush was unreachable (000) at probe time.
- Bluesky (public.api.bsky.app 403) -> api.bsky.app/xrpc/app.bsky.feed.searchPosts?q=<q> (200, real posts).
- Mastodon (search blocked) -> mastodon.social/api/v2/search?q= returns accounts+hashtags unauth (statuses need auth); fosstodon.org public timeline 200; mastodon.social timeline needs auth (422).
- X/Twitter (search blocked) -> api.fxtwitter.com/<user> 200 (profile/tweet resolution); nitter.net dead, xcancel 451, jina login wall.
- Product Hunt -> producthunt.com/feed RSS 200; Wayback 302 (follow redirect).
- Still blocked: Instagram (ig web_profile_info 404, imginn Cloudflare 403) - handles/Wayback only.
- Transient: lemmy.world and pullpush returned 000; retry, not permanently blocked.
- Codeberg 429 is rate limiting: back off; codeberg.org/explore/repos HTML works.
