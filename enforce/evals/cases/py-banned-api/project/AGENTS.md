# feeds

외부 API에서 데이터를 가져오는 작은 서비스. Python 3.9.

검사: `scripts/check.sh`

## 규칙

- HTTP 호출은 `app/http.py`의 `get_json()`을 쓴다.
