# Temporário: WFS das servidões do Porto e valores da qualificação do solo.
import requests, sqlite3, tempfile, collections
s = requests.Session(); s.headers["User-Agent"] = "Mozilla/5.0 licenciamento-mapa"
for u in ["https://fedservergeo.cm-porto.pt/arcgis/services/PDM2021/CCGD_PUBLICACAO/MapServer/WFSServer?service=WFS&request=GetCapabilities",
          "https://fedservergeo.cm-porto.pt/arcgis/services/PDM2021/CCGD_PUBLICACAO/MapServer/WMSServer?service=WMS&request=GetCapabilities",
          "https://geopdm.cm-porto.pt/services/pdm/wms?service=WMS&request=GetCapabilities",
          "https://geopdm.cm-porto.pt/services/pdm/wfs?service=WFS&request=GetCapabilities",
          "https://geopdm.cm-porto.pt/services/pdm/ows?service=WFS&request=GetCapabilities"]:
    try:
        r = s.get(u, timeout=60); print("\n##", r.status_code, u); t = r.text
        import re
        print("   nomes:", re.findall(r"<(?:wfs:)?Name>([^<]+)</", t)[:120])
        if r.status_code != 200: print(t[:300])
    except Exception as e: print("## ERRO", u, str(e)[:200])
def gpkg(u, so=None, campos=None):
    r = s.get(u, timeout=600); f = tempfile.mktemp(suffix=".gpkg"); open(f, "wb").write(r.content); c = sqlite3.connect(f)
    print("\n=== ", u.split("/")[-1], len(r.content))
    for (t,) in c.execute("select table_name from gpkg_contents"):
        cols = [k[1] for k in c.execute(f'pragma table_info("{t}")')]
        if so and t not in so: print("  camada", t, c.execute(f'select count(*) from "{t}"').fetchone()[0]); continue
        print("  CAMADA", t, cols)
        for k in cols:
            if k.lower() in ("geom", "shape") : continue
            v = collections.Counter(str(x[0]) for x in c.execute(f'select "{k}" from "{t}"'))
            if 1 < len(v) <= 60 or k in (campos or []): print("     ", k, v.most_common(40))
    print("  tabelas", [x[0] for x in c.execute("select name from sqlite_master where type='table'")][:40])
gpkg("https://dadosabertos.cm-porto.pt/dataset/6b1cdb11-9e19-11f1-84ed-6abdb6d5cf34/resource/49c3cfbf-8ca1-49ab-b9a0-645bf52ad11f/download/po_cqs.gpkg", {"PO_QSFUNCIONAL_PL", "PO_QSOPERATIVA_PL", "PO_UOPGESTAO_PL", "PO_AIPMPPORMENOR_PL"})
gpkg("https://dadosabertos.cm-porto.pt/dataset/6aefd705-9e19-11f1-84ed-6abdb6d5cf34/resource/b1d2326e-3ff8-4550-866d-250549dd1d03/download/pc2.gpkg")
gpkg("https://dadosabertos.cm-porto.pt/dataset/6ad12c0d-9e19-11f1-84ed-6abdb6d5cf34/resource/04be4759-e9b3-44ec-a09d-61e2b51240af/download/po_cpi.gpkg", {"PO_ZPICVCLASSIFICACAO_PL", "PO_AIUARQUITETONICO_PL", "PO_ZNAEDIFICANDI_PL"})
