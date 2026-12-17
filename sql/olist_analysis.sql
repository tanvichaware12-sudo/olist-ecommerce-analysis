-- =============================================================
-- Olist E-Commerce: Delivery Performance & Customer Satisfaction (MySQL 8)
-- Business question: Do late deliveries hurt reviews, and where should Olist fix delivery first?
-- Input: the 4 sql_*.csv files in data/clean (made by python/olist_analysis.py)
-- =============================================================

-- -------------------------------------------------------------
-- PART 1: SETUP (run ONCE, then switch these lines off with --)
-- -------------------------------------------------------------
CREATE DATABASE IF NOT EXISTS olist;
USE olist;

CREATE TABLE IF NOT EXISTS customers (
    customer_id         VARCHAR(32) PRIMARY KEY,
    customer_unique_id  VARCHAR(32),
    customer_city       VARCHAR(60),
    customer_state      CHAR(2)
);

CREATE TABLE IF NOT EXISTS orders (
    order_id                       VARCHAR(32) PRIMARY KEY,
    customer_id                    VARCHAR(32),
    order_status                   VARCHAR(20),
    order_purchase_timestamp       DATETIME,
    order_delivered_customer_date  DATETIME NULL,
    order_estimated_delivery_date  DATETIME
);

CREATE TABLE IF NOT EXISTS order_items (
    order_id       VARCHAR(32),
    order_item_id  INT,
    product_id     VARCHAR(32),
    seller_id      VARCHAR(32),
    price          DECIMAL(10,2),
    freight_value  DECIMAL(10,2),
    PRIMARY KEY (order_id, order_item_id)
);

CREATE TABLE IF NOT EXISTS reviews (
    order_id      VARCHAR(32) PRIMARY KEY,
    review_score  TINYINT
);

-- ---- Load the data (fast: ~100,000 rows in seconds) ----
-- The Import Wizard is too slow for this size. Use LOAD DATA instead:
--   1. In MySQL Workbench: Database > Manage Connections > your connection >
--      Advanced > Others box, add:  OPT_LOCAL_INFILE=1   then reconnect.
--   2. Run:  SET GLOBAL local_infile = 1;
--   3. Change C:/path/to/ below to YOUR folder (use forward slashes / ).

LOAD DATA LOCAL INFILE 'C:/path/to/olist-ecommerce-analysis/data/clean/sql_customers.csv'
INTO TABLE customers FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n' IGNORE 1 ROWS;

LOAD DATA LOCAL INFILE 'C:/path/to/olist-ecommerce-analysis/data/clean/sql_orders.csv'
INTO TABLE orders FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n' IGNORE 1 ROWS
(order_id, customer_id, order_status, @purchase, @delivered, @estimated)
SET order_purchase_timestamp      = NULLIF(@purchase, ''),
    order_delivered_customer_date = NULLIF(@delivered, ''),
    order_estimated_delivery_date = NULLIF(@estimated, '');

LOAD DATA LOCAL INFILE 'C:/path/to/olist-ecommerce-analysis/data/clean/sql_order_items.csv'
INTO TABLE order_items FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n' IGNORE 1 ROWS;

LOAD DATA LOCAL INFILE 'C:/path/to/olist-ecommerce-analysis/data/clean/sql_reviews.csv'
INTO TABLE reviews FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\n' IGNORE 1 ROWS;

-- Check: customers 99441 | orders 99441 | order_items 112650 | reviews 99441
SELECT 'customers' AS tbl, COUNT(*) AS row_count FROM customers
UNION ALL SELECT 'orders', COUNT(*) FROM orders
UNION ALL SELECT 'order_items', COUNT(*) FROM order_items
UNION ALL SELECT 'reviews', COUNT(*) FROM reviews;


-- -------------------------------------------------------------
-- PART 2: ANALYSIS (run one query at a time with Ctrl + Enter)
-- -------------------------------------------------------------

-- Q1. Orders by status
SELECT order_status, COUNT(*) AS orders,
       ROUND(100 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct
FROM orders
GROUP BY order_status
ORDER BY orders DESC;

-- Q2. Overall KPIs for delivered orders (JOIN orders + items + reviews)
WITH order_totals AS (
    SELECT order_id, SUM(price) AS revenue, SUM(price + freight_value) AS order_value
    FROM order_items
    GROUP BY order_id
)
SELECT
    COUNT(*)                                                   AS delivered_orders,
    ROUND(SUM(t.revenue), 0)                                   AS product_revenue,
    ROUND(AVG(t.order_value), 2)                               AS avg_order_value,
    ROUND(AVG(TIMESTAMPDIFF(DAY, o.order_purchase_timestamp,
                                     o.order_delivered_customer_date)), 1)        AS avg_delivery_days,
    ROUND(100 * AVG(o.order_delivered_customer_date
                    > o.order_estimated_delivery_date), 1)     AS late_pct,
    ROUND(AVG(r.review_score), 2)                              AS avg_review
FROM orders o
JOIN order_totals t ON t.order_id = o.order_id
LEFT JOIN reviews r ON r.order_id = o.order_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL;

-- Q3. KEY INSIGHT: review score for on-time vs late orders
SELECT
    CASE WHEN o.order_delivered_customer_date > o.order_estimated_delivery_date
         THEN 'Late' ELSE 'On time' END                     AS delivery,
    COUNT(*)                                                AS orders,
    ROUND(AVG(r.review_score), 2)                           AS avg_review,
    ROUND(100 * AVG(r.review_score = 1), 1)                 AS pct_1_star,
    ROUND(100 * AVG(r.review_score = 5), 1)                 AS pct_5_star
FROM orders o
JOIN reviews r ON r.order_id = o.order_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
GROUP BY delivery;

-- Q4. Review score by HOW late the order was
SELECT
    CASE
        WHEN o.order_delivered_customer_date <= o.order_estimated_delivery_date THEN '1. On time / early'
        WHEN CEIL(TIMESTAMPDIFF(SECOND, o.order_estimated_delivery_date,
                                o.order_delivered_customer_date) / 86400) <= 7  THEN '2. 1-7 days late'
        WHEN CEIL(TIMESTAMPDIFF(SECOND, o.order_estimated_delivery_date,
                                o.order_delivered_customer_date) / 86400) <= 14 THEN '3. 8-14 days late'
        ELSE '4. 15+ days late'
    END                                   AS late_bucket,
    COUNT(*)                              AS orders,
    ROUND(AVG(r.review_score), 2)         AS avg_review
FROM orders o
JOIN reviews r ON r.order_id = o.order_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
GROUP BY late_bucket
ORDER BY late_bucket;

-- Q5. Revenue by state (JOIN orders + customers + items)
SELECT c.customer_state,
       COUNT(DISTINCT o.order_id)                                 AS orders,
       ROUND(SUM(i.price), 0)                                     AS revenue,
       ROUND(100 * SUM(i.price) / SUM(SUM(i.price)) OVER (), 1)   AS revenue_share_pct
FROM orders o
JOIN customers c   ON c.customer_id = o.customer_id
JOIN order_items i ON i.order_id = o.order_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
GROUP BY c.customer_state
ORDER BY revenue DESC
LIMIT 10;

-- Q6. Late % and delivery days by state (states with 500+ orders)
SELECT c.customer_state,
       COUNT(*)                                                           AS orders,
       ROUND(AVG(TIMESTAMPDIFF(DAY, o.order_purchase_timestamp,
                                     o.order_delivered_customer_date)), 1)                AS avg_delivery_days,
       ROUND(100 * AVG(o.order_delivered_customer_date
                       > o.order_estimated_delivery_date), 1)             AS late_pct
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
GROUP BY c.customer_state
HAVING COUNT(*) >= 500
ORDER BY late_pct DESC;

-- Q7. Priority states: big revenue AND above-average late % (CTE + subquery)
WITH state_stats AS (
    SELECT c.customer_state,
           COUNT(*) AS orders,
           100 * AVG(o.order_delivered_customer_date > o.order_estimated_delivery_date) AS late_pct
    FROM orders o
    JOIN customers c ON c.customer_id = o.customer_id
    WHERE o.order_status = 'delivered'
      AND o.order_delivered_customer_date IS NOT NULL
    GROUP BY c.customer_state
)
SELECT customer_state, orders, ROUND(late_pct, 1) AS late_pct
FROM state_stats
WHERE orders >= 2000
  AND late_pct > (SELECT 100 * AVG(order_delivered_customer_date > order_estimated_delivery_date)
                  FROM orders
                  WHERE order_status = 'delivered'
                    AND order_delivered_customer_date IS NOT NULL)
ORDER BY orders DESC;

-- Q8. Monthly trend: orders, late % and review (full months only)
SELECT DATE_FORMAT(o.order_purchase_timestamp, '%Y-%m')               AS month,
       COUNT(*)                                                        AS orders,
       ROUND(100 * AVG(o.order_delivered_customer_date
                       > o.order_estimated_delivery_date), 1)          AS late_pct,
       ROUND(AVG(r.review_score), 2)                                   AS avg_review
FROM orders o
LEFT JOIN reviews r ON r.order_id = o.order_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date IS NOT NULL
  AND o.order_purchase_timestamp >= '2017-01-01'
  AND o.order_purchase_timestamp <  '2018-09-01'
GROUP BY month
ORDER BY month;

-- Q9. Month-over-month order growth (window function LAG)
WITH monthly AS (
    SELECT DATE_FORMAT(order_purchase_timestamp, '%Y-%m') AS month, COUNT(*) AS orders
    FROM orders
    WHERE order_status = 'delivered'
      AND order_delivered_customer_date IS NOT NULL
      AND order_purchase_timestamp >= '2017-01-01'
      AND order_purchase_timestamp <  '2018-09-01'
    GROUP BY month
)
SELECT month, orders,
       LAG(orders) OVER (ORDER BY month)                                         AS prev_month,
       ROUND(100 * (orders - LAG(orders) OVER (ORDER BY month))
             / LAG(orders) OVER (ORDER BY month), 1)                             AS growth_pct
FROM monthly
ORDER BY month;

-- Q10. Repeat customers (one person can have many customer_id values)
WITH per_person AS (
    SELECT c.customer_unique_id, COUNT(DISTINCT o.order_id) AS orders
    FROM orders o
    JOIN customers c ON c.customer_id = o.customer_id
    WHERE o.order_status = 'delivered'
      AND o.order_delivered_customer_date IS NOT NULL
    GROUP BY c.customer_unique_id
)
SELECT COUNT(*)                                  AS customers,
       SUM(orders > 1)                           AS repeat_customers,
       ROUND(100 * AVG(orders > 1), 1)           AS repeat_pct
FROM per_person;

-- Q11. Rank states by late % within region size groups (window function RANK)
WITH s AS (
    SELECT c.customer_state,
           COUNT(*) AS orders,
           ROUND(100 * AVG(o.order_delivered_customer_date > o.order_estimated_delivery_date), 1) AS late_pct
    FROM orders o
    JOIN customers c ON c.customer_id = o.customer_id
    WHERE o.order_status = 'delivered'
      AND o.order_delivered_customer_date IS NOT NULL
    GROUP BY c.customer_state
)
SELECT customer_state, orders, late_pct,
       CASE WHEN orders >= 2000 THEN 'Large market' ELSE 'Small market' END AS market_size,
       RANK() OVER (PARTITION BY CASE WHEN orders >= 2000 THEN 1 ELSE 0 END
                    ORDER BY late_pct DESC)                                   AS late_rank
FROM s
WHERE orders >= 500
ORDER BY market_size, late_rank;

-- Q12. Revenue at risk: revenue from orders that were late AND got 1-2 stars
SELECT COUNT(DISTINCT o.order_id)  AS unhappy_late_orders,
       ROUND(SUM(i.price), 0)      AS revenue_from_those_orders
FROM orders o
JOIN reviews r     ON r.order_id = o.order_id
JOIN order_items i ON i.order_id = o.order_id
WHERE o.order_status = 'delivered'
  AND o.order_delivered_customer_date > o.order_estimated_delivery_date
  AND r.review_score <= 2;
