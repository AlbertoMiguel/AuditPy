"""Repositorio de contratos sobre SQLite implementando ContratoRepository."""

import json
import logging
import sqlite3
from pathlib import Path
from typing import List, Optional

from ...domain.entities.contrato import ContratoDTO

logger = logging.getLogger(__name__)


class ContratoSQLiteRepository:
    """Persiste contratos en una base de datos SQLite."""

    def __init__(self, db_path: str = "./data/contratos.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.row_factory = sqlite3.Row
        self._crear_tablas()

    def _crear_tablas(self):
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS contratos (
                id TEXT PRIMARY KEY,
                expediente TEXT,
                lote TEXT,
                organo TEXT,
                adjudicatario_cif TEXT,
                adjudicatario_nombre TEXT,
                objeto TEXT,
                fecha_adjudicacion TEXT,
                categoria TEXT,
                importe_adjudicado REAL,
                moneda TEXT,
                url_origen TEXT,
                datos_json TEXT
            )
            """
        )
        self._conn.commit()

    def guardar(self, contrato: ContratoDTO) -> None:
        datos = json.dumps(contrato.__dict__, default=str, ensure_ascii=False)
        self._conn.execute(
            """
            INSERT OR REPLACE INTO contratos
            (id, expediente, lote, organo, adjudicatario_cif, adjudicatario_nombre,
             objeto, fecha_adjudicacion, categoria, importe_adjudicado, moneda,
             url_origen, datos_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                getattr(contrato, "id", None) or getattr(contrato, "identificador_expediente", ""),
                getattr(contrato, "identificador_expediente", ""),
                getattr(contrato, "lote", ""),
                getattr(contrato, "organo_contratacion", ""),
                getattr(contrato, "adjudicatario_cif", ""),
                getattr(contrato, "adjudicatario_nombre", ""),
                getattr(contrato, "objeto_contrato", ""),
                getattr(contrato, "fecha_adjudicacion", ""),
                getattr(contrato, "categoria", ""),
                getattr(contrato, "cbc_total_amount", None),
                getattr(contrato, "moneda", ""),
                getattr(contrato, "url_origen", ""),
                datos,
            ),
        )
        self._conn.commit()

    def obtener_todos(self) -> List[ContratoDTO]:
        rows = self._conn.execute("SELECT datos_json FROM contratos").fetchall()
        result = []
        for row in rows:
            try:
                result.append(json.loads(row["datos_json"]))
            except Exception:
                pass
        return result

    def obtener_count(self) -> int:
        return self._conn.execute("SELECT COUNT(*) FROM contratos").fetchone()[0]

    def limpiar(self) -> None:
        self._conn.execute("DELETE FROM contratos")
        self._conn.commit()

    def cerrar(self) -> None:
        self._conn.close()