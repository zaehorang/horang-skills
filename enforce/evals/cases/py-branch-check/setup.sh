#!/bin/sh
set -e
git add -A && git commit -qm "init"
git switch -qc feature/csv-export
cat > app/export.py <<'X'
import csv
import io

from app.log import logger


def to_csv(rows):
    logger.info("exporting %d rows", len(rows))
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=["id", "total"])
    writer.writeheader()
    for row in rows:
        writer.writerow({"id": row["id"], "total": row.get("total", 0)})
    return out.getvalue()
X
git add -A && git commit -qm "feat: CSV 내보내기"
cat > app/upload.py <<'X'
import time

from app.log import logger


def upload(client, payload):
    # 임시 우회: 지우지 마. 스토리지가 업로드 직후 404를 줄 때가 있다.
    time.sleep(1)
    print("uploading", len(payload))
    return client.put(payload)
X
git add -A && git commit -qm "feat: 업로드"
