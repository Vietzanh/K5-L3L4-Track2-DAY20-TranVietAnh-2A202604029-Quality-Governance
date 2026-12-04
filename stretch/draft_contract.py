import argparse
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.contracts import load_contract
from lib.io import canonical, read_jsonl, write_json, write_text
from lib.llm import draft
from lib.paths import CONTRACTS, DATA, RESULTS
from stretch.draft_review import review


def run(out):
    """Nhận thư mục results cần ghi bản nháp, đối chiếu và usage.
    Trả danh sách vấn đề từ bản nháp so với hợp đồng chuẩn.
    Xử lý YAML sai hoặc YAML bọc trong code fence. Mặc định mock.
    Mẫu tối đa 50 lần nhận cho bản nháp mock có 4 sai lệch.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và B-M1 s97.
    """
    out = Path(out)
    # Chỉ gửi trường cấu trúc, bỏ delivery_note (văn bản tự do có thể chứa PII) và metadata lần nhận.
    fields = ("order_id", "customer_id", "status", "amount_vnd", "currency", "event_at")
    samples = []
    for row in read_jsonl(DATA / "integration/order_events.jsonl")[:50]:
        after = row.get("after") if isinstance(row, dict) else None
        if isinstance(after, dict):
            samples.append({key: after.get(key) for key in fields})
    messages = [
        {"role": "system", "content": (
            "Bạn soạn hợp đồng dữ liệu ODCS v3.2.0 dạng YAML thuần, không giải thích. Cấu trúc: "
            "apiVersion, kind: DataContract, id, version, schema: [{name, properties: [{name, "
            "logicalType, required, primaryKey, enum: [{value}], classification}]}].")},
        {"role": "user", "content": "Soạn hợp đồng cho bảng orders từ các bản ghi mẫu sau:\n"
                                    + canonical(samples)},
    ]
    reply = draft(messages, out)
    text = reply.strip()
    if text.startswith("```"):
        # Bỏ dòng mở ```yaml và dấu ``` đóng nếu mô hình bọc YAML trong code fence.
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    stretch_dir = out / "stretch"
    write_text(stretch_dir / "orders.draft.odcs.yaml", text)
    try:
        document = yaml.safe_load(text)
        if not isinstance(document, dict) or not isinstance(document.get("schema"), list):
            raise ValueError("Bản nháp không có schema")
        issues = review(document, load_contract(CONTRACTS / "orders.odcs.yaml"),
                        load_contract(CONTRACTS / "customers.odcs.yaml"))
    except (yaml.YAMLError, ValueError, KeyError, TypeError, IndexError, AttributeError):
        issues = ["INVALID_DRAFT"]
    write_json(stretch_dir / "draft_review.json", {"samples": len(samples), "issues": issues})
    return issues


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="So bản nháp ODCS với hợp đồng chuẩn")
    parser.add_argument("--out", type=Path, default=RESULTS)
    print("\n".join(run(parser.parse_args().out)))
