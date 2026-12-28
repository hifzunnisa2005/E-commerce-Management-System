import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from schema import DB_PATH
ALLOWED_UPDATE_COLUMNS = {
    "customers": {"customer_unique_id", "customer_zip_code_prefix", "customer_city", "customer_state"},
    "sellers": {"seller_zip_code_prefix", "seller_city", "seller_state"},
    "products": {
        "product_category_name", "product_name_length", "product_description_length",
        "product_photos_qty", "product_weight_g", "product_length_cm",
        "product_height_cm", "product_width_cm",
    },
    "orders": {"order_status", "order_approved_at", "order_delivered_carrier_date",
               "order_delivered_customer_date", "order_estimated_delivery_date"},
}
def connect(db_path=DB_PATH):
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn
def add_customer(customer_unique_id, zip_prefix, city, state, db_path=DB_PATH):
    customer_id = str(uuid.uuid4())
    with connect(db_path) as conn:
        conn.execute(
            "INSERT INTO customers VALUES (?, ?, ?, ?, ?)",
            (customer_id, customer_unique_id.strip(), str(zip_prefix).strip(),
             city.strip(), state.strip().upper()),
        )
    return customer_id
def add_seller(zip_prefix, city, state, db_path=DB_PATH):
    seller_id = str(uuid.uuid4())
    with connect(db_path) as conn:
        conn.execute(
            "INSERT INTO sellers VALUES (?, ?, ?, ?)",
            (seller_id, str(zip_prefix).strip(), city.strip(), state.strip().upper()),
        )
    return seller_id
def add_product(category_name, name_length, description_length, photos_qty,
                weight_g, length_cm, height_cm, width_cm, db_path=DB_PATH):
    product_id = str(uuid.uuid4())
    values = (name_length, description_length, photos_qty, weight_g,
              length_cm, height_cm, width_cm)
    if any(value is not None and float(value) < 0 for value in values):
        raise ValueError("Product measurements cannot be negative")
    with connect(db_path) as conn:
        if category_name:
            exists = conn.execute(
                "SELECT 1 FROM category_translations WHERE product_category_name = ?",
                (category_name,),
            ).fetchone()
            if not exists:
                raise ValueError("Unknown product category")
        conn.execute(
            "INSERT INTO products VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (product_id, category_name or None, name_length, description_length,
             photos_qty, weight_g, length_cm, height_cm, width_cm),
        )
    return product_id
def search(table, search_column, search_text, db_path=DB_PATH):
    allowed = {
        "customers": {"customer_id", "customer_unique_id", "customer_city", "customer_state"},
        "sellers": {"seller_id", "seller_city", "seller_state"},
        "products": {"product_id", "product_category_name"},
        "orders": {"order_id", "customer_id", "order_status"},
        "order_items": {"order_id", "product_id", "seller_id"},
        "order_payments": {"order_id", "payment_type"},
        "order_reviews": {"review_id", "order_id"},
    }
    if table not in allowed or search_column not in allowed[table]:
        raise ValueError("Invalid table or search column")
    with connect(db_path) as conn:
        rows = conn.execute(
            f"SELECT * FROM {table} WHERE {search_column} LIKE ?",
            (f"%{search_text}%",),
        ).fetchall()
        return [dict(row) for row in rows]
def update_record(table, key_column, key_value, updates, db_path=DB_PATH):
    if table not in ALLOWED_UPDATE_COLUMNS:
        raise ValueError("Table does not support updates")
    allowed = ALLOWED_UPDATE_COLUMNS[table]
    if not updates or not set(updates).issubset(allowed):
        raise ValueError("Invalid update column")
    primary_keys = {
        "customers": "customer_id",
        "sellers": "seller_id",
        "products": "product_id",
        "orders": "order_id",
    }
    if key_column != primary_keys[table]:
        raise ValueError("Invalid primary-key column")
    set_clause = ", ".join(f"{column} = ?" for column in updates)
    values = list(updates.values()) + [key_value]
    with connect(db_path) as conn:
        cursor = conn.execute(
            f"UPDATE {table} SET {set_clause} WHERE {key_column} = ?",
            values,
        )
        if cursor.rowcount == 0:
            raise ValueError("Record not found")
        return cursor.rowcount
def delete_record(table, key_column, key_value, db_path=DB_PATH):
    primary_keys = {
        "customers": "customer_id",
        "sellers": "seller_id",
        "products": "product_id",
        "orders": "order_id",
        "order_items": ("order_id", "order_item_id"),
        "order_payments": ("order_id", "payment_sequential"),
        "order_reviews": "review_id",
    }
    if table not in primary_keys:
        raise ValueError("Table cannot be deleted")
    key = primary_keys[table]
    with connect(db_path) as conn:
        if isinstance(key, tuple):
            if not isinstance(key_value, tuple) or len(key_value) != 2:
                raise ValueError("Invalid key")
            cursor = conn.execute(
                f"DELETE FROM {table} WHERE {key[0]} = ? AND {key[1]} = ?",
                key_value,
            )
        else:
            if key_column != key:
                raise ValueError("Invalid key")
            cursor = conn.execute(f"DELETE FROM {table} WHERE {key} = ?", (key_value,))
        if cursor.rowcount == 0:
            raise ValueError("Record not found")
        return cursor.rowcount
def place_order(customer_id, items, payment_type="credit_card",
                payment_installments=1, db_path=DB_PATH):
    if not items:
        raise ValueError("An order must contain at least one item")
    order_id = str(uuid.uuid4())
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with connect(db_path) as conn:
        conn.execute("BEGIN")
        try:
            customer = conn.execute(
                "SELECT customer_id FROM customers WHERE customer_id = ?",
                (customer_id,),
            ).fetchone()
            if not customer:
                raise ValueError("Customer does not exist")
            total = 0.0
            cleaned_items = []
            for item in items:
                product_id = item["product_id"]
                seller_id = item["seller_id"]
                price = float(item["price"])
                freight = float(item.get("freight_value", 0))
                if price < 0 or freight < 0:
                    raise ValueError("Price and freight cannot be negative")
                if not conn.execute(
                    "SELECT 1 FROM products WHERE product_id = ?", (product_id,)
                ).fetchone():
                    raise ValueError("Product does not exist")
                if not conn.execute(
                    "SELECT 1 FROM sellers WHERE seller_id = ?", (seller_id,)
                ).fetchone():
                    raise ValueError("Seller does not exist")
                cleaned_items.append((product_id, seller_id, price, freight))
                total += price + freight
            conn.execute(
                "INSERT INTO orders "
                "(order_id, customer_id, order_status, order_purchase_timestamp, "
                "order_approved_at, order_estimated_delivery_date) "
                "VALUES (?, ?, 'created', ?, NULL, NULL)",
                (order_id, customer_id, now),
            )
            for item_number, (product_id, seller_id, price, freight) in enumerate(
                cleaned_items, start=1
            ):
                conn.execute(
                    "INSERT INTO order_items "
                    "(order_id, order_item_id, product_id, seller_id, "
                    "shipping_limit_date, price, freight_value) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (order_id, item_number, product_id, seller_id, now, price, freight),
                )
            if float(total) < 0:
                raise ValueError("Payment value cannot be negative")
            conn.execute(
                "INSERT INTO order_payments "
                "(order_id, payment_sequential, payment_type, "
                "payment_installments, payment_value) "
                "VALUES (?, 1, ?, ?, ?)",
                (order_id, payment_type, int(payment_installments), total),
            )
            conn.commit()
            return order_id
        except Exception:
            conn.rollback()
            raise
def make_payment(order_id, payment_type, installments, value, db_path=DB_PATH):
    value = float(value)
    installments = int(installments)
    if value < 0:
        raise ValueError("Payment value cannot be negative")
    if installments <= 0:
        raise ValueError("Payment installments must be positive")
    with connect(db_path) as conn:
        if not conn.execute(
            "SELECT 1 FROM orders WHERE order_id = ?", (order_id,)
        ).fetchone():
            raise ValueError("Order does not exist")
        next_sequence = conn.execute(
            "SELECT COALESCE(MAX(payment_sequential), 0) + 1 "
            "FROM order_payments WHERE order_id = ?",
            (order_id,),
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO order_payments VALUES (?, ?, ?, ?, ?)",
            (order_id, next_sequence, payment_type, installments, value),
        )
def cancel_order(order_id, db_path=DB_PATH):
    with connect(db_path) as conn:
        row = conn.execute(
            "SELECT order_status FROM orders WHERE order_id = ?", (order_id,)
        ).fetchone()
        if not row:
            raise ValueError("Order does not exist")
        if row["order_status"].lower() == "delivered":
            raise ValueError("Delivered orders cannot be cancelled")
        conn.execute(
            "UPDATE orders SET order_status = 'canceled' WHERE order_id = ?",
            (order_id,),
        )
def add_review(order_id, review_score, comment_title=None,
               comment_message=None, db_path=DB_PATH):
    review_score = int(review_score)
    if not 1 <= review_score <= 5:
        raise ValueError("Review score must be from 1 to 5")
    with connect(db_path) as conn:
        row = conn.execute(
            "SELECT order_status FROM orders WHERE order_id = ?", (order_id,)
        ).fetchone()
        if not row:
            raise ValueError("Order does not exist")
        if row["order_status"].lower() != "delivered":
            raise ValueError("Only delivered orders can be reviewed")
        review_id = str(uuid.uuid4())
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            "INSERT INTO order_reviews "
            "(review_id, order_id, review_score, review_comment_title, "
            "review_comment_message, review_creation_date, review_answer_timestamp) "
            "VALUES (?, ?, ?, ?, ?, ?, NULL)",
            (review_id, order_id, review_score, comment_title, comment_message, now),
        )
        return review_id
