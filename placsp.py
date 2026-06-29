"""Descarga del feed ATOM de PLACSP y parseo de entradas CODICE."""
import requests
from lxml import etree
import config

# Namespaces de CODICE/PLACSP. Si en explorar_feed.py viste otros, ajústalos.
NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "cac-place-ext": "urn:dgpe:names:draft:codice-place-ext:schema:xsd:CommonAggregateComponents-2",
    "cbc-place-ext": "urn:dgpe:names:draft:codice-place-ext:schema:xsd:CommonBasicComponents-2",
    "cac": "urn:dgpe:names:draft:codice:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:dgpe:names:draft:codice:schema:xsd:CommonBasicComponents-2",
}


def _texto(nodo, ruta):
    """Devuelve el texto de un subelemento, o None si no existe.
    Las rutas usan los prefijos de NS, p.ej. 'cac:ProcurementProject/cbc:Name'."""
    encontrado = nodo.find(ruta, NS)
    return encontrado.text.strip() if encontrado is not None and encontrado.text else None


def descargar_paginas(max_paginas=config.MAX_PAGINAS):
    """Devuelve la lista de <entry> del fichero base y N-1 páginas anteriores."""
    url = config.FEED_URL
    entradas = []
    for _ in range(max_paginas):
        resp = requests.get(url, timeout=60)
        resp.raise_for_status()
        root = etree.fromstring(resp.content)
        entradas.extend(root.findall("atom:entry", NS))
        # buscar el enlace a la página anterior en el tiempo
        siguiente = None
        for link in root.findall("atom:link", NS):
            if link.get("rel") == "next":
                siguiente = link.get("href")
        if not siguiente:
            break
        url = siguiente
    return entradas


def parsear_entrada(entry):
    """Convierte un <entry> ATOM en un diccionario plano para la BBDD.
    Devuelve None si la entrada no es una licitación (p.ej. deleted-entry)."""
    folder = entry.find("cac-place-ext:ContractFolderStatus", NS)
    if folder is None:
        return None

    proyecto = folder.find("cac:ProcurementProject", NS)
    if proyecto is None:
        return None

    # CPVs: puede haber varios → los unimos con ';'
    cpvs = [
        c.text.strip()
        for c in proyecto.findall(
            "cac:RequiredCommodityClassification/cbc:ItemClassificationCode", NS)
        if c.text
    ]

    # Importe: probamos sin IVA y, si no está, el total estimado
    importe = (_texto(proyecto, "cac:BudgetAmount/cbc:TaxExclusiveAmount")
               or _texto(proyecto, "cac:BudgetAmount/cbc:TotalAmount"))

    return {
        "expediente": _texto(folder, "cbc:ContractFolderID"),
        "titulo": _texto(proyecto, "cbc:Name"),
        "organo": _texto(folder,
            "cac-place-ext:LocatedContractingParty/cac:Party/cac:PartyName/cbc:Name"),
        "estado": _texto(folder, "cbc-place-ext:ContractFolderStatusCode"),
        "tipo_contrato": _texto(proyecto, "cbc:TypeCode"),
        "procedimiento": _texto(folder, "cac:TenderingProcess/cbc:ProcedureCode"),
        "importe": float(importe) if importe else None,
        "cpvs": ";".join(cpvs),
        "nuts": _texto(proyecto, "cac:RealizedLocation/cbc:CountrySubentityCode"),
        "fecha_limite": _texto(folder,
            "cac:TenderingProcess/cac:TenderSubmissionDeadlinePeriod/cbc:EndDate"),
        "url": (entry.find("atom:link", NS).get("href")
        if entry.find("atom:link", NS) is not None
        else _texto(entry, "atom:id")),
        "url_pliego_admin": _texto(folder,"cac:LegalDocumentReference/cac:Attachment/cac:ExternalReference/cbc:URI"),
        "url_pliego_tecnico": _texto(folder, "cac:TechnicalDocumentReference/cac:Attachment/cac:ExternalReference/cbc:URI"),
        "actualizado": _texto(entry, "atom:updated"),
    }