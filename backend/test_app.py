"""Pengujian API Kantin Kampus. Jalankan dari folder kantin-kampus:
python -m unittest discover -s backend -p "test_app.py" -v
"""

import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import app as backend


class TestKantin(unittest.TestCase):
    def setUp(self):
        # Tiap pengujian mendapat database kosong yang berbeda.
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name) / "test.db"
        self.enterContext(patch.object(backend, "DATABASE", path))
        self.enterContext(patch.dict(backend.app.config, TESTING=True))
        with closing(backend.get_db_connection()) as db:
            active = db.execute("PRAGMA database_list").fetchone()[2]
            self.assertEqual(Path(active).resolve(), path.resolve(),
                             "Koneksi tidak menggunakan database uji.")
        backend.init_db()
        backend.seed_menu()
        self.client = backend.app.test_client()
        self.order = {
            "customer_name": "Mahasiswa Uji",
            "nim": "00123",
            "items": [{"menu_id": 1, "quantity": 2},
                      {"menu_id": 3, "quantity": 1}],
        }

    def create(self):
        response = self.client.post("/api/orders", json=self.order)
        self.assertEqual(response.status_code, 201, response.get_data(as_text=True))
        return response.get_json()

    def update(self, oid, status, expected):
        response = self.client.patch(f"/api/orders/{oid}/status",
                                     json={"status": status})
        self.assertEqual(response.status_code, expected)
        self.assertEqual(response.json["success"], expected == 200)
        return response.json

    def detail(self, oid):
        response = self.client.get(f"/api/orders/{oid}")
        self.assertEqual(response.status_code, 200)
        return response.json["data"]

    def test_index(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "running")

    def test_health(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["database"], "connected")
        self.assertEqual(response.json["status"], "healthy")

    def test_menu_tanpa_duplikasi(self):
        self.assertEqual(backend.seed_menu(), 0)
        response = self.client.get("/api/menu")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["total"], 4)
        self.assertEqual([m["id"] for m in response.json["data"]], [1, 2, 3, 4])

    def test_pesanan_baru(self):
        self.order["total_price"] = 1  # Server harus menghitung sendiri.
        data = self.create()
        self.assertTrue(data["success"])
        self.assertEqual(data["status"], "Diterima")
        self.assertEqual(data["total_price"], 35000)

    def test_jumlah_tidak_valid(self):
        for value in (0, -1, 100, True, "2", 1.5):
            with self.subTest(quantity=value):
                self.order["items"][1]["quantity"] = value
                response = self.client.post("/api/orders", json=self.order)
                self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.get("/api/orders").json["total"], 0)

    def test_menu_tidak_ditemukan(self):
        self.order["items"][1]["menu_id"] = 999
        response = self.client.post("/api/orders", json=self.order)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.client.get("/api/orders").json["total"], 0)

    def test_menu_habis(self):
        with closing(backend.get_db_connection()) as db, db:
            db.execute("UPDATE menu SET available = 0 WHERE id = 3")
        response = self.client.post("/api/orders", json=self.order)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(self.client.get("/api/orders").json["total"], 0)

    def test_riwayat_dan_filter(self):
        first = self.create()["order_id"]
        self.order["nim"] = "00456"
        second = self.create()["order_id"]
        history = self.client.get("/api/orders")
        self.assertEqual(history.status_code, 200)
        self.assertEqual([r["id"] for r in history.json["data"]], [second, first])
        filtered = self.client.get("/api/orders?nim=00123")
        self.assertEqual(filtered.status_code, 200)
        self.assertEqual([r["id"] for r in filtered.json["data"]], [first])
        self.assertEqual(self.client.get("/api/orders?nim=999").json["data"], [])
        self.assertEqual(self.client.get("/api/orders?nim=abc").status_code, 400)

    def test_detail_dan_harga_transaksi(self):
        oid = self.create()["order_id"]
        with closing(backend.get_db_connection()) as db, db:
            db.execute("UPDATE menu SET price = 17000 WHERE id = 1")
        data = self.detail(oid)
        self.assertEqual(data["total_items"], 3)
        self.assertEqual(data["total_price"], 35000)
        self.assertEqual([r["subtotal"] for r in data["items"]], [30000, 5000])

    def test_pesanan_tidak_ditemukan(self):
        self.assertEqual(self.client.get("/api/orders/999").status_code, 404)
        self.update(999, "Dimasak", 404)

    def test_status_berurutan(self):
        oid = self.create()["order_id"]
        for old, new in (("Diterima", "Dimasak"), ("Dimasak", "Siap Diambil"),
                         ("Siap Diambil", "Siap Diambil")):
            data = self.update(oid, new, 200)
            self.assertEqual(data["previous_status"], old)
            self.assertEqual(self.detail(oid)["status"], new)
        self.assertEqual(self.detail(oid)["total_price"], 35000)

    def test_status_ditolak(self):
        oid = self.create()["order_id"]
        self.update(oid, "Selesai", 400)
        self.update(oid, "Siap Diambil", 409)
        self.assertEqual(self.detail(oid)["status"], "Diterima")
        self.update(oid, "Dimasak", 200)
        self.update(oid, "Diterima", 409)
        self.assertEqual(self.detail(oid)["status"], "Dimasak")


    def test_health_endpoint(self):
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json["status"], "healthy")
        self.assertEqual(r.json["database"], "connected")

    def test_container_id(self):
        r = self.client.get("/api/menu")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json["container_id"])

    def test_handled_by_header(self):
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertIn("X-Handled-By", r.headers)
        self.assertEqual(r.headers["X-Handled-By"], r.json["container_id"])

    def test_put_status(self):
        oid = self.create()["order_id"]
        r = self.client.put(f"/api/orders/{oid}/status", json={"status": "Dimasak"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json["status"], "Dimasak")
        self.assertEqual(self.detail(oid)["status"], "Dimasak")

    def test_delete_order(self):
        oid = self.create()["order_id"]
        r = self.client.delete(f"/api/orders/{oid}")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json["success"])
        self.assertEqual(self.client.get(f"/api/orders/{oid}").status_code, 404)
        with closing(backend.get_db_connection()) as db:
            count = db.execute(
                "SELECT COUNT(*) FROM order_items WHERE order_id = ?", (oid,)
            ).fetchone()[0]
        self.assertEqual(count, 0)

    def test_delete_order_not_found(self):
        r = self.client.delete("/api/orders/999")
        self.assertEqual(r.status_code, 404)
        self.assertFalse(r.json["success"])



if __name__ == "__main__":
    unittest.main(verbosity=2)

    def test_health_endpoint(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "healthy")
        self.assertEqual(response.json["database"], "connected")

    def test_container_id(self):
        response = self.client.get("/api/menu")
        self.assertEqual(response.status_code, 200)
        self.assertIn("container_id", response.json)
        self.assertTrue(response.json["container_id"])

    def test_handled_by_header(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertIn("X-Handled-By", response.headers)
        self.assertEqual(
            response.headers["X-Handled-By"],
            response.json["container_id"]
        )

    def test_put_status(self):
        oid = self.create()["order_id"]

        response = self.client.put(
            f"/api/orders/{oid}/status",
            json={"status": "Dimasak"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["status"], "Dimasak")
        self.assertEqual(self.detail(oid)["status"], "Dimasak")

    def test_delete_order(self):
        oid = self.create()["order_id"]

        response = self.client.delete(
            f"/api/orders/{oid}"
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json["success"])

        detail = self.client.get(f"/api/orders/{oid}")
        self.assertEqual(detail.status_code, 404)

        with closing(backend.get_db_connection()) as db:
            count = db.execute(
                "SELECT COUNT(*) FROM order_items WHERE order_id = ?",
                (oid,)
            ).fetchone()[0]

        self.assertEqual(count, 0)

    def test_delete_order_not_found(self):
        response = self.client.delete("/api/orders/999")
        self.assertEqual(response.status_code, 404)
        self.assertFalse(response.json["success"])