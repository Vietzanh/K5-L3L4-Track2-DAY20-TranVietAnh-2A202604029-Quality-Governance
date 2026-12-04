import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import duckdb
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.harness import ci_matrix
from lib.io import read_jsonl, read_yaml, write_json
from lib.paths import CONTRACTS, FIXTURES, RESULTS, ROOT, SCHEMAS


def run(out):
    """Nhận thư mục đích cho JUnit và JSON parity.
    Trả danh sách kết quả DCC và core theo ca, đồng thời ghi out/dcc_parity.json dạng
    {"cases": [{"case", "core", "breaking_exit", "ci_exit", ...}], "explanation": "..."}.
    Báo lỗi rõ nếu thiếu CLI. Ghi kết quả CLI kể cả khi phát hiện breaking.
    Ghi 3 ca đối chiếu cho 1 minor và 2 major.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch4 s38–s44.
    """
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cli = os.environ.get("LAB_DCC_BIN") or shutil.which("datacontract")
    if not cli or not Path(cli).is_file():
        raise RuntimeError("Không tìm thấy datacontract-cli. Cài datacontract-cli[duckdb]==1.2.12 "
                           "(xem docs/STRETCH.md mục S2) rồi đặt LAB_DCC_BIN hoặc thêm vào PATH.")
    fixture = FIXTURES / "cp3"
    base = CONTRACTS / "orders.odcs.yaml"
    rows = read_jsonl(fixture / "orders_v2.jsonl")
    cases = {"minor_rename": "minor_rename", "major_unapproved": "major", "major_approved": "major"}
    results = []
    with TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        core = ci_matrix(tmp / "core")
        # File DuckDB theo định dạng lưu trữ v1.4.0 để duckdb bản trong DCC đọc được.
        database = tmp / "orders.duckdb"
        con = duckdb.connect(str(database), config={"storage_compatibility_version": "v1.4.0"})
        try:
            con.execute("CREATE TABLE orders AS SELECT * FROM read_json_auto(?)",
                        [str(fixture / "orders_v2.jsonl")])
        finally:
            con.close()
        for case, candidate in cases.items():
            source = fixture / f"{candidate}.odcs.yaml"
            breaking = subprocess.run([cli, "breaking", str(base), str(source)],
                                      capture_output=True, text=True, encoding="utf-8", errors="replace")
            document = read_yaml(source)
            for server in document.get("servers", []):
                if server.get("server") == "lab":
                    server["database"] = database.as_posix()
            contract = tmp / f"{case}.odcs.yaml"
            contract.write_text(yaml.safe_dump(document, sort_keys=False, allow_unicode=True),
                                encoding="utf-8")
            junit = out / f"dcc_{case}.xml"
            ci = subprocess.run([cli, "ci", str(contract), "--server", "lab",
                                 "--json-schema", str(SCHEMAS / "odcs-3.2.0.json"),
                                 "--output", str(junit), "--output-format", "junit"],
                                capture_output=True, text=True, encoding="utf-8", errors="replace",
                                cwd=ROOT)
            results.append({
                "case": case, "candidate": source.name, "core": core[case].decision,
                "core_reason": core[case].reason, "breaking_exit": breaking.returncode,
                "ci_exit": ci.returncode, "junit": junit.name, "rows": len(rows),
                "breaking_output": breaking.stdout.strip()[-2000:],
            })
    explanation = (
        "datacontract-cli chỉ so cấu trúc/schema (breaking) và kiểm dữ liệu khớp hợp đồng (ci). "
        "Nó không biết registry phê duyệt của consumer, digest candidate hay migration, nên cùng "
        "một candidate 2.0.0 có thể đạt ở DCC nhưng bị cổng core chặn MISSING_CONSUMER_APPROVAL; "
        "ngược lại breaking của DCC báo khác biệt ở cả ca đã được phê duyệt. Cổng core là nơi "
        "quyết định công bố, DCC là bằng chứng kỹ thuật bổ sung.")
    write_json(out / "dcc_parity.json", {"cases": results, "explanation": explanation})
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Chạy so chéo datacontract-cli")
    parser.add_argument("--out", type=Path, default=RESULTS / "stretch")
    run(parser.parse_args().out)
