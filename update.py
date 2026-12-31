import collections, csv, io, json, os, time, datetime as dt, urllib.request
from zoneinfo import ZoneInfo

LEAGUES = {"E0":"Premier League","E1":"Championship","SP1":"La Liga","I1":"Serie A","D1":"Bundesliga","F1":"Ligue 1","B1":"Jupiler Pro League",
  "E2":"League One","E3":"League Two","SC0":"Scottish Premiership","SP2":"La Liga 2","I2":"Serie B",
  "D2":"2. Bundesliga","F2":"Ligue 2","N1":"Eredivisie","P1":"Primeira Liga","T1":"Turkish Super Lig","G1":"Greek Super League"}
BASE = "https://www.football-data.co.uk/"
today = dt.date.today()
start = today.year if today.month >= 7 else today.year - 1
SEASONS = [f"{y%100:02d}{(y+1)%100:02d}" for y in (start-1, start)]

def rows(path):
    req = urllib.request.Request(BASE + path, headers={"User-Agent": "personal-stats-app"})
    folder = os.path.expanduser("~/fdcache")
    os.makedirs(folder, exist_ok=True)
    saved = os.path.join(folder, path.replace("/", "_"))
    now = dt.datetime.now(dt.timezone.utc)
    midnight = now.replace(hour=3, minute=0, second=0, microsecond=0)
    due = next(t for t in (midnight - dt.timedelta(days=i) for i in range(8)) if t <= now and t.weekday() in (0, 3))
    if not os.path.exists(saved) or os.path.getmtime(saved) < due.timestamp():
        try:
            raw = urllib.request.urlopen(req, timeout=60).read()
            with open(saved, "wb") as f:
                f.write(raw)
        except Exception as e:
            if not os.path.exists(saved):
                raise
            print("using saved copy of", path, e)
    with open(saved, "rb") as f:
        text = f.read().decode("utf-8-sig", errors="replace")
    return list(csv.DictReader(io.StringIO(text)))

def date(s):
    d, m, y = s.split("/")
    return dt.date(int(y) + (2000 if len(y) == 2 else 0), int(m), int(d)).isoformat()

def num(r, *keys):
    for k in keys:
        try: return float(r[k])
        except (KeyError, TypeError, ValueError): pass

data = {"updated": dt.datetime.now(dt.timezone.utc).isoformat(), "leagues": {}, "fixtures": []}
for code, name in LEAGUES.items():
    games = []
    for s in SEASONS:
        for r in rows(f"mmz4281/{s}/{code}.csv"):
            if r.get("FTHG") and r.get("FTAG"):
                games.append([date(r["Date"]), r["HomeTeam"], r["AwayTeam"], int(r["FTHG"]), int(r["FTAG"]), s,
                    [num(r,"B365H","AvgH"), num(r,"B365D","AvgD"), num(r,"B365A","AvgA"), num(r,"B365>2.5","Avg>2.5"), num(r,"B365<2.5","Avg<2.5")]])
    data["leagues"][code] = {"name": name, "season": SEASONS[1], "games": sorted(games, key=lambda g: g[:3])}
for r in rows("fixtures.csv"):
    if r.get("Div") in LEAGUES and date(r["Date"]) >= today.isoformat():
        data["fixtures"].append({"league": r["Div"], "date": date(r["Date"]), "time": r.get("Time"), "home": r["HomeTeam"], "away": r["AwayTeam"],
            "odds": {"h": num(r,"B365H","AvgH"), "d": num(r,"B365D","AvgD"), "a": num(r,"B365A","AvgA"),
                     "o": num(r,"B365>2.5","Avg>2.5"), "u": num(r,"B365<2.5","Avg<2.5")}})
def champions_league(token):
    uk, games, fixtures = ZoneInfo("Europe/London"), [], []
    for year in (start-1, start):
        req = urllib.request.Request(f"https://api.football-data.org/v4/competitions/CL/matches?season={year}", headers={"X-Auth-Token": token})
        try:
            matches = json.load(urllib.request.urlopen(req, timeout=60))["matches"]
        except Exception as e:
            print("Champions League", year, "skipped:", e)
            continue
        for m in matches:
            h, a = m["homeTeam"].get("shortName"), m["awayTeam"].get("shortName")
            if not h or not a:
                continue
            when = dt.datetime.fromisoformat(m["utcDate"].replace("Z", "+00:00")).astimezone(uk)
            day, sc = when.date().isoformat(), m["score"]
            ft = sc.get("regularTime") or sc.get("fullTime") or {}  # 90 minutes, as bets are settled
            if m["status"] == "FINISHED" and ft.get("home") is not None:
                games.append([day, h, a, ft["home"], ft["away"], f"{year%100:02d}{(year+1)%100:02d}", []])
            elif m["status"] in ("SCHEDULED", "TIMED") and day >= today.isoformat():
                fixtures.append({"league": "CL", "date": day, "time": when.strftime("%H:%M"), "home": h, "away": a, "odds": {}})
    if games:
        data["leagues"]["CL"] = {"name": "Champions League", "season": max(g[5] for g in games), "games": sorted(games, key=lambda g: g[:3])}
        data["fixtures"] += fixtures

def quicker_results(token):
    """Add finished matches that Football-Data.co.uk has not published yet."""
    codes = {"E0":"PL","E1":"ELC","SP1":"PD","I1":"SA","D1":"BL1","F1":"FL1","N1":"DED","P1":"PPL"}
    for code, comp in codes.items():
        time.sleep(7)  # free plan: 10 calls a minute
        try:
            req = urllib.request.Request(f"https://api.football-data.org/v4/competitions/{comp}/matches", headers={"X-Auth-Token": token})
            matches = json.load(urllib.request.urlopen(req, timeout=60))["matches"]
        except Exception as e:
            print(comp, "skipped:", e)
            continue
        league = data["leagues"][code]
        season, games = league["season"], league["games"]
        current = {(g[0], g[3], g[4]): [] for g in games if g[5] == season}
        for g in games:
            if g[5] == season:
                current[(g[0], g[3], g[4])].append(g)
        found = []
        for m in matches:
            ft = m["score"].get("fullTime") or {}
            if ft.get("home") is None:
                continue
            day = dt.datetime.fromisoformat(m["utcDate"].replace("Z", "+00:00")).astimezone(ZoneInfo("Europe/London")).date().isoformat()
            found.append((day, m["homeTeam"]["shortName"], m["awayTeam"]["shortName"], ft["home"], ft["away"]))
        # learn how the two sources spell each team, from matches both already have
        votes = collections.defaultdict(collections.Counter)
        for day, h, a, x, y in found:
            for g in current.get((day, x, y), []):
                votes[h][g[1]] += 1
                votes[a][g[2]] += 1
        names = {}
        for k, c in votes.items():
            top = c.most_common(2)
            if top[0][1] >= 3 and (len(top) == 1 or top[0][1] >= 2 * top[1][1]):
                names[k] = top[0][0]
        have = {(g[1], g[2]) for g in games if g[5] == season}
        for day, h, a, x, y in found:
            h2, a2 = names.get(h), names.get(a)
            if h2 and a2 and (h2, a2) not in have:
                games.append([day, h2, a2, x, y, season, []])
                print("added", code, day, h2, x, y, a2)
        games.sort(key=lambda g: g[:3])
        listed = {(f["home"], f["away"]) for f in data["fixtures"] if f["league"] == code}
        last = (today + dt.timedelta(days=30)).isoformat()
        for m in matches:
            when = dt.datetime.fromisoformat(m["utcDate"].replace("Z", "+00:00")).astimezone(ZoneInfo("Europe/London"))
            day = when.date().isoformat()
            h, a = names.get(m["homeTeam"].get("shortName")), names.get(m["awayTeam"].get("shortName"))
            if m["status"] in ("SCHEDULED", "TIMED") and h and a and today.isoformat() <= day <= last and (h, a) not in listed:
                data["fixtures"].append({"league": code, "date": day, "time": when.strftime("%H:%M"), "home": h, "away": a, "odds": {}})

if os.environ.get("FOOTBALL_DATA_TOKEN"):
    quicker_results(os.environ["FOOTBALL_DATA_TOKEN"])
    time.sleep(60)
    champions_league(os.environ["FOOTBALL_DATA_TOKEN"])
played = {(c, g[0], g[1]) for c, l in data["leagues"].items() for g in l["games"]}
data["fixtures"] = [f for f in data["fixtures"] if (f["league"], f["date"], f["home"]) not in played]
data["fixtures"].sort(key=lambda f: (f["date"], f.get("time") or ""))
with open("data.json", "w") as f:
    json.dump(data, f)
