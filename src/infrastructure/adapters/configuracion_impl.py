"""Implementación de configuración del sistema."""

import logging
import yaml
from typing import List, Dict
from pathlib import Path

from ...application.ports.configuracion_port import ConfiguracionPort
from src.utils.normalizers import normalize_cif
from ...domain.valueobjects.cif import CIF

logger = logging.getLogger(__name__)


class ConfiguracionImpl(ConfiguracionPort):
    """Implementación de configuración cargada desde config.yaml."""

    def __init__(self, ruta_config: str = "config/config.yaml"):
        self._config = {}
        self.project_root = Path(__file__).resolve().parents[3]
        ruta_resuelta = self._resolver_ruta(ruta_config)
        self._cargar_configuracion(str(ruta_resuelta))

    def _resolver_ruta(self, ruta: str) -> Path:
        path = Path(ruta)
        if not path.is_absolute():
            path = self.project_root / path
        return path

    def _cargar_configuracion(self, ruta: str):
        """Carga la configuración desde archivo YAML."""
        try:
            with open(ruta, 'r', encoding='utf-8') as f:
                self._config = yaml.safe_load(f)
        except FileNotFoundError:
            logger.warning(f"Configuración no encontrada en {ruta}, usando valores por defecto")
            self._config = self._valores_por_defecto()
        except yaml.YAMLError as e:
            logger.error(f"Error leyendo configuración YAML: {e}")
            raise

    def _valores_por_defecto(self) -> dict:
        """Valores por defecto si no hay configuración."""
        return {
            'organo_contratacion': {
                'cifs': ['P2800700C'],
                'nombre': 'Ayuntamiento Default'
            },
            'umbral_legal': {
                'lcsp': {
                    'vigente_desde': '2020-02-06',
                    'base_importe': 'valor_estimado_sin_iva',
                    'suministros_servicios_eur': 15000.00,
                    'obras_eur': 40000.00,
                }
            },
            'indicadores_heuristicos': {
                'importes': {
                    'proximidad_porcentaje': 0.95,
                    'repeticiones_minimas': 2,
                },
                'limites_contratos_menores': {
                    'bandas_proximidad': {
                        'suministros_servicios': {
                            'desde_eur': 14000.00,
                            'hasta_eur': 14999.99,
                        },
                        'obras': {
                            'desde_eur': 38000.00,
                            'hasta_eur': 39999.99,
                        },
                    },
                    'acumulado_anual': {
                        'suministros_servicios_eur': 15000.00,
                        'obras_eur': 40000.00,
                    },
                },
                'acumulados_otros_procedimientos': {
                    'suministros_servicios_eur': 15000.00,
                    'obras_eur': 40000.00,
                },
                'fraccionamiento': {
                    'dias_ventana': 90,
                    'similitud_objeto_minima': 0.6,
                    'prefijo_cpv': 4,
                },
                'concentracion': {
                    'proporcion_minima': 0.5,
                    'adjudicaciones_minimas': 3,
                    'max_licitadores': 1,
                },
            },
            'rutas': {
                'xml_entrada': './data/contratos.xml',
                'reportes_salida': './reports'
            }
        }

    def obtener_cifs_organo(self) -> List[str]:
        """Devuelve los CIFs del órgano de contratación."""
        try:
            raw = self._config['organo_contratacion']['cifs']
            if not raw:
                return ['P2800700C']
            # Normalizar todos los CIFs usando util central
            cifs = [normalize_cif(c) for c in raw if c]
            return cifs if cifs else ['P2800700C']
        except (KeyError, TypeError):
            return ['P2800700C']

    def obtener_umbrales(self) -> Dict:
        """Devuelve la vista compatible de bandas y acumulados heurísticos."""
        indicators = self.obtener_indicadores_riesgo()["indicadores_heuristicos"]
        minor_limits = indicators["limites_contratos_menores"]
        bands = minor_limits["bandas_proximidad"]
        annual = minor_limits["acumulado_anual"]
        return {
            "servicios": {
                "limite_inferior": bands["suministros_servicios"]["desde_eur"],
                "limite_superior": bands["suministros_servicios"]["hasta_eur"],
                "acumulado_anual": annual["suministros_servicios_eur"],
            },
            "obras": {
                "limite_inferior": bands["obras"]["desde_eur"],
                "limite_superior": bands["obras"]["hasta_eur"],
                "acumulado_anual": annual["obras_eur"],
            },
        }

    def obtener_dias_ventana(self) -> int:
        """Devuelve la única ventana configurada para la heurística temporal."""
        return int(
            self.obtener_indicadores_riesgo()["indicadores_heuristicos"]
            ["fraccionamiento"]["dias_ventana"]
        )

    def obtener_indicadores_riesgo(self) -> dict:
        """Devuelve referencias legales y heurísticas bajo claves diferenciadas."""
        defaults = self._valores_por_defecto()
        legal = self._combinar(
            defaults["umbral_legal"],
            self._config.get("umbral_legal", {}) or {},
        )
        configured_heuristics = self._config.get("indicadores_heuristicos", {}) or {}
        heuristics = self._combinar(
            defaults["indicadores_heuristicos"],
            configured_heuristics,
        )
        if "limites_contratos_menores" not in configured_heuristics:
            legacy_importes = configured_heuristics.get("importes", {}) or {}
            legacy_bands = legacy_importes.get("bandas_proximidad")
            legacy_annual = configured_heuristics.get("acumulado_anual")
            if legacy_bands:
                heuristics["limites_contratos_menores"]["bandas_proximidad"] = (
                    self._combinar(
                        heuristics["limites_contratos_menores"]["bandas_proximidad"],
                        legacy_bands,
                    )
                )
            if legacy_annual:
                heuristics["limites_contratos_menores"]["acumulado_anual"] = (
                    self._combinar(
                        heuristics["limites_contratos_menores"]["acumulado_anual"],
                        legacy_annual,
                    )
                )
        if "acumulados_otros_procedimientos" not in configured_heuristics:
            heuristics["acumulados_otros_procedimientos"] = {
                "suministros_servicios_eur": legal["lcsp"]["suministros_servicios_eur"],
                "obras_eur": legal["lcsp"]["obras_eur"],
            }

        # Mantener las claves anteriores para consumidores de configuración existentes.
        heuristics["importes"]["bandas_proximidad"] = (
            heuristics["limites_contratos_menores"]["bandas_proximidad"]
        )
        heuristics["acumulado_anual"] = (
            heuristics["limites_contratos_menores"]["acumulado_anual"]
        )
        return {
            "umbral_legal": legal,
            "indicadores_heuristicos": heuristics,
        }

    @classmethod
    def _combinar(cls, defaults: dict, configured: dict) -> dict:
        """Completa recursivamente la configuración parcial con valores por defecto."""
        result = dict(defaults)
        for key, value in configured.items():
            if isinstance(value, dict) and isinstance(defaults.get(key), dict):
                result[key] = cls._combinar(defaults[key], value)
            else:
                result[key] = value
        return result

    def obtener_ruta_xml(self) -> str:
        """Devuelve la ruta del XML de entrada."""
        try:
            return str(self._resolver_ruta(self._config['rutas']['xml_entrada']))
        except (KeyError, TypeError):
            return str(self.project_root / 'data' / 'contratos.xml')

    def obtener_ruta_reportes(self) -> str:
        """Devuelve la ruta de salida para reportes."""
        try:
            return str(self._resolver_ruta(self._config['rutas']['reportes_salida']))
        except (KeyError, TypeError):
            return str(self.project_root / 'reports')

    def obtener_encoding(self) -> str:
        """Devuelve la codificación del XML."""
        try:
            return self._config['procesamiento']['encoding']
        except (KeyError, TypeError):
            return 'utf-8'

    def obtener_fuentes_externas(self) -> dict:
        """Devuelve la configuración de fuentes externas.

        Estructura esperada en YAML bajo `fuentes_externas`.
        """
        try:
            return self._config.get('fuentes_externas', {}) or {}
        except Exception:
            return {}
        try:
            return int(self._config['descarga']['max_reintentos'])
        except (KeyError, TypeError):
            return 3

    def obtener_retry_delay(self) -> float:
        try:
            return float(self._config['descarga']['delay_inicial_seg'])
        except (KeyError, TypeError):
            return 2.0

    def obtener_backoff_factor(self) -> float:
        try:
            return float(self._config['descarga']['factor_backoff'])
        except (KeyError, TypeError):
            return 2.0

    def obtener_timeout_descarga(self) -> int:
        try:
            return int(self._config['descarga']['timeout_seg'])
        except (KeyError, TypeError):
            return 60

    def obtener_modo_incremental(self) -> bool:
        try:
            return bool(self._config['descarga']['modo_incremental'])
        except (KeyError, TypeError):
            return True

    def obtener_cache_persistente(self) -> str:
        try:
            return str(self._config['descarga']['cache_persistente'])
        except (KeyError, TypeError):
            return './data/cache_contratos'
