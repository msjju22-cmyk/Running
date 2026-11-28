"""intervals.icu에서 러닝 기록과 체력 지표를 받아 data/*.json 으로 저장한다.

GitHub Actions에서 주기적으로 실행된다. 필요한 환경변수:
  INTERVALS_API_KEY     intervals.icu 설정 > Developer Settings 의 API 키
  INTERVALS_ATHLETE_ID  주소창의 i123456 형태 ID (비우면 0 = 키 주인)
공개 저장소용이라 활동 이름·GPS 경로는 저장하지 않는다.
"""
import base64, datetime as dt, json, os, sys, urllib.request, urllib.error

OUT = os.path.join(os.path.dirname(__file__), "..", "data")


def fail(msg):
    """실패 이유를 data/status.json 에 남기고 끝낸다 (대시보드와 저장소에서 바로 보이도록)."""
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "status.json"), "w", encoding="utf-8") as f:
        json.dump({"ok": False, "error": msg, "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}, f, ensure_ascii=False)
    print("실패:", msg)
    sys.exit(0)

KEY = os.environ.get("INTERVALS_API_KEY", "").strip()
AID = os.environ.get("INTERVALS_ATHLETE_ID", "").strip().strip("/") or "0"
if AID.isdigit() and AID != "0":
    AID = "i" + AID  # 숫자만 넣었으면 앞에 i 붙이기
IDINFO = f"Athlete ID 형식 {AID[:1]}{'*' * (len(AID) - 1)} ({len(AID)}자), 키 길이 {len(KEY)}자"
print(f"Athlete ID 형식: {AID[:1]}{'*' * (len(AID) - 1)} ({len(AID)}자), API 키 길이: {len(os.environ.get('INTERVALS_API_KEY', '').strip())}자")
RUN_TYPES = {"Run", "TrailRun", "VirtualRun", "TreadmillRun"}

if not KEY:
    fail("INTERVALS_API_KEY 가 없습니다 (저장소 Settings > Secrets 에 추가하세요)")

AUTH = "Basic " + base64.b64encode(f"API_KEY:{KEY}".encode()).decode()


def get(path, **params):
    q = "&".join(f"{k}={v}" for k, v in params.items())
    url = f"https://intervals.icu/api/v1/athlete/{AID}/{path}?{q}"
    req = urllib.request.Request(url, headers={"Authorization": AUTH, "Accept": "application/json", "User-Agent": "running-dashboard/1.0 (GitHub Actions)"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        hint = {401: "API 키를 확인하세요", 403: "권한이 없습니다 (Athlete ID 확인)", 404: "Athlete ID 를 확인하세요"}.get(e.code, "")
        body = e.read()[:300].decode("utf-8", "replace")
        fail(f"intervals.icu 요청 실패 {e.code} {path} {hint} | {IDINFO} | 응답: {body}")
    except urllib.error.URLError as e:
        fail(f"intervals.icu 연결 실패 {path}: {e.reason}")


def num(v, nd=1):
    return round(v, nd) if isinstance(v, (int, float)) else None


today = dt.date.today()
oldest = (today - dt.timedelta(days=730)).isoformat()
newest = (today + dt.timedelta(days=1)).isoformat()

acts = get("activities", oldest=oldest, newest=newest)
runs, hidden = [], 0
for a in acts:
    if a.get("type") not in RUN_TYPES:
        continue
    if not a.get("distance"):
        hidden += 1  # 원본 서비스 정책으로 내용이 비어 오는 활동
        continue
    runs.append({
        "id": a.get("id"),
        "t": (a.get("start_date_local") or "")[:16],
        "type": a.get("type"),
        "km": num(a["distance"] / 1000, 2),
        "sec": a.get("moving_time") or a.get("elapsed_time"),
        "up": num(a.get("total_elevation_gain"), 0),
        "hr": num(a.get("average_heartrate"), 0),
        "hrMax": num(a.get("max_heartrate"), 0),
        "load": num(a.get("icu_training_load"), 0),
        "cad": num(a.get("average_cadence") * 2 if a.get("average_cadence") and a["average_cadence"] < 120 else a.get("average_cadence"), 0),
    })
runs.sort(key=lambda r: r["t"])

well = get("wellness", oldest=(today - dt.timedelta(days=400)).isoformat(), newest=newest)
fitness = [{
    "d": w.get("id"),
    "ctl": num(w.get("ctl")), "atl": num(w.get("atl")),
    "rhr": w.get("restingHR"), "hrv": num(w.get("hrv"), 0),
    "sleep": num((w.get("sleepSecs") or 0) / 3600, 1) or None,
} for w in well if w.get("ctl") is not None]

os.makedirs(OUT, exist_ok=True)
payload = {"runs": runs, "fitness": fitness, "hiddenRuns": hidden}
path = os.path.join(OUT, "running.json")
old = None
if os.path.exists(path):
    with open(path, encoding="utf-8") as f:
        old = json.load(f)
    old.pop("updated", None)
if old != payload:  # 바뀐 게 있을 때만 시간 갱신 → 불필요한 커밋 방지
    payload["updated"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
    print(f"갱신: 러닝 {len(runs)}개, 체력 지표 {len(fitness)}일, 비어 온 활동 {hidden}개")
else:
    print("변경 없음")
with open(os.path.join(OUT, "status.json"), "w", encoding="utf-8") as f:
    json.dump({"ok": True, "runs": len(runs)}, f)
