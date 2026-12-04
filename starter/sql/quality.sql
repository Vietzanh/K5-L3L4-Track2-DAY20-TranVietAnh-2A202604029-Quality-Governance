-- Q01
SELECT e.unit_id FROM scope e
LEFT JOIN ledger l USING (order_id, source_seq)
-- Thiếu dòng ledger cùng khóa, hoặc số tiền khác ledger (kể cả NULL ở một phía).
WHERE l.order_id IS NULL OR e.amount_vnd IS DISTINCT FROM l.amount_vnd
-- Q02
SELECT e.unit_id FROM scope e
LEFT JOIN status_snapshot s USING (order_id, cutoff_utc)
-- Thiếu dòng snapshot tại cùng cutoff, hoặc trạng thái khác snapshot.
WHERE s.order_id IS NULL OR e.status IS DISTINCT FROM s.status
-- Q03
SELECT unit_id FROM scope
-- NULL hoặc chỉ gồm ký tự trắng (dấu cách, tab, xuống dòng...).
WHERE customer_id IS NULL OR regexp_full_match(customer_id, '\s*')
-- Q04
SELECT unit_id FROM scope
-- Kiểu gốc không phải số nguyên, số tiền NULL/âm, trạng thái NULL hoặc ngoài miền.
WHERE amount_is_integer IS NOT TRUE
   OR amount_vnd IS NULL OR amount_vnd < 0
   OR status IS NULL OR status NOT IN ('pending', 'paid', 'cancelled', 'refunded')
-- Q05
SELECT unit_id FROM scope
GROUP BY order_id, source_seq, unit_id
-- Khóa nguồn xuất hiện nhiều hơn một hàng; mỗi khóa tính một lần.
HAVING count(*) > 1
-- Q06
SELECT unit_id FROM scope
-- Độ trễ nhận âm (nhận trước khi phát sinh) hoặc vượt 300 giây.
WHERE ingest_ts IS NULL OR event_at IS NULL
   OR ingest_ts < event_at
   OR ingest_ts > event_at + INTERVAL 300 SECOND
