import csv, io, json, datetime as dt, urllib.request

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
with open("data.json", "w") as f:
    json.dump(data, f)
