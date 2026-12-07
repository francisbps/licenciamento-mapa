# Temporário: explorar serviços do Porto.
import requests, re
s = requests.Session(); s.headers["User-Agent"] = "Mozilla/5.0 licenciamento-mapa"
def get(u, **kw):
    try:
        r = s.get(u, timeout=40, **kw); print("##", r.status_code, r.url[:200]); return r
    except Exception as e:
        print("## ERRO", u, str(e)[:150]); return None
r = get("https://opendata.porto.digital/api/3/action/package_search", params={"q": "pdm OR ordenamento OR condicionantes OR plano OR loteamento OR patrimonio", "rows": 100})
if r is not None and r.ok:
    for p in r.json()["result"]["results"]:
        print("PKG", p["name"], "|", p["title"][:80])
        for x in p.get("resources", []): print("    ", x.get("format"), x.get("url", "")[:180])
for u in ["https://mapas.cm-porto.pt/", "https://sigweb.cm-porto.pt/", "https://sigweb.cm-porto.pt/munisigweb/"]:
    r = get(u)
    if r is not None:
        t = r.text
        print("   título:", re.findall(r"<title>(.*?)</title>", t, re.S)[:1])
        for m in sorted(set(re.findall(r"""https?://[^"' <>]+(?:MapServer|FeatureServer|wms|WMS|wfs|geoserver|rest/services|mapservices)[^"' <>]*""", t)))[:40]: print("   URL", m)
        for m in sorted(set(re.findall(r"""(?:src|href)=["']([^"']+\.js)""", t)))[:15]: print("   JS", m)
for base in ["https://sigweb.cm-porto.pt/MuniSIG/REST/sites", "https://sigweb.cm-porto.pt/munisigweb/REST/sites", "https://mapas.cm-porto.pt/MuniSIG/REST/sites",
             "https://sigweb.cm-porto.pt/arcgis/rest/services", "https://mapas.cm-porto.pt/arcgis/rest/services", "https://mapas.cm-porto.pt/server/rest/services",
             "https://mapas.cm-porto.pt/geoserver/ows?service=WMS&request=GetCapabilities"]:
    r = get(base, params={"f": "json"} if "geoserver" not in base else None)
    if r is not None: print("   ", r.text[:600].replace("\n", " "))
