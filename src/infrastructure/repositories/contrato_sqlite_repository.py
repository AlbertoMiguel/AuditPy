"""Repositorio opcional de contratos sobre SQLite."""

import json
import sqlite3
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from ...application.models.contrato_dto import ContratoDTO
from ...application.ports.contrato_repository import ContratoRepository
from ...domain.valueobjects.version_expediente import VersionExpediente


class ContratoSQLiteRepository(ContratoRepository):
    """Persiste contratos y reconstruye su DTO e historial tipados."""

    def __init__(self, db_path: str | Path = "./data/contratos.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.row_factory = sqlite3.Row
        self._crear_tablas()

    def _crear_tablas(self) -> None:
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
        datos_dict = asdict(contrato)
        if not contrato.versiones:
            importe = (
                contrato.importe_adjudicado_neto
                if contrato.importe_adjudicado_neto is not None
                else contrato.cbc_total_amount
            )
            datos_dict["versiones"] = [
                VersionExpediente(
                    expediente=contrato.identificador_expediente or contrato.id,
                    lote=contrato.identificador_lote,
                    numero_version=1,
                    identificador_anuncio=contrato.identificador_anuncio or contrato.id,
                    fecha_actualizacion=contrato.fecha_actualizacion,
                    estado_adjudicacion=contrato.estado_adjudicacion,
                    importe_adjudicado=importe,
                    moneda=contrato.moneda,
                    adjudicatario_cif=contrato.adjudicatario_cif or contrato.cbc_company_id,
                    organo=contrato.cbc_contracting_authority_id,
                    url_origen=contrato.url_origen,
                    seleccionada=True,
                    motivo_seleccion=contrato.motivo_seleccion_version or "version_unica",
                ).como_dict()
            ]
        datos = json.dumps(datos_dict, default=str, ensure_ascii=False)
        self._conn.execute(
            """
            INSERT OR REPLACE INTO contratos
            (id, expediente, lote, organo, adjudicatario_cif, adjudicatario_nombre,
             objeto, fecha_adjudicacion, categoria, importe_adjudicado, moneda,
             url_origen, datos_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                contrato.id or contrato.identificador_expediente,
                contrato.identificador_expediente,
                contrato.identificador_lote,
                contrato.cbc_contracting_authority_id,
                contrato.adjudicatario_cif,
                contrato.adjudicatario_nombre,
                contrato.cbc_contract_object,
                contrato.cbc_issue_date,
                contrato.tipo_contrato,
                (
                    str(contrato.importe_adjudicado_neto)
                    if contrato.importe_adjudicado_neto is not None
                    else None
                ),
                contrato.moneda,
                contrato.url_origen,
                datos,
            ),
        )
        self._conn.commit()

    @staticmethod
    def _reconstruir_contrato(datos_json: str) -> ContratoDTO:
        datos = json.loads(datos_json)
        if not isinstance(datos, dict):
            raise ValueError("Los datos persistidos del contrato deben ser un objeto JSON")
        versions = datos.get("versiones", ())
        if not isinstance(versions, (list, tuple)):
            raise ValueError("El historial persistido del contrato no es una lista")
        datos["versiones"] = tuple(
            VersionExpediente(**version) for version in versions
        )
        return ContratoDTO(**datos)

    def obtener_todos(self) -> List[ContratoDTO]:
        rows = self._conn.execute(
            "SELECT datos_json FROM contratos ORDER BY rowid"
        ).fetchall()
        return [self._reconstruir_contrato(row["datos_json"]) for row in rows]

    def obtener_por_cif(self, cif: str) -> List[ContratoDTO]:
        return [
            contrato
            for contrato in self.obtener_todos()
            if contrato.cbc_company_id == cif
        ]

    @staticmethod
    def _orden_version(version: VersionExpediente) -> tuple[datetime, str]:
        try:
            fecha = datetime.fromisoformat(
                version.fecha_actualizacion.replace("Z", "+00:00")
            )
        except ValueError:
            fecha = datetime.min.replace(tzinfo=timezone.utc)
        if fecha.tzinfo is None:
            fecha = fecha.replace(tzinfo=timezone.utc)
        return fecha.astimezone(timezone.utc), version.identificador_anuncio

    def obtener_historial(
        self,
        expediente: str,
        lote: Optional[str] = None,
        organo: Optional[str] = None,
    ) -> List[VersionExpediente]:
        versions = (
            version
            for contrato in self.obtener_todos()
            for version in contrato.versiones
            if version.expediente == expediente
            and (lote is None or version.lote == lote)
            and (organo is None or version.organo == organo)
        )
        return sorted(versions, key=self._orden_version)

    def obtener_count(self) -> int:
        return self._conn.execute(
            "SELECT COUNT(*) FROM contratos"
        ).fetchone()[0]

    def limpiar(self) -> None:
        self._conn.execute("DELETE FROM contratos")
        self._conn.commit()

    def cerrar(self) -> None:
        self._conn.close()
