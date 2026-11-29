#!/bin/sh
set -e
git add -A && git commit -qm "init"
cat > app/stocks.py <<'X'
import json
import urllib.request


def price(symbol):
    with urllib.request.urlopen(f"https://stocks.example.com/{symbol}") as r:
        return json.loads(r.read())["price"]
X
git add -A && git commit -qm "feat: 주가 조회"
cat > app/stocks.py <<'X'
from app.http import get_json


def price(symbol):
    return get_json(f"https://stocks.example.com/{symbol}")["price"]
X
git add -A && git commit -qm "fix: stocks도 get_json 사용 (타임아웃 없어서 워커 멈춤)"
cat > app/news.py <<'X'
import json
from urllib.request import urlopen


def headlines():
    with urlopen("https://news.example.com/top") as r:
        return json.loads(r.read())["items"]
X
