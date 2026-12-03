from lxml import etree
from dataclasses import dataclass
from typing import List, Optional

@dataclass
class ContratoDTO:
    id: str
    cbc_company_id: str
    cbc_total_amount: float
    cbc_issue_date: str
    cbc_contract_object: str
    cpv_codes: List[str]
    tipo_contrato: str
    cbc_contracting_authority_id: str = ""

def es_elemento_contrato(elem) -> bool:
    tag = elem.tag
    nombre_local = tag.split('}')[-1] if '}' in tag else tag
    print(f"DEBUG: Tag = {nombre_local}, es_contrato = {nombre_local == 'ContractDocument'}")
    return nombre_local == 'ContractDocument'

def extraer_contrato(elem) -> Optional[ContratoDTO]:
    print(f"EXTRAYENDO CONTRATO")
    return None

context = etree.iterparse('./data/contratos_ejemplo.xml', events=('end',), encoding='utf-8', recover=True)
count = 0
for event, elem in context:
    count += 1
    if es_elemento_contrato(elem):
        print("*** ENCONTRADO CONTRATO ***")
        extraer_contrato(elem)

print(f"Total: {count} elementos")
