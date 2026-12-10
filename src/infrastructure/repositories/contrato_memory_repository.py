"""Repositorio en memoria con consolidación e historial de versiones."""

import logging
from dataclasses import replace
from datetime import datetime, timezone
from typing import List, Optional

from ...application.models.contrato_dto import ContratoDTO
from ...application.ports.contrato_repository import ContratoRepository
from ...domain.valueobjects.version_expediente import VersionExpediente


_MIN_FECHA = datetime.min.replace(tzinfo=timezone.utc)
logger = logging.getLogger(__name__)


class ContratoMemoryRepository(ContratoRepository):
    """Almacena una versión vigente por expediente/lote y conserva las anteriores."""

    def __init__(self):
        self._contratos: List[ContratoDTO] = []
        self._indices_por_clave: dict[tuple[str, str, str, str, str], int] = {}
        self._historiales: dict[
            tuple[str, str, str, str, str],
            list[VersionExpediente],
        ] = {}
        self.duplicados_detectados = 0
        self.versiones_reemplazadas = 0
        self.versiones_ignoradas = 0
        self.versiones_historial_duplicadas = 0

    @staticmethod
    def _clave(contrato: ContratoDTO) -> tuple[str, str, str, str, str]:
        identificador = (
            contrato.identificador_expediente
            or contrato.identificador_anuncio
            or contrato.id
        )
        adjudicatario_sin_lote = (
            ""
            if contrato.identificador_lote
            else contrato.adjudicatario_cif or contrato.cbc_company_id
        )
        organo_sin_identificar = (
            ""
            if contrato.cbc_contracting_authority_id
            else contrato.identificador_anuncio or contrato.id
        )
        return (
            identificador,
            contrato.identificador_lote,
            adjudicatario_sin_lote,
            contrato.cbc_contracting_authority_id,
            organo_sin_identificar,
        )

    @staticmethod
    def _fecha_orden(value: str) -> datetime:
        if not value:
            return _MIN_FECHA
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            logger.warning("Fecha de actualización no válida en versión de expediente: %r", value)
            return _MIN_FECHA
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)

    @classmethod
    def _crear_version(cls, contrato: ContratoDTO) -> VersionExpediente:
        importe = (
            contrato.importe_adjudicado_neto
            if contrato.importe_adjudicado_neto is not None
            else contrato.cbc_total_amount
        )
        return VersionExpediente(
            expediente=contrato.identificador_expediente or contrato.id,
            lote=contrato.identificador_lote,
            numero_version=0,
            identificador_anuncio=contrato.identificador_anuncio or contrato.id,
            fecha_actualizacion=contrato.fecha_actualizacion,
            estado_adjudicacion=contrato.estado_adjudicacion,
            importe_adjudicado=importe,
            moneda=contrato.moneda,
            adjudicatario_cif=contrato.adjudicatario_cif or contrato.cbc_company_id,
            organo=contrato.cbc_contracting_authority_id,
            url_origen=contrato.url_origen,
        )

    @classmethod
    def _orden_version(cls, version: VersionExpediente) -> tuple:
        return (
            cls._fecha_orden(version.fecha_actualizacion),
            version.identificador_anuncio,
            version.estado_adjudicacion,
            str(version.importe_adjudicado),
        )

    def _agregar_version(
        self,
        historial: list[VersionExpediente],
        version: VersionExpediente,
    ) -> bool:
        normalized = replace(
            version,
            numero_version=0,
            seleccionada=False,
            motivo_seleccion="",
        )
        if any(existing.clave_contenido() == normalized.clave_contenido() for existing in historial):
            self.versiones_historial_duplicadas += 1
            return False
        historial.append(normalized)
        return True

    def guardar(self, contrato: ContratoDTO) -> None:
        """Consolida por expediente/lote/órgano y retiene cada versión distinta."""
        clave = self._clave(contrato)
        indice = self._indices_por_clave.get(clave)
        historial = self._historiales.setdefault(clave, [])

        for version in contrato.versiones:
            self._agregar_version(historial, version)
        incoming_version = self._crear_version(contrato)
        incoming_already_in_input = any(
            version.clave_contenido() == incoming_version.clave_contenido()
            for version in contrato.versiones
        )
        incoming_nueva = (
            False
            if incoming_already_in_input
            else self._agregar_version(historial, incoming_version)
        )

        if indice is None:
            self._indices_por_clave[clave] = len(self._contratos)
            seleccionada = contrato
            motivo_seleccion = (
                contrato.motivo_seleccion_version
                or ("version_unica" if len(historial) == 1 else "version_seleccionada_en_origen")
            )
            self._contratos.append(contrato)
        else:
            existente = self._contratos[indice]
            self.duplicados_detectados += 1
            incoming_date = self._fecha_orden(contrato.fecha_actualizacion)
            existing_date = self._fecha_orden(existente.fecha_actualizacion)
            same_snapshot = (
                incoming_version.clave_contenido()
                == self._crear_version(existente).clave_contenido()
            )
            if same_snapshot:
                seleccionada = existente
                motivo_seleccion = (
                    existente.motivo_seleccion_version or "version_repetida"
                )
            elif incoming_date >= existing_date:
                seleccionada = contrato
                if incoming_date > existing_date:
                    motivo_seleccion = "fecha_actualizacion_mas_reciente"
                else:
                    motivo_seleccion = "empate_fecha_actualizacion_ultima_recibida"
                if incoming_nueva:
                    self.versiones_reemplazadas += 1
            else:
                seleccionada = existente
                motivo_seleccion = (
                    existente.motivo_seleccion_version
                    or "se_conserva_fecha_actualizacion_mas_reciente"
                )
                if incoming_nueva:
                    self.versiones_ignoradas += 1

        selected_snapshot = self._crear_version(seleccionada)
        ordered_history = sorted(historial, key=self._orden_version)
        numbered_history = tuple(
            replace(
                version,
                numero_version=index,
                seleccionada=version.clave_contenido() == selected_snapshot.clave_contenido(),
                motivo_seleccion=(
                    motivo_seleccion
                    if version.clave_contenido() == selected_snapshot.clave_contenido()
                    else ""
                ),
            )
            for index, version in enumerate(ordered_history, start=1)
        )
        stored_contract = replace(
            seleccionada,
            versiones=numbered_history,
            motivo_seleccion_version=motivo_seleccion,
        )
        if indice is None:
            self._contratos[-1] = stored_contract
        else:
            self._contratos[indice] = stored_contract
        self._historiales[clave] = list(numbered_history)

    def obtener_todos(self) -> List[ContratoDTO]:
        """Devuelve la versión seleccionada por expediente/lote con su historial."""
        return list(self._contratos)

    def obtener_por_cif(self, cif: str) -> List[ContratoDTO]:
        return [contrato for contrato in self._contratos if contrato.cbc_company_id == cif]

    def obtener_historial(
        self,
        expediente: str,
        lote: Optional[str] = None,
        organo: Optional[str] = None,
    ) -> List[VersionExpediente]:
        """Devuelve historial cronológico, filtrable por lote y órgano."""
        histories = (
            versions
            for (
                record_expediente,
                record_lote,
                _,
                record_organo,
                _,
            ), versions
            in self._historiales.items()
            if record_expediente == expediente
            and (lote is None or record_lote == lote)
            and (organo is None or record_organo == organo)
        )
        return sorted(
            (version for history in histories for version in history),
            key=self._orden_version,
        )

    def limpiar(self) -> None:
        self._contratos.clear()
        self._indices_por_clave.clear()
        self._historiales.clear()
        self.duplicados_detectados = 0
        self.versiones_reemplazadas = 0
        self.versiones_ignoradas = 0
        self.versiones_historial_duplicadas = 0

    def obtener_count(self) -> int:
        """Devuelve el número de contratos vigentes consolidado."""
        return len(self._contratos)
