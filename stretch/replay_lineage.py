import argparse
import os
import sys
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.io import canonical, read_jsonl, write_json
from lib.paths import RESULTS
from lib.runevent import NAMESPACE, validate


def replay(events, url, out):
    """Nhận đường dẫn JSONL, địa chỉ API và tệp JSON kết quả.
    Trả danh sách mã HTTP đã nhận (theo thứ tự event) và ghi kèm danh sách job vào tệp out.
    Xác thực schema mỗi event trước khi gửi. Phân biệt lỗi HTTP với mã 200 hoặc 201.
    Ca full gửi 8 event. Run A nhận 8 mã HTTP 201.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch7 s75–s82.
    """
    from urllib.error import HTTPError

    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        raise ValueError("URL Marquez phải là http hoặc https")
    rows = read_jsonl(events)
    for event in rows:
        validate(event)  # dừng trước khi gửi nếu có event sai schema
    codes = []
    for event in rows:
        request = Request(url, data=canonical(event).encode("utf-8"), method="POST",
                          headers={"Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=30) as response:
                codes.append(response.status)
        except HTTPError as error:
            raise RuntimeError(f"Marquez trả HTTP {error.code} cho run "
                               f"{event['run']['runId']} ({event['eventType']})") from error
        if codes[-1] not in (200, 201):
            raise RuntimeError(f"Mã HTTP ngoài 200/201: {codes[-1]}")
    # Đọc lại job từ API để đối chiếu run ID với events.jsonl.
    api = f"{parts.scheme}://{parts.netloc}{parts.path.rsplit('/lineage', 1)[0]}"
    with urlopen(f"{api}/namespaces/{quote(NAMESPACE, safe='')}/jobs?limit=100", timeout=30) as response:
        listed = json.load(response).get("jobs", [])
    expected = {}
    for event in rows:
        expected[event["job"]["name"]] = event["run"]["runId"]
    jobs = []
    for job in sorted(listed, key=lambda item: item["name"]):
        latest = (job.get("latestRun") or {}).get("id")
        jobs.append({"name": job["name"], "latest_run_id": latest,
                     "events_run_id": expected.get(job["name"]),
                     "run_id_matches": latest == expected.get(job["name"]),
                     "inputs": sorted(d["name"] for d in job.get("inputs", [])),
                     "outputs": sorted(d["name"] for d in job.get("outputs", []))})
    write_json(out, {"url": url, "events": len(rows), "http_codes": codes, "jobs": jobs})
    return codes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Phát lại RunEvent vào Marquez")
    parser.add_argument("--events", type=Path, default=RESULTS / "lineage/full/events.jsonl")
    port = int(os.environ.get("LAB_PORT_BASE", 29200)) + 1
    parser.add_argument("--url", default=f"http://127.0.0.1:{port}/api/v1/lineage")
    parser.add_argument("--out", type=Path, default=RESULTS / "stretch/marquez_jobs.json")
    args = parser.parse_args()
    replay(args.events, args.url, args.out)
