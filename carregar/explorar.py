# Temporário: ver os dados do PDM 2021 do Porto.
import requests, re, sqlite3, tempfile, os
s = requests.Session(); s.headers["User-Agent"] = "Mozilla/5.0 licenciamento-mapa"
B = "https://dadosabertos.cm-porto.pt/api/3/action/"
QUER = ["servidoes-e-restricoes-de-utilidade-publica-em-vigor-pdm-2021", "carta-de-qualificacao-do-solo-pdm-2021", "carta-de-patrimonio-i-patrimonio-urbanistico-e-arquitetonico-e-patrimonio-natural-pdm-2021",
        "carta-de-patrimonio-ii-patrimonio-arqueologico-pdm-2021", "carta-de-riscos-naturais-pdm-2021-2a-alteracao-por-adaptacao-ao-pdm-do-porto", "carta-de-zonamento-acustico-pdm-2021",
        "carta-de-estrutura-ecologica-municipal-pdm-2021", "carta-de-perigosidade-de-incendio-florestal-pdm-2021", "zonamento-inclusivo-pdm-2021", "oru-de-lordelo-do-ouro-2025", "carta-de-areas-de-equipamentos-de-utilizacao-coletiva-pdm-2021"]
for n in QUER:
    p = s.get(B + "package_show", params={"id": n}, timeout=60).json()["result"]
    print("\n=== PKG", n, "| licença:", p.get("license_id"), p.get("license_title"), "| modificado", p.get("metadata_modified"))
    for x in p["resources"]:
        u = x.get("url", ""); print("   RES", x.get("format"), x.get("name"), u)
        if u.endswith(".gpkg"):
            try:
                r = s.get(u, timeout=300); f = tempfile.mktemp(suffix=".gpkg"); open(f, "wb").write(r.content)
                print("      tamanho", len(r.content))
                c = sqlite3.connect(f)
                for (t, srs) in c.execute("select table_name, srs_id from gpkg_contents where data_type='features'"):
                    cols = [k[1] for k in c.execute(f'pragma table_info("{t}")')]
                    n_ = c.execute(f'select count(*) from "{t}"').fetchone()[0]
                    print(f"      CAMADA {t} srs={srs} n={n_} campos={cols}")
                    nomes = [k for k in cols if k.lower() not in ("geom", "geometry", "shape", "fid", "objectid")][:6]
                    for row in c.execute(f'select {",".join(chr(34)+k+chr(34) for k in nomes)} from "{t}" limit 3'): print("        ", str(row)[:250])
                os.remove(f)
            except Exception as e: print("      ERRO", str(e)[:200])
for u in ["https://fedservergeo.cm-porto.pt/arcgis/rest/services/PDM2021?f=json", "https://fedservergeo.cm-porto.pt/arcgis/rest/services/PDM2021/CCGD_PUBLICACAO/MapServer?f=json",
          "https://fedservergeo.cm-porto.pt/arcgis/rest/services?f=json"]:
    try: r = s.get(u, timeout=60); print("\n##", r.status_code, u, r.text[:2500])
    except Exception as e: print("## ERRO", u, e)
