"""Caso de uso: Analizar XML de contratos."""

from typing import List, Iterator
from dataclasses import dataclass

from ..models.contrato_dto import ContratoDTO
from ..ports.contrato_repository import ContratoRepository
from ..ports.configuracion_port import ConfiguracionPort
from ..ports.xml_parser_port import XMLParserPort
from ...domain.valueobjects.cif import CIF


@dataclass
class AnalizarXmlInput:
    """Input del caso de uso."""
    configuracion: ConfiguracionPort
    repositorio: ContratoRepository
    parser: XMLParserPort


class AnalizarXmlUseCase:
    """Caso de uso para analizar XML de contratos."""

    def __init__(self, input: AnalizarXmlInput):
        self._config = input.configuracion
        self._repositorio = input.repositorio
        self._parser = input.parser

    def ejecutar(self) -> int:
        """Ejecuta el análisis del XML y retorna el número de contratos procesados."""
        ruta_xml = self._config.obtener_ruta_xml()

        # Limpiar repositorio
        self._repositorio.limpiar()

        # CIFs del órgano de contratación a auditar (puede estar vacía)
        cifs_organo = set(self._config.obtener_cifs_organo())

        # Procesar XML por streaming
        contratos_procesados = 0
        for contrato_dto in self._parser.parsear_streaming(ruta_xml):
            if not self.es_cif_auditable(contrato_dto, cifs_organo):
                continue

            self._repositorio.guardar(contrato_dto)
            contratos_procesados += 1

        return contratos_procesados

    def es_cif_auditable(self, contrato, cifs_organo=None) -> bool:
        """Verifica si un contrato pertenece al órgano a auditar.

        El filtro se aplica sobre el ente que contrata
        (cbc_contracting_authority_id). Si falta o no es válido, el registro
        se conserva como órgano desconocido para revisión de calidad, sin
        inferir que el adjudicatario sea el órgano contratante.

        Un contrato pasa el filtro si:
          1. El CIF del ente tiene formato español válido, y
          2. No hay CIFs de órgano configurados, o bien el CIF del ente
             está en la lista de CIFs del config.
        """
        ente_cif = contrato.cbc_contracting_authority_id
        if not ente_cif or not contrato.cbc_contracting_authority_valido:
            return True

        try:
            CIF(ente_cif)
        except ValueError:
            return True

        if cifs_organo is None:
            cifs_organo = set(self._config.obtener_cifs_organo())

        # Si no hay CIFs de órgano configurados, se acepta cualquier CIF válido.
        if not cifs_organo:
            return True

        return ente_cif in cifs_organo
