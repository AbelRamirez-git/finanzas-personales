import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import database.db as db
from core.comandos import procesar_comando
from core.consultas import ingresos_totales, gastos_totales
from excel import exportar_excel as excel
from openpyxl import load_workbook


class RegressionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        p = patch.object(db, "DB_PATH", self.root / "test.db")
        p.start()
        self.addCleanup(p.stop)
        p = patch.object(excel, "EXCEL_PATH", self.root / "test.xlsx")
        p.start()
        self.addCleanup(p.stop)
        db.crear_base_datos()

    def test_amounts_are_strict_integers(self):
        for amount in (True, 1.5, "10.5", 0, -1, 2**63):
            with self.subTest(amount=amount), self.assertRaises(ValueError):
                db.registrar_movimiento("gasto", "test", "test", amount)
        self.assertEqual(gastos_totales(), 0)

    def test_invalid_command_does_not_write(self):
        for command in ("gasto 12.5 comida", "ingreso 100abc", "gasto 1,000 comida"):
            with self.subTest(command=command):
                self.assertIn("No entendí", procesar_comando(command))
        self.assertEqual((ingresos_totales(), gastos_totales()), (0, 0))

    def test_parallel_savings(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(db.agregar_ahorro, [100] * 20))
        self.assertEqual(db.obtener_ahorro_actual(), 2000)
        with db.conectar() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM ahorro_historial").fetchone()[0], 20)

    def test_savings_reject_invalid_amount_and_accept_zero_adjustment(self):
        for amount in (True, 1.5, -1, "1.5"):
            with self.subTest(amount=amount), self.assertRaises(ValueError):
                db.establecer_ahorro(amount)
        self.assertEqual(db.establecer_ahorro(0), 0)

    def test_export_real_workbook(self):
        db.registrar_movimiento("ingreso", "salario", "demo", 150000)
        db.agregar_ahorro(10000)
        path = excel.exportar_excel()
        book = load_workbook(path, read_only=True)
        try:
            self.assertEqual(book.sheetnames, ["Movimientos", "Historial ahorro"])
            self.assertEqual(book["Movimientos"]["F2"].value, 150000)
            self.assertEqual(book["Historial ahorro"]["D2"].value, 10000)
        finally:
            book.close()
