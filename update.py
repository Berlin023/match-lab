import csv, io, json, os, datetime as dt, urllib.request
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
    text = urllib.request.urlopen(req, timeout=60).read().decode("utf-8-sig", errors="replace")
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

if os.environ.get("FOOTBALL_DATA_TOKEN"):
    champions_league(os.environ["FOOTBALL_DATA_TOKEN"])
with open("data.json", "w") as f:
    json.dump(data, f)
