#!/usr/bin/env python3
"""Fetch public comments from the sources this corpus was built from.

Writes one JSONL file per platform under --out (default: raw/). Nothing here
labels anything and nothing here redacts: run loader.py afterwards, which applies
the same normalise-redact-hash pipeline the labels file was keyed with, and joins.

Usage
  python3 collect.py reddit   --pages 6 --subs Egypt,askegypt
  python3 collect.py reddit   --pages 6 --before 2026-12-13T00:00:00
  python3 collect.py youtube  --pages 4 --max-videos 20
  python3 collect.py telegram --pages 3
  python3 collect.py all      --pages 3

Be a good citizen: the delays below exist because the archive and the platforms
throttle, and hammering them gets an IP blocked rather than a bigger corpus.
"""
import argparse, html as htmlmod, json, os, re, sys, time
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sources
from tathabbut.youtube import YT, comments_of, next_token, newest_token, http, UA

NOW = lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")


def out_path(outdir, platform):
    os.makedirs(outdir, exist_ok=True)
    return os.path.join(outdir, "%s.jsonl" % platform)


def load_ids(path):
    ids = set()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    ids.add(json.loads(line)["item_id"])
                except Exception:
                    pass
    return ids


def append(path, rows, seen):
    n = 0
    with open(path, "a", encoding="utf-8") as f:
        for r in rows:
            if r["item_id"] in seen:
                continue
            seen.add(r["item_id"])
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            n += 1
    return n


# ---------------------------------------------------------------- reddit
def arctic(path):
    return json.loads(http("https://arctic-shift.photon-reddit.com/api/" + path,
                           headers={"User-Agent": "corpus-research/0.2"}))


def collect_reddit(outdir, pages=6, subs=None, before=None):
    """Page a public Reddit archive, newest first, per subreddit."""
    subs = subs or sources.REDDIT_SUBREDDITS
    path = out_path(outdir, "reddit")
    seen = load_ids(path)
    total = 0
    for sub in subs:
        cur = before
        got = 0
        for _ in range(pages):
            q = "comments/search?subreddit=%s&limit=100&sort=desc" % sub
            if cur:
                q += "&before=" + cur
            d = None
            for _attempt in range(3):
                try:
                    d = arctic(q)
                    break
                except Exception as e:
                    print("  retry", sub, e)
                    time.sleep(4)
            if d is None:
                break
            rows_in = d.get("data", [])
            if not rows_in:
                break
            rows = []
            for r in rows_in:
                body = (r.get("body") or "").strip()
                if not body or body in ("[deleted]", "[removed]"):
                    continue
                perma = r.get("permalink") or ""
                rows.append({
                    "platform": "reddit",
                    "item_id": r.get("id", ""),
                    "source_url": "https://www.reddit.com" + perma if perma else "",
                    "text": body,
                    "author": r.get("author", ""),
                    "source_name": "r/" + (r.get("subreddit") or sub),
                    "category": "discussion",
                    "posted": (datetime.fromtimestamp(r.get("created_utc", 0), timezone.utc)
                               .isoformat(timespec="seconds") if r.get("created_utc") else ""),
                    "thread_title": r.get("link_title", ""),
                    "collected_at": NOW(),
                })
            total += append(path, rows, seen)
            got += len(rows)
            cur = datetime.fromtimestamp(min(int(r.get("created_utc", 0)) for r in rows_in),
                                         timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
            time.sleep(1.2)
        print("  r/%s: %d comments" % (sub, got))
    print("reddit new rows:", total)


# ---------------------------------------------------------------- youtube
def collect_youtube(outdir, pages=4, max_videos=40):
    path = out_path(outdir, "youtube")
    seen = load_ids(path)
    total = 0
    yt = YT()
    for vid, cat in sources.YOUTUBE_VIDEOS[:max_videos]:
        try:
            tok = yt.open_video(vid)
            if not tok:
                print("  no comments section:", vid)
                continue
            resp = yt.next(tok)
            nt = newest_token(resp)
            if nt:
                resp = yt.next(nt)
            got, page = 0, 0
            while page < pages:
                rows = []
                for c in comments_of(resp):
                    rows.append({
                        "platform": "youtube",
                        "item_id": c["comment_id"],
                        "source_url": "https://www.youtube.com/watch?v=%s&lc=%s" % (vid, c["comment_id"]),
                        "text": c["text"],
                        "author": c["author"],
                        "source_name": vid,
                        "category": cat,
                        "posted": c.get("published", ""),
                        "collected_at": NOW(),
                    })
                total += append(path, rows, seen)
                got += len(rows)
                page += 1
                nt = next_token(resp)
                if not nt:
                    break
                time.sleep(0.7)
                resp = yt.next(nt)
            print("  %s [%s]: %d comments" % (vid, cat, got))
        except Exception as e:
            print("  ERR", vid, type(e).__name__, e)
        time.sleep(0.5)
    print("youtube new rows:", total)


# ---------------------------------------------------------------- telegram
TEXT_RE = re.compile(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', re.S)
POST_RE = re.compile(r'data-post="([^"]+)"')


def clean(h):
    h = re.sub(r"<br\s*/?>", "\n", h)
    h = re.sub(r"<[^>]+>", "", h)
    return htmlmod.unescape(h).strip()


def telegram_page(ch, before=None):
    u = "https://t.me/s/%s" % ch
    if before:
        u += "?before=%s" % before
    return http(u, headers={"User-Agent": UA})


def collect_telegram(outdir, pages=3, channels=None):
    """Read the public web preview of a channel. No account, no API key."""
    path = out_path(outdir, "telegram")
    seen = load_ids(path)
    total = 0
    for ch in (channels or sources.TELEGRAM_CHANNELS):
        before, got = None, 0
        for _ in range(pages):
            try:
                h = telegram_page(ch, before)
            except Exception as e:
                print("  ERR", ch, e)
                break
            posts = POST_RE.findall(h)
            texts = TEXT_RE.findall(h)
            ids = [x for x in posts if "/" in x]
            rows = []
            for pid, raw in zip(ids[-len(texts):], texts):
                t = clean(raw)
                if not t:
                    continue
                rows.append({
                    "platform": "telegram",
                    "item_id": pid.replace("/", "_"),
                    "source_url": "https://t.me/" + pid,
                    "text": t,
                    "author": ch,
                    "source_name": "@" + ch,
                    "category": "channel_post",
                    "posted": "",
                    "collected_at": NOW(),
                })
            total += append(path, rows, seen)
            got += len(rows)
            if not ids:
                break
            before = ids[0].split("/")[-1]
            time.sleep(0.6)
        print("  @%s: %d posts" % (ch, got))
    print("telegram new rows:", total)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", choices=["reddit", "youtube", "telegram", "all"])
    ap.add_argument("--pages", type=int, default=None)
    ap.add_argument("--out", default="raw", help="output directory (default: raw)")
    ap.add_argument("--subs", default=None, help="comma separated subreddits")
    ap.add_argument("--before", default=None, help="reddit cursor, ISO timestamp")
    ap.add_argument("--max-videos", type=int, default=40)
    ap.add_argument("--channels", default=None, help="comma separated telegram channels")
    a = ap.parse_args()
    if a.source in ("youtube", "all"):
        print("YOUTUBE")
        collect_youtube(a.out, a.pages or 4, a.max_videos)
    if a.source in ("reddit", "all"):
        print("REDDIT")
        collect_reddit(a.out, a.pages or 6,
                       a.subs.split(",") if a.subs else None, a.before)
    if a.source in ("telegram", "all"):
        print("TELEGRAM")
        collect_telegram(a.out, a.pages or 3,
                         a.channels.split(",") if a.channels else None)


if __name__ == "__main__":
    main()
