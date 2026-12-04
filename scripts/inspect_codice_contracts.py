from lxml import etree

context = etree.iterparse('./data/contratos_ejemplo.xml', events=('end',), encoding='utf-8')
count = 0
for event, elem in context:
    tag = elem.tag
    nombre_local = tag.split('}')[-1] if '}' in tag else tag
    if nombre_local == 'ContractDocument':
        count += 1
        print(f"Encontrado ContractDocument #{count}")
        # Buscar campos
        for child in elem:
            child_local = child.tag.split('}')[-1] if '}' in child.tag else child.tag
            print(f"  - {child_local}: {child.text[:30] if child.text else 'None'}")

print(f"\nTotal ContractDocuments encontrados: {count}")
context.close()
