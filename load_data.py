import sqlite3
from pathlib import Path
import pandas as pd
from schema import DB_PATH, create_schema
BASE_DIR = Path(__file__).resolve().parent
REJECTED_DIR = BASE_DIR / "rejected"
FILES = {
    "customers": ("olist_customers_dataset.csv", "olist_customers_dataset.csv"),
    "category_translations": ("product_category_name_translation.csv", "product_category_name_translation.csv"),
    "sellers": ("olist_sellers_dataset.csv", "olist_sellers_dataset.csv"),
    "products": ("olist_products_dataset.csv", "olist_products_dataset.csv"),
    "orders": ("olist_orders_dataset.csv", "olist_orders_dataset.csv"),
    "order_items": ("olist_order_items_dataset.csv", "olist_order_items_dataset.csv"),
    "order_payments": ("olist_order_payments_dataset.csv", "olist_order_payments_dataset.csv"),
    "order_reviews": ("olist_order_reviews_dataset.csv", "olist_order_reviews_dataset.csv"),
}

TIMESTAMP_CACHE = {}
def clean_text(value):
    if pd.isna(value):
        return None
    text = str(value).strip()
    return text or None
def clean_int(value):
    if pd.isna(value):
        return None
    try:
        number = float(value)
        return int(number) if number.is_integer() else None
    except (TypeError, ValueError):
        return None
def clean_float(value):
    if pd.isna(value):
        return None
    try:
        number = float(value)
        return number
    except (TypeError, ValueError):
        return None
def clean_timestamp(value):
    if pd.isna(value):
        return None
    text = str(value)
    if text in TIMESTAMP_CACHE:
        return TIMESTAMP_CACHE[text]
    parsed = pd.to_datetime(text, errors="coerce")
    TIMESTAMP_CACHE[text] = (
        None if pd.isna(parsed) else parsed.strftime("%Y-%m-%d %H:%M:%S")
    )
    return TIMESTAMP_CACHE[text]
def save_rejections(table_name, rejections):
    REJECTED_DIR.mkdir(parents=True, exist_ok=True)
    path = REJECTED_DIR / f"{table_name}_rejected.csv"
    if rejections:
        pd.DataFrame(rejections).to_csv(path, index=False)
    elif path.exists():
        path.unlink()
def print_stats(table_name, read_count, loaded_count, rejected_count):
    print(f"{table_name}: read={read_count}, loaded={loaded_count}, rejected={rejected_count}")
def clear_tables(conn):
    for table in (
        "order_reviews", "order_payments", "order_items", "orders",
        "products", "sellers", "category_translations", "customers",
    ):
        conn.execute(f"DELETE FROM {table}")
def load_all(db_path=DB_PATH):
    db_path = Path(db_path)
    create_schema(db_path)
    REJECTED_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        clear_tables(conn)
        customers = pd.read_csv(BASE_DIR / FILES["customers"][0])
        rejections = []
        rows = []
        seen = set()
        for raw in customers.to_dict("records"):
            row = (
                clean_text(raw["customer_id"]),
                clean_text(raw["customer_unique_id"]),
                clean_text(raw["customer_zip_code_prefix"]),
                clean_text(raw["customer_city"]),
                clean_text(raw["customer_state"]),
            )
            if not all(row):
                rejections.append({**raw, "rejection_reason": "missing required customer field"})
            elif row[0] in seen:
                rejections.append({**raw, "rejection_reason": "duplicate customer_id"})
            else:
                seen.add(row[0])
                rows.append(row)
        conn.executemany(
            "INSERT INTO customers VALUES (?, ?, ?, ?, ?)", rows
        )
        save_rejections("customers", rejections)
        print_stats("customers", len(customers), len(rows), len(rejections))

        categories = pd.read_csv(BASE_DIR / FILES["category_translations"][0])
        rejections = []
        rows = []
        seen_names = set()
        seen_english = set()
        for raw in categories.to_dict("records"):
            portuguese = clean_text(raw["product_category_name"])
            english = clean_text(raw["product_category_name_english"])
            if not portuguese or not english:
                rejections.append({**raw, "rejection_reason": "missing required category field"})
            elif portuguese in seen_names:
                rejections.append({**raw, "rejection_reason": "duplicate product_category_name"})
            elif english in seen_english:
                rejections.append({**raw, "rejection_reason": "duplicate English category name"})
            else:
                seen_names.add(portuguese)
                seen_english.add(english)
                rows.append((portuguese, english))
        conn.executemany(
            "INSERT INTO category_translations VALUES (?, ?)", rows
        )
        save_rejections("category_translations", rejections)
        print_stats("category_translations", len(categories), len(rows), len(rejections))

        sellers = pd.read_csv(BASE_DIR / FILES["sellers"][0])
        rejections = []
        rows = []
        seen = set()
        for raw in sellers.to_dict("records"):
            row = (
                clean_text(raw["seller_id"]),
                clean_text(raw["seller_zip_code_prefix"]),
                clean_text(raw["seller_city"]),
                clean_text(raw["seller_state"]),
            )
            if not all(row):
                rejections.append({**raw, "rejection_reason": "missing required seller field"})
            elif row[0] in seen:
                rejections.append({**raw, "rejection_reason": "duplicate seller_id"})
            else:
                seen.add(row[0])
                rows.append(row)
        conn.executemany("INSERT INTO sellers VALUES (?, ?, ?, ?)", rows)
        save_rejections("sellers", rejections)
        print_stats("sellers", len(sellers), len(rows), len(rejections))
        products = pd.read_csv(BASE_DIR / FILES["products"][0])
        rejections = []
        rows = []
        seen = set()
        valid_categories = set(seen_names)
        for raw in products.to_dict("records"):
            product_id = clean_text(raw["product_id"])
            category = clean_text(raw["product_category_name"])
            if not product_id:
                rejections.append({**raw, "rejection_reason": "missing product_id"})
            elif product_id in seen:
                rejections.append({**raw, "rejection_reason": "duplicate product_id"})
            elif category is not None and category not in valid_categories:
                rejections.append({**raw, "rejection_reason": "unmatched product category"})
            else:
                row = (
                    product_id, category,
                    clean_int(raw["product_name_lenght"]),
                    clean_int(raw["product_description_lenght"]),
                    clean_int(raw["product_photos_qty"]),
                    clean_float(raw["product_weight_g"]),
                    clean_float(raw["product_length_cm"]),
                    clean_float(raw["product_height_cm"]),
                    clean_float(raw["product_width_cm"]),
                )
                if any(value is not None and value < 0 for value in row[5:]):
                    rejections.append({**raw, "rejection_reason": "negative product dimension or weight"})
                else:
                    seen.add(product_id)
                    rows.append(row)
        conn.executemany(
            "INSERT INTO products VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", rows
        )
        save_rejections("products", rejections)
        print_stats("products", len(products), len(rows), len(rejections))

        orders = pd.read_csv(BASE_DIR / FILES["orders"][0])
        rejections = []
        rows = []
        seen = set()
        valid_customers = set(row[0] for row in rows) if rows else set()
        valid_customers = {r[0] for r in conn.execute("SELECT customer_id FROM customers")}
        for raw in orders.to_dict("records"):
            order_id = clean_text(raw["order_id"])
            customer_id = clean_text(raw["customer_id"])
            status = clean_text(raw["order_status"])
            purchased = clean_timestamp(raw["order_purchase_timestamp"])
            if not all((order_id, customer_id, status, purchased)):
                rejections.append({**raw, "rejection_reason": "missing required order field"})
            elif order_id in seen:
                rejections.append({**raw, "rejection_reason": "duplicate order_id"})
            elif customer_id not in valid_customers:
                rejections.append({**raw, "rejection_reason": "unmatched customer_id"})
            else:
                seen.add(order_id)
                rows.append((
                    order_id, customer_id, status, purchased,
                    clean_timestamp(raw["order_approved_at"]),
                    clean_timestamp(raw["order_delivered_carrier_date"]),
                    clean_timestamp(raw["order_delivered_customer_date"]),
                    clean_timestamp(raw["order_estimated_delivery_date"]),
                ))
        conn.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows)
        save_rejections("orders", rejections)
        print_stats("orders", len(orders), len(rows), len(rejections))
        items = pd.read_csv(BASE_DIR / FILES["order_items"][0])
        rejections = []
        rows = []
        seen = set()
        valid_orders = {r[0] for r in conn.execute("SELECT order_id FROM orders")}
        valid_products = {r[0] for r in conn.execute("SELECT product_id FROM products")}
        valid_sellers = {r[0] for r in conn.execute("SELECT seller_id FROM sellers")}
        for raw in items.to_dict("records"):
            order_id = clean_text(raw["order_id"])
            item_id = clean_int(raw["order_item_id"])
            product_id = clean_text(raw["product_id"])
            seller_id = clean_text(raw["seller_id"])
            shipping = clean_timestamp(raw["shipping_limit_date"])
            price = clean_float(raw["price"])
            freight = clean_float(raw["freight_value"])
            key = (order_id, item_id)
            reason = None
            if not all((order_id, item_id, product_id, seller_id, shipping)):
                reason = "missing required item field"
            elif price is None or freight is None:
                reason = "invalid price or freight"
            elif price < 0 or freight < 0:
                reason = "negative price or freight"
            elif key in seen:
                reason = "duplicate order_id and order_item_id"
            elif order_id not in valid_orders:
                reason = "unmatched order_id"
            elif product_id not in valid_products:
                reason = "unmatched product_id"
            elif seller_id not in valid_sellers:
                reason = "unmatched seller_id"
            if reason:
                rejections.append({**raw, "rejection_reason": reason})
            else:
                seen.add(key)
                rows.append((order_id, item_id, product_id, seller_id, shipping, price, freight))
        conn.executemany(
            "INSERT INTO order_items VALUES (?, ?, ?, ?, ?, ?, ?)", rows
        )
        save_rejections("order_items", rejections)
        print_stats("order_items", len(items), len(rows), len(rejections))

        payments = pd.read_csv(BASE_DIR / FILES["order_payments"][0])
        rejections = []
        rows = []
        seen = set()
        valid_orders = {r[0] for r in conn.execute("SELECT order_id FROM orders")}
        for raw in payments.to_dict("records"):
            order_id = clean_text(raw["order_id"])
            sequential = clean_int(raw["payment_sequential"])
            payment_type = clean_text(raw["payment_type"])
            installments = clean_int(raw["payment_installments"])
            value = clean_float(raw["payment_value"])
            key = (order_id, sequential)
            reason = None
            if not all((order_id, sequential, payment_type, installments)):
                reason = "missing required payment field"
            elif value is None:
                reason = "invalid payment value"
            elif value < 0:
                reason = "negative payment value"
            elif sequential <= 0 or installments <= 0:
                reason = "payment sequence or installments must be positive"
            elif key in seen:
                reason = "duplicate order_id and payment_sequential"
            elif order_id not in valid_orders:
                reason = "unmatched order_id"
            if reason:
                rejections.append({**raw, "rejection_reason": reason})
            else:
                seen.add(key)
                rows.append((order_id, sequential, payment_type, installments, value))
        conn.executemany(
            "INSERT INTO order_payments VALUES (?, ?, ?, ?, ?)", rows
        )
        save_rejections("order_payments", rejections)
        print_stats("order_payments", len(payments), len(rows), len(rejections))
        reviews = pd.read_csv(BASE_DIR / FILES["order_reviews"][0])
        rejections = []
        rows = []
        seen = set()
        valid_orders = {r[0] for r in conn.execute("SELECT order_id FROM orders")}
        delivered_orders = {
            r[0] for r in conn.execute(
                "SELECT order_id FROM orders WHERE lower(order_status) = 'delivered'"
            )
        }
        for raw in reviews.to_dict("records"):
            review_id = clean_text(raw["review_id"])
            order_id = clean_text(raw["order_id"])
            score = clean_int(raw["review_score"])
            reason = None
            if not all((review_id, order_id, score)):
                reason = "missing required review field"
            elif not 1 <= score <= 5:
                reason = "review score outside 1-5"
            elif review_id in seen:
                reason = "duplicate review_id"
            elif order_id not in valid_orders:
                reason = "unmatched order_id"
            elif order_id not in delivered_orders:
                reason = "order is not delivered"
            if reason:
                rejections.append({**raw, "rejection_reason": reason})
            else:
                seen.add(review_id)
                rows.append((
                    review_id, order_id, score,
                    clean_text(raw["review_comment_title"]),
                    clean_text(raw["review_comment_message"]),
                    clean_timestamp(raw["review_creation_date"]),
                    clean_timestamp(raw["review_answer_timestamp"]),
                ))
        conn.executemany(
            "INSERT INTO order_reviews VALUES (?, ?, ?, ?, ?, ?, ?)", rows
        )
        save_rejections("order_reviews", rejections)
        print_stats("order_reviews", len(reviews), len(rows), len(rejections))
        conn.commit()
if __name__ == "__main__":
    load_all()
