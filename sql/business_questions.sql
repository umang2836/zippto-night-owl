-- Q1 Delivered orders after cleaning
SELECT COUNT(*) AS delivered_orders FROM orders;
-- Q2 Net GMV by city, ranked
SELECT city, ROUND(SUM(net_gmv),2) AS net_gmv
FROM orders WHERE since_launch=1
GROUP BY city ORDER BY net_gmv DESC;
-- Q3 Night order share percent
SELECT ROUND(100.0*SUM(CASE WHEN band='Night' THEN 1 ELSE 0 END)/COUNT(*),4) AS night_share_pct
FROM orders WHERE since_launch=1;
-- Q4 Average order value
SELECT band, ROUND(AVG(gmv),2) AS aov FROM orders
WHERE since_launch=1 GROUP BY band;
-- Q5 On-time delivery rate
SELECT band, ROUND(100.0*AVG(on_time),4) AS on_time_pct FROM orders
WHERE since_launch=1 GROUP BY band;
-- Q6 Contribution margin per order
SELECT band, COUNT(*) AS orders, ROUND(SUM(margin)/COUNT(*),2) AS margin_per_order,
ROUND(SUM(refund_adjusted_margin)/COUNT(*),2) AS refund_adjusted_margin_per_order
FROM orders WHERE since_launch=1 GROUP BY band;
-- Q7 City with most negative night contribution margin per order
SELECT city, ROUND(AVG(margin),2) AS margin_per_order
FROM orders WHERE since_launch=1 AND band='Night'
GROUP BY city ORDER BY AVG(margin) ASC LIMIT 1;
-- Q8 Night repeat rate
WITH users AS (
 SELECT customer_id, COUNT(*) AS n FROM orders
 WHERE since_launch=1 AND band='Night' GROUP BY customer_id
)
SELECT COUNT(*) AS night_customers, SUM(CASE WHEN n>=2 THEN 1 ELSE 0 END) AS repeat_customers,
ROUND(100.0*AVG(CASE WHEN n>=2 THEN 1.0 ELSE 0.0 END),4) AS repeat_pct FROM users;
-- Q9 Refund rate
SELECT band, ROUND(100.0*SUM(refund)/SUM(gmv),4) AS refund_pct
FROM orders WHERE since_launch=1 GROUP BY band;
-- Q10 Duplicate rows removed
SELECT CAST(value AS INTEGER) AS duplicates_removed FROM audit WHERE metric='duplicate_rows_removed';
-- Q11 Raw UTC rows
SELECT CAST(value AS INTEGER) AS raw_utc_rows FROM audit WHERE metric='raw_utc_rows';
-- Q12 Experiment night orders per assigned user and lift
WITH counts AS (
 SELECT customer_id, COUNT(*) AS night_orders FROM orders
 WHERE since_launch=1 AND band='Night' GROUP BY customer_id
), n AS (
 SELECT a.experiment_group, COUNT(*) AS assigned_users,
 SUM(COALESCE(c.night_orders,0)) AS night_orders,
 AVG(COALESCE(c.night_orders,0)*1.0) AS orders_per_user
 FROM assignment a LEFT JOIN counts c USING(customer_id)
 GROUP BY a.experiment_group
)
SELECT experiment_group, assigned_users, night_orders, ROUND(orders_per_user,6) AS orders_per_user,
CASE WHEN experiment_group='free_delivery' THEN ROUND(100.0*(orders_per_user/(SELECT orders_per_user FROM n WHERE experiment_group='control')-1),4) END AS lift_pct
FROM n ORDER BY experiment_group;
