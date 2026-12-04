"""Especificaciones de reglas para contratos menores adjudicados."""

import logging
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Optional, Sequence

from ..entities.contrato import Contrato

from ..valueobjects.normalizador_texto import NormalizadorTexto

logger = logging.getLogger(__name__)


def _decimal(value: Decimal | float | int) -> Decimal:
    return value if isinstance(value, Decimal) else Decimal(str(value))


def _categoria(contrato: Contrato) -> str:
    tipo = contrato.categoria_contrato.lower()
    if tipo in {"obra", "obras"}:
        return "obras"
    if tipo in {"suministro", "suministros"}:
        return "suministros"
    if tipo in {"servicio", "servicios"}:
        return "servicios"
    return "desconocido"


def _fecha(texto: str) -> Optional[date]:
    if not texto:
        return None
    try:
        return datetime.fromisoformat(texto.replace("Z", "+00:00")).date()
    except ValueError:
        try:
            return date.fromisoformat(texto[:10])
        except ValueError:
            return None


def _id_expediente(contrato: Contrato) -> str:
    return contrato.expediente or contrato.id


@dataclass(frozen=True)
class UmbralConfig:
    """Bandas y acumulados heurísticos de revisión, expresados en euros."""

    limite_inferior: Decimal
    limite_superior: Decimal
    acumulado_anual: Decimal

    def __post_init__(self):
        object.__setattr__(self, "limite_inferior", _decimal(self.limite_inferior))
        object.__setattr__(self, "limite_superior", _decimal(self.limite_superior))
        object.__setattr__(self, "acumulado_anual", _decimal(self.acumulado_anual))


@dataclass(frozen=True)
class ResultadoAcumulacionAnual:
    """Resultado tipado de una acumulación anual para revisión."""

    cif: str
    anno: int
    categoria: str
    importe: Decimal
    limite: Decimal
    contratos: tuple[Contrato, ...]
    bases: tuple[str, ...]


@dataclass
class ReglaLimite:
    """Marca importes dentro de una banda heurística de proximidad configurable."""

    umbral_servicios: UmbralConfig
    umbral_obras: UmbralConfig
    vigente_desde: date

    def _umbral_para(self, contrato: Contrato) -> Optional[UmbralConfig]:
        categoria = _categoria(contrato)
        if categoria == "obras":
            return self.umbral_obras
        if categoria in {"servicios", "suministros"}:
            return self.umbral_servicios
        return None

    def es_sospechoso(self, contrato: Contrato) -> bool:
        if not contrato.es_contrato_menor:
            return False
        fecha = _fecha(contrato.fecha_adjudicacion)
        if fecha is None or fecha < self.vigente_desde:
            return False
        umbral = self._umbral_para(contrato)
        if umbral is None:
            return False
        importe = _importe_heuristico(contrato)
        if importe is None:
            return False
        return umbral.limite_inferior <= importe <= umbral.limite_superior

    def obtener_rango_sospechoso(
        self,
        tipo_contrato: str = "servicios",
    ) -> tuple[Decimal, Decimal]:
        umbral = self.umbral_obras if tipo_contrato == "obras" else self.umbral_servicios
        return umbral.limite_inferior, umbral.limite_superior


@dataclass
class ReglaFraccionamientoTemporal:
    """Genera alertas heurísticas de grupos similares dentro de una ventana."""

    dias_ventana: int
    umbral_servicios: UmbralConfig
    umbral_obras: UmbralConfig
    vigente_desde: date
    similitud_objeto_minima: float
    prefijo_cpv: int

    def __post_init__(self):
        if self.dias_ventana < 1:
            raise ValueError("dias_ventana debe ser mayor que cero")
        if not 0 <= self.similitud_objeto_minima <= 1:
            raise ValueError("similitud_objeto_minima debe estar entre 0 y 1")
        if self.prefijo_cpv < 1:
            raise ValueError("prefijo_cpv debe ser mayor que cero")
        self._normalizador = NormalizadorTexto()

    def es_sospechoso(
        self,
        contratos: Sequence[Contrato],
        cif: str,
    ) -> list[tuple[Contrato, Contrato, Decimal, Decimal, tuple[Contrato, ...]]]:
        contratos_cif = self._contratos_elegibles(contratos, cif)
        preparados = [
            (contrato, _fecha(contrato.fecha_adjudicacion), _categoria(contrato))
            for contrato in contratos_cif
        ]
        preparados.sort(key=lambda item: item[1] or date.max)

        hallazgos = []
        vistos: set[tuple[str, ...]] = set()
        for inicio, (primero, fecha_inicio, categoria) in enumerate(preparados):
            if fecha_inicio is None:
                continue
            grupo = [primero]
            total = _importe_heuristico(primero)
            if total is None:
                continue
            for contrato, fecha, categoria_actual in preparados[inicio + 1:]:
                if fecha is None:
                    continue
                dias = (fecha - fecha_inicio).days
                if dias > self.dias_ventana:
                    break
                if categoria_actual != categoria:
                    continue
                if not self._objetos_similares(primero, contrato):
                    continue
                if self._clave_expediente(primero) == self._clave_expediente(contrato):
                    continue
                if any(
                    self._clave_expediente(contrato) == self._clave_expediente(anterior)
                    for anterior in grupo
                ):
                    continue
                importe = _importe_heuristico(contrato)
                if importe is None:
                    continue
                grupo.append(contrato)
                total += importe
                umbral = self._umbral(categoria).acumulado_anual
                if len(grupo) < 2 or total <= umbral:
                    continue

                clave = tuple(sorted(self._clave_expediente(item) for item in grupo))
                if clave not in vistos:
                    vistos.add(clave)
                    hallazgos.append((grupo[0], grupo[-1], total, umbral, tuple(grupo)))
                break
        return hallazgos

    def _contratos_elegibles(
        self,
        contratos: Sequence[Contrato],
        cif: str,
    ) -> list[Contrato]:
        unicos: dict[str, Contrato] = {}
        for contrato in contratos:
            if contrato.proveedor_cif != cif or not contrato.es_contrato_menor:
                continue
            if _importe_heuristico(contrato) is None:
                continue
            fecha = _fecha(contrato.fecha_adjudicacion)
            if (
                _categoria(contrato) == "desconocido"
                or fecha is None
                or fecha < self.vigente_desde
            ):
                continue
            clave = self._clave_expediente(contrato)
            existente = unicos.get(clave)
            if (
                existente is None
                or contrato.fecha_actualizacion > existente.fecha_actualizacion
            ):
                unicos[clave] = contrato
        return list(unicos.values())

    def _objetos_similares(self, primero: Contrato, segundo: Contrato) -> bool:
        cpv_primero = {
            value[:self.prefijo_cpv]
            for value in primero.codigos_cpv
            if len(value) >= self.prefijo_cpv
        }
        cpv_segundo = {
            value[:self.prefijo_cpv]
            for value in segundo.codigos_cpv
            if len(value) >= self.prefijo_cpv
        }
        if cpv_primero & cpv_segundo:
            return True
        return self._normalizador.son_similares(
            primero.objeto,
            segundo.objeto,
            self.similitud_objeto_minima,
        )

    def _umbral(self, categoria: str) -> UmbralConfig:
        return self.umbral_obras if categoria == "obras" else self.umbral_servicios

    @staticmethod
    def _clave_expediente(contrato: Contrato) -> str:
        expediente = _id_expediente(contrato)
        return f"{expediente}::{contrato.lote}"


@dataclass
class ReglaAnualNatural:
    """Genera alertas de acumulación anual heurística por adjudicatario y categoría."""

    umbral_servicios: UmbralConfig
    umbral_obras: UmbralConfig
    vigente_desde: date

    def es_sospechoso(
        self,
        contratos: Sequence[Contrato],
        cif: str,
    ) -> list[ResultadoAcumulacionAnual]:
        por_anno: dict[tuple[int, str], list[Contrato]] = {}
        unicos: dict[str, Contrato] = {}
        for contrato in contratos:
            if contrato.proveedor_cif != cif or not contrato.es_contrato_menor:
                continue
            if _importe_heuristico(contrato) is None:
                continue
            fecha = _fecha(contrato.fecha_adjudicacion)
            categoria = _categoria(contrato)
            if (
                fecha is None
                or fecha < self.vigente_desde
                or categoria == "desconocido"
            ):
                continue
            clave = ReglaFraccionamientoTemporal._clave_expediente(contrato)
            existente = unicos.get(clave)
            if existente is not None:
                if contrato.fecha_actualizacion <= existente.fecha_actualizacion:
                    continue
                fecha_existente = _fecha(existente.fecha_adjudicacion)
                if fecha_existente is not None:
                    por_anno[(fecha_existente.year, _categoria(existente))].remove(
                        existente
                    )
            unicos[clave] = contrato
            por_anno.setdefault((fecha.year, categoria), []).append(contrato)

        alertas: list[ResultadoAcumulacionAnual] = []
        for (anno, categoria), contratos_anno in por_anno.items():
            total = sum(
                (
                    importe
                    for contrato in contratos_anno
                    if (importe := _importe_heuristico(contrato)) is not None
                ),
                Decimal("0"),
            )
            umbral = self.umbral_obras if categoria == "obras" else self.umbral_servicios
            if total > umbral.acumulado_anual:
                alertas.append(
                    ResultadoAcumulacionAnual(
                        cif=cif,
                        anno=anno,
                        categoria=categoria,
                        importe=total,
                        limite=umbral.acumulado_anual,
                        contratos=tuple(contratos_anno),
                        bases=tuple(
                        _base_importe_heuristico(contrato)
                        for contrato in contratos_anno
                    ),
                    )
                )
        return alertas


def _importe_heuristico(contrato: Contrato) -> Optional[Decimal]:
    return contrato.importe_para_revision


def _base_importe_heuristico(contrato: Contrato) -> str:
    return contrato.base_importe_para_revision
