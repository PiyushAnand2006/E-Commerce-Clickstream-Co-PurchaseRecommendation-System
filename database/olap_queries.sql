-- ============================================================================
-- Module 3: OLAP Operations on ecommerce_dw Star Schema
-- Demonstrates Roll-up, Drill-down, Slice, and Dice
-- ============================================================================

USE ecommerce_dw;

-- ----------------------------------------------------------------------------
-- 1. ROLL-UP: Daily sales -> Monthly sales -> Yearly sales
-- ----------------------------------------------------------------------------
-- 1a. Monthly roll-up from daily transaction facts
SELECT
    t.year,
    t.month,
    t.month_name,
    COUNT(DISTINCT ft.session_id) AS purchasing_sessions,
    SUM(ft.quantity)              AS units_sold,
    ROUND(SUM(ft.total_amount), 2) AS total_revenue
FROM fact_transaction ft
JOIN dim_time t ON ft.time_key = t.time_key
GROUP BY t.year, t.month, t.month_name
ORDER BY t.year, t.month;

-- 1b. Yearly roll-up
SELECT
    t.year,
    COUNT(DISTINCT ft.session_id) AS purchasing_sessions,
    SUM(ft.quantity)              AS units_sold,
    ROUND(SUM(ft.total_amount), 2) AS total_revenue
FROM fact_transaction ft
JOIN dim_time t ON ft.time_key = t.time_key
GROUP BY t.year
ORDER BY t.year;

-- ----------------------------------------------------------------------------
-- 2. DRILL-DOWN: Yearly -> Monthly -> Daily sales & clickstream activity
-- ----------------------------------------------------------------------------
SELECT
    t.year,
    t.month_name,
    t.full_date,
    COUNT(DISTINCT ft.session_id)  AS orders,
    SUM(ft.quantity)               AS units_sold,
    ROUND(SUM(ft.total_amount), 2) AS daily_revenue
FROM fact_transaction ft
JOIN dim_time t ON ft.time_key = t.time_key
GROUP BY t.year, t.month_name, t.full_date
ORDER BY t.full_date;

-- ----------------------------------------------------------------------------
-- 3. SLICE: View only Purchase events across products/categories
-- ----------------------------------------------------------------------------
SELECT
    p.category_label,
    e.event_type,
    COUNT(*)                  AS event_count,
    COUNT(DISTINCT fc.session_id) AS unique_sessions
FROM fact_clickstream fc
JOIN dim_event e   ON fc.event_key = e.event_key
JOIN dim_product p ON fc.product_key = p.product_key
WHERE e.event_type = 'Purchase'
GROUP BY p.category_label, e.event_type
ORDER BY event_count DESC;

-- ----------------------------------------------------------------------------
-- 4. DICE: Analyze purchases for selected categories and specific date ranges
-- ----------------------------------------------------------------------------
SELECT
    t.month_name,
    p.category_label,
    p.item_id,
    SUM(ft.quantity)               AS units_sold,
    ROUND(SUM(ft.total_amount), 2) AS revenue
FROM fact_transaction ft
JOIN dim_time t    ON ft.time_key = t.time_key
JOIN dim_product p ON ft.product_key = p.product_key
WHERE t.month IN (6, 7, 8, 9)
  AND p.category IN ('1', '2', '3', 'S', '0')
GROUP BY t.month_name, p.category_label, p.item_id
ORDER BY revenue DESC
LIMIT 25;
