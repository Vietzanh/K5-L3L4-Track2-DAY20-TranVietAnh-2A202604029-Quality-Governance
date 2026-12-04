# Tổng quan Lab Track 2 · Day 20: Data Contracts, Quality, Lineage & Governance

## 1. Mục đích của bài lab

Câu hỏi trung tâm: **bảng `orders` đã đủ tin cậy để công bố chưa? Nếu chưa thì ai biết, ai bị ảnh hưởng, và ai được phép đọc?**

Bối cảnh (hư cấu): một nhà phân phối thiết bị văn phòng cần công bố bảng `orders` cho dashboard, tập huấn luyện ML và agent hỗ trợ khách hàng. Có hai sự cố:
- Đơn **O-1042** bị nhận lại ở cùng offset (at-least-once delivery) nên bị cộng lặp thành 480.000 VND.
- Producer muốn đổi cột `status`, trong khi các consumer đang đọc cột này.

Day 18 đã đưa dữ liệu CDC vào, Day 19 đã dựng Bronze/Silver/Gold. Day 20 trả lời các câu hỏi còn lại: **khi nào được công bố, ai bị ảnh hưởng khi hợp đồng thay đổi, và ai được đọc dữ liệu cá nhân**.

Sau bài lab, người học làm được:
- Đo **sáu chiều chất lượng** với đúng grain, mẫu số và nguồn đối chứng, đồng thời phân biệt `NO_DATA` với `PASS`.
- **Giữ con trỏ Gold** ở bản trước khi đối soát lệch, và cách ly hàng lỗi theo `(rule_id, run_id)`.
- Phân loại thay đổi hợp đồng **ODCS 3.2.0** (minor/major), và chặn thay đổi major trong **CI** khi chưa có phê duyệt gắn với đúng tệp candidate.
- Phát **OpenLineage RunEvent 2-0-2** kèm column lineage 1-2-0, truy tác động ở cấp cột và đo độ phủ lineage.
- Phân loại **dữ liệu cá nhân** theo Nghị định 356/2025/NĐ-CP, lọc dữ liệu theo vùng, che trường và kiểm quyền đọc qua một **PDP có audit**, mặc định từ chối.

Môi trường: Python và DuckDB nhúng chạy cục bộ ở chế độ mock, dữ liệu tổng hợp, không cần Docker hay API key (trừ một số stretch).

## 2. Các phần của bài lab và mục đích từng phần

| Mốc | Nội dung | Mục đích | Tệp học viên làm | Lệnh tự kiểm |
|---|---|---|---|---|
| **CP0**, trước buổi | Cài đặt, preflight, chạy baseline | Thấy tận mắt lỗi cộng lặp O-1042 do at-least-once, làm động lực cho cả bài | (chỉ chạy lệnh) → `results/{preflight,baseline}.json` | `python run.py preflight`, `python run.py baseline` |
| **CP1**, 25′ | Sáu phép đo chất lượng Q01–Q06 (completeness, uniqueness, validity, reconciliation với sổ cái thanh toán…), tổng hợp severity → action | Hiểu grain, mẫu số, nguồn đối chứng, và vì sao mẫu số rỗng phải là `NO_DATA` chứ không phải `PASS` | `starter/sql/quality.sql`, `starter/quality.py` | `python run.py check CP1` |
| **CP2**, 40′ | Ba cổng trước Gold: kiểm envelope ở Bronze, replay/dedup và xung đột ở Silver, đối soát ở Gold; quyết định publish/quarantine/hold | Không chắc thì giữ: lệch đối soát ở bất kỳ nhóm nào thì con trỏ Gold vẫn ở `gold-prev`; dedup idempotent; cách ly hàng lỗi | `starter/gates.py` | `python run.py check CP2`, `python run.py run --case hold --out .work/cp2-hold` (trả 2) |
| **CP3**, 35′ | Contract CI: so hợp đồng ODCS base và candidate, phân loại thay đổi, quyết định semver bump, xuất JUnit và mã thoát | Thay đổi breaking cần bump major và phê duyệt gắn đúng tệp candidate; CI tự chặn | `starter/contract_ci.py`, bước CP3 trong `.github/workflows/contracts.yml` | `python run.py check CP3`, `python run.py ci-matrix --out .work/ci` (BLOCK, BLOCK, PASS) |
| **CP4**, 30′ | Lineage: lắp OpenLineage RunEvent (job/dataset/parent/root facet), column lineage, độ phủ (deck 2/3, full 3/3), phân tích tác động hai mức | Biết thay đổi một cột thì consumer nào bị ảnh hưởng; cạnh thiếu nghĩa là bất định; run lỗi không tạo cạnh | `starter/lineage.py` | `python run.py check CP4` |
| **CP5**, 40′ | Governance: phát hiện PII, gắn nhãn phân loại cột, view lọc theo vùng có che trường, PDP quyết định allow/deny kèm audit | Least privilege, purpose limitation, mặc định từ chối, deny thì không chạy SQL, không để PII thô lọt ra | `starter/governance.py`, `starter/sql/orders_agent.sql`, nhãn trong `contracts/customers.odcs.yaml` | `python run.py check CP5` (2 allow, 6 deny, 0 SQL khi deny) |
| **CP6**, 20′ | Chạy lại toàn bộ, chấm điểm công khai, viết báo cáo, tự kiểm bài nộp | Gắn bằng chứng trong `results/` với đúng commit nộp | `submission/REPORT.md`, `submission/REFLECTION.md` | `python run.py all`, `python evaluate.py`, `python run.py submit-check`, `python -m labkit` |
| **S1–S14** (tùy chọn, +10 điểm) | Great Expectations, datacontract-cli, OPA, Marquez, Airflow 3, MLflow 3, Prometheus, retention theo Luật 91/2025/QH15 và NĐ 356/2025/NĐ-CP | Nối các khái niệm của lab với công cụ thực tế | Xem `docs/STRETCH.md` | |

Thứ tự ưu tiên khi bị chậm: CP1 → CP2 → CP3 → CP5 → CP4. Mỗi mốc có fixture riêng nên có thể làm độc lập.

## 3. Những gì đã thực hiện

Bài làm có sự hỗ trợ của AI (Claude Code), theo thông báo cho phép của giảng viên; mức dùng AI được khai báo trong `submission/REFLECTION.md`.

| Mốc | Trạng thái | Đã làm gì | Bằng chứng |
|---|---|---|---|
| CP0 | ✅ | Tạo `.venv`, cài gói theo phiên bản ghim, chạy preflight và baseline: Gold "ngây thơ" cộng O-1042 thành 480.000 VND | `results/preflight.json`, `results/baseline.json` |
| CP1 | ✅ 13/13 test | Viết 6 truy vấn Q01–Q06 trong `quality.sql`: đối soát ledger/snapshot bằng LEFT JOIN + `IS DISTINCT FROM` (thiếu dòng đối chứng cũng là lỗi), ký tự trắng bằng regex `\s*`, kiểm cờ kiểu gốc `amount_is_integer`, đếm khóa trùng, biên trễ 0–300 s. `summarize_rule` khử trùng ID, `NO_DATA` khi mẫu số 0, so ngưỡng bằng nhân chéo; `decide_action` chọn mức nặng nhất PASS < WARN < QUARANTINE < HOLD | `results/quality.json` |
| CP2 | ✅ 12/12 test | `validate_envelope` kiểm 7 mã lỗi theo đúng thứ tự (loại boolean khỏi `source_seq`); `deduplicate` gom theo `(order_id, source_seq)`: khác payload thì cách ly cả nhóm, cùng payload thì giữ lần nhận sớm nhất `(ingest_ts, ingest_id)`; `reconcile` trả HOLD theo thứ tự UPSTREAM_HOLD → EMPTY_SILVER → GROUP_MISMATCH, còn lại PUBLISH | `results/gate.json` (ca hold giữ `gold-prev`, mã thoát 2), `results/integration.json`, `results/quarantine.jsonl` |
| CP3 | ✅ 16/16 test | `classify_changes` so cột chung (kiểu, required, enum, mô tả, classification) và khóa chính; `required_bump`; `contract_gate` kiểm lần lượt version → phê duyệt gắn SHA-256 candidate → migration → fixture. Thêm bước CI chạy CLI tin cậy trong `base/`, đọc candidate từ `../head/` | `results/ci/results.xml` (BLOCK, BLOCK, PASS), `.github/workflows/contracts.yml` |
| CP4 | ✅ 8/8 test | `build_run_event` chỉ gắn output + `columnLineage` khi COMPLETE; `trace_impact` chỉ nhận run có đúng START → COMPLETE cùng job, khử cạnh trùng, tính coverage và phân CONFIRMED/POSSIBLE_IMPACT bằng hai lượt BFS | `results/lineage/{deck,full,hold}/` (deck 2/3, full 3/3) |
| CP5 | ✅ 10/10 test | Regex email, di động VN, CCCD (kiểm mã tỉnh) với lookaround để lấy span độc lập (precision = recall = 1,0); `classify_columns`; PDP `decide` từ chối mặc định theo 5 lý do; PEP `read_orders` không chạy SQL khi deny; view che email `n***@domain`; gắn nhãn cột trong `customers.odcs.yaml` theo `docs/POLICY.md` | `results/pii.json`, `results/access.json` (2 allow / 6 deny), `results/audit.jsonl` |
| CP6 | ✅ | `run.py test` 88 passed (26 stretch skipped), `run.py all` trả 0, `evaluate.py` **điểm D 85/85**, `submit-check` và `labkit` báo sẵn sàng nộp; viết `REPORT.md` (R1–R5) và `REFLECTION.md` | `results/score_public.json`, `submission/` |
| S1 | ✅ | GX 1.25.0 Checkpoint (pandas datasource → asset → batch → suite → ValidationDefinition) cho Q03–Q05 | `tests/stretch/test_s1_gx.py` |
| S2 | ✅ | Chạy datacontract-cli 1.2.12 `breaking` và `ci --output-format junit` trên 3 ca CP3 với file DuckDB định dạng v1.4.0 | `results/stretch/dcc_parity.json`, `dcc_*.xml` |
| S3 | ✅ | Rego từ chối mặc định, mã lý do theo thứ tự như PDP; `opa test` 6/6, khớp PDP 20/20 input | `policy/orders_authz.rego` |
| S4 | ✅ | Phát lại 8 RunEvent ca full vào Marquez 0.51.1 (8 × HTTP 201), run ID 4 job khớp `events.jsonl` | `results/stretch/marquez_jobs.json` |
| S5 | ✅ | Nháp ODCS từ 50 lần nhận (bỏ `delivery_note`), rà soát ra đủ 4 sai lệch, bản nháp hỏng → `INVALID_DRAFT` | `results/stretch/{orders.draft.odcs.yaml,draft_review.json}`, `results/llm_usage.jsonl` |
| S6 | ✅ | Năm tín hiệu quan sát: volume, freshness, dải nền ±3σ, phân phối, SLO (so biên bằng `Fraction`) | `tests/stretch/test_s6_s8.py` |
| S7 | ✅ | Cổng tập huấn luyện: feature đến sau mốc dự báo và đơn bị chia nhiều split → HOLD | như trên |
| S8 | ✅ | Kế hoạch xóa theo BFS lineage: delete / retain_legal_hold / escalate kèm audit | `results/stretch/erasure_plan.json` |
| S9 | ✅ | Đổi đơn vị km → m là major; trung vị lệch ×1000 → BLOCK | `tests/stretch/test_s9_s10.py` |
| S10 | ✅ | Kiểm RACI một A, leo thang sự cố theo severity, hạn phản hồi, consumer cần báo | như trên, dùng trong REPORT R3 |
| S11 | ✅ | RunEvent kiểu Airflow 3 (DAG/task, ParentRunFacet, JobTypeJobFacet), suy đồ thị task | `tests/stretch/test_s11_s14.py` |
| S12 | ✅ | Chỉ huấn luyện từ Gold đã PUBLISH; tag `lineage.*`, dataset digest, facet `mlflow`; round-trip MLflow sqlite | như trên |
| S13 | ✅ | Text exposition Prometheus 0.0.4 viết tay, thoát nhãn, không NaN, mốc thành công chỉ khi PASS/WARN | như trên |
| S14 | ✅ | Retention từ `slaProperties`, kế hoạch keep/purge/legal hold, hồ sơ vi phạm ≥ 5 năm, hạn DSAR | như trên |

Điểm cộng tối đa là +10; S5–S14 đã đủ vượt trần, S1–S4 làm thêm để đối chiếu với công cụ thật.
