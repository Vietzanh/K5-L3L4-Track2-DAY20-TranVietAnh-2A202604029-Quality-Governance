# Báo cáo công bố orders

Trả lời năm câu R7 bằng kết quả của chính lần chạy đã nộp. Mỗi câu 3–6 câu văn, toàn báo cáo tối đa 2 trang. Nêu số đo hoặc ID, đường dẫn và cơ chế tạo kết quả.

Giữ các tiêu đề và viết câu trả lời ngay dưới dòng nguồn số liệu.

## R1 · Chất lượng và đối soát

Trên dữ liệu tích hợp, từng chiều có bao nhiêu đơn vị lỗi và action nào được áp dụng? Rule nào dùng `WARN` thay cho `HOLD`, và điều gì xảy ra nếu đổi mức? Vì sao Gold so theo nhóm? Dẫn chênh lệch O-1042.

Nguồn số liệu: `results/quality.json` (khóa `integration`), `results/integration.json`, `results/gate.json` (`hold.order_diffs`).

Trên lô tích hợp (`results/integration.json`, 4262 envelope), Q01 accuracy có 32/4054 khóa `order_id/source_seq` lỗi → `HOLD`; Q02 consistency 8/2000 đơn tại cutoff → `HOLD`; Q03 completeness 9/4252 lần nhận → `QUARANTINE`; Q04 validity 27/4252 → `QUARANTINE`; Q05 uniqueness 162/4090 khóa → `WARN`; Q06 timeliness 60/4252 (đạt 98,6 % ≥ ngưỡng 95) → `PASS`. Lô thô vì thế có `naive_decision = HOLD`, và chỉ sau khi cách ly 107 hàng theo `(rule_id, run_id)` (`quarantine_by_rule`: BRONZE_ENVELOPE 10, Q01 20, Q02 17, Q03 9, Q04 27, SILVER_CONFLICT 24) và gỡ 150 replay thì `silver_decision = PUBLISH` với 1630 hàng Gold, 358.429.000 VND trong 42 nhóm. Q05 và Q06 dùng `WARN` vì trùng khóa được Silver khử idempotent và nhận trễ không làm sai số tiền; nếu nâng chúng lên `HOLD`, 162 khóa replay hợp lệ sẽ chặn cả lô dù Gold đúng, còn nếu hạ Q01 xuống `WARN` thì tiền sai lệch so với ledger sẽ lọt lên dashboard. Gold so theo nhóm `(cutoff_utc, order_date_utc, region, currency)` vì đó là grain mà consumer đọc, và so từng nhóm (không chỉ tổng lô) để việc dịch 1 VND giữa hai nhóm không bị tổng che mất. Ca hold trong `results/gate.json` cho thấy nhóm NORTH ngày 2026-12-03 lệch 460.000 → 700.000 VND, truy xuống `order_diffs` là O-1042 có `silver_vnd = 240000` nhưng `candidate_vnd = 480000` (cộng lặp replay), nên `reason = GROUP_MISMATCH` và con trỏ giữ `gold-prev`.

## R2 · Nguồn đối chứng

Chỉ ra một đơn cụ thể bị Q01 bắt nhưng qua Q04. Vì sao validity chưa đủ để bảo đảm accuracy và hệ thật cần nguồn đối chứng gì?

Nguồn số liệu: `results/quarantine.jsonl` (dòng `rule_id` = `Q01`), `data/integration/order_events.jsonl` (đọc dòng theo `raw_ref`), `data/integration/payments_ledger.csv`.

Dòng quarantine `rule_id = Q01`, `ingest_id = orders:0:816`, `code = ACCURACY_MISMATCH`, `raw_ref = order_events.jsonl#L817` trỏ tới đơn O-00141, `source_seq = 2`, `status = paid`, `amount_vnd = 261500`. Ledger `payments_ledger.csv` có cùng khóa `(O-00141, 2)` với `amount_vnd = 261000`, nên Q01 (LEFT JOIN ledger theo `(order_id, source_seq)`, so `IS DISTINCT FROM`) bắt lệch 500 VND. Cũng giá trị đó qua Q04 vì 261500 là số nguyên kiểu gốc, không âm và `paid` nằm trong miền trạng thái, và `orders:0:816` không có dòng Q04 nào. Validity chỉ kiểm giá trị có "hình dạng" hợp lệ, không thể biết giá trị đó có đúng với sự thật hay không; accuracy cần một nguồn độc lập với producer. Hệ thật cần sổ cái thanh toán từ cổng thanh toán/kế toán (đối soát theo mã giao dịch và lần ghi), cùng snapshot trạng thái đơn từ hệ OMS tại cùng cutoff cho Q02.

## R3 · Hợp đồng và RACI

Giải thích ba kết quả bằng reason trong JUnit. Đề xuất version, thời gian giữ song song hai cột và người duyệt khi đổi `status` sang `order_status`. Ghi một dòng RACI từ ownership, có đúng một A. Nếu làm S2, đối chiếu với datacontract-cli.

Nguồn số liệu: `results/ci/results.xml`, `results/ci/summary.json`, `contracts/ownership.yaml`.

`results/ci/results.xml` có 3 testcase, 2 failure. `minor_rename` → `BREAKING_REQUIRES_MAJOR / SKIPPED`: `summary.json` ghi hai thay đổi `status REMOVE BREAKING` và `order_status ADD BREAKING` (cột required mới), nên bump tối thiểu là major mà candidate chỉ lên 1.5.0; cổng dừng trước khi chạy fixture. `major_unapproved` → `MISSING_CONSUMER_APPROVAL / SKIPPED`: đã lên 2.0.0 nhưng registry phê duyệt trong base rỗng, không phủ ba consumer bắt buộc. `major_approved` → `MIGRATION_VERIFIED / PASS`: cả ba consumer `revenue_dashboard`, `cancel_training_set`, `orders_agent` duyệt đúng `to_version = 2.0.0` và SHA-256 của chính tệp candidate, migration alias `status → order_status` khớp và fixture `orders_v2.jsonl` đạt. Đề xuất: phát hành `orders` 2.0.0, trong thời gian chuyển tiếp giữ song song `status` (deprecated) và `order_status` qua một bản 1.x minor (cột mới optional), đề xuất khoảng 30 ngày hoặc ít nhất hai chu kỳ phát hành của consumer chậm nhất; mốc cụ thể do owner chốt với các consumer. Người duyệt là `orders_owner` (A), cùng phê duyệt của ba consumer. Dòng RACI: *Đổi `status` → `order_status`: A = `orders_owner`; R = `orders_steward`, `platform_custodian`; C = `privacy_officer`, `revenue_dashboard`, `cancel_training_set`, `orders_agent`.* Cơ chế này được kiểm bằng S10: `validate_raci` xác nhận đúng một A là `orders_owner`, và sự cố SEV1 INC-20 cho người quyết định `orders_owner`, người duyệt ngoại lệ `data_council`, hạn phản hồi 2026-12-04T07:40:00Z, chỉ thông báo `cancel_training_set` (consumer đọc cột bị ảnh hưởng). Đối chiếu S2 (`results/stretch/dcc_parity.json`): datacontract-cli 1.2.12 trả `breaking` = 1 và `ci` = 0 (17/17 kiểm tra dữ liệu đạt) ở cả ba ca, trong khi cổng core cho BLOCK, BLOCK, PASS; DCC chỉ thấy cấu trúc và dữ liệu, không biết registry phê duyệt, digest candidate hay migration, nên không thể thay cổng phê duyệt.

## R4 · Lineage và độ phủ

Nêu run ID thật của `normalize_orders` và đường tới `serving.orders_agent/order_status`. Coverage 2/3 cho phép kết luận gì về view và cần sự kiện nào để xác nhận?

Nguồn số liệu: `results/lineage/deck/events.jsonl`, `results/lineage/deck/impact.json`, `results/lineage/full/impact.json`.

Trong ca deck, `normalize_orders` có runId `7924f02e-8cad-5692-bb04-7b3993fccb16` (uuid5 tất định theo batch/job, cũng là `_ol_run_id` trên các hàng Silver), input `bronze.order_events` mang facet `version = delta:14` từ manifest Day 19. Đường cột là `source.orders/status → bronze.order_events/after.status → silver.orders/status → serving.orders_agent/order_status`; `graph.mmd` chỉ vẽ hai cạnh sau vì chỉ chúng được quan sát từ run có đúng `START` rồi `COMPLETE`. Coverage 2/3 nghĩa là cạnh `source.orders/status → bronze.order_events/after.status` chưa có sự kiện, nên từ nguồn chỉ có thể kết luận `POSSIBLE_IMPACT` cho view, trong khi truy từ Bronze thì `CONFIRMED_IMPACT` (`from_bronze` trong `impact.json`). Để xác nhận cần RunEvent `START`/`COMPLETE` của job `ingest_orders` có `columnLineage` cho `after.status`; ca full bổ sung đúng sự kiện đó (runId `9b7f7fdf-d7fc-4ad5-8d52-652cb5c1ad15`), đạt 3/3 và mọi mục `from_source` thành `CONFIRMED_IMPACT`. Ở ca hold, `publish_gold` phát `FAIL` với output rỗng nên không tạo cạnh Gold.

## R5 · Quyền đọc và lưu giữ

Đối chiếu một allow và một deny theo request ID. Nêu một ca detector báo nhầm hoặc bỏ sót, hoặc ghi rõ kết quả quan sát nếu không có lỗi. Nhãn hợp đồng bảo vệ gì khi detector bỏ sót? Dựa trên Luật 91/2025/QH15 và Nghị định 356/2025/NĐ-CP, trường nào cần bảo vệ, view đáp ứng đến đâu và đề xuất giữ quarantine bao lâu? Dẫn điều khoản theo [LEGAL_NOTES](../docs/LEGAL_NOTES.md).

Nguồn số liệu: `results/audit.jsonl`, `results/access.json`, `results/pii.json` (`errors`), `docs/LEGAL_NOTES.md`.

`req-01` (agent_north, read, orders_agent, NORTH) nhận `ALLOW / ALLOW_REGION`, 1 lượt SQL tham số hóa với vùng lấy từ registry, trả 1 hàng O-1042 240.000 VND, `masked_email = n***@orders.invalid`, ghi chú `Gọi [PHONE] trước khi giao.`. `req-03` (agent_north xin SOUTH) nhận `DENY / REGION_DENIED`, `row_count = 0` và `sql_calls = 0` trong `results/access.json`; toàn ma trận có 2 allow, 6 deny, mỗi request một dòng audit có mã lý do. Trên 120 câu công khai, `results/pii.json` có tp 78, fp 0, fn 0 (precision = recall = 1,0, `errors` rỗng), nên không quan sát thấy ca báo nhầm hay bỏ sót. Dù vậy detector không nhận ra họ tên, nên nhãn `restricted` trong `customers.odcs.yaml` cho `full_name`, `email`, `phone`, `national_id` (cột chưa nhãn mặc định restricted) mới là lớp bảo vệ chính: view không chiếu các cột này, chỉ trả email đã che. Theo Luật 91/2025/QH15 Điều 2 khoản 1 và Nghị định 356/2025/NĐ-CP Điều 3 khoản 1, 7, 11, họ tên, điện thoại, số định danh và email (cùng `customer_id` vì liên kết được với người) cần bảo vệ; view đáp ứng nguyên tắc đúng mục đích và tối thiểu hóa (Luật 91 Điều 3 khoản 2–4) qua projection, lọc vùng và che, nhưng email đã che và mã đơn vẫn có thể hỗ trợ liên kết nên chưa phải khử nhận dạng theo Điều 2 khoản 11. Đề xuất giữ quarantine tối đa 30 ngày cho đối soát và phát lại rồi xóa an toàn (Luật 91 Điều 14 khoản 1, 3; NĐ 356 Điều 9 khoản 2 điểm b–c); thời hạn và ngoại lệ lưu giữ bắt buộc cần bộ phận pháp chế xác nhận.
