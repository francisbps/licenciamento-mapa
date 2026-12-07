"""Descarrega as condicionantes de um concelho e guarda-as como ficheiros GeoJSON no próprio site.

Uso: python carregar/carregar.py [concelho ...]       (sem argumentos: todos os de fontes.json)

Para cada concelho junta três origens, todas recortadas pelo limite oficial do concelho (CAOP):
- cartas nacionais da DGT (serviços WFS SRUP);
- planta de condicionantes da câmara, quando tem serviço aberto (dados/municipios.json): ArcGIS ou GeoServer;
- ficheiros carregados à mão em dados/condicionantes/manual/<concelho>/ (respostas escritas de entidades).
Se uma fonte falhar, fica o ficheiro da semana anterior e o erro fica registado no índice.
"""
import io
import json
import math
import re
import unicodedata
import sys
import time
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import requests
import shapely
from pyproj import Transformer
from shapely import make_valid
from shapely.geometry import (LinearRing, box, MultiLineString, MultiPoint, MultiPolygon, Point, Polygon,
                              mapping, shape)
from shapely.ops import transform

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "dados" / "condicionantes"
WFS_DGT = "https://servicos.dgterritorio.pt/SDISNITWFSSRUP_{}_PT1/WFService.aspx"
CAOP = "https://ogcapi.dgterritorio.gov.pt/collections/municipios/items/{}?f=json"
PAGINA_DGT = 200  # páginas pequenas: a REN e o domínio hídrico esgotavam o tempo com 1000
LOTE_IDS = 200  # elementos por pedido à câmara (o servidor não pagina)
ESPERA = 150  # segundos por pedido: a DGT é lenta
TEMPO_FONTE = 900  # uma fonte que passe disto (15 min) é dada como falhada nesta semana
SIMPLIFICAR = 0.000005  # cerca de 0,5 m
CASAS = 6  # casas decimais das coordenadas (cerca de 10 cm)
LADRILHO = 0.05  # graus (cerca de 5 km): fontes grandes são partidas em ladrilhos
MAX_FICHEIRO = 8e6  # bytes; acima disto a fonte é partida, para o browser só descarregar a zona do ponto
CAMPOS_FORA = ("objectid", "shape", "globalid", "fid", "st_area", "st_length", "gml_id")
CAMPOS_NOME = ("nome", "designa", "denomina", "name", "titulo", "tipo")

sessao = requests.Session()
sessao.headers["User-Agent"] = "licenciamento-mapa (github.com/francisbps/licenciamento-mapa)"
de_pttm = Transformer.from_crs(3763, 4326, always_xy=True).transform
para_pttm = Transformer.from_crs(4326, 3763, always_xy=True).transform


PRAZO = [None]  # hora limite da fonte em curso (ver gravar)


def pedir(url, params=None, tentativas=2):
    falhas, esperas = 0, 0
    while True:
        if PRAZO[0] and time.time() > PRAZO[0]:
            raise TimeoutError(f"mais de {TEMPO_FONTE // 60} min sem terminar")
        try:
            r = sessao.get(url, params=params, timeout=ESPERA)
            if r.status_code == 429 and esperas < 10:
                # Demasiados pedidos (vários concelhos ao mesmo tempo): espera o que o servidor pedir e repete.
                esperas += 1
                print(f"   429 em {url.split('?')[0]}: espera {esperas}", flush=True)
                time.sleep(min(int(r.headers.get("Retry-After") or 0) or 30 * esperas, 300))
                continue
            r.raise_for_status()
            return r
        except requests.RequestException:
            falhas += 1
            if falhas >= tentativas:
                raise
            time.sleep(10 * falhas)


def nome_de(props):
    for campo in CAMPOS_NOME:
        for k, v in props.items():
            if v and campo in k.lower():
                return str(v)
    return None


def so_um_tipo(g):
    """Um recorte pode dar uma mistura (polígono + linha solta): fica a parte de maior dimensão."""
    if g.geom_type != "GeometryCollection":
        return g
    partes = [p for p in getattr(g, "geoms", []) if not p.is_empty]
    if not partes:
        return g
    dim = max(shapely.get_dimensions(p) for p in partes)
    partes = [p for p in partes if shapely.get_dimensions(p) == dim]
    return shapely.union_all(partes)


def elemento(geom, limite, props, **extra):
    """Recorta pelo concelho e devolve um elemento GeoJSON, ou None se ficar fora."""
    g = so_um_tipo(make_valid(geom).intersection(limite))
    if g.is_empty:
        return None
    g = shapely.transform(g.simplify(SIMPLIFICAR, preserve_topology=True), lambda c: c.round(CASAS))
    props = {k: v for k, v in props.items()
             if v not in (None, "", " ") and not k.lower().startswith(CAMPOS_FORA)}
    return {"type": "Feature", "geometry": mapping(g),
            "properties": {"nome": nome_de(props) or extra.get("camada"), "atributos": props}}


def json_ou_erro(r):
    """Devolve o JSON da resposta; se o serviço respondeu outra coisa, o erro mostra o início da resposta."""
    try:
        return r.json()
    except ValueError:
        texto = " ".join(r.text.split())[:200]
        raise RuntimeError(f"resposta não é JSON ({r.headers.get('content-type', '?')}): {texto}") from None


def de_pttm_certo(g, perto):
    """Passa de PT-TM06 para graus. Alguns serviços trocam a ordem dos eixos (norte, este):
    fica a leitura que cai perto do concelho."""
    a = transform(de_pttm, g)
    if a.intersects(perto):
        return a
    b = transform(de_pttm, transform(lambda x, y, z=None: (y, x), g))
    return b if b.intersects(perto) else a


def wfs_dgt(f, limite):
    url = f.get("url") or WFS_DGT.format(f["codigo"])
    caps = ET.fromstring(pedir(url, {"service": "WFS", "version": "2.0.0", "request": "GetCapabilities"}).content)
    nomes = [e.text for e in caps.iter() if e.tag.endswith("}Name") and e.text and ":" in e.text]
    x0, y0, x1, y1 = transform(para_pttm, limite).bounds
    perto = limite.envelope.buffer(0.05)
    vistos = set()
    com_dados = set()
    # A ordem dos eixos da caixa não é igual em todos os serviços: pede-se na ordem normal e, para as camadas
    # que não deram nada no concelho, na ordem trocada (o que cair fora do concelho é cortado depois).
    for n, caixa in enumerate((f"{x0},{y0},{x1},{y1}", f"{y0},{x0},{y1},{x1}")):
        # Nem todos os serviços aceitam o mesmo pedido: experimenta variantes e fica com a primeira que der JSON.
        variantes = [
            {"outputFormat": "application/vnd.geo+json", "bbox": f"{caixa},urn:ogc:def:crs:EPSG::3763"},
            {"outputFormat": "application/vnd.geo+json", "bbox": caixa},
            {"outputFormat": "application/json", "bbox": caixa},
        ]
        for camada in nomes:
            if n and camada in com_dados:
                continue
            inicio, erro, pagina = 0, None, PAGINA_DGT
            while True:
                try:
                    for v in list(variantes):
                        try:
                            lote = json_ou_erro(pedir(url, {
                                "service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": camada,
                                "count": pagina, "startIndex": inicio, **v})).get("features") or []
                            variantes.remove(v)
                            variantes.insert(0, v)
                            break
                        except RuntimeError as e:
                            erro = e
                    else:
                        raise erro
                except (RuntimeError, requests.RequestException):
                    # Alguns serviços caem (erro 500) ou esgotam o tempo com páginas grandes: tenta com páginas mais pequenas.
                    if pagina <= 25:
                        raise
                    pagina //= 2
                    continue
                for el in lote:
                    if not el.get("geometry"):
                        continue
                    chave = (camada, el.get("id") or json.dumps(el["geometry"])[:500])
                    if chave in vistos:
                        continue
                    vistos.add(chave)
                    e = elemento(de_pttm_certo(shape(el["geometry"]), perto), limite, el.get("properties") or {},
                                 camada=camada.split(":")[-1].replace("_", " "))
                    if e:
                        com_dados.add(camada)
                    yield e
                if not lote or len(lote) < pagina:
                    break
                inicio += len(lote)


def esri_para_shape(g):
    """Converte uma geometria Esri JSON (pontos, linhas ou polígonos) numa geometria shapely."""
    if "x" in g:
        return Point(g["x"], g["y"])
    if "points" in g:
        return MultiPoint(g["points"])
    if "paths" in g:
        return MultiLineString(g["paths"])
    # Nos polígonos Esri os anéis exteriores andam no sentido dos ponteiros do relógio e os buracos ao contrário.
    exteriores, buracos = [], []
    for anel in g.get("rings", []):
        if len(anel) < 4:
            continue
        (buracos if LinearRing(anel).is_ccw else exteriores).append(anel)
    polis = [Polygon(e, [b for b in buracos if Polygon(e).contains(Point(b[0]))]) for e in exteriores]
    return MultiPolygon(polis) if len(polis) > 1 else polis[0]


def ags_camara(servico, camada, limite):
    """O servidor da Câmara não pagina: pede primeiro os identificadores e depois os elementos em lotes."""
    url = f"{servico['url']}/{camada['id']}/query"
    x0, y0, x1, y1 = limite.bounds
    zona = {"geometry": f"{x0},{y0},{x1},{y1}", "geometryType": "esriGeometryEnvelope", "inSR": 4326,
            "spatialRel": "esriSpatialRelIntersects", "f": "json"}
    j = json_ou_erro(pedir(url, {**zona, "where": "1=1", "returnIdsOnly": "true"}))
    if "error" in j:
        raise RuntimeError(j["error"].get("message", "erro do serviço"))
    ids = sorted(j.get("objectIds") or [])
    for i in range(0, len(ids), LOTE_IDS):
        j = json_ou_erro(pedir(url, {"objectIds": ",".join(map(str, ids[i:i + LOTE_IDS])),
                                     "outFields": "*", "outSR": 4326, "f": "json"}))
        if "error" in j:
            raise RuntimeError(j["error"].get("message", "erro do serviço"))
        for el in j.get("features") or []:
            if el.get("geometry"):
                yield elemento(esri_para_shape(el["geometry"]), limite, el.get("attributes") or {},
                               camada=camada["nome"])


def camadas_mapserver(servico):
    """Lista as camadas com elementos de um MapServer (sem os grupos); respeita os ids indicados, se houver."""
    j = json_ou_erro(pedir(servico["url"], {"f": "json"}))
    if "error" in j:
        raise RuntimeError(j["error"].get("message", "erro do serviço"))
    so = {int(i) for i in str(servico.get("ids") or "").split(",") if i.strip()}
    return [{"id": c["id"], "nome": c["name"]} for c in j.get("layers") or []
            if not c.get("subLayerIds") and (not so or c["id"] in so)
            and not re.search(LIMITES, sem_acentos(c["name"]))]


def lonlat(g):
    """Algumas respostas em EPSG:4326 vêm em latitude, longitude: em Portugal a longitude é negativa."""
    x, y = g.representative_point().coords[0][:2]
    return transform(lambda a, b, z=None: (b, a), g) if x > 0 and y < 0 else g


OGCAPI = "https://ogcapi.dgterritorio.gov.pt/collections/{}/items"


OGC_MAX = 10000  # o servidor da DGT não pagina para lá deste deslocamento (responde 429)


def ogc_do_concelho(f, cfg, limite):
    """Cartas nacionais com o código do concelho (CRUS): pede só as do concelho, que são muito menos do que as
    da caixa (vizinhos incluídos) e não esgotam o limite de pedidos da OGC API. Se o filtro não der nada, pede pela caixa."""
    els = list(ogcapi_dgt({**f, "filtros": [{"dtcc": cfg["dico"]}]}, limite))
    yield from els or ogcapi_dgt(f, limite)


def ogcapi_dgt(f, limite):
    """Cartas SRUP da OGC API da DGT (GeoJSON em graus, por páginas, só a zona do concelho).
    É o mesmo servidor da CAOP e responde muito melhor do que os WFS antigos da DGT.
    Cartas muito pormenorizadas (perigosidade, faixas de gestão de combustível) passam dos
    10 000 elementos por pedido: aí a zona divide-se em quatro e pede-se cada parte."""
    vistos = set()
    filtros = f.get("filtros") or [{}]

    def zona(col, filtro, caixa, nivel):
        x0, y0, x1, y1 = caixa
        if not limite.intersects(box(x0, y0, x1, y1)):
            return
        url, params = OGCAPI.format(col), {"f": "json", "limit": f.get("pagina", 500), "bbox": f"{x0},{y0},{x1},{y1}", **filtro}
        lote, offset = [], 0
        while url:
            j = json_ou_erro(pedir(url, params))
            if "features" not in j:
                raise RuntimeError(f"{col}: {str(j)[:200]}")
            total = j.get("numberMatched")
            if nivel < 6 and ((isinstance(total, int) and total > OGC_MAX) or offset + len(j["features"]) >= OGC_MAX):
                mx, my = (x0 + x1) / 2, (y0 + y1) / 2
                for c in ((x0, y0, mx, my), (mx, y0, x1, my), (x0, my, mx, y1), (mx, my, x1, y1)):
                    yield from zona(col, filtro, c, nivel + 1)
                return
            lote += j["features"]
            offset += len(j["features"])
            url = next((l["href"] for l in j.get("links") or [] if l.get("rel") == "next"), None) if j["features"] else None
            params = None
            if url:
                time.sleep(1)  # a OGC API limita os pedidos por minuto: com 5 concelhos em paralelo, a última carta (CRUS) dava 429
        for el in lote:
            chave = (col, el.get("id")) if el.get("id") is not None else None
            if chave:
                if chave in vistos:
                    continue
                vistos.add(chave)
            props = el.get("properties") or {}
            # Cartas por classes (perigosidade de incêndio): só se guardam as classes que contam.
            if f.get("classe") and not re.search(f["classe"], json.dumps(props, ensure_ascii=False), re.I):
                continue
            if el.get("geometry"):
                yield elemento(lonlat(shape(el["geometry"])), limite, props, camada=f.get("descricao") or col)

    for col in f["ogc"]:
        for filtro in filtros:
            yield from zona(col, filtro, limite.bounds, 0)


def zip_shp(f, limite):
    """Shapefile nacional em .zip (APA): descarrega-se o ficheiro todo e fica só o que toca no concelho."""
    import shapefile  # pyshp
    z = zipfile.ZipFile(io.BytesIO(pedir(f["url"]).content))
    nomes = {n.lower(): n for n in z.namelist()}
    x0, y0, x1, y1 = transform(para_pttm, limite).bounds
    shps = [n for n in nomes if n.endswith(".shp")]
    if not shps:
        raise RuntimeError("o ficheiro não tem nenhum .shp")
    for shp in shps:
        base = shp[:-4]
        ler = lambda ext: io.BytesIO(z.read(nomes[base + ext])) if base + ext in nomes else None  # noqa: E731
        prj = z.read(nomes[base + ".prj"]).decode(errors="ignore") if base + ".prj" in nomes else ""
        graus = prj.lstrip().upper().startswith("GEOGCS")
        sf = shapefile.Reader(shp=ler(".shp"), shx=ler(".shx"), dbf=ler(".dbf"), encodingErrors="replace")
        print(f"   {f['fonte']}: {shp} ({len(sf)} elementos, caixa {[round(v) for v in sf.bbox]}, prj {prj[:60]!r})")
        for rec in sf.iterShapeRecords():
            if not rec.shape.points:
                continue
            bx0, by0, bx1, by1 = rec.shape.bbox
            if not graus and (bx1 < x0 or bx0 > x1 or by1 < y0 or by0 > y1):
                continue
            g = shape(rec.shape.__geo_interface__)
            yield elemento(g if graus else transform(de_pttm, g), limite, rec.record.as_dict(), camada=f["descricao"])


GPKG = {}  # ficheiros já descarregados nesta execução (várias fontes saem do mesmo GeoPackage)


def gpkg(f, limite):
    """GeoPackage de dados abertos (ex.: PDM 2021 do Porto): lê as camadas indicadas com o sqlite3 do Python.
    A geometria de cada linha é um cabeçalho GeoPackage seguido de WKB; passa-se para graus se vier noutro sistema."""
    import sqlite3
    import tempfile
    url = f["url"]
    if url not in GPKG:
        tmp = tempfile.NamedTemporaryFile(suffix=".gpkg", delete=False)
        with sessao.get(url, stream=True, timeout=ESPERA) as r:
            r.raise_for_status()
            for bloco in r.iter_content(1 << 20):
                tmp.write(bloco)
        tmp.close()
        GPKG[url] = tmp.name
    c = sqlite3.connect(GPKG[url])
    for camada in f["camadas"]:
        linha = c.execute("select column_name, srs_id from gpkg_geometry_columns where table_name = ?", (camada,)).fetchone()
        if not linha:
            raise RuntimeError(f"camada {camada!r} não existe no ficheiro")
        col, srs = linha
        passa = None if srs == 4326 else Transformer.from_crs(srs, 4326, always_xy=True).transform
        cur = c.execute(f'select * from "{camada}"')
        nomes = [d[0] for d in cur.description]
        for row in cur:
            props = dict(zip(nomes, row))
            blob = props.pop(col)
            if not blob or blob[:2] != b"GP" or blob[3] & 0x10:  # sem geometria ou geometria vazia
                continue
            envelope = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[(blob[3] >> 1) & 7]
            g = shapely.force_2d(shapely.from_wkb(bytes(blob[8 + envelope:])))
            yield elemento(transform(passa, g) if passa else g, limite,
                           {k: v for k, v in props.items() if not isinstance(v, bytes)}, camada=f.get("descricao"))


def wfs_geoserver(servico, camada, limite):
    """Camada de um GeoServer, pedida por WFS em páginas. Com "caixa", só a zona do concelho
    (na forma urn, a ordem latitude, longitude é a da norma)."""
    url, inicio = servico["url"], 0
    extra = {}
    if servico.get("caixa"):
        x0, y0, x1, y1 = limite.bounds
        extra = {"bbox": f"{y0},{x0},{y1},{x1},urn:ogc:def:crs:EPSG::4326"}
    while True:
        lote = json_ou_erro(pedir(url, {
            "service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": camada,
            "outputFormat": "application/json", "srsName": "EPSG:4326", "count": 1000, "startIndex": inicio, **extra}))
        if "features" not in lote:
            raise RuntimeError(str(lote)[:200])
        els = lote["features"]
        for el in els:
            if el.get("geometry"):
                yield elemento(lonlat(shape(el["geometry"])), limite, el.get("properties") or {},
                               camada=servico.get("nome") or camada)
        if len(els) < 1000:
            break
        inicio += len(els)


CONDICIONANTE = (r"(^|[^a-z])(ran|ren)([^a-z]|$)|reserva|patrim|prote|servid|perigos|captac|cursos de agua|leitos|"
                 r"(^|[^a-z])rnt([^a-z]|$)|eletric|rodovi|ferrovi|linha da beira|geositi|concess|jazig|habitat|natura|"
                 r"(^|[^a-z])(zec|zpe)([^a-z]|$)|incend|aeropor|militar|gasod|marco|vertice|albufeir|cheia|inunda|"
                 r"arvore|regime florestal|baldio|rega")
BASE = r"toponimia|curnivel|edificado|cartogener|caop|freguesia|percurso|uopg|qualificacao|espanha|policia|hidrgener|fotovolt|ocupsolo"


LIMITES = r"^limite (de |da |do |dos |das )?(freguesia|concelho|municipio|administrativo)"


def sem_acentos(t):
    return unicodedata.normalize("NFD", t).encode("ascii", "ignore").decode().lower().replace("_", " ")


def camadas_geoserver(servico):
    caps = ET.fromstring(pedir(servico["url"], {"service": "WFS", "version": "2.0.0",
                                                "request": "GetCapabilities"}).content)
    local = lambda e: e.tag.split("}")[-1]  # nome da etiqueta sem o espaço de nomes
    nomes = [e.text for t in caps.iter() if local(t) == "FeatureType"
             for e in t if local(e) == "Name" and e.text]
    pedidas = [n.strip() for n in str(servico.get("layers") or "").split(",") if n.strip()]
    if not pedidas:
        return nomes
    escolhidas = [n for n in nomes if n.split(":")[-1] in pedidas or n in pedidas]
    if not escolhidas:
        # Um nome do WMS pode ser um grupo de camadas: o GeoServer diz quais são as camadas WFS por baixo.
        try:
            j = json_ou_erro(pedir(servico["url"], {"service": "WMS", "version": "1.1.1", "request": "DescribeLayer",
                                                    "layers": ",".join(pedidas), "outputFormat": "application/json"}))
            tipos = {d.get("typeName") for d in j.get("layerDescriptions") or []}
            escolhidas = [n for n in nomes if n in tipos or n.split(":")[-1] in {str(t).split(":")[-1] for t in tipos}]
        except Exception:
            pass
    if not escolhidas:
        # Ou então a lista do grupo no GetCapabilities do WMS.
        try:
            wms = ET.fromstring(pedir(servico["url"], {"service": "WMS", "version": "1.3.0",
                                                       "request": "GetCapabilities"}).content)
            for camada in wms.iter():
                if local(camada) != "Layer":
                    continue
                nome = next((e.text for e in camada if local(e) == "Name"), None)
                if nome and nome.split(":")[-1] in pedidas:
                    filhos = {e.text.split(":")[-1] for c in camada.iter() if local(c) == "Layer" and c is not camada
                              for e in c if local(e) == "Name" and e.text}
                    escolhidas = [n for n in nomes if n.split(":")[-1] in filhos]
                    break
        except Exception:
            pass
    if not escolhidas:
        # Último recurso: as camadas cujo nome diz que são condicionantes (sem a cartografia de base).
        escolhidas = [n for n in nomes if re.search(CONDICIONANTE, sem_acentos(n.split(":")[-1]))
                      and not re.search(BASE, sem_acentos(n.split(":")[-1]))]
    if not escolhidas:
        raise RuntimeError(f"camada {', '.join(pedidas)} não existe no WFS (há: {', '.join(n.split(':')[-1] for n in nomes)})"[:1000])
    return escolhidas


def colecao(els):
    return json.dumps({"type": "FeatureCollection", "features": els}, ensure_ascii=False, separators=(",", ":"))


def escrever(pasta, fonte, els):
    """Grava a fonte num ficheiro; se for grande, parte-a em ladrilhos numa pasta com o nome da fonte."""
    texto = colecao(els)
    pasta_l = pasta / fonte
    for velho in pasta_l.glob("*.geojson") if pasta_l.exists() else []:
        velho.unlink()
    if len(texto.encode()) <= MAX_FICHEIRO:
        (pasta / f"{fonte}.geojson").write_text(texto)
        return {"ladrilhos": None}
    (pasta / f"{fonte}.geojson").unlink(missing_ok=True)
    pasta_l.mkdir(exist_ok=True)
    grupos = {}
    for e in els:
        g = shape(e["geometry"])
        x0, y0, x1, y1 = g.bounds
        for ix in range(math.floor(x0 / LADRILHO), math.floor(x1 / LADRILHO) + 1):
            for iy in range(math.floor(y0 / LADRILHO), math.floor(y1 / LADRILHO) + 1):
                if g.geom_type.endswith("Polygon") and (x1 - x0 > LADRILHO or y1 - y0 > LADRILHO):
                    # Elementos grandes: só o pedaço dentro do ladrilho (com 20 m de folga).
                    caixa = box(ix * LADRILHO, iy * LADRILHO, (ix + 1) * LADRILHO, (iy + 1) * LADRILHO).buffer(0.0002)
                    parte = g.intersection(caixa)
                    if parte.is_empty:
                        continue
                    e2 = {**e, "geometry": mapping(shapely.transform(parte, lambda c: c.round(CASAS)))}
                else:
                    e2 = e
                grupos.setdefault(f"{ix}_{iy}", []).append(e2)
    for nome, lista in grupos.items():
        (pasta_l / f"{nome}.geojson").write_text(colecao(lista))
    return {"ladrilhos": {"tamanho": LADRILHO, "lista": sorted(grupos)}}


def iter_erro(e):
    raise e
    yield


def gravar(pasta, fonte, gerador, meta, indice):
    """Grava só se correr bem; em caso de falha mantém o ficheiro anterior."""
    t = time.time()
    PRAZO[0] = t + TEMPO_FONTE
    try:
        els = []
        for e in gerador:
            if time.time() - t > TEMPO_FONTE:
                raise TimeoutError(f"mais de {TEMPO_FONTE // 60} min sem terminar")
            if e:
                els.append(e)
        if fonte.startswith("CM_") and not meta.get("por_elemento"):
            # Camada com vários tipos de condicionante (ex.: Póvoa de Varzim, "PDM - Condicionantes - Polígonos"):
            # o mapa mostra o nome de cada elemento em vez do nome da camada.
            nomes = {e["properties"].get("nome") for e in els} - {None, meta.get("descricao")}
            meta = {**meta, "por_elemento": 2 <= len(nomes) <= 50 and len(els) >= 3 * len(nomes)}
        extra = escrever(pasta, fonte, els)
        indice[fonte] = {**meta, "ficheiro": f"{fonte}.geojson", "ok": True, "elementos": len(els),
                         "atualizado": agora(), "erro": None, **extra}
        print(f"OK    {fonte:28} {len(els):6} elementos  {time.time() - t:5.0f} s")
    except Exception as e:  # uma fonte em baixo não pára as outras
        anterior = indice.get(fonte, {})
        guardado = anterior.get("ok") and anterior.get("atualizado")
        # Se havia dados bons de uma semana anterior, continuam a valer (o mapa usa-os); fica registada a falha.
        indice[fonte] = {**anterior, **meta, "ok": bool(guardado), "tentativa": agora(), "erro": str(e)[:300]}
        print(f"FALHA {fonte:28} {e}")
    PRAZO[0] = None
    gravar_indice(pasta, indice)


def gravar_indice(pasta, indice):
    # Gravado depois de cada fonte, para não se perder o trabalho se a execução for interrompida.
    (pasta / "indice.json").write_text(json.dumps(
        {"concelho": pasta.name, "gerado": agora(), "fontes": indice}, ensure_ascii=False, indent=1))


def agora():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def limite_caop(cfg):
    """Limite do concelho na CAOP. O identificador do elemento nem sempre é o código DICO
    (o elemento 1312 é Arouca, não o Porto): confirma-se sempre pelo código ou pelo nome."""
    nome = sem_acentos(cfg["nome"]).upper()

    def e_este(el):
        p = (el or {}).get("properties") or {}
        for k, v in p.items():
            k = k.lower()
            if ("dico" in k or k == "dtmn") and str(v).zfill(4) == cfg["dico"]:
                return True
            if k in ("municipio", "concelho") and sem_acentos(str(v)).upper() == nome:
                return True
        return False

    try:
        el = pedir(CAOP.format(cfg["dico"]), tentativas=1).json()
        if e_este(el):
            return el
    except requests.HTTPError:
        pass
    base = CAOP.split("/items/")[0] + "/items"
    for filtro in ({"dico": cfg["dico"]}, {"dtmn": cfg["dico"]}, {"municipio": cfg["nome"]},
                   {"municipio": nome}, {"concelho": cfg["nome"]}, {"concelho": nome}):
        try:
            els = pedir(base, {"f": "json", "limit": 20, **filtro}, tentativas=1).json().get("features") or []
        except requests.RequestException:
            continue
        for el in els:
            if e_este(el):
                return el
    # Último recurso: percorrer a lista toda (308 municípios).
    url, params = base, {"f": "json", "limit": 500}
    while url:
        j = pedir(url, params, tentativas=2).json()
        for el in j.get("features") or []:
            if e_este(el):
                return el
        url = next((l["href"] for l in j.get("links") or [] if l.get("rel") == "next"), None)
        params = None
    raise RuntimeError(f"limite de {cfg['nome']} ({cfg['dico']}) não encontrado na CAOP")


def freguesias_caop(cfg, limite):
    """Freguesias do concelho na CAOP (para o mapa dizer a freguesia oficial do ponto)."""
    url = CAOP.split("/municipios/")[0] + "/freguesias/items"
    x0, y0, x1, y1 = limite.bounds
    params = {"f": "json", "limit": 500, "bbox": f"{x0},{y0},{x1},{y1}"}
    nome_mun = sem_acentos(cfg["nome"]).upper()
    els = []
    while url:
        j = pedir(url, params, tentativas=2).json()
        for el in j.get("features") or []:
            p = el.get("properties") or {}
            codigo = str(next((v for k, v in p.items() if "dicofre" in k.lower()), ""))
            mun = sem_acentos(str(next((v for k, v in p.items() if k.lower() in ("municipio", "concelho")), ""))).upper()
            if not (codigo.startswith(cfg["dico"]) or mun == nome_mun):
                continue
            nome = next((v for k, v in p.items() if k.lower() in ("freguesia", "nome", "designacao")), None)
            if not nome or not el.get("geometry"):
                continue
            g = shape(el["geometry"]).simplify(0.00005)
            els.append({"type": "Feature", "geometry": mapping(g), "properties": {"nome": str(nome), "dicofre": codigo}})
        url = next((l["href"] for l in j.get("links") or [] if l.get("rel") == "next"), None)
        params = None
    if not els:
        raise RuntimeError("nenhuma freguesia encontrada")
    return {"type": "FeatureCollection", "features": els}


def carregar(chave, cfg, municipios, cfgs):
    pasta = DADOS / chave
    pasta.mkdir(parents=True, exist_ok=True)
    ficheiro_indice = pasta / "indice.json"
    indice = json.loads(ficheiro_indice.read_text())["fontes"] if ficheiro_indice.exists() else {}

    caop = limite_caop(cfg)
    limite = shape(caop["geometry"])
    print(f"== {cfg['nome']} (CAOP {cfg['dico']}: {(caop.get('properties') or {}).get('municipio', '?')})")
    folga = limite.buffer(0.002)  # cerca de 200 m, para servidões que entram a partir do concelho vizinho
    try:
        fr = freguesias_caop(cfg, limite)
        (pasta / "freguesias.geojson").write_text(json.dumps(fr, ensure_ascii=False, separators=(",", ":")))
        print(f"   {len(fr['features'])} freguesias")
    except Exception as e:  # sem freguesias o mapa usa o nome dado pela pesquisa de moradas
        print(f"   freguesias: {e}")
    (pasta / "limite.geojson").write_text(json.dumps({"type": "Feature", "geometry": mapping(
        limite.simplify(0.0001)), "properties": {"nome": cfg["nome"], "dico": cfg["dico"]}}))

    if cfg.get("camara"):
        origem = f"Câmara Municipal de {cfg['nome']} (planta de condicionantes)"
        m = municipios.get(chave) or municipios.get(chave.replace("-", " ")) or {}
        servicos = m.get("servicos", [])
        vistas = {f["fonte"] for f in cfg.get("extra", [])}  # fontes CM_ próprias do concelho (ex.: dados abertos)
        for n, s in enumerate(servicos, 1):
            pre = "CM_" if len(servicos) == 1 else f"CM_{n}_"
            try:
                if s.get("tipo") == "ags-query":
                    camadas = s["camadas"]
                elif s.get("tipo") == "ags-identify":
                    camadas = camadas_mapserver(s)
                elif s.get("tipo") == "wms":
                    camadas = camadas_geoserver(s)
                else:
                    continue
            except Exception as e:
                indice[f"{pre}servico"] = {"origem": origem, "descricao": s["url"], "ok": False,
                                           "tentativa": agora(), "erro": str(e)[:1000]}
                print(f"FALHA {pre}servico {e}")
                continue
            indice.pop(f"{pre}servico", None)
            for c in camadas:
                if s.get("tipo") == "wms":
                    # Uma só camada com todas as condicionantes: o nome de cada uma vem do próprio elemento.
                    curto = c.split(":")[-1]
                    rotulo = (s.get("nome") or curto) if len(camadas) == 1 else \
                        re.sub(r"^(PDM)?\d{4}_", "", curto).replace("_", " ")
                    fonte = pre + re.sub(r"[^a-z0-9]+", "_", sem_acentos(curto)).strip("_")
                    gravar(pasta, fonte, wfs_geoserver({**s, "nome": rotulo}, c, folga),
                           {"origem": origem, "descricao": rotulo, "app": None, "entidade": "Câmara municipal",
                            "por_elemento": len(camadas) == 1}, indice)
                else:
                    fonte = f"{pre}{c['id']}"
                    gravar(pasta, fonte, ags_camara(s, c, folga),
                           {"origem": origem, "descricao": c["nome"], "app": c.get("k") or None,
                            "entidade": "Câmara municipal"}, indice)
                vistas.add(fonte)
        if not any(k.endswith("servico") for k in indice):
            # Camadas que a câmara já não publica (ou que passaram a ficar de fora) saem do site.
            for k in [k for k in indice if k.startswith("CM_") and k not in vistas]:
                indice.pop(k)
                (pasta / f"{k}.geojson").unlink(missing_ok=True)
                for velho in (pasta / k).glob("*.geojson") if (pasta / k).exists() else []:
                    velho.unlink()

    nacionais = cfg.get("nacionais")
    if nacionais is None:  # cartas nacionais comuns, com a REN da região do concelho
        ren = cfg.get("ren")
        nacionais = ([{"fonte": "DGT_REN", "codigo": "REN", "app": "ren", "entidade": cfgs["_ren"][ren],
                       "descricao": "Reserva Ecológica Nacional", "ogc": ["srup_ren_areal", "srup_ren_linear"]}]
                     if ren else []) + cfgs["_nacionais"] + cfg.get("extra", [])
    esperas_dgt = 0
    for f in nacionais:
        meta = {"origem": f.get("origem") or "DGT (SNIT, SRUP)", "descricao": f.get("descricao") or f.get("codigo"),
                "app": f["app"], "entidade": f["entidade"]}
        for k in ("dist", "classe", "ordenamento"):
            if f.get(k):
                meta[k] = f[k]
        if f.get("tipo") == "ags":
            gerador = (e for c in f["camadas"] for e in ags_camara(f, {"id": c, "nome": meta["descricao"]}, folga))
        elif f.get("tipo") == "wfs":
            gerador = wfs_geoserver({**f, "nome": meta["descricao"]}, f["camada"], folga)
        elif f.get("tipo") == "zipshp":
            gerador = zip_shp(f, folga)
        elif f.get("tipo") == "gpkg":
            gerador = gpkg(f, folga)
        elif f.get("ogc") and f.get("por_dtcc"):
            gerador = ogc_do_concelho(f, cfg, folga)
        elif f.get("ogc"):
            gerador = ogcapi_dgt(f, folga)
        elif esperas_dgt >= 3:
            # A DGT não respondeu a 3 cartas seguidas: as restantes ficam para a próxima semana (mantêm os dados).
            gerador = iter_erro(RuntimeError("DGT sem resposta nesta execução"))
        else:
            gerador = wfs_dgt(f, folga)
        gravar(pasta, f["fonte"], gerador, meta, indice)
        if f.get("tipo") is None and not f.get("ogc") and esperas_dgt < 3:
            r = indice.get(f["fonte"], {})
            falhou_agora = r.get("erro") and r.get("tentativa", "") >= (r.get("atualizado") or "")
            # Conta também os erros do servidor (500, 502, 503): com a DGT em baixo, cada carta gastava 15 min.
            esperou = any(t in str(r.get("erro")) for t in ("timed out", "min sem terminar", "Max retries", "Server Error"))
            esperas_dgt = esperas_dgt + 1 if falhou_agora and esperou else 0

    manual = DADOS / "manual" / chave
    for fich in sorted(manual.glob("*.geojson")) if manual.exists() else []:
        j = json.loads(fich.read_text())
        meta = j.get("metadados", {})
        gravar(pasta, f"MANUAL_{fich.stem}",
               (elemento(shape(e["geometry"]), folga, e.get("properties") or {}, camada=meta.get("descricao", fich.stem))
                for e in j.get("features", []) if e.get("geometry")),
               {"origem": "Carregado à mão", **meta}, indice)

    gravar_indice(pasta, indice)
    tam = sum(p.stat().st_size for p in pasta.glob("*.geojson"))
    print(f"{cfg['nome']}: {sum(1 for v in indice.values() if v.get('ok'))}/{len(indice)} fontes, {tam / 1e6:.1f} MB")
    return all(not v.get("ok") for v in indice.values())


def main():
    cfgs = json.loads((RAIZ / "carregar" / "fontes.json").read_text())
    municipios = json.loads((RAIZ / "dados" / "municipios.json").read_text())
    escolhidos = sys.argv[1:] or [c for c in cfgs if not c.startswith("_")]
    tudo_falhou = [carregar(c, cfgs[c], municipios, cfgs) for c in escolhidos]
    sys.exit(1 if all(tudo_falhou) else 0)


if __name__ == "__main__":
    main()
