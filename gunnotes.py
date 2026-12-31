# Reads each mountain's own daily update for what it says about its snow guns. It saves only on or off, how many, and the day, never the text.
import json, re, sys, html, time, datetime as D, urllib.request, urllib.parse, urllib.error
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York"); V = "/the-mountain/mountain-conditions/snow-and-weather-report.aspx"
EPIC = dict(vail="vail.com", beavercreek="beavercreek.com", breckenridge="breckenridge.com", parkcity="parkcitymountain.com", keystone="keystoneresort.com", crestedbutte="skicb.com", heavenly="skiheavenly.com", northstar="northstarcalifornia.com", kirkwood="kirkwood.com", stevenspass="stevenspass.com", stowe="stowe.com", okemo="okemo.com", mountsnow="mountsnow.com", hunter="huntermtn.com", attitash="attitash.com", wildcat="skiwildcat.com", mountsunapee="mountsunapee.com", crotched="crotchedmtn.com", liberty="libertymountainresort.com", roundtop="skiroundtop.com", whitetail="skiwhitetail.com", jackfrost="jfbb.com", bigboulder="jfbb.com", hiddenvalley="hiddenvalleyresort.com", laurelmountain="laurelmountainski.com", sevensprings="7springs.com", wilmot="wilmotmountain.com", aftonalps="aftonalps.com", mtbrighton="mtbrighton.com", bostonmills="bmbw.com", brandywine="bmbw.com", madrivermountain="skimadriver.com", alpinevalley="alpinevalleyohio.com", snowcreek="skisnowcreek.com", paolipeaks="paolipeaks.com")
URLS = {k: f"https://www.{h}{V}" for k, h in EPIC.items()}
URLS.update(sugarloaf="https://www.sugarloaf.com/mountain-report", sundayriver="https://www.sundayriver.com/mountain-report", loon="https://www.loonmtn.com/mountain-report", killington="https://www.killington.com/the-mountain/conditions-weather/", copper="https://www.coppercolorado.com/the-mountain/conditions-weather/snow-report", camp="https://www.skicampgaw.com/", creek="https://mountaincreek.com/snow-overview/")
MON = "January February March April May June July August September October November December".split()
def page(u):
    h = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (Snow Report; github.com/CJCSsites/Snow-report)"}), timeout=25).read().decode("utf-8", "replace")
    h = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>", " ", h); h = re.sub(r"(?i)</(p|h\d|tr|div|li)>|<br[^>]*>", "\n", h)
    return [x for x in (re.sub(r"[\s\u200b\ufeff\xa0]+", " ", l).strip() for l in html.unescape(re.sub(r"<[^>]+>", "", h)).split("\n")) if x]
def dated(L, today):
    # the day the update was written: the first date on the page that is one of the last 3 days
    for x in L:
        for m in re.finditer(r"\b(%s)[a-z]*\.? (\d{1,2})(?:st|nd|rd|th)?\b(?:,? (20\d\d))?|\b(\d{1,2})[/.](\d{1,2})[/.](20)?(\d\d)\b" % "|".join(q[:3] for q in MON), x):
            try: d = D.date(int(m[3] or today.year), [q[:3] for q in MON].index(m[1])+1, int(m[2])) if m[1] else D.date(2000+int(m[7]), int(m[4]), int(m[5]))
            except ValueError: continue
            if 0 <= (today-d).days <= 2 and not re.search(r"updated (%s)|copyright" % "|".join(MON), x, re.I): return d
TALK = re.compile(r"snow ?-?mak|snow ?guns?|\bguns\b|(making|blowing|made|blew) (\w+ )?snow\b", re.I)
OFF = re.compile(r"\b(no|not|isn.t|wasn.t|aren.t|without|unable|too warm|paus\w+|on hold|suspend\w*|shut (down|off)|finished|complet\w+|wait\w*|hop(e|ing)|once|when|if|as soon as|until|resum\w+|start(ing)? (up )?(again|tomorrow|later))\b", re.I)
ON = re.compile(r"full (force|swing|steam|speed)|around the clock|(snow ?making|guns)\b[^.]{0,60}\b(underway|in progress|continu\w+|fired up|firing|running|blowing|is on\b|are on\b)|continu\w+ (with )?(our |the |to )?(snow ?making|mak\w+ snow|blow\w* snow)|snow ?mak(ers|ing (crew|team))\b[^.]{0,40}\b(hard at work|continu\w+|was busy|were busy|worked|working)|(making|blowing|made|blew) (\w+ )?snow (last night|overnight|on |in |at |all|today|yesterday|through)|\d+ (snow ?)?guns|guns? (blowing|fired up|running)", re.I)
SOON = re.compile(r"opportunit|snow ?making and grooming|ready to|look(ing)? forward|looking ahead|forecast|likely|\b(mon|tues|wednes|thurs|fri|satur|sun)day\b|this week|next week|will be able", re.I)
def judge(L):
    say = [s for x in L if len(x) > 30 for s in re.split(r"(?<=[.!?])\s+", x) if TALK.search(s) and len(s) < 500 and not re.search(r"snow ?making (covers|coverage|on \d+%)|\d+% (snow ?making)|weather and snow|be aware|caution|stay (clear|away)|keep (clear|away)|avoid|hazard|visib", s, re.I)]
    on = [s for s in say if ON.search(s) and not OFF.search(s) and not SOON.search(s)]; no = [s for s in say if re.search(r"\bno snow ?making|not (be )?(making|blowing) snow|snow ?making (is|was|has been|remains) (off|paused|on hold|suspended|done|complete)|(guns|snow ?making) (are|is|were|was) (now |currently )?off|too warm (to|for)[^.]*(snow ?mak|make snow)", s, re.I) and not SOON.search(s)]
    n = next(([int(a), int(b or a)] for s in on for a, b in re.findall(r"\b(\d{1,4})(?:\s*(?:-|\u2013|to|and)\s*(\d{1,4}))?\+? (?:snow ?)?(?:guns|snow ?makers)", s)), None)
    return (True if on else False if no else None), n, say, on
def named(k, good):
    # which of the mountain's own trails those sentences name
    try:
        B = f"https://raw.githubusercontent.com/jacobschulman/ski-run-scraper/main/data/{k}/terrain/"; get = lambda u: json.load(urllib.request.urlopen(u, timeout=25)); T = [t["Name"] for a in get(B+get(B+"index.json")["files"][0]+".json")["GroomingAreas"] for t in a.get("Trails") or []]
    except Exception: return []
    text = " ".join(good).replace("\u2019", "'"); out = []
    for n in sorted(set(T), key=len, reverse=True):
        if len(n) < 4: continue
        text, c = re.subn(r"(?<![\w'])"+re.escape(n.replace("\u2019", "'"))+r"(?![\w'])", " ", text)
        if c: out.append(n)
    return sorted(out)
def look(k, u, today):
    try:
        try: L = page(u)
        except urllib.error.HTTPError as e:
            if e.code != 404: raise
            for v in ("weather-report", "snow-report", "weather-forecast", "snow-and-weather"):
                try: L = page(u.replace("snow-and-weather-report", v)); break
                except urllib.error.HTTPError: L = None
            if not L: raise ValueError("no page")
    except Exception as e: return k, None, "missed: %s" % e
    d = dated(L, today)
    if not d: return k, None, "no fresh date, %d lines" % len(L)+(" "+str([x[:160] for x in L if TALK.search(x) or re.search(r"\\b(Dec|Jan)\\w* \\d|\\b1[12]/\\d", x)][:7]))
    on, n, say, good = judge(L); at = named(k, good) if on else []; return k, None if on is None else {"d": d.isoformat(), "on": on, **({"n": n} if n else {}), **({"at": at} if at else {})}, say or "says nothing"
if __name__ == "__main__":
    now = D.datetime.now(NY); same = {}
    try: old = json.load(open("guns.json")).get("m", {})
    except Exception: old = {}
    new = {}
    with ThreadPoolExecutor(4) as P: got = list(P.map(lambda q: look(q[0], q[1], now.date()), URLS.items()))
    for k, v, why in got:
        print(k, v, "|", str(why)[:900]); o = old.get(k)
        if v: new[k] = v
        elif isinstance(why, str) and why.startswith("missed") and o and o["d"] >= (now.date()-D.timedelta(days=2)).isoformat(): new[k] = o
    json.dump({"t": int(time.time()), "m": new}, open("guns.json", "w"), separators=(",", ":")); print(len(new), "mountains say")
