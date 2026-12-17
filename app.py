import os
import time
from flask import Flask, request, redirect, url_for, render_template_string
import mysql.connector
from mysql.connector import Error

app = Flask(__name__)

# Database configuration is supplied through environment variables.
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "user": os.getenv("DB_USER", "chaistall"),
    "password": os.getenv("DB_PASSWORD", "chaipassword"),
    "database": os.getenv("DB_NAME", "chaistall_db")
}

# Simple HTML interface.
HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>Chai Stall</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body {
            font-family: Arial, sans-serif;
            background: #fff8ed;
            margin: 40px auto;
            max-width: 850px;
            padding: 20px;
            color: #38251b;
        }
        h1 { color: #8b4513; }
        .card {
            background: white;
            padding: 18px;
            margin: 12px 0;
            border-radius: 10px;
        }
        input, button {
            padding: 10px;
            margin: 5px;
        }
        button {
            background: #8b4513;
            color: white;
            border: 0;
            cursor: pointer;
        }
    </style>
</head>
<body>
    <h1>Chai Stall ☕</h1>
    <p>Fresh chai, made with love!</p>

    <h2>Our Menu</h2>
    {% for item in menu %}
    <div class="card">
        <strong>{{ item.name }}</strong>
        <p>Price: ₹{{ item.price }}</p>
        <form method="POST" action="/order">
            <input type="hidden" name="item_id" value="{{ item.id }}">
            <input type="number" name="quantity" value="1" min="1" required>
            <button type="submit">Order Now</button>
        </form>
    </div>
    {% endfor %}

    <h2>Recent Orders</h2>
    {% for order in orders %}
    <div class="card">
        Order #{{ order.id }} -
        {{ order.item_name }} -
        Quantity: {{ order.quantity }} -
        ₹{{ order.total_price }}
    </div>
    {% else %}
    <p>No orders yet.</p>
    {% endfor %}
</body>
</html>
"""


def get_connection():
    return mysql.connector.connect(**DB_CONFIG)


def initialize_database():
    """Create the orders table and insert sample menu items."""
    for attempt in range(15):
        try:
            connection = get_connection()
            cursor = connection.cursor()

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS menu (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) NOT NULL UNIQUE,
                    price DECIMAL(10,2) NOT NULL
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS orders (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    item_id INT NOT NULL,
                    quantity INT NOT NULL,
                    total_price DECIMAL(10,2) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (item_id) REFERENCES menu(id)
                )
            """)

            cursor.execute("""
                INSERT IGNORE INTO menu (name, price)
                VALUES
                ('Regular Chai', 15.00),
                ('Ginger Chai', 20.00),
                ('Masala Chai', 25.00)
            """)

            connection.commit()
            cursor.close()
            connection.close()
            print("Database initialized successfully.")
            return

        except Error as error:
            print(f"Database not ready (attempt {attempt + 1}/15): {error}")
            time.sleep(2)

    raise RuntimeError("Could not connect to the MySQL database.")


@app.route("/")
def home():
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    cursor.execute("SELECT * FROM menu ORDER BY id")
    menu = cursor.fetchall()

    cursor.execute("""
        SELECT orders.id, menu.name AS item_name,
               orders.quantity, orders.total_price
        FROM orders
        JOIN menu ON orders.item_id = menu.id
        ORDER BY orders.id DESC
        LIMIT 10
    """)
    orders = cursor.fetchall()

    cursor.close()
    connection.close()

    return render_template_string(HTML, menu=menu, orders=orders)


@app.route("/order", methods=["POST"])
def place_order():
    item_id = request.form.get("item_id", type=int)
    quantity = request.form.get("quantity", type=int)

    if not item_id or not quantity or quantity < 1:
        return "Invalid order details", 400

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("SELECT price FROM menu WHERE id = %s", (item_id,))
    item = cursor.fetchone()

    if item is None:
        cursor.close()
        connection.close()
        return "Menu item not found", 404

    total = item[0] * quantity

    cursor.execute("""
        INSERT INTO orders (item_id, quantity, total_price)
        VALUES (%s, %s, %s)
    """, (item_id, quantity, total))

    connection.commit()
    cursor.close()
    connection.close()

    return redirect(url_for("home"))


@app.route("/health")
def health():
    try:
        connection = get_connection()
        connection.close()
        return {"status": "healthy", "database": "connected"}, 200
    except Error:
        return {"status": "unhealthy", "database": "disconnected"}, 503


if __name__ == "__main__":
    initialize_database()
    app.run(host="0.0.0.0", port=5000)