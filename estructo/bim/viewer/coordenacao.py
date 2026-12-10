"""G14V.13: os IFC da coordenação (arquitetura, instalações e outras disciplinas federadas no edifício) dentro do viewer.

Pedido do Eng. Rodrigo (09/12/2026): «Gerar viewer» exporta também os IFC da coordenação, escolhidos numa lista, e o
viewer deixa mexer em cada um à parte (mostrar, ocultar, transparência, cor, arestas). Sem Qt.

Cada IFC vira UMA camada do viewer, lida pelo mesmo `leitura_ifc.ler_ifc` da vista 3D (coordenadas de mundo em m,
levadas ao sistema do projeto pela origem compartilhada, federação de 28/11/2026). Para caber no limite de 45 MB por
arquivo do site (estructocalc-site, Storage do Supabase), a malha vai compacta:

- vértices soldados e quantizados em 16 bits dentro da caixa da camada (passo = lado da caixa / 65 535; numa
  arquitetura de 60 m, menos de 1 mm, abaixo do que o olho separa na tela e da tolerância de modelagem dos IFC), na
  ordem em que aparecem nos triângulos, gravados por eixo (x de todos, depois y, depois z) como diferença do anterior
  (módulo 2¹⁶);
- índices dos triângulos e das arestas como diferença do anterior em 32 bits, com os bytes separados por posição
  (todos os 1ºs bytes, depois os 2ºs…), e tudo comprimido em gzip (o navegador abre com `DecompressionStream`).
  Medido no IFC do edifício-exemplo com armaduras (1,43 milhão de triângulos): 11,5 MB com os números crus, ~1 MB assim;
- a cor do próprio IFC por trechos de triângulos (uma entrada por troca de cor, não por triângulo);
- as arestas vivas (borda livre ou dobra ≥ 30°, a mesma regra de `estructo_ui/vista3d/modelos_ifc.ANGULO_ARESTA`)
  calculadas aqui, para o navegador não refazer a topologia de centenas de milhares de triângulos.

G14V.13c (10/12/2026): um toque num elemento da coordenação mostra o nome e a classe IFC dele. Cada camada leva a
lista dos elementos na ordem dos triângulos (`elementos_da_camada`), com a geometria de cada um (medida na malha) e as
medidas que o próprio IFC escreve (diâmetro, comprimento…), em JSON comprimido: o navegador acha o elemento
pela posição do triângulo tocado. A estrutura opaca ganha do IFC transparente no toque (o IFC em vidro só é escolhido
onde não há estrutura atrás).
"""
from __future__ import annotations

import base64
import gzip
import json
import math
import os
from dataclasses import dataclass

import numpy as np

ANGULO_ARESTA = 30.0           # graus: o mesmo da vista 3D (estructo_ui/vista3d/modelos_ifc.py)
LIMITE_SITE = 45 * 1024 * 1024  # bytes por arquivo no site (estructocalc-site app/main.py, LIMITE_VIEWER)
PASSOS = 65535                  # quantização em 16 bits
COR_SEM_ESTILO = (0.8, 0.8, 0.8)


@dataclass
class IFCDaCoordenacao:
    """Um IFC do edifício, como a lista do «Gerar viewer» o mostra."""
    id: str
    nome: str
    disciplina: str
    caminho: str              # já resolvido (absoluto)
    existe: bool
    tamanho: int              # bytes do .ifc (0 se não existe)


def caminho_do_modelo(modelo, pasta_projeto: str = "") -> str:
    """O caminho do IFC como a vista 3D o resolve: absoluto, ou relativo à pasta do projeto."""
    c = modelo.caminho or ""
    return c if os.path.isabs(c) or not pasta_projeto else os.path.join(pasta_projeto, c)


def ifcs_do_edificio(edificio, pasta_projeto: str = "") -> list[IFCDaCoordenacao]:
    """Os IFC federados no edifício (BIM › Importar IFC), na ordem do painel «Modelos» da vista 3D."""
    itens = []
    for m in getattr(edificio, "modelos_ifc", []) or []:
        c = caminho_do_modelo(m, pasta_projeto)
        existe = os.path.isfile(c)
        itens.append(IFCDaCoordenacao(m.id, m.nome or os.path.splitext(os.path.basename(m.caminho))[0],
                                      m.disciplina, c, existe, os.path.getsize(c) if existe else 0))
    return itens


def _gz(arr: np.ndarray) -> str:
    return base64.b64encode(gzip.compress(np.ascontiguousarray(arr).astype(arr.dtype.newbyteorder("<")).tobytes(),
                                          compresslevel=9, mtime=0)).decode("ascii")


def _hex(cor) -> str:
    return "#" + "".join(f"{max(0, min(255, round(float(c) * 255))):02X}" for c in cor[:3])


def soldar_e_quantizar(vertices: np.ndarray, triangulos: np.ndarray):
    """Vértices quantizados em 16 bits na caixa (lo, passo) e soldados (o mesmo ponto quantizado vira um vértice só),
    numerados na ordem em que aparecem (os índices dos triângulos ficam quase crescentes, e a diferença comprime bem);
    os triângulos que degeneram (dois cantos no mesmo ponto) saem. Devolve (q uint16 (n, 3), tri uint32 (m, 3),
    manter bool (m_original,), lo, passo)."""
    v = np.asarray(vertices, dtype=float).reshape(-1, 3)
    t = np.asarray(triangulos, dtype=np.int64).reshape(-1, 3)
    lo = v.min(axis=0)
    lado = np.maximum(v.max(axis=0) - lo, 1e-9)
    passo = lado / PASSOS
    q = np.rint((v - lo) / passo).clip(0, PASSOS).astype(np.uint16)
    # só os vértices usados, na ordem da 1ª aparição nos triângulos
    usados, primeira = np.unique(t.reshape(-1), return_index=True)
    usados = usados[np.argsort(primeira)]
    unicos, primeiro, inverso = np.unique(q[usados], axis=0, return_index=True, return_inverse=True)
    ordem = np.argsort(primeiro)
    posto = np.empty_like(ordem)
    posto[ordem] = np.arange(len(ordem))
    novo = np.full(len(v), -1, dtype=np.int64)
    novo[usados] = posto[inverso.reshape(-1)]
    tri = novo[t]
    manter = (tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 2] != tri[:, 0])
    return unicos[ordem], tri[manter].astype(np.uint32), manter, lo, passo


def codificar_vertices(q: np.ndarray) -> np.ndarray:
    """(n, 3) uint16 → x de todos, y de todos, z de todos, cada um como diferença do anterior módulo 2¹⁶."""
    col = np.ascontiguousarray(np.asarray(q, dtype=np.uint16).T)
    return np.diff(col.astype(np.int64), axis=1, prepend=0).astype(np.int64) % 65536


def decodificar_vertices(d: np.ndarray, n: int) -> np.ndarray:
    """Inverso de `codificar_vertices` (o que o viewer faz em JavaScript)."""
    col = np.cumsum(np.asarray(d, dtype=np.int64).reshape(3, n), axis=1) % 65536
    return col.T.astype(np.uint16)


def codificar_indices(ix: np.ndarray) -> np.ndarray:
    """Inteiros ≥ 0 → diferença do anterior em int32, bytes separados por posição (uint8, 4 × n)."""
    d = np.diff(np.asarray(ix, dtype=np.int64).reshape(-1), prepend=0).astype("<i4")
    return np.ascontiguousarray(d.view(np.uint8).reshape(-1, 4).T).reshape(-1)


def decodificar_indices(b: np.ndarray) -> np.ndarray:
    """Inverso de `codificar_indices` (o que o viewer faz em JavaScript)."""
    b = np.asarray(b, dtype=np.uint8).reshape(4, -1)
    d = np.ascontiguousarray(b.T).reshape(-1).view("<i4")
    return np.cumsum(d.astype(np.int64))


def arestas_vivas(pontos: np.ndarray, tri: np.ndarray, angulo_graus: float = ANGULO_ARESTA) -> np.ndarray:
    """Pares de vértices (k, 2) das arestas vivas: borda livre, aresta de mais de duas faces ou dobra entre as duas faces
    com ângulo ≥ `angulo_graus` (a regra do vtkFeatureEdges da vista 3D). Vetorizado: o IFC de arquitetura passa de
    centenas de milhares de triângulos."""
    if not len(tri):
        return np.zeros((0, 2), dtype=np.uint32)
    p = np.asarray(pontos, dtype=float)
    a, b, c = p[tri[:, 0]], p[tri[:, 1]], p[tri[:, 2]]
    n = np.cross(b - a, c - a)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-30)
    lados = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]).astype(np.int64)
    face = np.tile(np.arange(len(tri)), 3)
    lados.sort(axis=1)
    chave = lados[:, 0] * (int(lados.max()) + 1) + lados[:, 1]
    ordem = np.argsort(chave, kind="stable")
    chave, face, lados = chave[ordem], face[ordem], lados[ordem]
    inicio = np.flatnonzero(np.r_[True, chave[1:] != chave[:-1]])
    conta = np.diff(np.r_[inicio, len(chave)])
    viva = conta != 2
    duas = np.flatnonzero(conta == 2)
    cosseno = np.einsum("ij,ij->i", n[face[inicio[duas]]], n[face[inicio[duas] + 1]])
    viva[duas] = cosseno < math.cos(math.radians(angulo_graus))
    return lados[inicio[viva]].astype(np.uint32)


def _trechos_de_cor(malhas, manter: np.ndarray) -> list[list]:
    """[(nº de triângulos, "#RRGGBB"), …] na ordem dos triângulos que ficaram, juntando as malhas seguidas da mesma
    cor (a cor do estilo de superfície do próprio IFC; cinza claro se o elemento não tem estilo)."""
    trechos: list[list] = []
    base = 0
    for m in malhas:
        nt = len(m.triangulos)
        k = int(manter[base:base + nt].sum())
        base += nt
        if not k:
            continue
        cor = _hex(m.cor if m.cor is not None else COR_SEM_ESTILO)
        if trechos and trechos[-1][1] == cor:
            trechos[-1][0] += k
        else:
            trechos.append([k, cor])
    return trechos


def geometria_da_malha(vertices, triangulos) -> list:
    """[comprimento, largura, altura, volume, cota da base, cota do topo] do elemento, em m e m³, da própria malha:
    comprimento e largura são os lados do menor retângulo que cobre a planta do elemento (lados do retângulo apoiados
    numa aresta do contorno convexo, o que é exato para peças retangulares em qualquer direção), altura = topo − base.
    Volume pelo teorema da divergência, V = Σ a·(b × c) / 6 sobre os triângulos, só se a malha for fechada (cada
    aresta em exatamente dois triângulos, depois de soldar a 0,1 mm); aberta, volume None."""
    v = np.asarray(vertices, float).reshape(-1, 3)
    t = np.asarray(triangulos, np.int64).reshape(-1, 3)
    z0, z1 = float(v[:, 2].min()), float(v[:, 2].max())
    xy = v[:, :2]
    comp, larg = np.ptp(xy, axis=0)
    try:
        from scipy.spatial import ConvexHull
        h = xy[ConvexHull(xy).vertices]
        melhor = None
        for i in range(len(h)):
            d = h[(i + 1) % len(h)] - h[i]
            n = math.hypot(*d)
            if n < 1e-9:
                continue
            u = d / n
            a = h @ u
            b = h @ np.array([-u[1], u[0]])
            lados = (float(np.ptp(a)), float(np.ptp(b)))
            if melhor is None or lados[0] * lados[1] < melhor[0] * melhor[1] - 1e-12:
                melhor = lados
        if melhor is not None:
            comp, larg = melhor
    except Exception:  # noqa: BLE001 (planta em linha ou ponto: fica a caixa nos eixos)
        pass
    comp, larg = max(comp, larg), min(comp, larg)
    volume = None
    if len(t):
        q = np.rint(v / 1e-4).astype(np.int64)
        _, ids = np.unique(q, axis=0, return_inverse=True)
        ts = ids.reshape(-1)[t]
        lados = np.sort(np.concatenate([ts[:, [0, 1]], ts[:, [1, 2]], ts[:, [2, 0]]]), axis=1)
        _, conta = np.unique(lados, axis=0, return_counts=True)
        if len(conta) and bool(np.all(conta == 2)):
            a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
            volume = abs(float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum()) / 6.0)
    return [round(float(comp), 4), round(float(larg), 4), round(z1 - z0, 4),
            None if volume is None else round(volume, 6), round(z0, 4), round(z1, 4)]


def elementos_da_camada(malhas, manter: np.ndarray, medidas: dict | None = None) -> dict:
    """Os elementos na ordem dos triângulos que ficaram: {"classes": [classe IFC, …], "n": [nº de triângulos], "c":
    [índice da classe], "nome": [Name do IFC], "tipos": [[Name do tipo, classe do tipo], …], "t": [índice do tipo ou
    −1]}. O tipo importa nos IFC de instalações em IFC2x3: o elemento vem sem nome e como IfcFlowSegment, e o que diz o
    que ele é está no tipo (IfcPipeSegmentType «Tubos…»). Elemento que perdeu todos os triângulos na soldagem sai."""
    classes: list[str] = []
    indice: dict[str, int] = {}
    tipos: list[list[str]] = []
    indice_tipo: dict[tuple[str, str], int] = {}
    n, c, nome, ti, geo, med = [], [], [], [], [], []
    medidas = medidas or {}
    base = 0
    for m in malhas:
        nt = len(m.triangulos)
        k = int(manter[base:base + nt].sum())
        base += nt
        if not k:
            continue
        if m.classe not in indice:
            indice[m.classe] = len(classes)
            classes.append(m.classe)
        n.append(k)
        c.append(indice[m.classe])
        nome.append(m.nome or "")
        geo.append(geometria_da_malha(m.vertices, m.triangulos))
        med.append([list(x) for x in medidas.get(m.guid, [])])
        chave = (getattr(m, "tipo", "") or "", getattr(m, "classe_tipo", "") or "")
        if chave == ("", ""):
            ti.append(-1)
            continue
        if chave not in indice_tipo:
            indice_tipo[chave] = len(tipos)
            tipos.append(list(chave))
        ti.append(indice_tipo[chave])
    return {"classes": classes, "n": n, "c": c, "nome": nome, "tipos": tipos, "t": ti, "geo": geo, "med": med}


def _gz_json(obj) -> str:
    return base64.b64encode(gzip.compress(json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
                                          compresslevel=9, mtime=0)).decode("ascii")


def camada(modelo, malhas, medidas: dict | None = None) -> dict | None:
    """A camada do viewer de um IFC (ModeloIFC + as malhas de `ler_ifc`), com o estilo dele como estado inicial (cor
    vazia = as cores do próprio IFC). None se o IFC não tem geometria."""
    malhas = [m for m in malhas if len(m.vertices) and len(m.triangulos)]
    if not malhas:
        return None
    vs, ts, base = [], [], 0
    for m in malhas:
        vs.append(np.asarray(m.vertices, float))
        ts.append(np.asarray(m.triangulos, np.int64) + base)
        base += len(m.vertices)
    q, tri, manter, lo, passo = soldar_e_quantizar(np.vstack(vs), np.vstack(ts))
    if not len(tri):
        return None
    pontos = lo + q.astype(float) * passo
    ares = arestas_vivas(pontos, tri)
    ares = ares[np.lexsort((ares[:, 1], ares[:, 0]))] if len(ares) else ares   # em ordem: a diferença comprime
    return {"id": modelo.id, "nome": modelo.nome or os.path.splitext(os.path.basename(modelo.caminho))[0],
            "disciplina": modelo.disciplina, "cor": modelo.cor or "", "op": round(float(modelo.opacidade), 3),
            "visivel": bool(modelo.visivel), "arestas": bool(modelo.arestas),
            "lo": [round(float(x), 6) for x in lo], "passo": [float(x) for x in passo],
            "nv": int(len(q)), "nt": int(len(tri)), "na": int(len(ares)), "elementos": len(malhas),
            "v": _gz(codificar_vertices(q).astype("<u2")), "i": _gz(codificar_indices(tri)),
            "a": _gz(codificar_indices(ares)),
            "cores": _trechos_de_cor(malhas, manter), "el": _gz_json(elementos_da_camada(malhas, manter, medidas))}


def camadas(edificio, ids, pasta_projeto: str = "", georreferencia=None, avisos: list | None = None) -> list[dict]:
    """As camadas dos IFC escolhidos (`ids`, na ordem do edifício). IFC ausente ou ilegível vira aviso e fica fora."""
    from estructo.bim.leitura_ifc import ErroLeituraIFC, ler_ifc, medidas_do_ifc
    escolhidos = set(ids or ())
    saida = []
    for m in getattr(edificio, "modelos_ifc", []) or []:
        if m.id not in escolhidos:
            continue
        rotulo = m.nome or os.path.basename(m.caminho)
        try:
            malhas = ler_ifc(caminho_do_modelo(m, pasta_projeto), georreferencia)
        except ErroLeituraIFC as erro:
            if avisos is not None:
                avisos.append(f"IFC «{rotulo}» fora do viewer: {erro}")
            continue
        caminho = caminho_do_modelo(m, pasta_projeto)
        c = camada(m, malhas, medidas_do_ifc(caminho, [x.guid for x in malhas]))
        if c is None:
            if avisos is not None:
                avisos.append(f"IFC «{rotulo}» sem geometria: ficou fora do viewer.")
            continue
        saida.append(c)
    return saida


def tamanho_mb(n_bytes: int) -> str:
    return f"{n_bytes / 1048576:.1f}".replace(".", ",") + " MB"
