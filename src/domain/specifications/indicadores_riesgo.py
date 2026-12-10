"""Indicadores configurables para revisión humana de contratación pública."""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Iterable, Optional, Sequence

from ..entities.contrato import Contrato
from ..valueobjects.cif import CIF
from ..valueobjects.estado_adjudicacion import (
    CODIGOS_RESULTADO_ADJUDICACION,
    CODIGOS_RESULTADO_RECONOCIDOS,
)
from ..valueobjects.normalizador_texto import NormalizadorTexto
from ..valueobjects.version_expediente import VersionExpediente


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


def _categoria(value: str) -> str:
    value = (value or "").strip().lower()
    if value in {"obra", "obras"}:
        return "obras"
    if value in {"suministro", "suministros"}:
        return "suministros"
    if value in {"servicio", "servicios"}:
        return "servicios"
    return ""


def _proveedor(contrato: Contrato) -> str:
    return contrato.adjudicatario_cif or contrato.proveedor_cif


def _importe_adjudicado(contrato: Contrato) -> Optional[Decimal]:
    if contrato.importe_adjudicado_neto is not None:
        return contrato.importe_adjudicado_neto
    return contrato.importe_adjudicado_reportado


def _base_importe_adjudicado(contrato: Contrato) -> str:
    if contrato.importe_adjudicado_neto is not None:
        return "importe adjudicado neto reportado como aproximación"
    return (
        "importe adjudicado reportado como aproximación; "
        "base IVA no verificada"
    )


def _expediente(contrato: Contrato) -> str:
    return contrato.expediente or contrato.id


@dataclass(frozen=True)
class DatosContratoIndicador:
    """Datos de origen de un contrato asociado a un indicador."""

    expediente: str
    organo: str
    proveedor: str
    adjudicatario: str
    objeto: str
    fecha_adjudicacion: str
    categoria: str
    codigo_procedimiento: str
    etiqueta_procedimiento: str
    estado_procedimiento: str
    estado_adjudicacion: str
    importe_adjudicado: Optional[Decimal]
    valor_estimado: Optional[Decimal]
    moneda: str
    url_origen: str
    versiones: tuple[VersionExpediente, ...] = ()


def _datos_contratos(
    contratos: Iterable[Contrato],
) -> tuple[DatosContratoIndicador, ...]:
    return tuple(
        DatosContratoIndicador(
            expediente=_expediente(contrato),
            organo=contrato.organo_cif or "",
            proveedor=_proveedor(contrato),
            adjudicatario=contrato.adjudicatario_nombre or "",
            objeto=contrato.objeto or "",
            fecha_adjudicacion=contrato.fecha_adjudicacion or "",
            categoria=contrato.categoria_contrato or "",
            codigo_procedimiento=(
                contrato.codigo_procedimiento_original
                or contrato.codigo_procedimiento
                or ""
            ),
            etiqueta_procedimiento=contrato.etiqueta_procedimiento or "",
            estado_procedimiento=contrato.estado_procedimiento or "",
            estado_adjudicacion=contrato.estado_adjudicacion or "",
            importe_adjudicado=(
                contrato.importe_adjudicado_neto
                if contrato.importe_adjudicado_neto is not None
                else contrato.importe_adjudicado_reportado
            ),
            valor_estimado=contrato.valor_estimado,
            moneda=contrato.moneda or "",
            url_origen=contrato.url_origen or "",
            versiones=contrato.versiones,
        )
        for contrato in contratos
    )


def _urls_origen(contratos: Iterable[Contrato]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(
        contrato.url_origen.strip()
        for contrato in contratos
        if contrato.url_origen and contrato.url_origen.strip()
    ))


def _organo_identificado(contrato: Contrato) -> bool:
    if not contrato.organo_cif or not contrato.organo_cif_valido:
        return False
    try:
        CIF(contrato.organo_cif)
    except ValueError:
        return False
    return True


def _organo_reportado(contrato: Contrato) -> str:
    return contrato.organo_cif if _organo_identificado(contrato) else ""


@dataclass(frozen=True)
class IndicadorRiesgo:
    """Hallazgo o estado de evaluabilidad, nunca una conclusión jurídica."""

    regla: str
    estado: str
    descripcion: str
    subregla: str = ""
    organo: str = ""
    proveedor: str = ""
    periodo: str = ""
    categoria: str = ""
    expedientes: tuple[str, ...] = ()
    urls_origen: tuple[str, ...] = ()
    importe: Optional[Decimal] = None
    umbral: str = ""
    evidencia: str = ""
    configuracion: str = ""
    limitaciones: str = ""
    contratos: tuple[DatosContratoIndicador, ...] = ()

    @property
    def versiones_usadas(self) -> tuple[VersionExpediente, ...]:
        versiones = []
        seen = set()
        for contrato in self.contratos:
            for version in contrato.versiones:
                key = version.clave_contenido()
                if key not in seen:
                    seen.add(key)
                    versiones.append(version)
        return tuple(versiones)


class EvaluadorIndicadoresRiesgo:
    """Evalúa indicadores solo cuando los campos necesarios están disponibles."""

    def __init__(self, config: dict):
        self._legal = config["umbral_legal"]["lcsp"]
        self._heuristicas = config["indicadores_heuristicos"]
        self._fraccionamiento = self._heuristicas["fraccionamiento"]
        self._concentracion = self._heuristicas["concentracion"]
        self._proximidad_importes = self._heuristicas["importes"]
        self._limites_menores = self._heuristicas.get(
            "limites_contratos_menores",
            {},
        )
        self._acumulados_otros = self._heuristicas.get(
            "acumulados_otros_procedimientos",
            self._legal,
        )
        self._dias = int(self._fraccionamiento["dias_ventana"])
        self._similitud = float(self._fraccionamiento["similitud_objeto_minima"])
        self._prefijo_cpv = int(self._fraccionamiento["prefijo_cpv"])
        self._normalizador = NormalizadorTexto()
        self._vigente_desde = date.fromisoformat(str(self._legal["vigente_desde"]))
        self._ratio_cercania = Decimal(
            str(self._proximidad_importes["proximidad_porcentaje"])
        )
        self._repeticiones_minimas = int(
            self._proximidad_importes["repeticiones_minimas"]
        )
        if not Decimal("0") < self._ratio_cercania < Decimal("1"):
            raise ValueError("proximidad_porcentaje debe estar entre 0 y 1, sin incluirlos")
        if self._repeticiones_minimas < 1:
            raise ValueError("repeticiones_minimas debe ser mayor que cero")

    def evaluar(self, contratos: Sequence[Contrato]) -> list[IndicadorRiesgo]:
        contratos = self._deduplicar(contratos)
        indicadores: list[IndicadorRiesgo] = []
        indicadores.extend(self._evaluar_fraccionamiento(contratos))
        indicadores.extend(self._evaluar_concentracion(contratos))
        indicadores.extend(self._evaluar_umbrales(contratos))
        indicadores.extend(self._evaluar_completitud(contratos))
        indicadores.extend(self._evaluar_fechas(contratos))
        indicadores.extend(self._evaluar_modificaciones(contratos))
        unknown_authorities = sum(
            not _organo_identificado(contrato) for contrato in contratos
        )
        if unknown_authorities:
            indicadores.append(self._no_evaluable(
                "organo_no_identificable",
                "No evaluable para atribuir estos registros a un órgano concreto.",
                f"Registros sin identificador de órgano válido: {unknown_authorities}; "
                "se conservan para revisión y no participan en agrupaciones por órgano.",
            ))
        missing_statuses = sum(
            not (contrato.estado_adjudicacion or "").strip()
            for contrato in contratos
        )
        unknown_statuses: dict[str, int] = {}
        for contrato in contratos:
            status = (contrato.estado_adjudicacion or "").strip()
            if status and status not in CODIGOS_RESULTADO_RECONOCIDOS:
                unknown_statuses[status] = unknown_statuses.get(status, 0) + 1
        if missing_statuses or unknown_statuses:
            unknown_codes = ", ".join(
                f"{code}: {count}"
                for code, count in sorted(unknown_statuses.items())
            ) or "ninguno"
            indicadores.append(self._no_evaluable(
                "estado_adjudicacion",
                "No evaluable para registros sin código o con resultado no reconocido.",
                f"Registros sin estado: {missing_statuses}; "
                f"registros con códigos no reconocidos: "
                f"{sum(unknown_statuses.values())} ({unknown_codes}). "
                "Se conservan para revisión y no participan en reglas que requieren "
                "un estado de adjudicación reconocido.",
            ))
        indicadores.append(self._no_evaluable(
            "pagos_ejecucion",
            "No evaluable: no hay datos de facturas, pagos ni hitos de ejecución.",
            "El feed ATOM procesado no proporciona registros de facturación o pagos.",
        ))
        return indicadores

    def _deduplicar(self, contratos: Sequence[Contrato]) -> list[Contrato]:
        unicos: dict[tuple[str, bool, str, str, str], Contrato] = {}
        for contrato in contratos:
            identidad = (
                contrato.organo_cif,
                contrato.organo_cif_valido,
                _expediente(contrato),
                contrato.lote,
                _proveedor(contrato),
            )
            existente = unicos.get(identidad)
            if existente is None or contrato.fecha_actualizacion > existente.fecha_actualizacion:
                unicos[identidad] = contrato
        return list(unicos.values())

    @staticmethod
    def _estado_incluido_en_indicadores(contrato: Contrato) -> bool:
        return (
            (contrato.estado_adjudicacion or "").strip()
            in CODIGOS_RESULTADO_ADJUDICACION
        )

    def _evaluar_fraccionamiento(
        self, contratos: list[Contrato]
    ) -> list[IndicadorRiesgo]:
        elegibles: list[Contrato] = []
        comparables = 0
        skipped_historical = 0
        estimated_below_threshold = 0
        approximate_below_threshold = 0
        for contract in contratos:
            if not self._estado_incluido_en_indicadores(contract):
                continue
            award_date = _fecha(contract.fecha_adjudicacion)
            category = _categoria(contract.categoria_contrato)
            if not _organo_identificado(contract) or not award_date or not category:
                continue
            amount = (
                contract.valor_estimado
                if contract.valor_estimado is not None
                else _importe_adjudicado(contract)
            )
            if amount is None:
                continue
            if award_date < self._vigente_desde:
                skipped_historical += 1
                continue

            comparables += 1
            ambito = self._ambito_procedimiento(contract)
            threshold = self._umbral_acumulacion(category, ambito)
            if amount >= threshold:
                continue
            if contract.valor_estimado is not None:
                estimated_below_threshold += 1
            else:
                approximate_below_threshold += 1
            elegibles.append(contract)

        grupos: dict[tuple[str, str, str], list[Contrato]] = {}
        for contrato in elegibles:
            grupos.setdefault(
                (
                    contrato.organo_cif,
                    _categoria(contrato.categoria_contrato),
                    self._ambito_procedimiento(contrato),
                ),
                [],
            ).append(contrato)

        found = []
        findings_by_subrule = {"3.1": 0, "3.2": 0}
        seen: set[tuple[str, ...]] = set()
        for (organo, categoria, ambito), grupo in grupos.items():
            preparados = sorted(
                grupo,
                key=lambda c: _fecha(c.fecha_adjudicacion) or date.max,
            )
            for index, first in enumerate(preparados):
                fecha_inicio = _fecha(first.fecha_adjudicacion)
                if fecha_inicio is None:
                    continue
                candidatos = [first]
                for other in preparados[index + 1:]:
                    fecha_otro = _fecha(other.fecha_adjudicacion)
                    if fecha_otro is None:
                        continue
                    dias = (fecha_otro - fecha_inicio).days
                    if dias > self._dias:
                        break
                    if dias < 0 or not self._similares(first, other):
                        continue
                    if _expediente(first) == _expediente(other):
                        continue
                    if any(_expediente(other) == _expediente(item) for item in candidatos):
                        continue
                    candidatos.append(other)
                    if len(candidatos) < 2:
                        continue
                    fechas = [
                        _fecha(item.fecha_adjudicacion)
                        for item in candidatos
                    ]
                    threshold = self._umbral_acumulacion(categoria, ambito)
                    bases = [
                        (
                            item.valor_estimado,
                            "valor estimado",
                        )
                        if item.valor_estimado is not None
                        else (
                            _importe_adjudicado(item),
                            "importe adjudicado reportado (aproximación; base IVA no verificada)",
                        )
                        for item in candidatos
                    ]
                    amounts = [value for value, _ in bases]
                    total = sum(
                        (value for value in amounts if value is not None),
                        Decimal("0"),
                    )
                    if total <= threshold:
                        continue
                    subrule = (
                        "3.1"
                        if all(item.valor_estimado is not None for item in candidatos)
                        else "3.2"
                    )
                    key = tuple(sorted(
                        f"{_expediente(item)}::{item.lote}::{_proveedor(item)}"
                        for item in candidatos
                    ))
                    if key in seen:
                        continue
                    seen.add(key)
                    findings_by_subrule[subrule] += 1
                    start_text = min(fecha for fecha in fechas if fecha is not None).isoformat()
                    end_text = max(fecha for fecha in fechas if fecha is not None).isoformat()
                    similarity_details = [
                        self._detalle_similitud(first, item)
                        for item in candidatos[1:]
                    ]
                    bases_text = "; ".join(
                        f"{_expediente(item)}={value:.2f} EUR ({basis})"
                        for item, (value, basis) in zip(candidatos, bases)
                        if value is not None
                    )
                    found.append(IndicadorRiesgo(
                        regla="posible_fraccionamiento",
                        estado="INDICIO",
                        descripcion=(
                            "Valores estimados individuales inferiores al umbral y suma "
                            "agregada superior."
                            if subrule == "3.1"
                            else "Importes individuales inferiores al umbral y suma agregada "
                            "superior; al menos un importe adjudicado aproxima el valor estimado."
                        ),
                        subregla=subrule,
                        organo=organo,
                        periodo=f"{start_text}/{end_text}",
                        categoria=categoria,
                        expedientes=tuple(_expediente(item) for item in candidatos),
                        urls_origen=_urls_origen(candidatos),
                        contratos=_datos_contratos(candidatos),
                        importe=total,
                        umbral=f"{threshold:.2f} EUR",
                        evidencia=(
                            f"Ventana de {self._dias} días; {bases_text}; "
                            f"total {total:.2f} EUR frente a {threshold:.2f} EUR. "
                            f"Coincidencia: {'; '.join(similarity_details)}."
                        ),
                        configuracion=(
                            f"indicador_heuristico=posible_fraccionamiento; "
                            f"subregla={subrule}; "
                            f"dias={self._dias}; similitud_objeto>={self._similitud}; "
                            f"prefijo_CPV={self._prefijo_cpv}; "
                            f"ambito={ambito}; "
                            f"fuente_umbral={self._fuente_umbral_acumulacion(ambito)}"
                        ),
                        limitaciones=(
                            "La similitud, proximidad y suma no demuestran fraccionamiento. "
                            "No se evalúan unidad funcional, necesidad, mercado ni expediente completo."
                            + (
                                " La subregla 3.2 usa el importe adjudicado reportado como "
                                "aproximación cuando falta el valor estimado; su tratamiento "
                                "del IVA depende del dato de origen."
                                if subrule == "3.2"
                                else ""
                            )
                        ),
                    ))
                    break

        for subrule in ("3.1", "3.2"):
            if findings_by_subrule[subrule]:
                continue
            if comparables == 0:
                found.append(self._no_evaluable(
                    "posible_fraccionamiento",
                    f"No evaluable para la subregla {subrule}: faltan registros comparables.",
                    "Se requiere órgano identificable, fecha, categoría e importe; los "
                    "umbrales actuales solo se aplican desde la fecha configurada.",
                    subregla=subrule,
                ))
            else:
                eligible_count = (
                    estimated_below_threshold
                    if subrule == "3.1"
                    else approximate_below_threshold
                )
                found.append(self._sin_hallazgos(
                    "posible_fraccionamiento",
                    f"No se encontraron grupos que cumplan la subregla {subrule}.",
                    f"Registros comparables: {comparables}; importes individuales inferiores "
                    f"al umbral bajo esta base: {eligible_count}.",
                    (
                        f"dias={self._dias}; similitud_objeto>={self._similitud}; "
                        f"prefijo_CPV={self._prefijo_cpv}; subregla={subrule}"
                    ),
                    subregla=subrule,
                ))
        if skipped_historical:
            found.append(self._no_evaluable(
                "posible_fraccionamiento_historico",
                "No se aplicó el umbral actual a grupos con fechas históricas.",
                f"{skipped_historical} registros comparables corresponden a fechas anteriores al "
                f"{self._vigente_desde.isoformat()}.",
            ))
        return found

    def _similares(self, first: Contrato, second: Contrato) -> bool:
        return bool(self._detalle_similitud(first, second))

    def _detalle_similitud(self, first: Contrato, second: Contrato) -> str:
        prefix = max(1, self._prefijo_cpv)
        cpvs_first = {
            value[:prefix] for value in first.codigos_cpv if len(value) >= prefix
        }
        cpvs_second = {
            value[:prefix] for value in second.codigos_cpv if len(value) >= prefix
        }
        shared_cpv = sorted(cpvs_first & cpvs_second)
        if shared_cpv:
            return f"prefijo CPV compartido {', '.join(shared_cpv)}"
        text_first = self._normalizador.normalizar(first.objeto)
        text_second = self._normalizador.normalizar(second.objeto)
        words_first = set(text_first.split())
        words_second = set(text_second.split())
        union = words_first | words_second
        if not union:
            return ""
        similarity = len(words_first & words_second) / len(union)
        if similarity < self._similitud:
            return ""
        return (
            f"similitud de objeto {similarity:.2f}: "
            f"{first.objeto!r} / {second.objeto!r}"
        )

    def _evaluar_concentracion(
        self, contratos: list[Contrato]
    ) -> list[IndicadorRiesgo]:
        groups: dict[tuple[str, int, str], list[Contrato]] = {}
        for contrato in contratos:
            fecha = _fecha(contrato.fecha_adjudicacion)
            category = _categoria(contrato.categoria_contrato)
            if (
                not self._estado_incluido_en_indicadores(contrato)
                or not _organo_identificado(contrato)
                or not fecha
                or not category
                or _importe_adjudicado(contrato) is None
            ):
                continue
            groups.setdefault(
                (contrato.organo_cif, fecha.year, category),
                [],
            ).append(contrato)

        minimum_awards = int(self._concentracion["adjudicaciones_minimas"])
        minimum_share = Decimal(str(self._concentracion["proporcion_minima"]))
        max_bidders = int(self._concentracion["max_licitadores"])
        concentration_findings = []
        bidder_findings = []
        comparable_groups = 0
        bidder_values = 0
        bidder_values_missing = 0
        for (organo, year, category), group in groups.items():
            total = sum(
                (
                    amount
                    for c in group
                    if (amount := _importe_adjudicado(c)) is not None
                ),
                Decimal("0"),
            )
            if total <= 0:
                continue
            comparable_groups += 1
            by_supplier: dict[str, list[Contrato]] = {}
            for contract in group:
                supplier = _proveedor(contract)
                if supplier and contract.cif_valido:
                    by_supplier.setdefault(supplier, []).append(contract)
            for supplier, awards in by_supplier.items():
                supplier_total = Decimal("0")
                for award in awards:
                    amount = _importe_adjudicado(award)
                    if amount is not None:
                        supplier_total += amount
                share = supplier_total / total
                if len(awards) >= minimum_awards and share >= minimum_share:
                    concentration_findings.append(IndicadorRiesgo(
                        regla="concentracion_adjudicaciones",
                        estado="INDICIO",
                        descripcion="Proveedor con proporción elevada del importe adjudicado en el ámbito configurado.",
                        organo=organo,
                        proveedor=supplier,
                        periodo=str(year),
                        categoria=category,
                        expedientes=tuple(_expediente(c) for c in awards),
                        urls_origen=_urls_origen(awards),
                        contratos=_datos_contratos(awards),
                        importe=supplier_total,
                        evidencia=(
                            f"{len(awards)} de {len(group)} adjudicaciones; "
                            f"{supplier_total:.2f} de {total:.2f} EUR "
                            f"({share:.1%} del importe del órgano, año y categoría)."
                        ),
                        configuracion=(
                            f"indicador_heuristico=concentracion_adjudicaciones; "
                            f"proporcion_minima={minimum_share:.1%}; "
                            f"adjudicaciones_minimas={minimum_awards}"
                        ),
                        limitaciones=(
                            "La cuota depende del ámbito seleccionado y no demuestra "
                            "trato de favor ni ausencia de competencia. Se calcula con "
                            "importe adjudicado neto/reportado, no con valor estimado."
                        ),
                    ))
            for contract in group:
                bidders = contract.numero_licitadores
                if bidders is None or bidders <= 0:
                    bidder_values_missing += 1
                    continue
                bidder_values += 1
                if bidders > max_bidders:
                    continue
                bidder_findings.append(IndicadorRiesgo(
                    regla="licitadores_escasos",
                    estado="INDICIO",
                    descripcion="Número reducido de ofertas recibidas en una adjudicación.",
                    organo=organo,
                    proveedor=_proveedor(contract),
                    periodo=str(year),
                    categoria=category,
                    expedientes=(_expediente(contract),),
                    urls_origen=_urls_origen((contract,)),
                    contratos=_datos_contratos((contract,)),
                    importe=_importe_adjudicado(contract),
                    evidencia=(
                        f"Ofertas recibidas: {bidders}; importe adjudicado reportado: "
                        f"{_importe_adjudicado(contract)} EUR."
                    ),
                    configuracion=(
                        f"indicador_heuristico=licitadores_escasos; "
                        f"max_licitadores={max_bidders}"
                    ),
                    limitaciones=(
                        "El número de ofertas no explica las causas ni acredita "
                        "restricción de competencia; puede faltar en el feed."
                    ),
                ))
        found = concentration_findings + bidder_findings
        if not comparable_groups:
            found.append(self._no_evaluable(
                "concentracion_adjudicaciones",
                "No evaluable: no hay ámbitos con órgano, periodo, categoría e importe.",
                "Se requieren adjudicaciones comparables para calcular proporciones.",
            ))
            found.append(self._no_evaluable(
                "licitadores_escasos",
                "No evaluable: no hay adjudicaciones comparables con órgano identificable.",
                "El número de ofertas solo se analiza dentro de ámbitos adjudicados comparables.",
            ))
            return found

        if not concentration_findings:
            found.append(self._sin_hallazgos(
                "concentracion_adjudicaciones",
                "No se alcanzaron los criterios configurados de concentración.",
                f"Ámbitos evaluables: {comparable_groups} (órgano, año y categoría).",
                (
                    "indicador_heuristico=concentracion_adjudicaciones; "
                    f"proporcion_minima={minimum_share:.1%}; "
                    f"adjudicaciones_minimas={minimum_awards}; "
                    "base_importe=importe_adjudicado_neto/reportado"
                ),
            ))
        if not bidder_findings:
            if bidder_values:
                found.append(self._sin_hallazgos(
                    "licitadores_escasos",
                    "No se encontraron adjudicaciones con pocas ofertas en los datos comparables.",
                    f"Adjudicaciones con número de ofertas conocido: {bidder_values}.",
                    f"max_licitadores={max_bidders}",
                ))
            else:
                found.append(self._no_evaluable(
                    "licitadores_escasos",
                    "No evaluable: no hay datos válidos sobre número de ofertas.",
                    f"Adjudicaciones comparables sin número de ofertas válido: {bidder_values_missing}.",
                ))
        if bidder_values_missing:
            found.append(self._no_evaluable(
                "licitadores_escasos_datos_incompletos",
                "No evaluable para adjudicaciones sin número de ofertas válido.",
                f"Adjudicaciones sin número de ofertas válido: {bidder_values_missing}.",
            ))
        return found

    def _evaluar_umbrales(
        self, contratos: list[Contrato]
    ) -> list[IndicadorRiesgo]:
        threshold_findings = []
        repeated_findings = []
        near: dict[
            tuple[str, str, int, str, str],
            list[tuple[Contrato, Decimal, Decimal, str]],
        ] = {}
        repeat_eligible_records = 0
        old_count = 0
        missing_date = 0
        missing_amount = 0
        missing_estimate = 0
        missing_authority = 0
        no_category = 0
        evaluated_count = 0
        for contract in contratos:
            if not self._estado_incluido_en_indicadores(contract):
                continue
            if not _organo_identificado(contract):
                missing_authority += 1
                continue
            award_date = _fecha(contract.fecha_adjudicacion)
            category = _categoria(contract.categoria_contrato)
            if award_date is None:
                missing_date += 1
                continue
            if award_date < self._vigente_desde:
                old_count += 1
                continue
            if not category:
                no_category += 1
                continue
            threshold = self._umbral_por_categoria(category)
            ambito = self._ambito_procedimiento(contract)
            accumulation_threshold = self._umbral_acumulacion(
                category,
                ambito,
            )
            supplier = _proveedor(contract)
            authority = _organo_reportado(contract)
            estimated = contract.valor_estimado
            award_amount = _importe_adjudicado(contract)
            if estimated is None:
                missing_estimate += 1
            else:
                evaluated_count += 1
                if estimated < threshold:
                    threshold_findings.append(IndicadorRiesgo(
                        regla="importe_bajo_umbral",
                        estado="INDICIO",
                        descripcion=(
                            "Valor estimado registrado por debajo de la referencia "
                            "configurada para revisión."
                        ),
                        organo=authority,
                        proveedor=supplier,
                        periodo=str(award_date.year),
                        categoria=category,
                        expedientes=(_expediente(contract),),
                        urls_origen=_urls_origen((contract,)),
                        contratos=_datos_contratos((contract,)),
                        importe=estimated,
                        umbral=f"{threshold:.2f} EUR",
                        evidencia=(
                            "Valor estimado (EstimatedOverallContractAmount; "
                            f"base declarada: {self._legal['base_importe']}): "
                            f"{estimated:.2f} EUR; referencia: {threshold:.2f} EUR."
                        ),
                        configuracion=self._texto_norma(),
                        limitaciones=(
                            "Indicador descriptivo, no determina el procedimiento legal "
                            "aplicable. Debe confirmarse que entidad y contrato están "
                            "sujetos a LCSP y que el campo del feed representa el valor "
                            "estimado sin IVA."
                            + self._limitacion_organo(contract)
                        ),
                    ))

            if estimated is None and award_amount is None:
                missing_amount += 1
                continue

            heuristic_amount = estimated if estimated is not None else award_amount
            basis = (
                "valor estimado"
                if estimated is not None
                else _base_importe_adjudicado(contract)
            )
            if heuristic_amount is None or heuristic_amount >= accumulation_threshold:
                continue
            if (
                supplier
                and contract.cif_valido
                and _organo_identificado(contract)
            ):
                repeat_eligible_records += 1
                if heuristic_amount >= accumulation_threshold * self._ratio_cercania:
                    near.setdefault(
                        (
                            authority,
                            supplier,
                            award_date.year,
                            category,
                            ambito,
                        ),
                        [],
                    ).append((contract, heuristic_amount, accumulation_threshold, basis))

        for (authority, supplier, year, category, ambito), records in near.items():
            if len(records) < self._repeticiones_minimas:
                continue
            total = sum((record[1] for record in records), Decimal("0"))
            threshold = records[0][2]
            repeated_findings.append(IndicadorRiesgo(
                regla="repeticion_bajo_umbral",
                estado="INDICIO",
                descripcion="Repetición de importes próximos por debajo del umbral heurístico configurado.",
                organo=authority,
                proveedor=supplier,
                periodo=str(year),
                categoria=category,
                expedientes=tuple(_expediente(record[0]) for record in records),
                urls_origen=_urls_origen(record[0] for record in records),
                contratos=_datos_contratos(record[0] for record in records),
                importe=total,
                umbral=f"{threshold:.2f} EUR",
                evidencia=(
                    f"{len(records)} adjudicaciones en el intervalo "
                    f"[{threshold * self._ratio_cercania:.2f}, "
                    f"{threshold:.2f}) EUR; "
                    + "; ".join(
                        f"{_expediente(c)}={amount:.2f} EUR ({basis})"
                        for c, amount, _, basis in records
                    )
                ),
                configuracion=(
                    f"indicador_heuristico=repeticion_bajo_umbral; "
                    f"proximidad_porcentaje={self._ratio_cercania:.0%}; "
                    f"intervalo=[{self._ratio_cercania:.0%} del umbral, umbral); "
                    f"repeticiones_minimas={self._repeticiones_minimas}; "
                    f"ambito={ambito}; "
                    f"fuente_umbral={self._fuente_umbral_acumulacion(ambito)}"
                ),
                limitaciones=(
                    "La proximidad y repetición no demuestran división indebida; "
                    "el importe adjudicado usado si falta el valor estimado es solo "
                    "una aproximación; su base IVA depende del campo de origen."
                ),
            ))

        found = threshold_findings + repeated_findings
        if not contratos:
            found.append(self._no_evaluable(
                "importes_bajo_umbral",
                "No evaluable: no hay registros de adjudicación para comparar.",
                "La fuente no proporcionó adjudicaciones en el periodo analizado.",
            ))
        elif evaluated_count == 0:
            found.append(self._no_evaluable(
                "importes_bajo_umbral",
                "No evaluable: no hay registros actuales atribuibles a un órgano con estado, "
                "fecha, tipo y valor estimado suficientes.",
                f"Sin órgano identificable: {missing_authority}; anteriores al ámbito temporal: "
                f"{old_count}; sin fecha: {missing_date}; "
                f"sin valor estimado: {missing_estimate}; sin importe para aproximación: "
                f"{missing_amount}; tipo desconocido: {no_category}.",
            ))
        elif not threshold_findings:
            found.append(self._sin_hallazgos(
                "importe_bajo_umbral",
                "No se encontraron valores estimados inferiores a la referencia configurada.",
                f"Registros sin órgano identificable: {missing_authority}; sin fecha: "
                f"{missing_date}; sin valor estimado: {missing_estimate}; "
                f"tipo desconocido: {no_category}; "
                f"anteriores al ámbito temporal configurado: {old_count}.",
                self._texto_norma(),
            ))

        if not repeated_findings:
            if repeat_eligible_records:
                found.append(self._sin_hallazgos(
                    "repeticion_bajo_umbral",
                    "No se encontraron repeticiones que alcancen el mínimo configurado.",
                    f"Registros bajo el umbral con órgano y adjudicatario identificables: "
                    f"{repeat_eligible_records}.",
                    (
                        f"proximidad_porcentaje={self._ratio_cercania:.0%}; "
                        f"repeticiones_minimas={self._repeticiones_minimas}"
                    ),
                ))
            else:
                found.append(self._no_evaluable(
                    "repeticion_bajo_umbral",
                    "No evaluable: no hay importes subumbral atribuibles a órgano y adjudicatario.",
                    "Los registros sin órgano o adjudicatario identificable no se agrupan entre sí.",
                ))
        if missing_authority or missing_date or missing_estimate or missing_amount or no_category:
            found.append(self._no_evaluable(
                "importes_bajo_umbral_datos_incompletos",
                "No evaluable para registros sin órgano, fecha, valor estimado o categoría conocidos.",
                f"Sin órgano identificable: {missing_authority}; sin fecha: {missing_date}; "
                f"sin valor estimado: {missing_estimate}; "
                f"sin importe adjudicado para heurística: {missing_amount}; "
                f"tipo desconocido: {no_category}.",
            ))
        if old_count:
            found.append(self._no_evaluable(
                "importes_bajo_umbral_historico",
                f"No se aplicaron los umbrales LCSP configurados a {old_count} registros anteriores a "
                f"{self._vigente_desde.isoformat()}.",
                "No se implementó una tabla histórica de umbrales por norma y vigencia.",
            ))
        return found

    def _evaluar_completitud(
        self, contratos: list[Contrato]
    ) -> list[IndicadorRiesgo]:
        found = []
        fields = (
            ("tipo_contractual", lambda c: bool(_categoria(c.categoria_contrato))),
            (
                "importe_adjudicado",
                lambda c: c.importe_adjudicado_reportado is not None,
            ),
            ("fecha_adjudicacion", lambda c: _fecha(c.fecha_adjudicacion) is not None),
            ("organo_contratacion", lambda c: _organo_identificado(c)),
            ("adjudicatario", lambda c: bool(_proveedor(c) and c.cif_valido)),
            (
                "codigo_procedimiento",
                lambda c: c.estado_procedimiento == "reconocido",
            ),
            (
                "estado_adjudicacion",
                lambda c: (c.estado_adjudicacion or "").strip()
                in CODIGOS_RESULTADO_RECONOCIDOS,
            ),
        )
        for contract in contratos:
            missing = [name for name, check in fields if not check(contract)]
            if not missing:
                continue
            fecha = _fecha(contract.fecha_adjudicacion)
            found.append(IndicadorRiesgo(
                regla="expediente_incompleto",
                estado="INDICIO",
                descripcion="Faltan campos esenciales o su clasificación es desconocida.",
                organo=_organo_reportado(contract),
                proveedor=_proveedor(contract),
                periodo=str(fecha.year) if fecha else "desconocido",
                categoria=_categoria(contract.categoria_contrato) or "desconocido",
                expedientes=(_expediente(contract),),
                urls_origen=_urls_origen((contract,)),
                contratos=_datos_contratos((contract,)),
                evidencia="Campos desconocidos: " + ", ".join(missing),
                configuracion="Campos obligatorios de calidad definidos por el evaluador.",
                limitaciones=(
                    "Un valor ausente no se interpreta como una categoría o estado válido. "
                    "Los registros sin órgano identificable no se pueden atribuir al ámbito."
                ),
            ))
        if not contratos:
            found.append(self._no_evaluable(
                "expediente_incompleto",
                "No evaluable: no hay registros conservados para revisar.",
                "El conjunto de datos está vacío.",
            ))
        elif not found:
            found.append(self._sin_hallazgos(
                "expediente_incompleto",
                "No se detectaron campos esenciales ausentes en los registros conservados.",
                f"{len(contratos)} registros examinados.",
                "tipo, importe, fecha, órgano, adjudicatario, procedimiento y estado",
            ))
        return found

    def _evaluar_fechas(self, contratos: list[Contrato]) -> list[IndicadorRiesgo]:
        found = []
        evaluated = 0
        missing_comparisons = {
            "adjudicación-formalización": 0,
            "formalización-inicio_publicado": 0,
            "inicio-fin_ejecución": 0,
            "periodo_planificado": 0,
        }
        for contract in contratos:
            if not self._estado_incluido_en_indicadores(contract):
                continue
            if not _organo_identificado(contract):
                continue
            award = _fecha(contract.fecha_adjudicacion)
            formal = _fecha(contract.fecha_formalizacion)
            start = _fecha(contract.fecha_inicio_ejecucion)
            end = _fecha(contract.fecha_fin_ejecucion)
            planned_start = _fecha(contract.fecha_inicio_periodo_planificado)
            planned_end = _fecha(contract.fecha_fin_periodo_planificado)
            evidence = []
            if award and formal:
                evaluated += 1
                if formal < award:
                    evidence.append(
                        f"formalización {formal.isoformat()} anterior a adjudicación {award.isoformat()}"
                    )
            else:
                missing_comparisons["adjudicación-formalización"] += 1
            if formal and start:
                evaluated += 1
                if start < formal:
                    evidence.append(
                        f"inicio {start.isoformat()} anterior a formalización {formal.isoformat()}"
                    )
            else:
                missing_comparisons["formalización-inicio_publicado"] += 1
            if start and end:
                evaluated += 1
                if end < start:
                    evidence.append(
                        f"fin de ejecución {end.isoformat()} anterior al inicio {start.isoformat()}"
                    )
            else:
                missing_comparisons["inicio-fin_ejecución"] += 1
            if planned_start and planned_end:
                evaluated += 1
                if planned_end < planned_start:
                    evidence.append(
                        f"fin del periodo planificado {planned_end.isoformat()} anterior "
                        f"al inicio planificado {planned_start.isoformat()}"
                    )
            else:
                missing_comparisons["periodo_planificado"] += 1
            if evidence:
                found.append(IndicadorRiesgo(
                    regla="incoherencia_temporal",
                    estado="INDICIO",
                    descripcion="Fechas publicadas con una secuencia potencialmente incompatible.",
                    organo=_organo_reportado(contract),
                    proveedor=_proveedor(contract),
                    periodo=str(award.year) if award else "desconocido",
                    categoria=_categoria(contract.categoria_contrato) or "desconocido",
                    expedientes=(_expediente(contract),),
                    urls_origen=_urls_origen((contract,)),
                    contratos=_datos_contratos((contract,)),
                    evidencia="; ".join(evidence),
                    configuracion=(
                        "Fechas comparadas solo dentro de su contexto publicado; "
                        "periodo planificado separado del inicio/fin de ejecución."
                    ),
                    limitaciones=(
                        "No se infiere inicio efectivo ni continuidad tras vencimiento. "
                        "Las fechas publicadas pueden tener semánticas distintas."
                        + self._limitacion_organo(contract)
                    ),
                ))
        missing_count = sum(missing_comparisons.values())
        if not found and not missing_count:
            if evaluated:
                found.append(self._sin_hallazgos(
                    "incoherencia_temporal",
                    "No se encontraron secuencias de fechas incompatibles.",
                    f"Comparaciones de fechas disponibles: {evaluated}.",
                    "AwardDate, formalización, fechas de ejecución y periodo planificado "
                    "comparados solo cuando sus campos están completos.",
                ))
            else:
                found.append(self._no_evaluable(
                    "incoherencia_temporal",
                    "No evaluable: no hay fechas comparables.",
                    "No se encontraron datos de fechas para las adjudicaciones.",
                ))
        if missing_count:
            found.append(self._no_evaluable(
                "incoherencia_temporal",
                "No se pudo evaluar completamente la secuencia de formalización y ejecución.",
                f"Comparaciones disponibles: {evaluated}; campos sin pareja comparable: "
                + "; ".join(
                    f"{name}={count}"
                    for name, count in missing_comparisons.items()
                )
                + ". El feed ATOM no permite inferir una fecha real de fin de ejecución "
                "a partir de plazos de presentación.",
            ))
        return found

    def _evaluar_modificaciones(
        self, contratos: list[Contrato]
    ) -> list[IndicadorRiesgo]:
        extension_records = sum(
            contract.numero_nodos_extension > 0 for contract in contratos
        )
        return [self._no_evaluable(
            "modificaciones_incrementos",
            "No evaluable: el conjunto no conserva historial comparable de precio/plazo inicial y modificado.",
            f"Registros con nodos ContractExtension: {extension_records}; el feed no permite "
            "determinar si son prórrogas ejercidas ni compararlas con el contrato inicial.",
        )]

    def _umbral_por_categoria(self, category: str) -> Decimal:
        key = "obras_eur" if category == "obras" else "suministros_servicios_eur"
        return Decimal(str(self._legal[key]))

    @staticmethod
    def _ambito_procedimiento(contrato) -> str:
        if contrato.es_contrato_menor:
            return "contratos_menores"
        codigo = (
            contrato.codigo_procedimiento_original
            or contrato.codigo_procedimiento
            or ""
        ).strip()
        if (
            contrato.estado_procedimiento == "reconocido"
            and codigo
            and codigo != "6"
        ):
            return "otros_procedimientos"
        return "procedimiento_no_clasificado"

    @staticmethod
    def _fuente_umbral_acumulacion(ambito: str) -> str:
        return {
            "contratos_menores": "limites_contratos_menores",
            "otros_procedimientos": "acumulados_otros_procedimientos",
            "procedimiento_no_clasificado": "umbral_legal_lcsp",
        }[ambito]

    def _umbral_acumulacion(self, category: str, ambito: str) -> Decimal:
        key = "obras_eur" if category == "obras" else "suministros_servicios_eur"
        if ambito == "contratos_menores":
            thresholds = self._limites_menores.get(
                "acumulado_anual",
                self._heuristicas.get("acumulado_anual", self._legal),
            )
        elif ambito == "otros_procedimientos":
            thresholds = self._acumulados_otros
        else:
            thresholds = self._legal
        return Decimal(str(thresholds[key]))

    def _texto_norma(self) -> str:
        return (
            "Referencia general LCSP (art. 118), configurada desde "
            f"{self._vigente_desde.isoformat()}; base {self._legal['base_importe']}; "
            f"obras < {self._umbral_por_categoria('obras'):.2f} EUR; "
            "suministros/servicios < "
            f"{self._umbral_por_categoria('servicios'):.2f} EUR. "
            "La comparación estricta es solo una referencia para revisión."
        )

    @staticmethod
    def _limitacion_organo(contrato) -> str:
        if _organo_identificado(contrato):
            return ""
        return " El órgano no es identificable; este registro no se atribuye al órgano auditado."

    @staticmethod
    def _sin_hallazgos(
        regla: str,
        descripcion: str,
        evidencia: str,
        config: str,
        subregla: str = "",
    ) -> IndicadorRiesgo:
        return IndicadorRiesgo(
            regla=regla,
            estado="SIN_HALLAZGOS",
            descripcion=descripcion,
            subregla=subregla,
            evidencia=evidencia,
            configuracion=config,
            limitaciones="La ausencia de hallazgos no demuestra ausencia de riesgos.",
        )

    @staticmethod
    def _no_evaluable(
        regla: str,
        descripcion: str,
        evidencia: str,
        subregla: str = "",
    ) -> IndicadorRiesgo:
        return IndicadorRiesgo(
            regla=regla,
            estado="NO_EVALUABLE",
            descripcion=descripcion,
            subregla=subregla,
            evidencia=evidencia,
            limitaciones="No se han inferido ni completado datos ausentes.",
        )
