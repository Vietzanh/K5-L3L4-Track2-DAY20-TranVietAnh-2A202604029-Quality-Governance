CREATE OR REPLACE VIEW serving.orders_agent AS
SELECT o.order_id, c.region, o.status AS order_status, o.amount_vnd,
       -- Che email: ký tự đầu + ***@ + tên miền; giá trị không đúng dạng thì trả NULL, không lộ thô.
       CASE WHEN c.email IS NOT NULL AND length(c.email) - length(replace(c.email, '@', '')) = 1
                 AND position('@' IN c.email) > 1
            THEN left(c.email, 1) || '***@' || split_part(c.email, '@', 2)
       END AS masked_email,
       o.delivery_note AS delivery_note
FROM silver.orders o
JOIN customers c USING (customer_id)
