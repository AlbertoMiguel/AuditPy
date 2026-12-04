"""Objeto de Valor CIF (Código de Identificación Fiscal)."""

import re
import logging
from dataclasses import dataclass
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CIF:
    """Representa un CIF español válido."""

    valor: str

    def __post_init__(self):
        # Normalizar: quitar caracteres no alfanuméricos y convertir a mayúsculas
        valor_normalizado = CIF.normalize(self.valor)
        object.__setattr__(self, 'valor', valor_normalizado)

        if not self._es_cif_valido(valor_normalizado):
            logger.warning(f"CIF inválido tras normalizar: original='{self.valor}', normalizado='{valor_normalizado}'")
            raise ValueError(f"CIF inválido: {self.valor}")

    @staticmethod
    def normalize(valor: Optional[str]) -> str:
        """Elimina separadores y normaliza un identificador fiscal."""
        if valor is None:
            return ""
        return re.sub(r"[^A-Za-z0-9]", "", str(valor)).upper().strip()

    @staticmethod
    def _es_cif_valido(cif: str) -> bool:
        """Valida formato y dígito de control de CIF, NIF o NIE."""
        if re.fullmatch(r'\d{8}[0-9A-Z]', cif):
            numero = cif[:8]
            letra = cif[8]
            return letra == 'TRWAGMYFPDXBNJZSQVHLCKE'[int(numero) % 23]

        if re.fullmatch(r'[XYZ]\d{7}[0-9A-Z]', cif):
            reemplazo = {'X': '0', 'Y': '1', 'Z': '2'}
            numero = reemplazo[cif[0]] + cif[1:8]
            control = cif[8]
            return control == 'TRWAGMYFPDXBNJZSQVHLCKE'[int(numero) % 23]

        patron = re.compile(r'^([ABCDEFGHJKLMNPQRSUVW])(\d{7})([0-9A-J])$')
        coincidencia = patron.fullmatch(cif)
        if not coincidencia:
            return False

        letra, numero, control = coincidencia.groups()
        pares = sum(int(numero[index]) for index in range(1, 7, 2))
        impares = 0
        for index in range(0, 7, 2):
            duplicado = int(numero[index]) * 2
            impares += (duplicado // 10) + (duplicado % 10)
        digito = (10 - ((pares + impares) % 10)) % 10
        letra_control = 'JABCDEFGHI'[digito]

        if letra in 'KLMNPQRSW':
            return control == letra_control
        if letra in 'ABEH':
            return control == str(digito)
        return control == str(digito) or control == letra_control

    def __str__(self) -> str:
        return self.valor

    def __hash__(self):
        return hash(self.valor)

    def __eq__(self, other):
        if not isinstance(other, CIF):
            return False
        return self.valor == other.valor
