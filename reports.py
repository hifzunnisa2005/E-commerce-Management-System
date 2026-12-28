import sqlite3
from pathlib import Path
import pandas as pd
from schema import DB_PATH
BASE_DIR = Path(__file__).resolve().parent
REPORTS_DIR = BASE_DIR / "reports"
REPORTS = {
    "01_sales_by_category": """
        SELECT t.product_category_name_english AS category,
               COUNT(DISTINCT oi.order_id) AS orders,
               ROUND(SUM(oi.price + oi.freight_value), 2) AS revenue
        FROM order_items oi
        JOIN products p ON p.product_id = oi.product_id
        JOIN category_translations t
          ON t.product_category_name = p.product_category_name
        GROUP BY t.product_category_name_english
        HAVING COUNT(DISTINCT oi.order_id) > 10
        ORDER BY revenue DESC
    """,
    "02_top_sellers": """
        SELECT s.seller_id, s.seller_city, s.seller_state,
               COUNT(DISTINCT oi.order_id) AS orders,
               ROUND(SUM(oi.price), 2) AS item_revenue
        FROM sellers s
        JOIN order_items oi ON oi.seller_id = s.seller_id
        GROUP BY s.seller_id, s.seller_city, s.seller_state
        ORDER BY item_revenue DESC
    """,
    "03_customer_spending": """
        SELECT c.customer_id, c.customer_city, c.customer_state,
               COUNT(DISTINCT o.order_id) AS orders,
               ROUND(SUM(p.payment_value), 2) AS total_paid
        FROM customers c
        JOIN orders o ON o.customer_id = c.customer_id
        JOIN order_payments p ON p.order_id = o.order_id
        GROUP BY c.customer_id, c.customer_city, c.customer_state
        HAVING SUM(p.payment_value) > 100
        ORDER BY total_paid DESC
    """,
    "04_order_status_counts": """
        SELECT order_status, COUNT(*) AS order_count
        FROM orders
        GROUP BY order_status
        HAVING COUNT(*) >= 1
        ORDER BY order_count DESC
    """,
    "05_payment_type_revenue": """
        SELECT payment_type,
               COUNT(*) AS payments,
               ROUND(SUM(payment_value), 2) AS revenue
        FROM order_payments
        GROUP BY payment_type
        HAVING SUM(payment_value) > 0
        ORDER BY revenue DESC
    """,
    "06_category_review_scores": """
        SELECT t.product_category_name_english AS category,
               ROUND(AVG(r.review_score), 2) AS average_score,
               COUNT(r.review_id) AS review_count
        FROM order_reviews r
        JOIN order_items oi ON oi.order_id = r.order_id
        JOIN products p ON p.product_id = oi.product_id
        JOIN category_translations t
          ON t.product_category_name = p.product_category_name
        GROUP BY t.product_category_name_english
        HAVING COUNT(r.review_id) >= 10
        ORDER BY average_score DESC
    """,
    "07_monthly_revenue": """
        SELECT substr(order_purchase_timestamp, 1, 7) AS month,
               COUNT(DISTINCT o.order_id) AS orders,
               ROUND(SUM(p.payment_value), 2) AS revenue
        FROM orders o
        JOIN order_payments p ON p.order_id = o.order_id
        GROUP BY substr(order_purchase_timestamp, 1, 7)
        HAVING COUNT(DISTINCT o.order_id) >= 1
        ORDER BY month
    """,
    "08_product_revenue": """
        SELECT p.product_id,
               COALESCE(t.product_category_name_english, 'unknown') AS category,
               COUNT(DISTINCT oi.order_id) AS orders,
               ROUND(SUM(oi.price), 2) AS revenue
        FROM products p
        JOIN order_items oi ON oi.product_id = p.product_id
        LEFT JOIN category_translations t
          ON t.product_category_name = p.product_category_name
        GROUP BY p.product_id, category
        HAVING SUM(oi.price) > 100
        ORDER BY revenue DESC
    """,
    "09_high_volume_sellers": """
        SELECT s.seller_id, s.seller_city,
               COUNT(DISTINCT oi.order_id) AS orders
        FROM sellers s
        JOIN order_items oi ON oi.seller_id = s.seller_id
        GROUP BY s.seller_id, s.seller_city
        HAVING COUNT(DISTINCT oi.order_id) >= 100
        ORDER BY orders DESC
    """,
    "10_top_customers_subquery": """
        SELECT c.customer_id, c.customer_city,
               ROUND(customer_totals.total_paid, 2) AS total_paid
        FROM customers c
        JOIN (
            SELECT o.customer_id, SUM(p.payment_value) AS total_paid
            FROM orders o
            JOIN order_payments p ON p.order_id = o.order_id
            GROUP BY o.customer_id
        ) customer_totals ON customer_totals.customer_id = c.customer_id
        WHERE customer_totals.total_paid >= (
            SELECT AVG(t.total_paid)
            FROM (
                SELECT SUM(p2.payment_value) AS total_paid
                FROM orders o2
                JOIN order_payments p2 ON p2.order_id = o2.order_id
                GROUP BY o2.customer_id
            ) t
        )
        ORDER BY total_paid DESC
    """,
    "11_delivered_review_summary": """
        SELECT o.order_status,
               COUNT(DISTINCT o.order_id) AS delivered_orders,
               ROUND(AVG(r.review_score), 2) AS average_score
        FROM orders o
        JOIN order_reviews r ON r.order_id = o.order_id
        WHERE o.order_status = 'delivered'
        GROUP BY o.order_status
        HAVING COUNT(r.review_id) > 0
    """,
}
def generate_reports(db_path=DB_PATH, reports_dir=REPORTS_DIR):
    db_path = Path(db_path)
    reports_dir = Path(reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        for name, query in REPORTS.items():
            frame = pd.read_sql_query(query, conn)
            path = reports_dir / f"{name}.csv"
            frame.to_csv(path, index=False)
            print(f"{name}: {len(frame)} rows -> {path}")
    return reports_dir
if __name__ == "__main__":
    generate_reports()
