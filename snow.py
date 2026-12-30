# After it snows, checks my snow guess against what really fell. Days run 7 AM to 7 AM.
# Stratton: its own report. The other places: the nearest people who measure snow each morning (ACIS weather records).
import json, math, re, statistics, urllib.parse, urllib.request, datetime as D, html
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York"); PLACES = {"home": (41.01, -74.17, 95), "creek": (41.19, -74.505, 300), "camp": (41.055, -74.197, 180), "strat": (43.09, -72.92, 876)}
def get(u): return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Snow Report (github.com/CJCSsites/Snow-report)"}), timeout=25))
def models(a, b, LAT, LON, UP):
    M = "gfs_seamless,ecmwf_ifs025,icon_seamless,gem_seamless,ecmwf_aifs025_single,ncep_nbm_conus"
    H = get(f"https://api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}&elevation={UP}&hourly=snowfall&precipitation_unit=inch&timeformat=unixtime&forecast_days=3&models={M}")["hourly"]; out = []
    for k, l in H.items():
        # each hour's number is the snow in the hour before it
        v = [x for t, x in zip(H["time"], l) if a < t <= b] if k != "time" else []
        if len(v) >= 24 and all(x is not None for x in v): out.append(sum(v))
    return out
def nws(a, b, LAT, LON, UP):
    P = get(get(f"https://api.weather.gov/points/{LAT},{LON}")["properties"]["forecastGridData"])["properties"]["snowfallAmount"]["values"]; s = 0; end = 0
    for o in P:
        t, d = o["validTime"].split("/"); t = D.datetime.fromisoformat(t).timestamp(); m = re.match(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?)?", d); n = (int(m[1] or 0)*24+int(m[2] or 0))*3600; end = max(end, t+n)
        if n: s += (o["value"] or 0)/25.4*max(0, min(b, t+n)-max(a, t))/n
    return s if end >= b else None
def tidy(v): return int(v+.5) if v >= 2 else int(v*10+.5)/10  # the same rounding as the page
def spread(l):
    l = sorted(l)
    if not l: return None
    if len(l) < 5: l = [l[0]*.7]*2+[l[-1]*1.3]*2
    def at(f): p = f*(len(l)-1); u = int(p); return l[u]+(l[min(u+1, len(l)-1)]-l[u])*(p-u)
    hi = tidy(at(.75)); return [min(hi, tidy(at(.25))), hi]
# how many hours the guns have run on each of Stratton's runs (24 is a full cover). Snow they made melts off slowly, over about 10 days
def guns(old, now, last, rep):
    on = {t["Name"] for A in rep["MountainAreas"] for t in A["Trails"] if t.get("SnowMaking") == "Yes"}; gap = min(24, max(0, (now-last)/3600)) if last else 0; out = {}
    for n in set(old) | on:
        o = old.get(n, {"h": 0, "on": 0}); h = o["h"]+(gap if n in on and o["on"] else 0 if n in on else -gap/10)
        h = max(1, min(24, h)) if n in on else min(24, h)
        if h > 0: out[n] = {"h": round(h, 1), "on": int(n in on)}
    return out
def measured(first, last):
    q = {"bbox": "-74.75,40.9,-74.0,41.35", "sdate": first, "edate": last, "elems": [{"name": "snow"}], "meta": ["name", "ll"], "output": "json"}
    return get("https://data.rcc-acis.org/MultiStnData?params="+urllib.parse.quote(json.dumps(q, separators=(",", ":"))))["data"]
def near(rows, k, LAT, LON):
    # the middle number from the 5 closest people within 9 miles, for the k-th day asked for
    l = []
    for o in rows:
        x, y = o["meta"]["ll"]; far = math.hypot((y-LAT)*69, (x-LON)*52); v = o["data"][k][0] if k < len(o["data"]) else "M"; v = "0" if v == "T" else v
        if far <= 9 and re.fullmatch(r"\d+(\.\d+)?", v): l.append((far, float(v)))
    l = [v for _, v in sorted(l)[:5]]
    return (round(statistics.median(l), 1), len(l)) if l else None
def step(log, now, rep, guess, rows=None):
    day = lambda k: (now.date()+D.timedelta(days=k)).isoformat(); by = {o["d"]: o for o in log}
    # the guess for the day that starts at 7 AM tomorrow. The last one before that morning is the one that counts
    for p, g in guess.items():
        if g: by.setdefault(day(1), {"d": day(1)}).setdefault(p, {}).update(lo=g[0], hi=g[1])
    # Stratton's own number for the day that just ended, read this morning
    y = by.get(day(-1), {}).get("strat")
    if y and rep and now.hour < 12:
        up = D.datetime.strptime(rep["LastUpdate"], "%Y-%m-%dT%H:%M:%S%z").astimezone(NY)
        if up.date() == now.date() and up.hour >= 5: y["got"] = float(rep["BaseArea"]["Last24HoursIn"])
    # people nearby write down each morning what fell in the 24 hours before. Some send it late, so look 3 mornings back
    for k in range(3):
        for p in ("home", "creek", "camp"):
            y = by.get(day(k-3), {}).get(p); n = near(rows, k, *PLACES[p][:2]) if y and rows else None
            if n: y["got"], y["n"] = n
    return sorted(by.values(), key=lambda o: o["d"])[-120:]
# open and close times from the two New Jersey mountains' own pages
def words(u):
    h = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=25).read().decode("utf-8", "replace")
    h = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>", " ", h); h = re.sub(r"(?i)</(p|h\d|tr|div|li)>|<br[^>]*>", "\n", h)
    return [re.sub(r"[\s\u200b\ufeff]+", " ", x).strip() for x in html.unescape(re.sub(r"<[^>]+>", " ", h)).split("\n") if re.sub(r"[\s\u200b\ufeff]+", "", x)]
def mins(x):
    m = re.match(r"(\d{1,2})(?::(\d\d))?\s*([AP])M", x.strip(), re.I); return (int(m[1])%12+(12 if m[3].upper() == "P" else 0))*60+int(m[2] or 0)
WEEK = ["sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday"]; SPAN = r"(\d{1,2}(?::\d\d)?\s*[AP]M)\s*(?:-|\u2013|\u2014|to)\s*(\d{1,2}(?::\d\d)?\s*[AP]M)"
def campgaw(L=None):
    L = L or words("https://www.skicampgaw.com/hours-of-operation"); days = [None]*7; cut = next((i for i, x in enumerate(L) if re.search("holiday hours", x, re.I)), len(L))
    for x in L[:cut]:
        m = re.search(SPAN, x, re.I)
        if m and mins(m[2]) > mins(m[1]):
            for i, d in enumerate(WEEK):
                if d in x.lower(): days[i] = [mins(m[1]), mins(m[2])]
    if not any(days): raise ValueError("no hours on the page")
    say = next((x for x in L[:40] if re.search(r"\bopen\b|\bclosed\b", x, re.I) and len(x) < 90), ""); shut = re.search(r"not (yet )?open|closed|opening", say, re.I)
    hol = " ".join(x for x in L[cut+1:cut+12] if re.search(SPAN, x, re.I))[:300]
    return {"open": not shut, "say": say.rstrip(". "), "days": days, "holiday": hol}
def creek(L=None):
    L = L or words("https://mountaincreek.com/skiing-riding/overview/"); i = next(k for k, x in enumerate(L) if re.search("hours of operation", x, re.I)); rows = []
    for x in L[i:i+16]:
        m = re.match(r"((?:(?:%s)s?[\s,&\u2013-]*(?:to |and )?)+)(.*)" % "|".join(WEEK), x, re.I)
        if m: rows.append([m[1].strip(" -\u2013,&").title(), m[2].strip()[:60]])
    if not rows: raise ValueError("no hours table")
    return {"rows": rows[:7]}
if __name__ == "__main__":
    now = D.datetime.now(NY); a = D.datetime.combine(now.date()+D.timedelta(days=1), D.time(7), NY).timestamp(); b = a+86400
    try: was = json.load(open("snow.json"))
    except Exception: was = {}
    log = was.get("log", []); made = was.get("guns", {}); seen = was.get("gt", 0)
    guess = {}
    for p, at in PLACES.items():
        got = []
        try: got += models(a, b, *at)
        except Exception as e: print(p, "models missed:", e)
        try:
            n = nws(a, b, *at)
            if n is not None: got += [n, n]
        except Exception as e: print(p, "weather service missed:", e)
        guess[p] = spread(got); print(p, [round(x, 2) for x in got], guess[p])
    rep = rows = None
    try:
        s = json.load(open("strat.json"))
        if now.timestamp()-s["t"] < 3600: rep = s["SnowReport"]; made = guns(made, now.timestamp(), seen, s); seen = int(now.timestamp())
    except Exception as e: print("report missed:", e)
    try: rows = measured((now.date()-D.timedelta(days=2)).isoformat(), now.date().isoformat()); print("people who measure:", len(rows))
    except Exception as e: print("measured snow missed:", e)
    hrs = was.get("hrs", {})
    for k, f in (("camp", campgaw), ("creek", creek)):
        try: hrs[k] = {"t": int(now.timestamp()), **f()}; print(k, "hours:", hrs[k])
        except Exception as e: print(k, "hours missed:", e)
    log = step(log, now, rep, guess, rows); json.dump({"t": int(now.timestamp()), "log": log, "guns": made, "gt": seen, "hrs": hrs}, open("snow.json", "w"), separators=(",", ":")); print("snow:", log[-3:], made)
