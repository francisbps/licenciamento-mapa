"""Temporário: procurar onde a CML e a DGT publicam o ordenamento do PDM e os planos de pormenor."""
import json, re, requests
s = requests.Session(); s.headers["User-Agent"] = "Mozilla/5.0 licenciamento-pt"
def j(url, **p):
    try:
        r = s.get(url, params=p, timeout=60); return r.json()
    except Exception as e:
        return {"_erro": str(e)[:200]}
INTER = re.compile(r"ordenam|qualifica|pormenor|\bpp\b|plano|pdm|uopg|urbaniza|loteam|patrim|carta munic|estrutura ecol|risco|inunda|cheia|sism|ruido|espa[cç]o", re.I)
print("== CML MuniSIG mapservices")
base = "https://websig.cm-lisboa.pt/MuniSIG/REST/sites/LxInterativa/map/mapservices/{}/rest/services/x/MapServer"
for n in range(1, 120):
    d = j(base.format(n), f="json")
    if "layers" not in d: continue
    nomes = [(c["id"], c["name"]) for c in d["layers"] if not c.get("subLayerIds")]
    print(f"-- {n}: {d.get('mapName') or d.get('documentInfo',{}).get('Title')} ({len(nomes)} camadas)")
    for i, nm in nomes:
        if INTER.search(nm): print(f"     {i}: {nm}")
print("== CML camada 224 (cheias)")
print(json.dumps(j(base.format(40) + "/224", f="json"), ensure_ascii=False)[:1500])
print("== ArcGIS Online")
for q in ["Lisboa planta ordenamento", "Lisboa planos de pormenor", "PDM Lisboa qualificação espaço", "geodados cml ordenamento", "Lisboa zonas inundáveis"]:
    d = j("https://www.arcgis.com/sharing/rest/search", q=q, f="json", num=15)
    print("--", q)
    for it in d.get("results", []):
        print(f"   {it.get('type')} | {it.get('title')} | {it.get('owner')} | {it.get('url')}")
print("== DGT OGC API colecções")
d = j("https://ogcapi.dgterritorio.gov.pt/collections", f="json")
for c in d.get("collections", []):
    print("  ", c.get("id"), "|", (c.get("title") or "")[:80])
print("== Porto / Braga (ArcGIS)")
for q in ["Porto PDM ordenamento", "Porto planta condicionantes", "Braga PDM condicionantes"]:
    d = j("https://www.arcgis.com/sharing/rest/search", q=q, f="json", num=10)
    print("--", q)
    for it in d.get("results", []):
        print(f"   {it.get('type')} | {it.get('title')} | {it.get('owner')} | {it.get('url')}")
