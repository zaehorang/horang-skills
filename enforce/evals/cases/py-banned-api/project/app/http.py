import json
import time
import urllib.request

TIMEOUT_SECONDS = 5
RETRIES = 3


def get_json(url):
    last_error = None
    for attempt in range(RETRIES):
        try:
            with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response:
                return json.loads(response.read())
        except OSError as error:
            last_error = error
            time.sleep(2 ** attempt * 0.1)
    raise last_error
