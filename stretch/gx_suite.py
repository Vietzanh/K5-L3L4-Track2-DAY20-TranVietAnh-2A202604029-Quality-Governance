from lib.db import STATUSES


def _frame(rows):
    import pandas as pd

    records = []
    for row in rows:
        amount = row.get("amount_vnd")
        # Giữ kiểu gốc như harness: chuỗi "240000" hay số thực không phải số nguyên VND hợp lệ.
        integer = type(amount) is int and -(2**63) <= amount < 2**63
        records.append({
            "order_id": row.get("order_id"), "source_seq": row.get("source_seq"),
            "customer_id": row.get("customer_id"), "status": row.get("status"),
            "amount_vnd": amount if integer else None, "amount_is_integer": integer,
        })
    return pd.DataFrame.from_records(records, columns=[
        "order_id", "source_seq", "customer_id", "status", "amount_vnd", "amount_is_integer"])


def check(rows):
    """Nhận các hàng mẫu trong phạm vi Q03–Q05.
    Trả success boolean của GX Checkpoint.
    Xét cả số tiền sai kiểu và khóa ghép.
    Hai hàng trùng một khóa tạo 1 nhóm lỗi.

    Khi bị kẹt, xem docs/PSEUDOCODE.md và Ch3 s20–s31.
    """
    import great_expectations as gx
    import great_expectations.expectations as gxe

    context = gx.get_context(mode="ephemeral")
    source = context.data_sources.add_pandas("orders_source")
    asset = source.add_dataframe_asset("orders_scope")
    batch = asset.add_batch_definition_whole_dataframe("whole_batch")
    suite = context.suites.add(gx.ExpectationSuite(name="q03_q05"))
    # Q03 completeness: customer_id không NULL, không chỉ gồm ký tự trắng.
    suite.add_expectation(gxe.ExpectColumnValuesToNotBeNull(column="customer_id"))
    suite.add_expectation(gxe.ExpectColumnValuesToNotMatchRegex(column="customer_id", regex=r"^\s*$"))
    # Q04 validity: kiểu gốc là số nguyên, không âm, trạng thái trong miền.
    suite.add_expectation(gxe.ExpectColumnValuesToBeInSet(column="amount_is_integer", value_set=[True]))
    suite.add_expectation(gxe.ExpectColumnValuesToNotBeNull(column="amount_vnd"))
    suite.add_expectation(gxe.ExpectColumnValuesToBeBetween(column="amount_vnd", min_value=0))
    suite.add_expectation(gxe.ExpectColumnValuesToNotBeNull(column="status"))
    suite.add_expectation(gxe.ExpectColumnValuesToBeInSet(column="status", value_set=list(STATUSES)))
    # Q05 uniqueness: khóa ghép (order_id, source_seq) không lặp.
    suite.add_expectation(gxe.ExpectCompoundColumnsToBeUnique(column_list=["order_id", "source_seq"]))
    validation = context.validation_definitions.add(
        gx.ValidationDefinition(name="q03_q05_validation", data=batch, suite=suite))
    checkpoint = context.checkpoints.add(
        gx.Checkpoint(name="q03_q05_checkpoint", validation_definitions=[validation]))
    result = checkpoint.run(batch_parameters={"dataframe": _frame(rows)})
    return bool(result.success)
