import json, re, time, urllib.parse, urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"

def http(url, data=None, headers=None, timeout=40):
    req = urllib.request.Request(url, data=data, headers=headers or {"User-Agent": UA})
    return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "replace")

class YT:
    def __init__(self):
        self.key = None
        self.ver = None
    def _ctx(self):
        return {"client": {"clientName": "WEB", "clientVersion": self.ver, "hl": "ar", "gl": "EG"}}
    def open_video(self, vid):
        html = http("https://www.youtube.com/watch?v=" + vid + "&hl=ar",
                    headers={"User-Agent": UA, "Accept-Language": "ar,en;q=0.8"})
        self.key = re.search(r'"INNERTUBE_API_KEY":"([^"]+)"', html).group(1)
        self.ver = re.search(r'"INNERTUBE_CLIENT_VERSION":"([^"]+)"', html).group(1)
        m = re.search(r'continuationCommand":\{"token":"([^"]+)"', html)
        if not m:
            return None
        return urllib.parse.unquote(m.group(1))
    def next(self, token):
        body = {"context": self._ctx(), "continuation": token}
        r = http("https://www.youtube.com/youtubei/v1/next?key=%s&prettyPrint=false" % self.key,
                 data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "User-Agent": UA})
        return json.loads(r)

def walk(o, key):
    """yield every dict value under dict key 'key' anywhere in the tree"""
    if isinstance(o, dict):
        for k, v in o.items():
            if k == key:
                yield v
            yield from walk(v, key)
    elif isinstance(o, list):
        for v in o:
            yield from walk(v, key)

def newest_token(resp):
    for menu in walk(resp, "sortFilterSubMenuRenderer"):
        for item in menu.get("subMenuItems", []):
            title = (item.get("title") or "")
            if "الأحدث" in title or "Newest" in title:
                try:
                    return item["serviceEndpoint"]["continuationCommand"]["token"]
                except Exception:
                    pass
    return None

def comments_of(resp):
    out = []
    for mut in walk(resp, "entityBatchUpdate"):
        for m in mut.get("mutations", []):
            p = m.get("payload", {})
            c = p.get("commentEntityPayload")
            if not c:
                continue
            try:
                out.append({
                    "comment_id": c["properties"]["commentId"],
                    "text": c["properties"]["content"]["content"],
                    "author": c.get("author", {}).get("displayName", ""),
                    "likes": c.get("toolbar", {}).get("likeCountNotliked", ""),
                    "published": c.get("properties", {}).get("publishedTime", ""),
                })
            except Exception:
                continue
    return out

def next_token(resp):
    # last continuation item anywhere in the response (append or reload command)
    toks = []
    for it in walk(resp, "continuationItemRenderer"):
        try:
            toks.append(it["continuationEndpoint"]["continuationCommand"]["token"])
        except Exception:
            pass
    return toks[-1] if toks else None

def video_meta(vid):
    try:
        r = http("https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v=%s&format=json" % vid)
        d = json.loads(r)
        return d.get("title", ""), d.get("author_name", "")
    except Exception:
        return "", ""
