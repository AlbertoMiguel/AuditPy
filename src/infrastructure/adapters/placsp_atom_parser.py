"""Parser streaming de adjudicaciones ATOM/CODICE de PLACSP."""

import logging
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Iterator, Optional
from urllib.parse import parse_qs, urlsplit

import lxml.etree as etree

from ...application.ports.contrato_repository import ContratoDTO
from ...application.ports.xml_parser_port import XMLParserPort
from ...domain.valueobjects.cif import CIF
from ...domain.valueobjects.cpv_mapping import CPVMapping
from ...domain.valueobjects.estado_adjudicacion import (
    CODIGOS_RESULTADO_ADJUDICACION,
    CODIGOS_RESULTADO_SIN_ADJUDICACION,
)
from .placsp_procedure_code import clasificar_codigo_procedimiento

logger = logging.getLogger(__name__)

ATOM_NAMESPACE = "http://www.w3.org/2005/Atom"
CONTRACT_TYPE_CODES = {
    "1": "suministros",
    "2": "servicios",
    "3": "obras",
    "21": "servicios",
    "22": "servicios",
    "31": "obras",
    "32": "obras",
}


class PlacspAtomParser(XMLParserPort):
    """Convierte entradas ATOM en adjudicaciones auditables."""

    def __init__(self, cifs_organo: set[str], year: Optional[int]):
        self.cifs_organo = {CIF.normalize(cif) for cif in cifs_organo}
        self.year = year
        self.estadisticas: Counter[str] = Counter()
        self.cpv_mapping = CPVMapping.from_yaml()

    def parsear_streaming(self, ruta_xml: str) -> Iterator[ContratoDTO]:
        ruta = Path(ruta_xml)
        logger.info("Parseando ATOM PLACSP: %s", ruta)
        context = etree.iterparse(
            str(ruta),
            events=("end",),
            recover=True,
            no_network=True,
            resolve_entities=False,
            load_dtd=False,
        )
        try:
            for _, elem in context:
                if self._nombre_local(elem) != "entry":
                    continue
                self.estadisticas["entradas_leidas"] += 1
                contratos = self._extraer_adjudicaciones(elem, ruta)
                for contrato in contratos:
                    self.estadisticas["contratos_incluidos"] += 1
                    yield contrato
                elem.clear()
                while elem.getprevious() is not None:
                    del elem.getparent()[0]
        except (OSError, etree.XMLSyntaxError):
            logger.exception("No se pudo procesar el feed ATOM %s", ruta)
            raise
        finally:
            close = getattr(context, "close", None)
            if close is not None:
                close()

    def _extraer_adjudicaciones(self, entry, ruta: Path) -> list[ContratoDTO]:
        authority_cif = self._extraer_cif_organo(entry)
        if authority_cif and authority_cif not in self.cifs_organo:
            self.estadisticas["descartadas_organo_no_objetivo"] += 1
            return []
        if not authority_cif:
            self.estadisticas["registros_sin_organo_identificable"] += 1

        procedure_code_original = self._texto_original(entry, "ProcedureCode")
        procedure_code = procedure_code_original.strip()
        procedure_status, procedure_label = clasificar_codigo_procedimiento(procedure_code)
        if procedure_status == "no_informado":
            self.estadisticas["entradas_codigo_procedimiento_no_informado"] += 1
        elif procedure_status == "no_reconocido":
            self.estadisticas["entradas_codigo_procedimiento_no_reconocido"] += 1
        elif procedure_code != "6":
            self.estadisticas["procedimientos_reconocidos_no_menores"] += 1

        expediente_id = self._texto(entry, "ContractFolderID")
        announcement_id = self._texto_directo(entry, "id", ATOM_NAMESPACE)
        announcement_url = self._url_detalle_anuncio(entry, announcement_id)
        updated = self._texto_directo(entry, "updated", ATOM_NAMESPACE)
        title = self._texto_directo(entry, "title", ATOM_NAMESPACE)
        cpv_codes = self._extraer_cpvs(entry)
        tipo, metodo_clasificacion = self._clasificar_tipo(entry, cpv_codes)
        if tipo == "desconocido":
            self.estadisticas["registros_tipo_desconocido"] += 1

        contratos: list[ContratoDTO] = []
        tender_results = [
            node for node in entry.iter()
            if self._nombre_local(node) == "TenderResult"
        ]
        if not tender_results:
            self.estadisticas["descartadas_sin_adjudicacion"] += 1
            return []

        for result in tender_results:
            award_date = self._texto(result, "AwardDate")
            result_code = self._texto(result, "ResultCode")
            if not self._fecha_en_anio(award_date, self.year):
                self.estadisticas["descartadas_fuera_periodo"] += 1
                continue
            if not award_date:
                self.estadisticas["registros_sin_fecha_adjudicacion"] += 1
            if result_code in CODIGOS_RESULTADO_SIN_ADJUDICACION:
                self.estadisticas["descartadas_estado_no_adjudicado"] += 1
                continue
            if not result_code:
                self.estadisticas["registros_sin_resultado_adjudicacion"] += 1
            elif (
                result_code not in CODIGOS_RESULTADO_ADJUDICACION
                and result_code not in CODIGOS_RESULTADO_SIN_ADJUDICACION
            ):
                self.estadisticas["registros_resultado_no_reconocido"] += 1

            winner = next(
                (node for node in result.iter() if self._nombre_local(node) == "WinningParty"),
                None,
            )
            adjudicatario_cif, adjudicatario_nombre = (
                self._extraer_adjudicatario(winner) if winner is not None else ("", "")
            )
            if not adjudicatario_cif:
                motivo_cif = (
                    "registros_cif_adjudicatario_invalido"
                    if winner is not None and self._tiene_identificador_fiscal(winner)
                    else "registros_sin_cif_adjudicatario"
                )
                self.estadisticas[motivo_cif] += 1

            proyectos = [
                node for node in result.iter()
                if self._nombre_local(node) == "AwardedTenderedProject"
            ]
            if not proyectos:
                self.estadisticas["registros_sin_proyecto_adjudicado"] += 1
                proyectos = [None]
            estimated_value = self._extraer_valor_estimado(entry)
            if len(proyectos) > 1 and estimated_value is not None:
                self.estadisticas["estimaciones_ambiguas_multilote"] += 1
                estimated_value = None

            for proyecto in proyectos:
                neto, bruto, raw_amount, amount_field, currency = (
                    self._extraer_importe(proyecto) if proyecto is not None
                    else (None, None, "", "", "EUR")
                )
                if neto is None:
                    self.estadisticas["registros_sin_importe_adjudicado"] += 1
                if currency != "EUR":
                    self.estadisticas["registros_importe_no_eur"] += 1
                    neto = None

                lot_id = self._extraer_id_lote(proyecto) if proyecto is not None else ""
                stable_id = "|".join(
                    part for part in (expediente_id, lot_id, adjudicatario_cif) if part
                ) or announcement_id
                contratos.append(
                    ContratoDTO(
                        id=stable_id,
                        cbc_company_id=adjudicatario_cif,
                        cbc_total_amount=neto,
                        cbc_issue_date=award_date,
                        cbc_contract_object=title or self._texto(entry, "Name"),
                        cpv_codes=cpv_codes,
                        tipo_contrato=tipo,
                        cbc_contracting_authority_id=authority_cif,
                        cbc_contracting_authority_valido=bool(authority_cif),
                        cif_valido=True,
                        adjudicatario_cif=adjudicatario_cif,
                        adjudicatario_nombre=adjudicatario_nombre,
                        identificador_expediente=expediente_id or announcement_id,
                        identificador_anuncio=announcement_id,
                        identificador_lote=lot_id,
                        codigo_procedimiento=procedure_code,
                        codigo_procedimiento_original=procedure_code_original,
                        estado_codigo_procedimiento=procedure_status,
                        etiqueta_codigo_procedimiento=procedure_label,
                        es_contrato_menor=procedure_code == "6",
                        estado_adjudicacion=result_code,
                        fecha_actualizacion=updated,
                        importe_adjudicado_neto=neto,
                        importe_adjudicado_bruto=bruto,
                        moneda=currency,
                        valor_estimado=estimated_value,
                        numero_licitadores=self._extraer_numero_licitadores(result, entry),
                        fecha_formalizacion=self._primer_texto(
                            entry,
                            "ContractFormalizationDate",
                            "FormalizationDate",
                        ),
                        fecha_inicio_ejecucion=self._texto(result, "StartDate"),
                        fecha_inicio_periodo_planificado=self._texto_en_ruta(
                            entry,
                            "ProcurementProject",
                            "PlannedPeriod",
                            "StartDate",
                        ),
                        fecha_fin_periodo_planificado=self._texto_en_ruta(
                            entry,
                            "ProcurementProject",
                            "PlannedPeriod",
                            "EndDate",
                        ),
                        numero_nodos_extension=sum(
                            self._nombre_local(node) == "ContractExtension"
                            for node in entry.iter()
                        ),
                        importe_original=raw_amount,
                        campo_importe_origen=amount_field,
                        url_origen=announcement_url,
                        archivo_origen=str(ruta),
                        metodo_clasificacion=metodo_clasificacion,
                    )
                )
        return contratos

    def _extraer_cif_organo(self, entry: etree._Element) -> str:
        for node in entry.iter():
            if self._nombre_local(node) != "LocatedContractingParty":
                continue
            for sub in node.iter():
                if self._nombre_local(sub) != "ID" or not sub.text:
                    continue
                scheme = (sub.get("schemeName") or sub.get("schemeID") or "").upper()
                if scheme not in {"NIF", "CIF"}:
                    continue
                cif = CIF.normalize(sub.text)
                try:
                    CIF(cif)
                except ValueError:
                    continue
                return cif
        return ""

    def _extraer_adjudicatario(self, winner: etree._Element) -> tuple[str, str]:
        cif = ""
        nombre = ""
        for node in winner.iter():
            local = self._nombre_local(node)
            if local == "ID" and node.text and not cif:
                scheme = (node.get("schemeName") or node.get("schemeID") or "").upper()
                if scheme not in {"NIF", "CIF"}:
                    continue
                candidate = CIF.normalize(node.text)
                try:
                    CIF(candidate)
                except ValueError:
                    continue
                cif = candidate
            elif local == "Name" and node.text and not nombre:
                nombre = node.text.strip()
        return cif, nombre

    def _tiene_identificador_fiscal(self, winner: etree._Element) -> bool:
        return any(
            self._nombre_local(node) == "ID"
            and bool(node.text)
            and (node.get("schemeName") or node.get("schemeID") or "").upper()
            in {"NIF", "CIF"}
            for node in winner.iter()
        )

    def _extraer_importe(
        self,
        scope: etree._Element,
    ) -> tuple[Optional[Decimal], Optional[Decimal], str, str, str]:
        neto: Optional[Decimal] = None
        bruto: Optional[Decimal] = None
        raw_amount = ""
        amount_field = ""
        currency = "EUR"
        for node in scope.iter():
            local = self._nombre_local(node)
            if local not in {"TaxExclusiveAmount", "PayableAmount"} or not node.text:
                continue
            try:
                amount = Decimal(node.text.strip())
            except InvalidOperation:
                self.estadisticas["importes_no_numericos"] += 1
                continue
            if amount < 0:
                self.estadisticas["importes_negativos"] += 1
                continue
            node_currency = (node.get("currencyID") or "EUR").upper()
            if local == "TaxExclusiveAmount" and neto is None:
                neto = amount
                raw_amount = node.text.strip()
                amount_field = local
                currency = node_currency
            elif local == "PayableAmount" and bruto is None:
                bruto = amount
                if neto is None:
                    raw_amount = node.text.strip()
                    amount_field = local
                    currency = node_currency
        return neto, bruto, raw_amount, amount_field, currency

    def _extraer_valor_estimado(self, entry: etree._Element) -> Optional[Decimal]:
        for node in entry.iter():
            if self._nombre_local(node) != "EstimatedOverallContractAmount" or not node.text:
                continue
            if (node.get("currencyID") or "EUR").upper() != "EUR":
                return None
            try:
                return Decimal(node.text.strip())
            except InvalidOperation:
                self.estadisticas["estimaciones_no_numericas"] += 1
                return None
        return None

    def _extraer_numero_licitadores(
        self,
        result: etree._Element,
        entry: etree._Element,
    ) -> Optional[int]:
        raw_count = self._texto(result, "ReceivedTenderQuantity") or self._texto(
            entry,
            "ReceivedTenderQuantity",
        )
        if not raw_count:
            return None
        try:
            count = Decimal(raw_count)
        except InvalidOperation:
            self.estadisticas["licitadores_no_numericos"] += 1
            return None
        if count < 0 or count != count.to_integral_value():
            self.estadisticas["licitadores_no_numericos"] += 1
            return None
        return int(count)

    def _primer_texto(self, scope: etree._Element, *names: str) -> str:
        for name in names:
            value = self._texto(scope, name)
            if value:
                return value
        return ""

    def _texto_en_ruta(self, scope: etree._Element, *names: str) -> str:
        nodes = [scope]
        for index, name in enumerate(names):
            matches = []
            for parent in nodes:
                candidates = parent.iter() if index == 0 else iter(parent)
                matches.extend(
                    node for node in candidates
                    if self._nombre_local(node) == name
                )
            nodes = matches
            if not nodes:
                return ""
        return (nodes[0].text or "").strip()

    def _clasificar_tipo(
        self,
        entry: etree._Element,
        cpv_codes: list[str],
    ) -> tuple[str, str]:
        code = self._texto(entry, "TypeCode")
        if code in CONTRACT_TYPE_CODES:
            return CONTRACT_TYPE_CODES[code], "CODICE.ContractCode"
        return self.cpv_mapping.clasificar(cpv_codes)

    def _extraer_cpvs(self, entry: etree._Element) -> list[str]:
        cpvs = []
        for node in entry.iter():
            local = self._nombre_local(node)
            if local != "ItemClassificationCode" or not node.text:
                continue
            code = node.text.strip()
            if len(code) == 8 and code.isdigit() and code not in cpvs:
                cpvs.append(code)
        return cpvs

    def _extraer_id_lote(self, project: etree._Element) -> str:
        for node in project.iter():
            if self._nombre_local(node) == "ProcurementProjectLotID" and node.text:
                return node.text.strip()
            if self._nombre_local(node) != "ProcurementProjectLot":
                continue
            for child in node.iter():
                if self._nombre_local(child) == "ID" and child.text:
                    return child.text.strip()
        return ""

    @staticmethod
    def _fecha_en_anio(value: str, year: Optional[int]) -> bool:
        if len(value) < 10:
            return True
        if year is None:
            return True
        try:
            return int(value[:4]) == year
        except ValueError:
            return True

    @staticmethod
    def _nombre_local(node: etree._Element) -> str:
        return node.tag.rsplit("}", 1)[-1] if isinstance(node.tag, str) else ""

    def _texto(self, scope: etree._Element, name: str) -> str:
        for node in scope.iter():
            if self._nombre_local(node) == name and node.text:
                return node.text.strip()
        return ""

    def _texto_original(self, scope: etree._Element, name: str) -> str:
        for node in scope.iter():
            if self._nombre_local(node) == name and node.text is not None:
                return node.text
        return ""

    @staticmethod
    def _texto_directo(scope: etree._Element, name: str, namespace: str) -> str:
        node = scope.find(f"{{{namespace}}}{name}")
        return (node.text or "").strip() if node is not None else ""

    @staticmethod
    def _url_detalle_anuncio(entry: etree._Element, fallback: str) -> str:
        for link in entry.findall(f"{{{ATOM_NAMESPACE}}}link"):
            href = (link.get("href") or "").strip()
            try:
                parsed = urlsplit(href)
            except ValueError:
                continue
            hostname = (parsed.hostname or "").lower()
            if (
                parsed.scheme not in {"http", "https"}
                or not (
                    hostname == "contrataciondelestado.es"
                    or hostname.endswith(".contrataciondelestado.es")
                )
                or parsed.path.rstrip("/") != "/wps/poc"
                or "deeplink:detalle_licitacion" not in parse_qs(parsed.query).get("uri", [])
            ):
                continue
            return href
        return fallback
