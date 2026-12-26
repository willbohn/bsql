-- Snowflake variant and bind sample
SELECT
    "ORDER_ID",
    payload:customer.name AS customer_name,
    payload:"raw" AS raw_payload,
    payload:items[0].sku AS sku
FROM analytics.orders
WHERE account_id = ?
  AND region_id = :1
  AND created_at >= DATEADD('day', -7, CURRENT_TIMESTAMP());

SELECT 'O\'Reilly', 'it''s snowflake', $$
multi
line
$$ AS body;

SELECT parse_json('{"a": 1}')::variant AS v, key => value
FROM TABLE(FLATTEN(input => payload:items));
