import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database.db as db
from web.app import app


class HttpTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = patch.object(db, "DB_PATH", Path(tmp.name) / "test.db")
        p.start()
        self.addCleanup(p.stop)
        p = patch.object(db, "_exportar_excel_seguro")
        p.start()
        self.addCleanup(p.stop)
        db.crear_base_datos()
        app.config["TESTING"] = True
        self.client = app.test_client()

    def test_dashboard_empty(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)

    def test_invalid_payloads(self):
        for payload in ([], [1], 42, "texto", {}, {"texto": 1}, {"texto": " "}):
            with self.subTest(payload=payload):
                self.assertEqual(self.client.post("/comando", json=payload).status_code, 400)

    def test_command_persists_income(self):
        response = self.client.post("/comando", json={"texto": "ingreso 50000 salario"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("50.000", response.get_json()["respuesta"])
        with db.conectar() as conn:
            self.assertEqual(conn.execute("SELECT SUM(valor) FROM movimientos").fetchone()[0], 50000)
