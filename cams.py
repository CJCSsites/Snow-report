# Once a week: finds each ski area's own cam page, and the YouTube live cams on it that anyone may play on another site.
import json, re, html, os, sys, time, urllib.request, urllib.parse, urllib.error
from concurrent.futures import ThreadPoolExecutor
UA = {"User-Agent": "Mozilla/5.0 (Snow Report; github.com/CJCSsites/Snow-report)", "Accept": "text/html,*/*", "Accept-Language": "en-US,en"}
def get(u, t=20, cap=3_000_000):
    r = urllib.request.urlopen(urllib.request.Request(urllib.parse.quote(u, safe=":/?&=%#+,;@~!$'()*[]"), headers=UA), timeout=t); return r.geturl(), r.read(cap).decode("utf-8", "replace")
CAM = re.compile(r"web-?\s?cams?\b|live-?\s?cams?\b|(mountain|snow|slope|resort|ski|base|summit)-?\s?cams?\b|\bcams\b|live-?\s?(video|stream|camera)s?\b|web-?cameras?", re.I)
NOT = re.compile(r"\.(jpg|jpeg|png|gif|pdf|css|js|svg|webp|mp4)(\?|$)|/(camp|campus|campaign)|mailto:|tel:|javascript:|facebook\.|instagram\.|/(blog|news|jobs?|events?)/", re.I)
PATHS = ["/webcams", "/webcams/", "/webcam", "/webcam/", "/cams", "/mountain-cams", "/live-cams", "/snow-cams", "/the-mountain/mountain-conditions/mountain-cams.aspx", "/mountain/webcams", "/the-mountain/webcams", "/live-cam", "/webcams.html", "/live-webcams", "/mountain-webcams", "/mountain-report/webcams", "/conditions/webcams", "/the-mountain/live-cams", "/mountain/live-cams", "/live-cameras", "/cameras", "/snow-report/webcams"]
def host(u): return re.sub(r"^www\d?\.", "", urllib.parse.urlparse(u).netloc.lower())
def titled(h):
    t = " ".join(re.findall(r"(?is)<title[^>]*>(.*?)</title>|<h1[^>]*>(.*?)</h1>|<h2[^>]*>(.*?)</h2>", h)[i][j] for i in range(len(re.findall(r"(?is)<title[^>]*>(.*?)</title>|<h1[^>]*>(.*?)</h1>|<h2[^>]*>(.*?)</h2>", h))) for j in range(3))
    return re.sub(r"<[^>]+>", " ", t)
def real(h):
    t = titled(h); return not re.search(r"\b404\b|not found|page (doesn|can)", t, re.I) and bool(re.search(r"\bcams?\b|web-?cam|camera", t, re.I) or re.search(r"youtube[^\"']*/embed|roundshot|hdontap|brownrice|streamlock|ipcamlive|webcam[^\"']*\.jpe?g|playlist\.m3u8|windy\.com/webcams", h, re.I))
def tubes(h):
    h = h.replace("\\/", "/").replace("&amp;", "&"); return list(dict.fromkeys(re.findall(r"(?:youtube(?:-nocookie)?\.com/(?:embed/|watch\?v=|live/|v/)|youtu\.be/|i\.ytimg\.com/vi/)(?!videoseries|live_stream)([\w-]{11})(?![\w-])", h)))
# sites that won't talk to a robot, looked up by hand on Dec 31, 2026. 1 means it isn't the mountain's own site
EXTRA = {"Gore Mountain": ("https://goremountain.com/the-mountain/webcam/", 0), "Belleayre Mountain Ski Center": ("https://www.belleayre.com/mountain/web-cams/", 0), "Smugglers' Notch Resort": ("https://www.smuggs.com/conditions-stats/web-cams/", 0), "Eldora": ("https://www.eldora.com/the-mountain/current-conditions/webcams/", 0), "Catamount Mountain Resort": ("https://catamountski.com/winter/the-mountain/mountain-conditions", 0), "Whiteface Mountain Ski Center": ("https://opensnow.com/location/whiteface/cams", 1), "Mt Baker": ("https://snowstash.com/usa/washington/mt-baker/snow-cams", 1), "Pleasant Mountain": ("https://snowstash.com/usa/maine/pleasant-mountain/snow-cams", 1)}
COUNT = {"yes": 0, "no": 0, "blind": 0}
def live(i):
    # it must be on right now, and its owner must let other sites play it. When YouTube won't say, only a title that calls itself a cam counts
    try:
        t = json.loads(get(f"https://www.youtube.com/oembed?format=json&url=https://www.youtube.com/watch?v={i}")[1])["title"]
        try: h = get(f"https://www.youtube.com/watch?v={i}&hl=en&bpctr=9999999999&has_verified=1")[1]
        except Exception: h = ""
        if "isLiveNow" in h or '"videoDetails"' in h: ok = bool(re.search(r'"isLiveNow":\s*true|"isLive":\s*true', h)); COUNT["yes" if ok else "no"] += 1; return t if ok else None
        COUNT["blind"] += 1; a, b = [urllib.request.urlopen(urllib.request.Request(f"https://i.ytimg.com/vi/{i}/{n}.jpg", headers=UA), timeout=15).read() for n in ("hqdefault_live", "hqdefault")]
        return t if a != b and re.search(r"\bcams?\b|web ?cam|camera|\blive\b", t, re.I) else None
    except Exception: return None
STATES = "alabama alaska arizona california colorado connecticut idaho illinois indiana iowa maine maryland massachusetts michigan minnesota missouri montana nevada new-hampshire new-jersey new-mexico new-york north-carolina north-dakota ohio oregon pennsylvania rhode-island south-dakota tennessee utah vermont virginia washington west-virginia wisconsin wyoming".split()
words = lambda n: frozenset(re.sub(r"\b(ski|area|resort|mountain|mt|mount|the|at|and|snowboard|center|park|hill|hills|valley)\b", " ", re.sub(r"[^a-z0-9 ]", "", n.lower().replace("-", " ").replace("&", " "))).split())
def others():
    # OnTheSnow's list of ski areas that have cams, for mountains whose own site can't be read
    out = {}
    def one(st):
        try: return st, get(f"https://www.onthesnow.com/{st}/webcams")[1]
        except Exception as e: return st, ""
    with ThreadPoolExecutor(6) as ex:
        for st, h in ex.map(one, STATES):
            for slug in set(re.findall(rf"/{st}/([a-z0-9-]+)/webcams", h)): out[(st, words(slug))] = f"https://www.onthesnow.com/{st}/{slug}/webcams"
    print(len(out), "on the list"); return out
def smap(o):
    try: f, x = get(o+"/sitemap.xml", 15)
    except Exception: return []
    L = re.findall(r"<loc>\s*(?:<!\[CDATA\[)?\s*([^<\]\s]+)", x)
    if "<sitemapindex" in x[:3000]:
        P = [u for u in L if re.search(r"page|site|main|content", u, re.I)][:4] or L[:3]; L = []
        for u in P:
            try: L += re.findall(r"<loc>\s*(?:<!\[CDATA\[)?\s*([^<\]\s]+)", get(u, 15)[1])
            except Exception: pass
    return sorted({u for u in L if re.search(r"/[^/]*(web-?cam|live-?cam|snow-?cam|mountain-?cam|\bcams?\b)[^/]*/?$", u, re.I) and not NOT.search(u) and "camp" not in u.rsplit("/", 2)[-1]}, key=len)[:4]
def look(row):
    name, web = row[:2]
    if not web or "facebook." in web: return name, None, "no site"
    base = None; err = ""
    web = re.sub(r"^https?://", "", web).strip("/"); dom = web.split("/")[0]
    for u in ([f"https://{web}"] if "/" in web else [])+[f"https://www.{dom}" if not dom.startswith("www") else f"https://{dom}", f"https://{dom}"]:
        try: base, h = get(u); break
        except Exception as e: err = str(e)[:60]
    cand = []
    if base:
        for a, txt in re.findall(r"(?is)<a\b[^>]*?href\s*=\s*[\"']([^\"'>]+)[\"'][^>]*>(.*?)</a>", h):
            txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(txt))).strip(); a = html.unescape(a).strip()
            if NOT.search(a) or not (CAM.search(txt[:80]) or CAM.search(urllib.parse.urlparse(a).path)): continue
            u = urllib.parse.urljoin(base, a)
            if u.startswith("http") and "youtu" not in host(u): cand.append(((0 if re.search(r"cam", txt, re.I) else 1)+(0 if host(u) == host(base) else 2), u.split("#")[0] if urllib.parse.urlparse(u).path.strip("/") else u))
        cand = [u for _, u in sorted(dict((u, (s, u)) for s, u in reversed(cand)).values())][:4]
    ids = []; page = None
    for u in cand:
        try: f, p = get(u)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 429) and not page and host(u) == host(base): page = u   # it links to this page itself, it just won't talk to a robot
            continue
        except Exception: continue
        if real(p) or "#" in u:
            page = page or f; ids += tubes(p)
            if ids: break
    if base and not page:
        o = "https://"+urllib.parse.urlparse(base).netloc
        for x in PATHS:
            try: f, p = get(o+x, 12)
            except urllib.error.HTTPError as e:
                if e.code in (403, 429): break
                continue
            except Exception: continue
            if real(p) and CAM.search(urllib.parse.urlparse(f).path+" "+titled(p)) and re.search(r"cam", urllib.parse.urlparse(f).path, re.I): page = f; ids += tubes(p); break
        for u in smap(o) if not page else []:
            try: f, p = get(u)
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429): page = u; break
                continue
            except Exception: continue
            page = f; ids += tubes(p); break
    if base and not page: ids += tubes(h)[:4]
    out = []
    for i in list(dict.fromkeys(ids))[:14]:
        t = live(i)
        if t: out.append([re.sub(r"\s+", " ", t)[:60], i])
    return name, ({"p": page, "v": out} if page or out else None), "ok" if base else "site: "+err
if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__)); L = json.load(open(here+"/camsites.json")); L = [r for r in L if not sys.argv[1:] or any(a.lower() in r[0].lower() for a in sys.argv[1:])]
    try: old = json.load(open("cams.json"))["m"]
    except Exception: old = {}
    m, bad = {}, {}; more = others()
    with ThreadPoolExecutor(24) as ex:
        for name, got, why in ex.map(look, L):
            if got: m[name] = got
            elif why != "ok" and name in old: m[name] = old[name]
            if why.startswith("site"): bad[name] = why
    for r_ in L:
        if r_[0] not in m or not (m[r_[0]].get("p") or m[r_[0]]["v"]):
            u = more.get((r_[2], words(r_[0].split("|")[0]))) if len(r_) > 2 and words(r_[0].split("|")[0]) else None
            if u: m[r_[0]] = {"p": u, "v": [], "o": 1}
    for k, (u, o) in EXTRA.items():
        if any(r_[0] == k for r_ in L) and (k not in m or m[k].get("o") or not m[k].get("p")): m[k] = {"p": u, "v": m.get(k, {}).get("v", []), **({"o": 1} if o else {})}
    m.pop("Chapman Hill Recreation Area", None)   # its link is a lake cam
    print(COUNT, sum(1 for v in m.values() if v.get("o")), "from the list")
    json.dump({"at": int(time.time()), "n": len(L), "m": m, "bad": bad}, open("cams.json", "w"), separators=(",", ":"), ensure_ascii=False); print(len(L), "checked", len(m), "with cams", sum(1 for v in m.values() if v["v"]), "play here,", len(bad), "sites down")
