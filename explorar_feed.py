"""Descarga el feed base y vuelca la primera entrada para inspeccionarla."""
import requests
from lxml import etree

URL = ("https://contrataciondelestado.es/sindicacion/sindicacion_643/"
       "licitacionesPerfilesContratanteCompleto3.atom")

resp = requests.get(URL, timeout=60)
resp.raise_for_status()  # si el servidor devuelve error, paramos aquí

root = etree.fromstring(resp.content)

# En XML con namespaces, los nombres de etiqueta llevan prefijo.
# Declaramos los namespaces para poder buscar con ellos:
NS = {"atom": "http://www.w3.org/2005/Atom"}

entries = root.findall("atom:entry", NS)
print(f"Entradas en este fichero: {len(entries)}")

# Volcamos la primera entrada completa, con formato legible:
print(etree.tostring(entries[0], pretty_print=True).decode("utf-8"))

# Y el enlace de paginación hacia atrás:
for link in root.findall("atom:link", NS):
    print(link.get("rel"), "->", link.get("href"))