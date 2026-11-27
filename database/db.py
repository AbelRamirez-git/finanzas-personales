import sqlite3
import re
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_ROOT / "finanzas.db"

TIPOS_VALIDOS = {"ingreso", "gasto"}


class ClosingConnection(sqlite3.Connection):
    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


def conectar():
    conexion = sqlite3.connect(DB_PATH, factory=ClosingConnection)
    conexion.row_factory = sqlite3.Row
    return conexion


def _normalizar_texto(valor, predeterminado=""):
    texto = str(valor or "").strip().lower()
    return texto or predeterminado


def _entero(valor, minimo=1):
    if type(valor) is int:
        numero = valor
    elif isinstance(valor, str) and re.fullmatch(r"[0-9]+", valor.strip()):
        numero = int(valor)
    else:
        raise ValueError("El valor debe ser un número entero.")
    if not minimo <= numero <= 2**63 - 1:
        raise ValueError("El valor está fuera del rango permitido.")
    return numero


def _validar_valor(valor):
    return _entero(valor)


def crear_base_datos():
    with conectar() as conexion:
        conexion.execute("""
            CREATE TABLE IF NOT EXISTS movimientos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT NOT NULL,
                tipo TEXT NOT NULL CHECK(tipo IN ('ingreso', 'gasto')),
                categoria TEXT NOT NULL,
                descripcion TEXT NOT NULL,
                valor INTEGER NOT NULL CHECK(valor > 0)
            )
        """)
        conexion.execute("""
            CREATE TABLE IF NOT EXISTS configuracion (
                clave TEXT PRIMARY KEY,
                valor INTEGER NOT NULL CHECK(valor >= 0)
            )
        """)
        conexion.execute("""
            CREATE TABLE IF NOT EXISTS ahorro_historial (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT NOT NULL,
                tipo TEXT NOT NULL CHECK(tipo IN ('aporte', 'retiro', 'ajuste')),
                valor INTEGER NOT NULL CHECK(valor >= 0),
                ahorro_resultante INTEGER NOT NULL CHECK(ahorro_resultante >= 0),
                descripcion TEXT NOT NULL
            )
        """)
        conexion.execute(
            "INSERT OR IGNORE INTO configuracion (clave, valor) VALUES ('ahorro_actual', 0)"
        )

        migrada = conexion.execute(
            "SELECT valor FROM configuracion WHERE clave = 'migracion_ahorro_v2'"
        ).fetchone()
        if not migrada:
            columnas = [fila[1] for fila in conexion.execute("PRAGMA table_info(movimientos)").fetchall()]
            if "tipo" in columnas:
                legado = conexion.execute(
                    "SELECT COALESCE(SUM(valor), 0) FROM movimientos WHERE LOWER(tipo) = 'ahorro'"
                ).fetchone()[0]
                ahorro_config = conexion.execute(
                    "SELECT valor FROM configuracion WHERE clave = 'ahorro_actual'"
                ).fetchone()[0]
                if legado and ahorro_config == 0:
                    conexion.execute(
                        "UPDATE configuracion SET valor = ? WHERE clave = 'ahorro_actual'",
                        (int(legado),),
                    )
                conexion.execute("DELETE FROM movimientos WHERE LOWER(tipo) = 'ahorro'")
            conexion.execute(
                "INSERT OR REPLACE INTO configuracion (clave, valor) VALUES ('migracion_ahorro_v2', 1)"
            )
        conexion.commit()


def registrar_movimiento(tipo, categoria, descripcion, valor):
    crear_base_datos()
    tipo = _normalizar_texto(tipo)
    if tipo not in TIPOS_VALIDOS:
        raise ValueError("Tipo inválido. Debe ser ingreso o gasto.")

    categoria = _normalizar_texto(categoria, "general")
    descripcion = _normalizar_texto(descripcion, categoria)
    valor = _validar_valor(valor)
    fecha = datetime.now().strftime("%Y-%m-%d")

    with conectar() as conexion:
        cursor = conexion.execute(
            """
            INSERT INTO movimientos (fecha, tipo, categoria, descripcion, valor)
            VALUES (?, ?, ?, ?, ?)
            """,
            (fecha, tipo, categoria, descripcion, valor),
        )
        conexion.commit()
        movimiento_id = cursor.lastrowid

    _exportar_excel_seguro()
    return movimiento_id


def actualizar_movimiento(movimiento_id, tipo, categoria, descripcion, valor):
    crear_base_datos()
    movimiento_id = _entero(movimiento_id)

    tipo = _normalizar_texto(tipo)
    if tipo not in TIPOS_VALIDOS:
        raise ValueError("Tipo inválido. Debe ser ingreso o gasto.")
    categoria = _normalizar_texto(categoria, "general")
    descripcion = _normalizar_texto(descripcion, categoria)
    valor = _validar_valor(valor)

    with conectar() as conexion:
        cursor = conexion.execute(
            """
            UPDATE movimientos
            SET tipo = ?, categoria = ?, descripcion = ?, valor = ?
            WHERE id = ?
            """,
            (tipo, categoria, descripcion, valor, movimiento_id),
        )
        conexion.commit()
        if cursor.rowcount == 0:
            raise ValueError("No existe un movimiento con ese ID.")

    _exportar_excel_seguro()
    return True


def eliminar_movimiento(movimiento_id):
    crear_base_datos()
    movimiento_id = _entero(movimiento_id)

    with conectar() as conexion:
        cursor = conexion.execute("DELETE FROM movimientos WHERE id = ?", (movimiento_id,))
        conexion.commit()
        if cursor.rowcount == 0:
            raise ValueError("No existe un movimiento con ese ID.")

    _exportar_excel_seguro()
    return True


def obtener_ahorro_actual():
    crear_base_datos()
    with conectar() as conexion:
        fila = conexion.execute(
            "SELECT valor FROM configuracion WHERE clave = 'ahorro_actual'"
        ).fetchone()
    return int(fila["valor"]) if fila else 0


def _cambiar_ahorro(tipo, valor, descripcion):
    valor = _entero(valor, minimo=0 if tipo == "ajuste" else 1)
    crear_base_datos()
    fecha = datetime.now().strftime("%Y-%m-%d")
    with conectar() as conexion:
        # Read and write in one transaction to avoid lost updates.
        conexion.execute("BEGIN IMMEDIATE")
        actual = conexion.execute(
            "SELECT valor FROM configuracion WHERE clave = 'ahorro_actual'"
        ).fetchone()[0]
        if tipo == "aporte":
            nuevo = actual + valor
        elif tipo == "retiro":
            if valor > actual:
                raise ValueError("El retiro no puede ser mayor que el ahorro actual.")
            nuevo = actual - valor
        else:
            nuevo = valor
        _entero(nuevo, minimo=0)
        conexion.execute(
            "UPDATE configuracion SET valor = ? WHERE clave = 'ahorro_actual'",
            (nuevo,),
        )
        conexion.execute(
            """
            INSERT INTO ahorro_historial (fecha, tipo, valor, ahorro_resultante, descripcion)
            VALUES (?, ?, ?, ?, ?)
            """,
            (fecha, tipo, abs(nuevo - actual), nuevo, _normalizar_texto(descripcion, tipo)),
        )
    return nuevo


def establecer_ahorro(valor, descripcion="ajuste manual"):
    return _cambiar_ahorro("ajuste", valor, descripcion)


def agregar_ahorro(valor, descripcion="aporte manual"):
    return _cambiar_ahorro("aporte", valor, descripcion)


def retirar_ahorro(valor, descripcion="retiro manual"):
    return _cambiar_ahorro("retiro", valor, descripcion)


def _exportar_excel_seguro():
    try:
        from excel.exportar_excel import exportar_excel
        exportar_excel()
    except Exception as exc:
        print(f"Advertencia: no se pudo actualizar el Excel: {exc}")


if __name__ == "__main__":
    crear_base_datos()
    print(f"Base de datos lista en: {DB_PATH}")
