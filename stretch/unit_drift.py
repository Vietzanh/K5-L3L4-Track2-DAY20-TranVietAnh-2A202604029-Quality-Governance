import statistics


def classify_unit_change(base_props: list, candidate_props: list) -> list:
    """Nhận danh sách property ODCS của bản base và candidate.
    Đơn vị nằm trong customProperties với property == "unit" (ODCS 3.x không có trường unit cho cột).
    Trả [{"column", "from", "to", "change": "major"}] cho mỗi cột có mặt ở cả hai bản mà đơn vị khác nhau,
    sắp theo tên cột. Kiểu dữ liệu giữ nguyên vẫn là major vì ý nghĩa giá trị đổi (km → m).

    Khi bị kẹt, xem Track 5 Ngày 4, tình huống km → m.
    """
    def units(props):
        found = {}
        for prop in props:
            for custom in prop.get("customProperties") or []:
                if custom.get("property") == "unit":
                    found[prop["name"]] = custom.get("value")
        return found

    old, new = units(base_props), units(candidate_props)
    old_names = {prop["name"] for prop in base_props}
    new_names = {prop["name"] for prop in candidate_props}
    changes = []
    for column in sorted(old_names & new_names):
        if old.get(column) != new.get(column):
            # Kiểu giữ nguyên nhưng ý nghĩa giá trị đổi: consumer đọc sai mà không lỗi.
            changes.append({"column": column, "from": old.get(column), "to": new.get(column),
                            "change": "major"})
    return changes


def unit_drift_check(baseline: list, observed: list, low: float = 0.5, high: float = 2.0) -> dict:
    """So trung vị quan sát với trung vị nền của cùng cột.
    Trả {"median_ratio": float làm tròn 3 chữ số hoặc None, "action": "PASS" | "BLOCK" | "NO_DATA"}.
    Danh sách rỗng hoặc trung vị nền bằng 0 cho NO_DATA. Tỷ lệ ngoài [low, high] cho BLOCK.
    """
    if not baseline or not observed:
        return {"median_ratio": None, "action": "NO_DATA"}
    base_median = statistics.median(baseline)
    if base_median == 0:
        return {"median_ratio": None, "action": "NO_DATA"}
    ratio = statistics.median(observed) / base_median
    action = "PASS" if low <= ratio <= high else "BLOCK"
    return {"median_ratio": round(ratio, 3), "action": action}
