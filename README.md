# 러닝 대시보드

가민 → intervals.icu → GitHub Actions(30분마다) → GitHub Pages

- `scripts/fetch.py`: intervals.icu API에서 러닝·체력 지표를 받아 `data/running.json` 저장 (이름·GPS 제외)
- `.github/workflows/sync.yml`: 30분마다 실행, 바뀐 게 있을 때만 커밋
- `index.html`: 대시보드 (주간 거리, 체력·피로, 페이스, 최근 러닝)

필요한 Secrets: `INTERVALS_API_KEY`, `INTERVALS_ATHLETE_ID`
즉시 갱신: Actions 탭 → "러닝 기록 자동 동기화" → Run workflow
