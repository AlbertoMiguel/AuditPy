"""Excepciones del dominio."""


# Reglas de Negocio


class ReglaNegocioError(Exception):
    """Excepción base para violaciones de reglas de negocio."""
    pass


class ContratoInvalidoError(ReglaNegocioError):
    """Contrato no cumple requisitos mínimos."""
    pass


class CIFInvalidoError(ReglaNegocioError):
    """CIF no tiene formato válido."""
    pass


class ImporteInvalidoError(ReglaNegocioError):
    """Importe no es válido (negativo, fuera de rango)."""
    pass


class ConfiguracionError(ReglaNegocioError):
    """Error en la configuración del sistema."""
    pass


# Infraestructura


class XMLCorruptoError(Exception):
    """XML corrupto o incompleto."""
    pass


class XMLParseError(Exception):
    """Error al parsear el XML."""
    pass


class FuenteDatosError(Exception):
    """Error al acceder a la fuente de datos."""
    pass
