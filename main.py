from pathlib import Path
from schema import DB_PATH, create_schema
from load_data import load_all
from operations import (
    add_customer,
    add_seller,
    add_product,
    search,
    update_record,
    delete_record,
    place_order,
    make_payment,
    cancel_order,
    add_review,
)
from reports import generate_reports
def read_int(prompt):
    while True:
        try:
            return int(input(prompt).strip())
        except ValueError:
            print("Please enter a whole number.")
def read_float(prompt):
    while True:
        try:
            return float(input(prompt).strip())
        except ValueError:
            print("Please enter a number.")
def print_rows(rows):
    if not rows:
        print("No records found.")
        return
    for row in rows:
        print(row)
def menu_add():
    print("\nAdd record")
    print("1. Customer")
    print("2. Seller")
    print("3. Product")
    choice = input("Choose: ").strip()
    if choice == "1":
        unique_id = input("Customer unique ID: ").strip()
        zip_prefix = input("ZIP prefix: ").strip()
        city = input("City: ").strip()
        state = input("State: ").strip()
        print("Created customer:", add_customer(unique_id, zip_prefix, city, state))
    elif choice == "2":
        zip_prefix = input("ZIP prefix: ").strip()
        city = input("City: ").strip()
        state = input("State: ").strip()
        print("Created seller:", add_seller(zip_prefix, city, state))
    elif choice == "3":
        category = input("Portuguese category (or blank): ").strip() or None
        name_length = read_int("Name length: ")
        description_length = read_int("Description length: ")
        photos = read_int("Photo count: ")
        weight = read_float("Weight (g): ")
        length = read_float("Length (cm): ")
        height = read_float("Height (cm): ")
        width = read_float("Width (cm): ")
        print("Created product:", add_product(
            category, name_length, description_length, photos,
            weight, length, height, width,
        ))
    else:
        print("Invalid choice.")
def menu_search():
    table = input("Table (customers/sellers/products/orders/order_items/order_payments/order_reviews): ").strip()
    column = input("Search column: ").strip()
    text = input("Text: ").strip()
    try:
        print_rows(search(table, column, text))
    except ValueError as error:
        print(error)
def menu_update():
    table = input("Table (customers/sellers/products/orders): ").strip()
    key_column = input("Primary-key column: ").strip()
    key_value = input("Primary-key value: ").strip()
    column = input("Column to update: ").strip()
    value = input("New value: ").strip()
    try:
        update_record(table, key_column, key_value, {column: value})
        print("Record updated.")
    except ValueError as error:
        print(error)
def menu_delete():
    table = input("Table to delete from: ").strip()
    key_column = input("Key column: ").strip()
    key_value = input("Key value: ").strip()
    try:
        delete_record(table, key_column, key_value)
        print("Record deleted.")
    except ValueError as error:
        print(error)
def menu_place_order():
    customer_id = input("Customer ID: ").strip()
    items = []
    count = read_int("Number of items: ")
    for number in range(1, count + 1):
        print(f"Item {number}")
        items.append({
            "product_id": input("  Product ID: ").strip(),
            "seller_id": input("  Seller ID: ").strip(),
            "price": read_float("  Price: "),
            "freight_value": read_float("  Freight: "),
        })
    payment_type = input("Payment type: ").strip() or "credit_card"
    installments = read_int("Installments: ")
    try:
        order_id = place_order(
            customer_id, items, payment_type, installments
        )
        print("Order and payment created:", order_id)
    except Exception as error:
        print("Could not place order:", error)
def menu_make_payment():
    order_id = input("Order ID: ").strip()
    payment_type = input("Payment type: ").strip()
    installments = read_int("Installments: ")
    value = read_float("Payment value: ")
    try:
        make_payment(order_id, payment_type, installments, value)
        print("Payment recorded.")
    except Exception as error:
        print("Could not record payment:", error)
def menu_cancel():
    order_id = input("Order ID: ").strip()
    try:
        cancel_order(order_id)
        print("Order cancelled.")
    except Exception as error:
        print("Could not cancel order:", error)
def menu_review():
    order_id = input("Order ID: ").strip()
    score = read_int("Review score (1-5): ")
    title = input("Comment title (optional): ").strip() or None
    message = input("Comment (optional): ").strip() or None
    try:
        review_id = add_review(order_id, score, title, message)
        print("Review created:", review_id)
    except Exception as error:
        print("Could not add review:", error)
def main():
    db_path = Path(DB_PATH)
    if not db_path.exists():
        print("Database not found. Creating schema and loading the Olist dataset...")
        load_all(db_path)
    while True:
        print("\n=== E-commerce Management System ===")
        print("1. Load/reload initial dataset")
        print("2. Generate reports")
        print("3. Add record")
        print("4. Search records")
        print("5. Update record")
        print("6. Delete record")
        print("7. Place order")
        print("8. Make payment")
        print("9. Cancel order")
        print("10. Add review")
        print("0. Exit")
        choice = input("Choose: ").strip()
        if choice == "1":
            try:
                load_all(db_path)
            except FileNotFoundError as error:
                print(error)
        elif choice == "2":
            generate_reports(db_path)
        elif choice == "3":
            menu_add()
        elif choice == "4":
            menu_search()
        elif choice == "5":
            menu_update()
        elif choice == "6":
            menu_delete()
        elif choice == "7":
            menu_place_order()
        elif choice == "8":
            menu_make_payment()
        elif choice == "9":
            menu_cancel()
        elif choice == "10":
            menu_review()
        elif choice == "0":
            print("Goodbye.")
            break
        else:
            print("Invalid choice.")
if __name__ == "__main__":
    main()
