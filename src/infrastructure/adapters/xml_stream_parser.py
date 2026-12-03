"""Parser XML por STREAMING para archivos CODICE de la PLACSP.

Utiliza lxml.etree.iterparse para procesamiento eficiente sin cargar
el XML completo en memoria.
"""

import logging
from decimal import Decimal, InvalidOperation
from typing import Iterator, List, Optional
import lxml.etree as etree

from ...application.ports.xml_parser_port import XMLParserPort, ContratoDTO
from ...config import resolve_path
from ...utils.normalizers import normalize_cif
from ...domain.valueobjects.cif import CIF
from ...domain.valueobjects.cpv_mapping import CPVMapping
from .placsp_procedure_code import clasificar_codigo_procedimiento

logger = logging.getLogger(__name__)


class XMLStreamParser(XMLParserPort):
    """Parser de XML CODICE usando streaming con iterparse."""

    def __init__(self, encoding: str = "utf-8"):
        self.encoding = encoding
        self.cpv_mapping = CPVMapping.from_yaml()

    def parsear_streaming(self, ruta_xml: str) -> Iterator[ContratoDTO]:
        """Parsea XML por streaming, yielding ContratoDTO uno a uno.
        
        La ruta se resuelve de forma absoluta respecto a la raíz del proyecto.
        """
        # Resolver ruta relativa a absoluta respecto a la raíz del proyecto
        ruta_absoluta = str(resolve_path(ruta_xml))
        logger.info(f"Iniciando parseo streaming de: {ruta_absoluta}")

        context = None
        try:
            context = etree.iterparse(
                ruta_absoluta,
                events=('end',),
                encoding=self.encoding,
                recover=True
            )

            elementos_procesados = 0
            for _, elem in context:
                elementos_procesados += 1
                if elementos_procesados % 100 == 0:
                    logger.debug(f"Procesados {elementos_procesados} elementos")

                if self._es_elemento_contrato(elem):
                    logger.debug(f"Elemento contrato detectado")
                    try:
                        contrato_dto = self._extraer_contrato(elem)
                        if contrato_dto:
                            logger.info(f"Contrato extraído: {contrato_dto.id} - {contrato_dto.cbc_company_id}")
                            yield contrato_dto
                    except Exception as e:
                        logger.warning(f"Error procesando contrato: {e}", exc_info=True)
                        continue

                # Liberar memoria solo si es ContractDocument
                nombre_local = elem.tag.split('}')[-1] if '}' in elem.tag else elem.tag
                if nombre_local == 'ContractDocument':
                    elem.clear()
                    while elem.getprevious() is not None:
                        del elem.getparent()[0]

            logger.info(f"Total elementos procesados: {elementos_procesados}")

        except etree.XMLSyntaxError as e:
            logger.error(f"XML corrupto o sintaxis inválida: {e}")
            raise
        except FileNotFoundError:
            logger.error(f"Archivo no encontrado: {ruta_absoluta}")
            raise
        except Exception as e:
            logger.error(f"Error inesperado parseando XML: {e}", exc_info=True)
            raise
        finally:
            if context is not None:
                try:
                    context.close()
                except Exception:
                    pass

    def _es_elemento_contrato(self, elem) -> bool:
        """Determina si un elemento es un contrato."""
        tag = elem.tag
        nombre_local = tag.split('}')[-1] if '}' in tag else tag
        # Solo ContractDocument
        resultado = nombre_local == 'ContractDocument'
        if resultado:
            logger.debug(f"CONTRATO DETECTADO: {nombre_local}")
        return resultado

    def _extraer_contrato(self, elem) -> Optional[ContratoDTO]:
        """Extrae datos de un contrato del elemento XML."""
        # El adjudicatario puede aparecer en Party/PartyIdentification; el
        # CompanyID directo se conserva como fallback de compatibilidad.
        adjud_cif, adjud_nombre = self._extraer_adjudicatario(elem)
        cbc_company_id_raw = adjud_cif or self._obtener_valor(elem, 'cbc:CompanyID')
        # Normalizar CIF: eliminar separadores y espacios, convertir a mayúsculas
        cbc_company_id = normalize_cif(cbc_company_id_raw) if cbc_company_id_raw else None

        # Intentar validar y loguear CIFs inválidos, pero no detener el parsing
        is_cif_valido = False
        if cbc_company_id:
            try:
                CIF(cbc_company_id)
                is_cif_valido = True
            except ValueError:
                is_cif_valido = False
                logger.warning(f"CIF inválido detectado en XML: original='{cbc_company_id_raw}', normalizado='{cbc_company_id}'")
        cbc_total_amount = self._obtener_valor(elem, 'cbc:TotalAmount')
        cbc_issue_date = self._obtener_valor(elem, 'cbc:IssueDate')
        cbc_contract_object = self._obtener_valor(elem, 'cbc:ContractDocumentDescription')
        cpv_codes = self._obtener_cpvs(elem)
        tipo_codigo = self._obtener_valor(elem, 'cbc:TypeCode')
        tipo_contrato, metodo_clasificacion = self._determinar_tipo_contrato(
            cpv_codes,
            tipo_codigo,
        )
        codigo_procedimiento = self._obtener_valor(elem, 'cbc:ProcedureCode') or ''
        codigo_procedimiento_original = (
            self._obtener_valor(elem, 'cbc:ProcedureCode', strip=False) or ''
        )
        estado_codigo_procedimiento, etiqueta_codigo_procedimiento = (
            clasificar_codigo_procedimiento(codigo_procedimiento)
        )

        contrato_id = self._obtener_valor(elem, 'cbc:ID') or self._generar_id(elem)

        logger.debug(f"Extrayendo contrato: ID={contrato_id}, CIF={cbc_company_id}, Importe={cbc_total_amount}")

        importe = None
        try:
            if cbc_total_amount:
                texto_importe = cbc_total_amount.strip().replace('€', '').replace(' ', '')
                if ',' in texto_importe and '.' in texto_importe:
                    texto_importe = texto_importe.replace('.', '').replace(',', '.')
                else:
                    texto_importe = texto_importe.replace(',', '.')
                importe = Decimal(texto_importe)
        except (InvalidOperation, AttributeError) as e:
            logger.debug(f"Error parseando importe: {cbc_total_amount}, error: {e}")

        # extraer órgano contratante (ente que contrata) para filtrado de auditoría
        organo_cif = self._extraer_organo_contratante(elem)
        organo_cif_valido = False
        if organo_cif:
            try:
                CIF(organo_cif)
                organo_cif_valido = True
            except ValueError:
                logger.warning("CIF de órgano contratante inválido: %s", organo_cif)

        logger.info(f"Contrato extraído correctamente: {contrato_id}")

        return ContratoDTO(
            id=contrato_id,
            cbc_company_id=cbc_company_id or "",
            cbc_total_amount=importe,
            cbc_issue_date=cbc_issue_date or "",
            cbc_contract_object=cbc_contract_object or "",
            cpv_codes=cpv_codes,
            tipo_contrato=tipo_contrato,
            cif_valido=is_cif_valido,
            adjudicatario_cif=adjud_cif,
            adjudicatario_nombre=adjud_nombre,
            cbc_contracting_authority_id=organo_cif or "",
            cbc_contracting_authority_valido=organo_cif_valido,
            codigo_procedimiento=codigo_procedimiento,
            codigo_procedimiento_original=codigo_procedimiento_original,
            estado_codigo_procedimiento=estado_codigo_procedimiento,
            etiqueta_codigo_procedimiento=etiqueta_codigo_procedimiento,
            es_contrato_menor=codigo_procedimiento == "6",
            importe_adjudicado_neto=importe,
            valor_estimado=self._decimal_opcional(
                self._obtener_valor(elem, 'cbc:EstimatedOverallContractAmount')
            ),
            numero_licitadores=self._entero_opcional(
                self._obtener_valor(elem, 'cbc:ReceivedTenderQuantity')
            ),
            fecha_formalizacion=self._obtener_valor(elem, 'cbc:ContractFormalizationDate') or '',
            fecha_inicio_ejecucion=self._obtener_valor(elem, 'cbc:StartDate') or '',
            fecha_fin_ejecucion=self._obtener_valor(elem, 'cbc:EndDate') or '',
            importe_original=cbc_total_amount,
            campo_importe_origen="cbc:TotalAmount",
            metodo_clasificacion=metodo_clasificacion,
        )

    def _obtener_valor(
        self,
        elem,
        nombre_campo: str,
        *,
        strip: bool = True,
    ) -> Optional[str]:
        """Obtiene el valor de un campo del XML."""
        try:
            # Extraer el nombre local del campo buscado (sin namespace)
            nombre_campo_sin_prefijo = nombre_campo.split(':')[-1]
            
            for child in elem.iter():
                nombre_local = child.tag.split('}')[-1] if '}' in child.tag else child.tag
                # Buscar por nombre local exacto
                if nombre_local == nombre_campo_sin_prefijo:
                    texto = child.text
                    if texto:
                        logger.debug(f"Campo encontrado: {nombre_campo_sin_prefijo} = {texto[:50]}")
                        return texto.strip() if strip else texto
        except Exception as e:
            logger.debug(f"Error buscando {nombre_campo}: {e}")
            pass
        
        logger.debug(f"Campo no encontrado: {nombre_campo}")
        return None

    def _obtener_cpvs(self, elem) -> List[str]:
        """Extrae códigos CPV del contrato."""
        cpvs = []
        try:
            for child in elem.iter():
                nombre_local = child.tag.split('}')[-1] if '}' in child.tag else child.tag
                if nombre_local in ('ClassificationCode', 'ItemClassificationCode'):
                    texto = child.text
                    if texto:
                        cpv = texto.strip()
                        if cpv and len(cpv) <= 10 and cpv not in cpvs:
                            scheme = (child.get('schemeID') or child.get('listID') or '').upper()
                            if scheme in ('CPV', '') and cpv.isdigit():
                                cpvs.append(cpv)
        except Exception:
            pass
        return cpvs

    @staticmethod
    def _decimal_opcional(value: Optional[str]) -> Optional[Decimal]:
        if not value:
            return None
        try:
            return Decimal(value.strip().replace(',', '.'))
        except (InvalidOperation, AttributeError):
            return None

    @staticmethod
    def _entero_opcional(value: Optional[str]) -> Optional[int]:
        if not value:
            return None
        try:
            parsed = Decimal(value.strip())
        except (InvalidOperation, AttributeError):
            return None
        if parsed < 0 or parsed != parsed.to_integral_value():
            return None
        return int(parsed)

    def _determinar_tipo_contrato(
        self,
        cpv_codes: List[str],
        tipo_codigo: Optional[str] = None,
    ) -> tuple[str, str]:
        """Prioriza ContractCode y usa divisiones CPV como respaldo."""
        tipos_codigo = {
            '1': 'suministros',
            '2': 'servicios',
            '3': 'obras',
            '21': 'servicios',
            '22': 'servicios',
            '31': 'obras',
            '32': 'obras',
        }
        if tipo_codigo in tipos_codigo:
            return tipos_codigo[tipo_codigo], "CODICE.ContractCode"

        return self.cpv_mapping.clasificar(cpv_codes)

    def _generar_id(self, elem) -> str:
        """Genera un ID único para el contrato."""
        import hashlib
        texto = etree.tostring(elem, encoding='utf-8')
        return hashlib.md5(texto).hexdigest()[:12]

    def _extraer_adjudicatario(self, elem) -> tuple[str, str]:
        """Intenta extraer CIF y nombre del adjudicatario dentro del elemento contrato.
        Busca primero nodos específicos de adjudicación y usa CompanyID solo como fallback.
        """
        cif = ''
        nombre = ''
        nodos_adjudicatario = (
            'TendererParty',
            'EconomicOperatorParty',
            'AwardedTendererParty',
            'WinningParty',
            'SellerSupplierParty',
        )
        try:
            for child in elem.iter():
                local = child.tag.split('}')[-1] if '}' in child.tag else child.tag
                if local not in nodos_adjudicatario:
                    continue
                for sub in child.iter():
                    sub_local = sub.tag.split('}')[-1] if '}' in sub.tag else sub.tag
                    if not cif and sub_local in ('CompanyID', 'CompanyIdentification', 'CompanyIdentifier'):
                        cif = normalize_cif(sub.text or '')
                    if sub_local == 'ID' and not cif:
                        cif = normalize_cif(sub.text or '')
                    if not nombre and sub_local in (
                        'Name', 'PartyName', 'PartyLegalEntity', 'RegistrationName',
                        'OrganizationName', 'CompanyName',
                    ):
                        nombre = (sub.text or '').strip()
                if cif:
                    break

            if not cif:
                for child in elem.iter():
                    local = child.tag.split('}')[-1] if '}' in child.tag else child.tag
                    if local == 'CompanyID' and child.text:
                        cif = normalize_cif(child.text.strip())
                        break
        except Exception:
            pass
        return cif or '', nombre or ''

    def _extraer_organo_contratante(self, elem) -> str:
        """Extrae el CIF del órgano/ente que contrata (órgano contratante).

        En CODICE/PLACSP el órgano contratante vive bajo
        cac:ContractingParty/cac:ContractingAuthority/cac:Party/cbc:CompanyID.
        Devuelve el CIF normalizado o cadena vacía si no se encuentra.
        """
        try:
            for node in elem.iter():
                local = node.tag.split('}')[-1] if '}' in node.tag else node.tag
                if local in ('ContractingAuthority', 'ContractingParty'):
                    for sub in node.iter():
                        sub_local = sub.tag.split('}')[-1] if '}' in sub.tag else sub.tag
                        if sub_local in ('CompanyID', 'ID') and sub.text:
                            cif = normalize_cif(sub.text.strip())
                            if cif:
                                return cif
        except Exception:
            pass
        return ''
