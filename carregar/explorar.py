# Temporário: explorar dados abertos do Porto.
import requests, re
s = requests.Session(); s.headers["User-Agent"] = "Mozilla/5.0 licenciamento-mapa"
B = "https://dadosabertos.cm-porto.pt/api/3/action/"
r = s.get(B + "package_search", params={"rows": 1000}, timeout=60).json()["result"]
print("TOTAL", r["count"])
for p in r["results"]:
    t = (p["name"] + " " + p["title"] + " " + " ".join(g["name"] for g in p.get("groups", []))).lower()
    print("PKG", p["name"], "|", p["title"][:70], "|", (p.get("organization") or {}).get("name"))
    if re.search(r"pdm|ordena|condicion|plano|lote|patrim|urban|solo|zona|servid|reabil|aru|classific|edif|ruido|ruído|risco|cheia|inunda|freguesia", t):
        for x in p.get("resources", []): print("    ", x.get("format"), x.get("url", "")[:200])
