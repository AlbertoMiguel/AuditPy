"""Caso de uso: generar indicios auditables a partir de contratos menores."""

import logging
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from ..ports.configuracion_port import ConfiguracionPort
from ..ports.contrato_repository import ContratoDTO, ContratoRepository
from ...domain.specifications.reglas_fraccionamiento import (
    ReglaAnualNatural,
    ReglaFraccionamientoTemporal,
    ReglaLimite,
    UmbralConfig,
)
from ...domain.valueobjects.version_expediente import VersionExpediente

logger = logging.getLogger(__name__)


def _fecha(value: str) -> Optional[date]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
    except ValueError:
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            return None


def _importe_heuristico(contrato: ContratoDTO) -> Optional[Decimal]:
    if contrato.valor_estimado is not None:
        return contrato.valor_estimado
    if contrato.importe_adjudicado_neto is not None:
        return contrato.importe_adjudicado_neto
    return contrato.cbc_total_amount


def _base_importe_heuristico(contrato: ContratoDTO) -> str:
    if contrato.valor_estimado is not None:
        return "valor estimado (base IVA según campo de origen)"
    if contrato.importe_adjudicado_neto is not None:
        return "importe adjudicado neto reportado"
    return "importe adjudicado reportado (base IVA no verificada)"


@dataclass
class Alerta:
    """Indicio explicable y trazable, no una conclusión jurídica."""

    tipo_regla: str
    descripcion: str
    cif: str
    importe: Decimal
    objeto: str = ""
    detalle: str = ""
    cif_valido: bool = True
    adjudicatario_nombre: str = ""
    adjudicatario_cif: str = ""
    anno: Optional[int] = None
    categoria: str = ""
    expedientes: tuple[str, ...] = ()
    urls_origen: tuple[str, ...] = ()
    contratos_contribuyentes: tuple[ContratoDTO, ...] = field(default_factory=tuple)
    base_calculo: str = ""

    @property
    def versiones_usadas(self) -> tuple[VersionExpediente, ...]:
        versiones = []
        seen = set()
        for contrato in self.contratos_contribuyentes:
            for version in getattr(contrato, "versiones", ()):
                key = version.clave_contenido()
                if key not in seen:
                    seen.add(key)
                    versiones.append(version)
        return tuple(versiones)


class GenerarInformeAlertasUseCase:
    """Aplica reglas de revisión a contratos menores dentro del periodo elegido."""

    def __init__(
        self,
        repositorio: ContratoRepository,
        configuracion: ConfiguracionPort,
        periodo_anio: Optional[int | str] = None,
    ):
        self._repositorio = repositorio
        self._config = configuracion
        self._periodo_anio = int(periodo_anio) if periodo_anio is not None else None
        self._alertas: list[Alerta] = []

    def ejecutar(self) -> list[Alerta]:
        """Genera alertas con contratos y fuentes que permiten revisar el cálculo."""
        self._alertas.clear()
        contratos = [
            contrato
            for contrato in self._repositorio.obtener_todos()
            if contrato.es_contrato_menor
            and _importe_heuristico(contrato) is not None
            and (fecha := _fecha(contrato.cbc_issue_date)) is not None
            and (self._periodo_anio is None or fecha.year == self._periodo_anio)
        ]
        logger.info(
            "Generando alertas sobre %s contratos menores elegibles del periodo %s",
            len(contratos),
            self._periodo_anio or "completo",
        )

        umbrales = self._config.obtener_umbrales()
        umbral_servicios = UmbralConfig(**umbrales["servicios"])
        umbral_obras = UmbralConfig(**umbrales["obras"])
        indicadores_config = self._config.obtener_indicadores_riesgo()
        vigente_desde = date.fromisoformat(
            indicadores_config["umbral_legal"]["lcsp"]["vigente_desde"]
        )
        fraccionamiento_config = indicadores_config["indicadores_heuristicos"][
            "fraccionamiento"
        ]
        dias_ventana = self._config.obtener_dias_ventana()
        por_cif: dict[str, list[ContratoDTO]] = {}
        for contrato in contratos:
            por_cif.setdefault(contrato.cbc_company_id, []).append(contrato)

        regla_limite = ReglaLimite(
            umbral_servicios,
            umbral_obras,
            vigente_desde=vigente_desde,
        )
        for contrato in contratos:
            if not regla_limite.es_sospechoso(contrato):
                continue
            fecha = _fecha(contrato.cbc_issue_date)
            self._alertas.append(
                Alerta(
                    tipo_regla="Indicador heurístico 1 - Proximidad al umbral",
                    descripcion=(
                        f"Contrato menor {contrato.id} dentro de una banda configurable "
                        "de proximidad"
                    ),
                    cif=contrato.cbc_company_id,
                    importe=_importe_heuristico(contrato),
                    objeto=contrato.cbc_contract_object,
                    cif_valido=contrato.cif_valido,
                    adjudicatario_nombre=contrato.adjudicatario_nombre,
                    adjudicatario_cif=contrato.adjudicatario_cif,
                    anno=fecha.year if fecha else None,
                    categoria=contrato.tipo_contrato,
                    expedientes=(contrato.identificador_expediente or contrato.id,),
                    urls_origen=(contrato.url_origen,) if contrato.url_origen else (),
                    contratos_contribuyentes=(contrato,),
                    base_calculo=_base_importe_heuristico(contrato),
                    detalle=(
                        f"Importe: {_importe_heuristico(contrato):.2f} EUR "
                        f"({_base_importe_heuristico(contrato)}); banda heurística: "
                        f"{regla_limite.obtener_rango_sospechoso(contrato.tipo_contrato)} EUR; "
                        "alerta de proximidad, no límite legal."
                    ),
                )
            )

        regla_temporal = ReglaFraccionamientoTemporal(
            dias_ventana,
            umbral_servicios,
            umbral_obras,
            vigente_desde=vigente_desde,
            similitud_objeto_minima=float(
                fraccionamiento_config["similitud_objeto_minima"]
            ),
            prefijo_cpv=int(fraccionamiento_config["prefijo_cpv"]),
        )
        for cif, contratos_cif in por_cif.items():
            for primero, ultimo, total, limite, contribuyentes in regla_temporal.es_sospechoso(
                contratos_cif,
                cif,
            ):
                fechas = [_fecha(c.cbc_issue_date) for c in contribuyentes]
                categorias = {c.tipo_contrato for c in contribuyentes}
                prefijo_cpv = int(fraccionamiento_config["prefijo_cpv"])
                cpvs_comunes = {
                    cpv[:prefijo_cpv]
                    for cpv in (contribuyentes[0].cpv_codes or [])
                    if len(cpv) >= prefijo_cpv
                }
                for contrato in contribuyentes[1:]:
                    prefijos = {
                        cpv[:prefijo_cpv]
                        for cpv in (contrato.cpv_codes or [])
                        if len(cpv) >= prefijo_cpv
                    }
                    cpvs_comunes.intersection_update(prefijos)
                coincidencia = (
                    f"CPV comunes: {', '.join(sorted(cpvs_comunes))}"
                    if cpvs_comunes
                    else "objetos contractuales similares"
                )
                self._alertas.append(
                    Alerta(
                        tipo_regla="Indicador heurístico 2 - Coincidencia temporal y de objeto",
                        descripcion=(
                            f"Grupo de contratos menores similares en una ventana de "
                            f"{dias_ventana} días; requiere revisión"
                        ),
                        cif=cif,
                        importe=total,
                        objeto=" || ".join(c.cbc_contract_object for c in contribuyentes),
                        cif_valido=all(c.cif_valido for c in contribuyentes),
                        adjudicatario_nombre=" || ".join(
                            c.adjudicatario_nombre for c in contribuyentes if c.adjudicatario_nombre
                        ),
                        adjudicatario_cif=cif,
                        anno=fechas[0].year if fechas and fechas[0] else None,
                        categoria=next(iter(categorias)) if len(categorias) == 1 else "mixto",
                        expedientes=tuple(
                            c.identificador_expediente or c.id for c in contribuyentes
                        ),
                        urls_origen=tuple(c.url_origen for c in contribuyentes if c.url_origen),
                        contratos_contribuyentes=contribuyentes,
                        base_calculo=(
                            "Suma heurística; las bases de cada importe se detallan por expediente."
                        ),
                        detalle=(
                            f"Fechas: {primero.cbc_issue_date} a {ultimo.cbc_issue_date}; "
                            f"total heurístico: {total:.2f} EUR; referencia de acumulación: "
                            f"{limite:.2f} EUR; bases: "
                            + "; ".join(
                                f"{c.identificador_expediente or c.id}="
                                f"{_importe_heuristico(c):.2f} EUR "
                                f"({_base_importe_heuristico(c)})"
                                for c in contribuyentes
                            )
                            + "; "
                            f"{coincidencia}; expedientes: "
                            f"{', '.join(c.identificador_expediente or c.id for c in contribuyentes)}"
                            "; configuración heurística: "
                            f"días={dias_ventana}, similitud de objeto>="
                            f"{float(fraccionamiento_config['similitud_objeto_minima']):.0%}, "
                            f"prefijo CPV={prefijo_cpv}; la coincidencia y la suma solo "
                            "activan una alerta para revisión."
                        ),
                    )
                )

        regla_anual = ReglaAnualNatural(
            umbral_servicios,
            umbral_obras,
            vigente_desde=vigente_desde,
        )
        for cif, contratos_cif in por_cif.items():
            for resultado in regla_anual.es_sospechoso(contratos_cif, cif):
                contribuyentes = resultado["contratos"]
                self._alertas.append(
                    Alerta(
                        tipo_regla="Indicador heurístico 3 - Acumulación anual",
                        descripcion=(
                            "Acumulado anual supera el valor heurístico configurado; "
                            "requiere revisión"
                        ),
                        cif=cif,
                        importe=resultado["importe"],
                        cif_valido=all(c.cif_valido for c in contribuyentes),
                        adjudicatario_cif=cif,
                        anno=resultado["anno"],
                        categoria=resultado["categoria"],
                        expedientes=tuple(
                            c.identificador_expediente or c.id for c in contribuyentes
                        ),
                        urls_origen=tuple(c.url_origen for c in contribuyentes if c.url_origen),
                        contratos_contribuyentes=contribuyentes,
                        base_calculo=(
                            "Suma anual heurística; las bases de cada importe se detallan por expediente."
                        ),
                        detalle=(
                            f"Año: {resultado['anno']}; categoría: {resultado['categoria']}; "
                            f"total heurístico: {resultado['importe']:.2f} EUR; "
                            f"referencia de acumulación: {resultado['limite']:.2f} EUR; "
                            f"bases: "
                            + "; ".join(
                                f"{c.identificador_expediente or c.id}="
                                f"{_importe_heuristico(c):.2f} EUR ({base})"
                                for c, base in zip(
                                    contribuyentes,
                                    resultado["bases"],
                                )
                            )
                            + "; expedientes: "
                            f"{', '.join(c.identificador_expediente or c.id for c in contribuyentes)}"
                            "; no es una conclusión de fraccionamiento o ilegalidad."
                        ),
                    )
                )

        return self._alertas
