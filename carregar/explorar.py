"""Temporário: detalhes das camadas de ordenamento e planos (Lisboa) e da CRUS."""
import json, requests
s = requests.Session(); s.headers["User-Agent"] = "Mozilla/5.0 licenciamento-pt"
def j(url, **p):
    try: return s.get(url, params=p, timeout=90).json()
    except Exception as e: return {"_erro": str(e)[:200]}
B = "https://websig.cm-lisboa.pt/MuniSIG/REST/sites/LxInterativa/map/mapservices/{}/rest/services/x/MapServer"
LX = {"geometry": "-9.24,38.68,-9.08,38.80", "geometryType": "esriGeometryEnvelope", "inSR": 4326, "spatialRel": "esriSpatialRelIntersects"}
def camada(url):
    m = j(url, f="json")
    n = j(url + "/query", where="1=1", returnCountOnly="true", f="json", **LX)
    a = j(url + "/query", where="1=1", outFields="*", returnGeometry="false", resultRecordCount=3, f="json", **LX)
    print(f"## {url.split('/rest/services/')[-1] if 'MuniSIG' not in url else url[-40:]} | {m.get('name')} | {m.get('geometryType')} | n={n.get('count', n)}")
    print("   campos:", [f["name"] for f in (m.get("fields") or [])][:30])
    for f in (a.get("features") or [])[:3]: print("   ex:", json.dumps(f.get("attributes"), ensure_ascii=False)[:400])
print("== serviço 40: todas as camadas")
d = j(B.format(40), f="json")
print([(c["id"], c["name"]) for c in d.get("layers", [])])
for sv, ids in [(40, [16, 18, 21, 26, 36, 37, 231]), (2, [11, 12, 13, 22, 23]), (41, [4, 5, 24, 132, 133, 3])]:
    for i in ids: camada(f"{B.format(sv)}/{i}")
print("== geodados Planeamento")
P = "https://services.arcgis.com/1dSrzEWVQn5kHHyK/arcgis/rest/services/Planeamento/FeatureServer"
d = j(P, f="json"); print([(c["id"], c["name"]) for c in d.get("layers", [])])
for c in d.get("layers", []): camada(f"{P}/{c['id']}")
print("== CRUS (OGC API)")
d = j("https://ogcapi.dgterritorio.gov.pt/collections/crus/items", f="json", limit=3, bbox="-9.24,38.68,-9.08,38.80")
print("numberMatched", d.get("numberMatched"))
for f in d.get("features", [])[:3]: print("  ", json.dumps(f.get("properties"), ensure_ascii=False)[:600])
for bb, n in [("-8.70,41.13,-8.55,41.19", "porto"), ("-8.50,41.50,-8.35,41.60", "braga")]:
    d = j("https://ogcapi.dgterritorio.gov.pt/collections/crus/items", f="json", limit=2, bbox=bb)
    print(n, "numberMatched", d.get("numberMatched"), [json.dumps(f.get("properties"), ensure_ascii=False)[:300] for f in d.get("features", [])[:2]])
