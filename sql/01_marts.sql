-- =====================================================================
-- MARTS: views shaped for Power BI (star schema)
--   Retail dataset (India, INR):  dim_date, dim_customer, dim_product,
--                                 fact_sales (one row per order item),
--                                 fact_orders (one row per order)
--   Global dataset (USD):         global_sales
--   Pipeline health:              data_quality_report, reject_reasons, load_history
-- Views read from the staging and audit schemas, so they are always up to
-- date after each load. Run with:  python scripts/04_build_marts.py
-- =====================================================================

DROP VIEW IF EXISTS marts.fact_sales, marts.fact_orders, marts.dim_customer,
    marts.dim_product, marts.dim_date, marts.global_sales,
    marts.data_quality_report, marts.reject_reasons, marts.load_history CASCADE;


-- ---------- Calendar: one row per day across both datasets ----------
CREATE VIEW marts.dim_date AS
WITH bounds AS (
    SELECT MIN(d)::date AS first_day, MAX(d)::date AS last_day
    FROM (
        SELECT order_datetime AS d FROM staging.orders
        UNION ALL
        SELECT order_date FROM staging.ecommerce_retail_transactions_raw_clean
    ) all_dates
)
SELECT
    day::date                                  AS date,
    EXTRACT(YEAR FROM day)::int                AS year,
    EXTRACT(QUARTER FROM day)::int             AS quarter,
    'Q' || EXTRACT(QUARTER FROM day)::int      AS quarter_label,
    EXTRACT(MONTH FROM day)::int               AS month_number,
    TO_CHAR(day, 'Mon')                        AS month_name,
    DATE_TRUNC('month', day)::date             AS month_start,
    EXTRACT(ISODOW FROM day)::int              AS weekday_number,   -- 1 = Monday
    TO_CHAR(day, 'Dy')                         AS weekday_name,
    EXTRACT(ISODOW FROM day) IN (6, 7)         AS is_weekend
FROM bounds,
     GENERATE_SERIES(bounds.first_day, bounds.last_day, INTERVAL '1 day') AS day;


-- ---------- Customers (personal contact details left out on purpose) ----------
CREATE VIEW marts.dim_customer AS
SELECT
    customer_id,
    first_name || ' ' || last_name             AS customer_name,
    gender,
    age,
    CASE WHEN age < 25 THEN '18-24'
         WHEN age < 35 THEN '25-34'
         WHEN age < 45 THEN '35-44'
         WHEN age < 55 THEN '45-54'
         ELSE '55+' END                        AS age_band,
    city,
    state,
    preferred_language,
    signup_date::date                          AS signup_date,
    acquisition_channel,
    app_installed,
    email_verified,
    marketing_opt_in
FROM staging.customers;


-- ---------- Products ----------
CREATE VIEW marts.dim_product AS
SELECT
    product_id,
    sku,
    product_name,
    category,
    sub_category,
    brand,
    fulfilled_by,
    mrp,
    selling_price,
    cost_price,
    discount_pct,
    rating_avg,
    rating_count,
    stock_quantity,
    is_cod_available
FROM staging.products;


-- ---------- Sales: one row per order item ----------
-- line_total includes GST, so net sales = line_total - gst_amount.
CREATE VIEW marts.fact_sales AS
WITH item_returns AS (
    SELECT order_item_id,
           SUM(refund_amount)                  AS refund_amount,
           MIN(return_reason)                  AS return_reason
    FROM staging.returns
    GROUP BY order_item_id
)
SELECT
    oi.order_item_id,
    oi.order_id,
    o.customer_id,
    oi.product_id,
    o.order_datetime::date                     AS order_date,
    o.channel,
    o.payment_method,
    o.shipping_city,
    o.shipping_state,
    o.city_tier,
    o.delivery_type,
    o.order_status,
    oi.quantity,
    oi.mrp,
    oi.unit_price,
    oi.line_total                              AS gross_sales,
    oi.gst_amount,
    oi.line_total - oi.gst_amount              AS net_sales,
    p.cost_price * oi.quantity                 AS cost,
    oi.line_total - oi.gst_amount
        - p.cost_price * oi.quantity           AS gross_profit,
    (r.order_item_id IS NOT NULL)              AS is_returned,
    COALESCE(r.refund_amount, 0)               AS refund_amount,
    r.return_reason
FROM staging.order_items oi
JOIN staging.orders o        ON o.order_id = oi.order_id
LEFT JOIN staging.products p ON p.product_id = oi.product_id
LEFT JOIN item_returns r     ON r.order_item_id = oi.order_item_id;


-- ---------- Orders: one row per order, with delivery performance ----------
CREATE VIEW marts.fact_orders AS
SELECT
    order_id,
    customer_id,
    order_datetime::date                       AS order_date,
    EXTRACT(HOUR FROM order_datetime)::int     AS order_hour,
    channel,
    payment_method,
    shipping_city,
    shipping_state,
    city_tier,
    delivery_type,
    order_status,
    cancel_reason,
    num_items,
    subtotal,
    coupon_code,
    coupon_discount,
    shipping_fee,
    cod_fee,
    order_total,
    is_plus_order,
    is_gift,
    expected_delivery_date::date               AS expected_delivery_date,
    actual_delivery_date::date                 AS actual_delivery_date,
    actual_delivery_date::date - order_datetime::date      AS days_to_deliver,
    actual_delivery_date::date - expected_delivery_date::date AS days_late,
    CASE WHEN actual_delivery_date IS NULL THEN NULL
         ELSE actual_delivery_date::date <= expected_delivery_date::date
    END                                        AS delivered_on_time
FROM staging.orders;


-- ---------- Global sales (the cleaned messy dataset, USD) ----------
CREATE VIEW marts.global_sales AS
SELECT
    order_id,
    customer_id,
    order_date::date                           AS order_date,
    product_category,
    product_name,
    quantity,
    unit_price_usd,
    COALESCE(discount_percent, 0)              AS discount_percent,
    quantity * unit_price_usd                  AS gross_revenue_usd,
    ROUND((quantity * unit_price_usd
           * (1 - COALESCE(discount_percent, 0) / 100.0))::numeric, 2) AS net_revenue_usd,
    payment_method,
    COALESCE(shipping_city, 'Unknown')         AS shipping_city,
    country,
    order_status,
    customer_rating
FROM staging.ecommerce_retail_transactions_raw_clean;


-- ---------- Pipeline health (for the data-quality page) ----------
CREATE VIEW marts.data_quality_report AS
SELECT step_order, quality_check, rows
FROM audit.ecommerce_retail_transactions_raw_quality_report;

CREATE VIEW marts.reject_reasons AS
SELECT TRIM(reason)                            AS reject_reason,
       COUNT(*)                                AS rows_rejected
FROM audit.ecommerce_retail_transactions_raw_rejects,
     REGEXP_SPLIT_TO_TABLE(reject_reason, ';') AS reason
GROUP BY TRIM(reason);

CREATE VIEW marts.load_history AS
SELECT loaded_at, schema_name, table_name, rows_loaded, source_file
FROM audit.load_log;
