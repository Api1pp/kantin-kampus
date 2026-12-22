import os
import sqlite3
from pathlib import Path
from contextlib import closing
import socket
from flask import Flask, jsonify, request

# Inisialisasi aplikasi Flask
app = Flask(__name__)

# Identitas instance backend
CONTAINER_ID = socket.gethostname()


# Menambahkan identitas backend pada respons
@app.after_request
def add_container_identity(response):

    response.headers["X-Handled-By"] = CONTAINER_ID

    if response.is_json:
        data = response.get_json(silent=True)

        if isinstance(data, dict):
            data["container_id"] = CONTAINER_ID
            response.set_data(app.json.dumps(data))

    return response


# Konfigurasi lokasi database
BASE_DIR = Path(__file__).resolve().parent

DATABASE = Path(
    os.environ.get("DATABASE_PATH", BASE_DIR / "kantin.db")
)

# Membuat koneksi ke database SQLite
def get_db_connection():
    connection = sqlite3.connect(
        DATABASE,
        timeout=10
    )

    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")

    return connection

# Membuat struktur database
def init_db():
    DATABASE.parent.mkdir(parents=True, exist_ok=True)

    with closing(get_db_connection()) as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS menu (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                price INTEGER NOT NULL CHECK (price >= 0),
                description TEXT NOT NULL DEFAULT '',
                image TEXT NOT NULL DEFAULT '',
                available INTEGER NOT NULL DEFAULT 1
                    CHECK (available IN (0, 1))
            ) STRICT;

            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_name TEXT NOT NULL,
                nim TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Diterima'
                    CHECK (
                        status IN (
                            'Diterima',
                            'Dimasak',
                            'Siap Diambil'
                        )
                    ),
                total_price INTEGER NOT NULL
                    CHECK (total_price >= 0),
                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP
            ) STRICT;

            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY,
                order_id INTEGER NOT NULL,
                menu_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL
                    CHECK (quantity > 0),
                unit_price INTEGER NOT NULL
                    CHECK (unit_price >= 0),

                FOREIGN KEY (order_id)
                    REFERENCES orders(id)
                    ON DELETE CASCADE,

                FOREIGN KEY (menu_id)
                    REFERENCES menu(id)
            ) STRICT;
        """)

        connection.commit()

    print("Database berhasil diinisialisasi.")

def seed_menu():
    menus = [
        (
            1,
            "Nasi Goreng",
            "Makanan",
            15000,
            "Nasi goreng dengan telur dan acar."
        ),
        (
            2,
            "Ayam Geprek",
            "Makanan",
            18000,
            "Nasi, ayam geprek, dan sambal."
        ),
        (
            3,
            "Es Teh Manis",
            "Minuman",
            5000,
            "Teh manis dengan es batu."
        ),
        (
            4,
            "Es Jeruk",
            "Minuman",
            7000,
            "Jeruk peras dengan es batu."
        ),
    ]

    with closing(get_db_connection()) as db:
        with db:
            result = db.executemany("""
                INSERT INTO menu (
                    id,
                    name,
                    category,
                    price,
                    description
                )
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(id) DO NOTHING
            """, menus)

        return result.rowcount

# Endpoint utama
@app.route("/", methods=["GET"])
def index():
    
    return jsonify({
        "message": "Kantin Kampus API",
        "status": "running",
        "version": "1.0.0"
    }), 200

# Memeriksa kondisi backend dan database
@app.route("/health", methods=["GET"])
@app.route("/api/health", methods=["GET"])
def health_check():
    try:
        with closing(get_db_connection()) as db:
            db.execute("SELECT 1 FROM menu LIMIT 1").fetchone()

        return jsonify({
            "status": "healthy",
            "database": "connected"
        }), 200
    

    except sqlite3.Error:
        return jsonify({
            "status": "unhealthy",
            "database": "error"
        }), 503
    # Mengambil seluruh daftar menu
@app.route("/api/menu", methods=["GET"])
def get_menu():
    try:
        with closing(get_db_connection()) as db:
            menus = db.execute("""
                SELECT
                    id,
                    name,
                    category,
                    price,
                    description,
                    image,
                    available
                FROM menu
                ORDER BY id ASC
            """).fetchall()

        return jsonify({
            "success": True,
            "total": len(menus),
            "data": [dict(menu) for menu in menus]
        }), 200

    except sqlite3.Error:
        return jsonify({
            "success": False,
            "message": "Gagal mengambil data menu."
        }), 500

# Membuat pesanan baru
@app.route("/api/orders", methods=["POST"])
def create_order():

    def error(message, code=400):
        return jsonify({
            "success": False,
            "message": message
        }), code

    # Mengambil data JSON
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error("Kirim pesanan dalam bentuk objek JSON.")

    name = data.get("customer_name")
    nim = data.get("nim")
    items = data.get("items")

    # Validasi nama pelanggan
    if not isinstance(name, str) or not name.strip():
        return error("Nama pemesan wajib diisi.")

    # Validasi NIM
    if not isinstance(nim, str) or not nim.strip().isdecimal():
        return error("NIM harus berupa teks berisi angka.")

    # Validasi daftar pesanan
    if not isinstance(items, list) or not items:
        return error("Pilih minimal satu menu.")

    quantities = {}

    for item in items:

        if not isinstance(item, dict):
            return error("Format item tidak valid.")

        mid = item.get("menu_id")
        qty = item.get("quantity")

        if type(mid) is not int or not 1 <= mid < 2**63:
            return error("ID menu tidak valid.")

        if type(qty) is not int or not 1 <= qty <= 99:
            return error("Jumlah harus bilangan bulat 1 sampai 99.")

        if mid in quantities:
            return error("Gabungkan jumlah untuk menu yang sama.")

        quantities[mid] = qty

    try:
        with closing(get_db_connection()) as db, db:

            # Memulai transaksi database
            db.execute("BEGIN IMMEDIATE")

            details = []
            total = 0

            # Memeriksa menu dan menghitung harga
            for mid, qty in quantities.items():

                menu = db.execute("""
                    SELECT price, available
                    FROM menu
                    WHERE id = ?
                """, (mid,)).fetchone()

                if menu is None:
                    return error(
                        f"Menu {mid} tidak ditemukan.", 404
                    )

                if not menu["available"]:
                    return error(
                        f"Menu {mid} sedang habis.", 409
                    )

                total += menu["price"] * qty

                details.append((
                    mid,
                    qty,
                    menu["price"]
                ))

            # Menyimpan data pesanan utama
            order_id = db.execute("""
                INSERT INTO orders (
                    customer_name,
                    nim,
                    total_price
                )
                VALUES (?, ?, ?)
            """, (
                name.strip(),
                nim.strip(),
                total
            )).lastrowid

            # Menyimpan detail pesanan
            db.executemany("""
                INSERT INTO order_items (
                    order_id,
                    menu_id,
                    quantity,
                    unit_price
                )
                VALUES (?, ?, ?, ?)
            """, [
                (order_id, *row)
                for row in details
            ])

    except sqlite3.Error:
        app.logger.exception("Gagal menyimpan pesanan")

        return error(
            "Pesanan gagal disimpan.", 500
        )

    return jsonify({
        "success": True,
        "order_id": order_id,
        "total_price": total,
        "status": "Diterima"
    }), 201

# Mengambil daftar riwayat pesanan
@app.route("/api/orders", methods=["GET"])
def get_orders():

    try:
        nim = request.args.get("nim")

        query = """
            SELECT
                o.id,
                o.customer_name,
                o.nim,
                o.status,
                o.total_price,
                o.created_at,
                COALESCE(SUM(oi.quantity), 0) AS total_items
            FROM orders o
            LEFT JOIN order_items oi
                ON o.id = oi.order_id
        """

        params = []

        # Filter pesanan berdasarkan NIM
        if nim is not None:

            nim = nim.strip()

            if not nim.isdecimal():
                return jsonify({
                    "success": False,
                    "message": "NIM harus berisi angka."
                }), 400

            query += " WHERE o.nim = ?"
            params.append(nim)

        # Mengurutkan pesanan terbaru
        query += """
            GROUP BY o.id
            ORDER BY o.id DESC
        """

        with closing(get_db_connection()) as db:
            orders = db.execute(
                query, params
            ).fetchall()

        return jsonify({
            "success": True,
            "total": len(orders),
            "data": [dict(order) for order in orders]
        }), 200

    except sqlite3.Error:

        app.logger.exception(
            "Gagal mengambil riwayat pesanan"
        )

        return jsonify({
            "success": False,
            "message": "Gagal mengambil riwayat pesanan."
        }), 500

# Mengambil detail pesanan berdasarkan ID
@app.route("/api/orders/<int:order_id>", methods=["GET"])
def get_order_detail(order_id):

    if order_id < 1 or order_id >= 2**63:
        return jsonify({
            "success": False,
            "message": "ID pesanan tidak valid."
        }), 400

    try:
        with closing(get_db_connection()) as db:

            # Mengambil informasi pesanan
            order = db.execute("""
                SELECT
                    id,
                    customer_name,
                    nim,
                    status,
                    total_price,
                    created_at
                FROM orders
                WHERE id = ?
            """, (order_id,)).fetchone()

            # Memeriksa keberadaan pesanan
            if order is None:
                return jsonify({
                    "success": False,
                    "message": "Pesanan tidak ditemukan."
                }), 404

            # Mengambil rincian menu pesanan
            items = db.execute("""
                SELECT
                    oi.menu_id,
                    m.name AS menu_name,
                    m.category,
                    oi.quantity,
                    oi.unit_price,
                    oi.quantity * oi.unit_price AS subtotal
                FROM order_items oi
                JOIN menu m
                    ON oi.menu_id = m.id
                WHERE oi.order_id = ?
                ORDER BY oi.id ASC
            """, (order_id,)).fetchall()

            # Menggabungkan data pesanan dan detail menu
            order_data = dict(order)

            order_data["items"] = [
                dict(item) for item in items
            ]

            order_data["total_items"] = sum(
                item["quantity"] for item in items
            )

        return jsonify({
            "success": True,
            "data": order_data
        }), 200

    except sqlite3.Error:

        app.logger.exception(
            "Gagal mengambil detail pesanan"
        )

        return jsonify({
            "success": False,
            "message": "Gagal mengambil detail pesanan."
        }), 500

# Memperbarui status pesanan
@app.route("/api/orders/<int:order_id>/status", methods=["PUT", "PATCH"])
def update_order_status(order_id):

    # Validasi ID pesanan
    if not 1 <= order_id < 2**63:
        return jsonify({
            "success": False,
            "message": "ID tidak valid."
        }), 400

    # Mengambil data JSON
    data = request.get_json(silent=True)

    target = data.get("status") if isinstance(data, dict) else None

    # Daftar urutan status yang diperbolehkan
    stages = (
        "Diterima",
        "Dimasak",
        "Siap Diambil"
    )

    # Validasi status
    if target not in stages:
        return jsonify({
            "success": False,
            "message": "Status tidak valid."
        }), 400

    try:
        with closing(get_db_connection()) as db, db:

            # Memulai transaksi database
            db.execute("BEGIN IMMEDIATE")

            # Mengambil status pesanan saat ini
            row = db.execute("""
                SELECT status
                FROM orders
                WHERE id = ?
            """, (order_id,)).fetchone()

            # Memeriksa keberadaan pesanan
            if row is None:
                return jsonify({
                    "success": False,
                    "message": "Pesanan tidak ditemukan."
                }), 404

            current = row["status"]

            # Memeriksa urutan perubahan status
            if target != current:

                if stages.index(target) != stages.index(current) + 1:
                    return jsonify({
                        "success": False,
                        "status": current,
                        "message": "Status hanya boleh maju satu tahap."
                    }), 409

                # Memperbarui status pesanan
                db.execute("""
                    UPDATE orders
                    SET status = ?
                    WHERE id = ?
                """, (target, order_id))

    except sqlite3.Error:

        app.logger.exception(
            "Gagal memperbarui status pesanan"
        )

        return jsonify({
            "success": False,
            "message": "Gagal menyimpan status."
        }), 500

    # Mengirimkan hasil pembaruan
    return jsonify({
        "success": True,
        "order_id": order_id,
        "previous_status": current,
        "status": target
    }), 200

# Menghapus pesanan
@app.route("/api/orders/<int:order_id>", methods=["DELETE"])
def delete_order(order_id):

    if not 1 <= order_id < 2**63:
        return jsonify({
            "success": False,
            "message": "ID pesanan tidak valid."
        }), 400

    try:
        with closing(get_db_connection()) as db, db:

            db.execute("BEGIN IMMEDIATE")

            order = db.execute("""
                SELECT id, status
                FROM orders
                WHERE id = ?
            """, (order_id,)).fetchone()

            if order is None:
                return jsonify({
                    "success": False,
                    "message": "Pesanan tidak ditemukan."
                }), 404

            db.execute("""
                DELETE FROM orders
                WHERE id = ?
            """, (order_id,))

    except sqlite3.Error:

        app.logger.exception(
            "Gagal menghapus pesanan"
        )

        return jsonify({
            "success": False,
            "message": "Gagal menghapus pesanan."
        }), 500

    return jsonify({
        "success": True,
        "message": "Pesanan berhasil dihapus.",
        "order_id": order_id
    }), 200

# Menjalankan aplikasi
if __name__ == "__main__":
    init_db()

    inserted = seed_menu()
    print(f"{inserted} menu berhasil ditambahkan.")

    app.run(
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", 5000)),
        debug=False
    )