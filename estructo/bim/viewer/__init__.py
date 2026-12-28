"""G14V.1: visualizador leve para cliente e obra (pacote HTML único, sem o Estructo).

`exportar_viewer` grava um arquivo `.html` que abre em qualquer navegador (celular da obra, computador do cliente),
sem instalar nada e sem internet: o modelo 3D vai embutido como malha (G14V.6: um bloco só, compactado, ver
`geometria_compacta`) e as pranchas
(PDF ou PNG) vão embutidas como data URI. O desenho é WebGL puro, escrito aqui (sem three.js nem CDN), no estilo
Trimble aprovado no #676: cinza 0.75/0.75/0.73 por tipo (`estilo3d.CORES_TIPO`), câmera axonométrica az −50°,
elevação 23°, campo 49°, seleção com contorno amarelo #FDCB14. O QR das pranchas (G.10b4, `link_modelo`, PR #726)
aponta para o endereço onde este arquivo for publicado.

Sem Qt: só domínio (`Cena3D` com o renderer nulo, que já recorta os encontros pilar > viga > laje, VIS-09).
"""
from __future__ import annotations

import base64
import html
import json
import math
import mimetypes
import struct
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Sequence

from estructo.estilo3d import EstiloVisualizacao
from estructo.geometria.solidos import Prisma, SolidoMalha
from estructo.geometria.triangulacao import triangular

VERSAO_PACOTE = 1
MODELO_HTML = Path(__file__).with_name("viewer.html")


@dataclass
class Malha:
    """Malha triangular de um sólido: vértices (x, y, z em m) e triângulos anti-horários vistos de fora."""
    vertices: list[tuple[float, float, float]] = field(default_factory=list)
    triangulos: list[tuple[int, int, int]] = field(default_factory=list)

    def volume(self) -> float:
        """Volume pelo teorema da divergência (soma dos tetraedros com a origem, ⅙ Σ a·(b×c))."""
        v = 0.0
        for i, j, k in self.triangulos:
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = self.vertices[i], self.vertices[j], self.vertices[k]
            v += ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)
        return v / 6.0

    def arestas_vivas(self, angulo_graus: float = 20.0) -> list[tuple[int, int]]:
        """G14V.4: arestas desenhadas no viewer (como o Trimble): borda livre ou dobra entre faces com ângulo maior que
        `angulo_graus`. As diagonais da triangulação (faces coplanares) ficam de fora."""
        import math
        normais = []
        for i, j, k in self.triangulos:
            a, b, c = self.vertices[i], self.vertices[j], self.vertices[k]
            u = [b[n] - a[n] for n in range(3)]
            w = [c[n] - a[n] for n in range(3)]
            nx, ny, nz = u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]
            tam = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            normais.append((nx / tam, ny / tam, nz / tam))
        por_aresta: dict[tuple[int, int], list[int]] = {}
        for t, tri in enumerate(self.triangulos):
            for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
                por_aresta.setdefault((min(a, b), max(a, b)), []).append(t)
        limite = math.cos(math.radians(angulo_graus))
        vivas = []
        for aresta, faces in por_aresta.items():
            if len(faces) != 2 or sum(x * y for x, y in zip(normais[faces[0]], normais[faces[1]])) < limite:
                vivas.append(aresta)
        return sorted(vivas)


def _aberto(anel):
    anel = list(anel)
    if len(anel) > 1 and anel[0] == anel[-1]:
        anel.pop()
    return anel


def _area(anel) -> float:
    return 0.5 * sum(anel[i][0] * anel[(i + 1) % len(anel)][1] - anel[(i + 1) % len(anel)][0] * anel[i][1]
                     for i in range(len(anel)))


def malha_do_solido(p: Prisma) -> Malha:
    """Malha fechada do prisma reto (base triangulada em z0 e z1 e uma faixa de 2 triângulos por lado de cada anel)
    ou a malha pronta do `SolidoMalha`."""
    if isinstance(p, SolidoMalha) and p.vertices:
        return Malha([tuple(map(float, v)) for v in p.vertices], [tuple(t) for t in p.triangulos])
    pts, tris = triangular(p.contorno, p.furos)
    n = len(pts)
    m = Malha()
    m.vertices = [(x, y, p.z0) for x, y in pts] + [(x, y, p.z1) for x, y in pts]
    m.triangulos = [(a, c, b) for a, b, c in tris]                 # fundo: normal para baixo
    m.triangulos += [(a + n, b + n, c + n) for a, b, c in tris]    # topo: normal para cima
    # anéis na ordem dos pontos devolvidos: contorno anti-horário, furos horários (lado de fora = vazio do furo)
    base = 0
    for k, anel in enumerate([_aberto(p.contorno)] + [_aberto(f) for f in p.furos]):
        q = len(anel)
        idx = list(range(base, base + q))
        sentido = _area(anel) > 0
        if (k == 0) != sentido:
            idx.reverse()
        for s in range(q):
            i, j = idx[s], idx[(s + 1) % q]
            m.triangulos += [(i, j, j + n), (i, j + n, i + n)]
        base += q
    return m


def _nome_da_peca(elemento_id: str, nomes: dict[str, str]) -> str:
    """Nome que o cliente reconhece (P1, V3, L2); peça interna «<id>#cubeta:17» vira «L3 · cubeta 17»."""
    base, _, resto = elemento_id.partition("#")
    nome = nomes.get(base, nomes.get(elemento_id, base))
    return f"{nome} · {resto.replace(':', ' ')}" if resto else nome


def _b64(fmt: str, valores: Sequence) -> str:
    return base64.b64encode(struct.pack(f"<{len(valores)}{fmt}", *valores)).decode("ascii")


def geometria_compacta(malhas: Sequence) -> dict:
    """G14V.6 (10/12/2026): a malha de todas as peças num bloco só, sem perda (o float32 de cada coordenada e cada
    índice voltam iguais), para o arquivo ficar pequeno. `malhas`: (vértices, triângulos, arestas) de cada peça, na
    ordem de `pecas`; cada peça guarda só as contagens (nv, ni, na).
    - "v": x de todos os vértices, depois y de todos, depois z (float32), em gzip: coordenadas vizinhas se repetem e
      o gzip as acha, o que não acontece com x, y, z intercalados (OBRA-4: 1,58 MB → 0,07 MB);
    - "i" e "a": índices locais de cada peça (triângulos e pares das arestas), em sequência, como diferença do anterior
      com os bytes separados por posição (`coordenacao.codificar_indices`, o mesmo dos IFC da coordenação), em gzip.
    O viewer desfaz tudo em JavaScript (`abrirGeo`); `pecas_da_geometria` é o mesmo em Python."""
    import numpy as np
    from estructo.bim.viewer.coordenacao import _gz, codificar_indices
    v = [np.asarray(m[0], dtype=np.float32).reshape(-1, 3) for m in malhas]
    t = [np.asarray(m[1], dtype=np.int64).reshape(-1) for m in malhas]
    a = [np.asarray(m[2], dtype=np.int64).reshape(-1) for m in malhas]
    junta = (lambda x, forma: np.concatenate(x) if x else np.zeros(forma))
    vv = junta(v, (0, 3)).astype(np.float32)
    return {"v": _gz(np.ascontiguousarray(vv.T).reshape(-1)),
            "i": _gz(codificar_indices(junta(t, 0)).astype(np.uint8)),
            "a": _gz(codificar_indices(junta(a, 0)).astype(np.uint8))}


def pecas_da_geometria(dados: dict) -> list[tuple]:
    """Inverso de `geometria_compacta` (o que o viewer faz em `abrirGeo`): (vértices (n, 3) float32, índices dos
    triângulos, índices das arestas) de cada peça de `dados["pecas"]`."""
    import gzip

    import numpy as np
    from estructo.bim.viewer.coordenacao import decodificar_indices
    g = dados["geo"]
    des = (lambda s, tipo: np.frombuffer(gzip.decompress(base64.b64decode(s)), dtype=tipo))
    vv = des(g["v"], "<f4").reshape(3, -1).T
    ix, ar = decodificar_indices(des(g["i"], np.uint8)), decodificar_indices(des(g["a"], np.uint8))
    saida, ov, oi, oa = [], 0, 0, 0
    for p in dados["pecas"]:
        saida.append((vv[ov:ov + p["nv"]], ix[oi:oi + p["ni"]], ar[oa:oa + p["na"]]))
        ov, oi, oa = ov + p["nv"], oi + p["ni"], oa + p["na"]
    return saida


@dataclass
class Prancha:
    titulo: str
    caminho: Path


EXTENSOES_PRANCHA = (".pdf", ".png", ".jpg", ".jpeg")


def pranchas_da_pasta(pasta: str | Path) -> list[Prancha]:
    """G14V.2: as folhas emitidas (PDF; PNG/JPG se houver) da pasta onde o viewer é gravado, em ordem de nome
    (EST-01, EST-02…); o mesmo nome em PDF e em imagem entra uma vez só, pelo PDF."""
    pasta = Path(pasta)
    if not pasta.is_dir():
        return []
    por_nome: dict[str, Path] = {}
    for c in sorted(pasta.iterdir()):
        if c.is_file() and c.suffix.lower() in EXTENSOES_PRANCHA:
            atual = por_nome.get(c.stem)
            if atual is None or c.suffix.lower() == ".pdf":
                por_nome[c.stem] = c
    return [Prancha(nome, por_nome[nome]) for nome in sorted(por_nome)]


# aparência medida no Trimble Connect, a mesma da vista 3D (`estructo_ui/vista3d/renderer_vtk.py`, 27–28/11/2026);
# o teste test_viewer_web confere que os números são os do renderer. A cubeta é fôrma recuperável (vazio depois da
# desforma): a vista 3D não a desenha, o viewer também não (04/12/2026, conferência viewer × vista 3D).
TIPOS_FORA = ("Cubeta",)
APARENCIA = {"ambiente": 0.529, "difusa": 0.484, "luz": (-0.056, 0.067, 0.996), "rasante": 0.751, "potencia": 8.0,
             "fator_aresta": 0.50, "fundo": (0.933, 0.933, 0.933), "face_selecao": (0.93, 0.83, 0.52),
             "contorno_selecao": (0.992, 0.796, 0.078), "corte": (0.62, 0.62, 0.62)}
# câmera axonométrica da janela 3D (`estructo_ui/vista3d/janela.py`, AXON_*): az −41°, elevação 18°, campo 35°,
# distância 1,601 × diagonal da caixa
CAMERA = {"azimute": -41.0, "elevacao": 18.0, "campo": 35.0, "distancia": 1.601}


def _malha_da_vista(p) -> tuple[Malha, list[tuple[int, int]], bool]:
    """A malha e as arestas que a vista 3D desenha (`geometria.malha3d._peca`, a mesma regra do renderer VTK: sem
    as arestas sob a capa das nervuras, sem as verticais dos vértices alinhados e das paredes curvas) e se a peça tem
    parede curva (estaca, pilar circular), cujo contorno o viewer tira da silhueta, como a vista 3D."""
    from estructo.geometria.malha3d import _peca, parede_curva
    v, t, a = _peca(p)
    m = Malha([tuple(map(float, x)) for x in v], [tuple(map(int, x)) for x in t])
    return m, [tuple(map(int, x)) for x in a], parede_curva(p)


def _chave(elemento_id: str, pavimento_id: str) -> str:
    return f"{elemento_id}|{pavimento_id}"


def dados_do_modelo(edificio, estilo: EstiloVisualizacao | None = None, projeto=None, armaduras: bool = False,
                    avisos: list | None = None) -> dict:
    """Peças do edifício para o viewer: uma entrada por sólido exibido na vista 3D, com tipo, pavimento, cor e
    opacidade do estilo do projeto, malha e a chave da ficha do elemento; as fichas (nome, descrição, concreto,
    fôrma, material, posição), os cartões do projeto e, com `armaduras`, as barras dos detalhes gerados."""
    from estructo.cena3d import Cena3D
    from estructo.bim.viewer import informacoes as inf
    if estilo is None:
        estilo = getattr(projeto, "estilo_3d", None) or EstiloVisualizacao()
    cena = Cena3D()
    cena.carregar(edificio)
    from estructo.bim.dxf_3d import nomes_dos_elementos
    nomes = nomes_dos_elementos(edificio)
    nomes_pav = {pv.id: (pv.nome or pv.id) for pv in getattr(edificio, "pavimentos", [])}
    pecas = []
    geo: list = []
    por_chave: dict[str, list] = {}
    for p in cena.exibidos.values():
        if p.tipo in TIPOS_FORA:
            continue
        try:
            m, arestas, curva = _malha_da_vista(p)
        except ValueError:
            continue
        if not m.triangulos:
            continue
        cor = getattr(p, "cor", None) if isinstance(p, SolidoMalha) else None
        chave = _chave(p.elemento_id, p.pavimento_id)
        por_chave.setdefault(chave, []).append(p)
        geo.append((m.vertices, m.triangulos, arestas))
        pecas.append({
            "id": p.id, "elemento": _nome_da_peca(p.elemento_id, nomes), "tipo": p.tipo,
            "pavimento": nomes_pav.get(p.pavimento_id, p.pavimento_id), "e": chave, "o": int(p.ocorrencia),
            "cor": [round(c, 4) for c in (cor or estilo.cor(p.tipo))],
            "op": round(float(getattr(p, "opacidade", 1.0) or 1.0) * estilo.opacidade(p.tipo), 3),
            "volume": round(abs(m.volume()), 4),
            "nv": len(m.vertices), "ni": 3 * len(m.triangulos), "na": 2 * len(arestas),
            **({"curva": 1} if curva else {}),
        })
    fichas = inf.elementos(edificio, por_chave)
    for chave, ficha in fichas.items():
        eid = chave.partition("|")[0]
        ficha["nome"] = nomes.get(eid, ficha["tipo"])
    dados = {"versao": VERSAO_PACOTE, "edificio": getattr(edificio, "nome", "") or "Edifício",
             "pavimentos": [nomes_pav[pv.id] for pv in sorted(getattr(edificio, "pavimentos", []),
                                                               key=lambda q: q.cota)] or list(nomes_pav.values()),
             "pecas": pecas, "geo": geometria_compacta(geo), "fichas": fichas, "projeto": inf.projeto(edificio, projeto),
             "aparencia": _aparencia(estilo), "camera": CAMERA, "barras": None, "cabos": None,
             "medicao": _unidade_de_medicao()}
    if armaduras:
        dados["barras"], dados["_barras_ifc"] = _barras(edificio, cena, nomes, fichas, avisos)
        chaves_pecas = {pc["e"] for pc in pecas}
        dados["cabos"] = _cabos(edificio, projeto, chaves_pecas, fichas, avisos)
    return dados


def _unidade_de_medicao() -> dict:
    """A unidade das medidas do Medir, a mesma da vista 3D (unidade de medição do projeto, cm por padrão, 27/11/2026)."""
    from estructo import unidades as un
    u = un.unidade_de_apresentacao("medicao")
    return {"unidade": u, "casas": un.casas_de_apresentacao("medicao", un.CASAS_MEDICAO.get(u, 1)),
            "fator": un.de_interna(1.0, "medicao", u)}


def _aparencia(estilo: EstiloVisualizacao) -> dict:
    """A do Trimble, com o fundo do estilo do projeto (I.6c) e a seção cortada em preto sólido."""
    from estructo.estilo3d import FUNDOS
    ap = dict(APARENCIA)
    # seção cortada: cor sólida preta, sem hachura, em todo viewer (Rodrigo, 04/12/2026: o cinza do estilo se
    # confundia com o concreto e a seção parecia não estar cheia)
    ap["corte"] = (0.0, 0.0, 0.0)
    ap["hachura"] = None
    if estilo.fundo in FUNDOS:
        pe, topo = FUNDOS[estilo.fundo]
        ap["fundo"] = tuple(round(c, 4) for c in pe)
        ap["fundo_topo"] = tuple(round(c, 4) for c in topo) if topo else None
    return ap


def _barras(edificio, cena, nomes, fichas, avisos) -> tuple[dict | None, list]:
    """As barras dos detalhes gerados (as mesmas do IFC com armaduras, `exportar_ifc.barras_do_edificio`): eixo em
    coordenadas do mundo, bitola e posição; a ficha do elemento ganha a lista das posições."""
    from estructo.bim.exportar_ifc import barras_do_edificio
    from estructo.bim.viewer import informacoes as inf
    from estructo.colisao.barra3d import ACO_LISO
    from estructo.colisao.cena import COR_ACO, LADOS, PASSO_ARCO, cor_da_bitola
    from estructo.colisao.painel_pi_3d import CANTONEIRA, secao_da_cantoneira
    from estructo.lajes.junta_pi import CANTONEIRA as MEDIDAS
    barras, av = barras_do_edificio(edificio, cena.exibidos.values(), nomes)
    if avisos is not None:
        avisos.extend(av)
    todas = barras
    barras = [b for b in barras if len(b.pontos) >= 2]
    if not barras:
        return None, todas
    chaves = sorted({_chave(b.elemento_id, b.pavimento_id) for b in barras})
    indice = {c: k for k, c in enumerate(chaves)}
    for chave, linhas in inf.resumo_barras([b for b in barras if b.uso != CANTONEIRA]).items():
        ficha = fichas.get(chave)
        if ficha is not None:
            # G14V.8: as barras de todas as repetições do pavimento entram na conta; a ficha diz isso (como o concreto)
            rep = int(ficha.get("repeticoes") or 1)
            total = [(f"Total dos {rep} pavimentos", "")] if rep > 1 else []
            ficha["grupos"].insert(1, ["Armadura", total + [
                (pos, f"{q} × Ø {inf._n(bit, 1).replace(',0', '')} mm, {inf._n(t, 1)} m") for pos, bit, q, t in linhas]])
    em_l = [k for k, b in enumerate(barras) if b.uso == CANTONEIRA]         # PRE.23f
    nome_l = "L{:.0f} × {:.0f}, {:.0f} cm".format(MEDIDAS[1] * 1000, MEDIDAS[2] * 1000, MEDIDAS[0] * 100)
    por_posicao = Counter((_chave(barras[k].elemento_id, barras[k].pavimento_id), barras[k].posicao) for k in em_l)
    for (chave, posicao), q in sorted(por_posicao.items()):
        grupo = next((g for g in (fichas.get(chave) or {}).get("grupos", ()) if g[0] == "Armadura"), None)
        if grupo is not None:
            grupo[1].append((posicao, f"{q} × {nome_l}"))
    bitolas = sorted({float(b.bitola) for b in barras if b.uso != CANTONEIRA})
    eixos = [_eixo_e_raio(b) for b in barras]
    return {"chaves": chaves, "k": [indice[_chave(b.elemento_id, b.pavimento_id)] for b in barras],
            "d": [float(b.bitola) for b in barras], "pos": [b.posicao for b in barras],
            "n": [len(e) for e, _f, _r in eixos],
            "f": [k for k, (_e, f, _r) in enumerate(eixos) if f], "lisas": [k for k, b in enumerate(barras) if b.aco == ACO_LISO and b.uso != CANTONEIRA],
            **({"L": {"i": em_l, "secao": secao_da_cantoneira(), "cor": [round(c, 3) for c in COR_ACO], "nome": nome_l}} if em_l else {}),
            "r": [r for _e, _f, r in eixos], "passo": PASSO_ARCO, "lados": LADOS,
            "p": _b64("f", [float(c) for e, _f, _r in eixos for pt in e for c in pt]),
            "cores": {f"{d:g}": [round(c, 3) for c in cor_da_bitola(d)] for d in bitolas}}, todas


# G14V.14 (10/12/2026, Eng. Rodrigo: «as barras possuem geometria estranha, distorcida»): o viewer fazia um tubo de 8
# lados só sobre os cantos da poligonal, com os anéis das quinas esticados (gancho de estribo achatado, quina viva).
# Agora o viewer refaz o eixo da vista 3D (`colisao.cena.eixo_de_exibicao`: cada canto vira o arco de raio
# r = D/2 + ø/2, pino da NBR 6118 9.4.2.3 / 9.4.6.1, amostrado a cada PASSO_ARCO) e varre a seção de LADOS lados.
# Vão só os cantos e o r de cada barra (o arquivo não cresce); `eixoReal` do viewer.html faz os arcos como o Python
# (test_viewer_barras_reais confere um contra o outro).
def _eixo_e_raio(b) -> tuple[list, bool, float]:
    """(cantos do eixo, fecha?, raio da dobra no eixo em m). Estribo/anel vai sem o ponto repetido do fechamento.
    Barra que a curva recusa (trecho curto para o raio, dobra de 180° num canto) vai com r = 0: a poligonal crua."""
    from estructo.colisao import barra3d as b3
    from estructo.colisao.painel_pi_3d import CANTONEIRA
    pts = [tuple(map(float, p)) for p in b.pontos]
    if b.uso == CANTONEIRA:
        return pts, False, 0.0
    fechada = bool(getattr(b, "fechada", False))
    if fechada and len(pts) > 1 and math.dist(pts[0], pts[-1]) <= 1e-9:
        pts = pts[:-1]
    if fechada and len(pts) < 3:
        fechada = False
    barra = b3.Barra3D("v", tuple(pts), float(b.bitola), getattr(b, "aco", "50A") or "50A",
                       getattr(b, "uso", "longitudinal") or "longitudinal", fechada, getattr(b, "pino", None))
    try:
        b3.curva(barra)
        r = b3.raio_dobra(barra)
    except (ValueError, ZeroDivisionError):
        r = 0.0
    return pts, fechada, round(float(r), 6)


def _cabos(edificio, projeto, chaves_pecas: set, fichas: dict, avisos: list | None) -> dict | None:
    """Cabos das lajes protendidas no viewer (LP.8 no G14V): os mesmos do IFC com armaduras e da «Vista espacial»
    (`exportar_ifc.cabos_do_edificio`, geometria real, todas as ocorrências). Cada cordoalha vai como tubo com o
    diâmetro da capa de PEAD (`protensao_3d.D_CAPA`) na cor da capa do VigaCalc, a ponta da ativa para o macaco em aço
    nu, e cada placa como uma INSTÂNCIA do bloco da ancoragem (`protensao.ancoragem_3d.pecas_locais`: o modelo vai uma
    vez por tipo e material, em cm locais; a instância leva só a origem e a direção), senão o arquivo cresceria ~100 kB
    por placa. Cabo e placa pertencem à laje sob o meio do cabo (somem com ela, como as barras); a ficha da laje ganha
    o grupo «Protensão» por feixe."""
    from estructo.bim.exportar_ifc import cabos_do_edificio
    from estructo.bim.viewer import informacoes as inf
    from estructo.colisao.colocacao import COR_ACO_NU
    from estructo.protensao import ancoragem_3d as a3
    from estructo.protensao.vigacalc import protensao_3d as p3
    res = cabos_do_edificio(edificio, projeto)
    if res is None:
        return None

    def chave(obj) -> str | None:
        ch = _chave(obj.laje_id, obj.pavimento_id) if obj.laje_id else None
        return ch if ch in chaves_pecas else None
    cord = [c for c in res.cordoalhas if len(c.pontos) >= 2]
    sem_laje = sorted({c.cabo_id for c in cord if chave(c) is None})
    if sem_laje and avisos is not None:
        avisos.append(f"{len(sem_laje)} cabo(s) de protensão fora de uma laje do 3D ficaram fora do viewer.")
    cord = [c for c in cord if chave(c) is not None]
    if not cord:
        return None
    por_cabo = {(c.cabo_id, c.ocorrencia): chave(c) for c in cord}
    # a ponta para o macaco: id «<cordoalha>:ponta» (cabos_3d._um_cabo); vai com a laje do cabo da cordoalha
    por_cordoalha = {c.id: chave(c) for c in cord}
    pontas = [(por_cordoalha[i.rsplit(":", 1)[0]], pts) for i, pts in res.pontas
              if i.rsplit(":", 1)[0] in por_cordoalha and len(pts) >= 2]
    ancs = [a for a in res.ancoragens if (a.cabo_id, a.ocorrencia) in por_cabo]
    chaves = sorted({chave(c) for c in cord})
    indice = {ch: k for k, ch in enumerate(chaves)}
    tubos = [(chave(c), f"{c.feixe} · cabo {c.indice} · cordoalha {c.cordoalha}", c.bitola, 1, c.pontos) for c in cord]
    tubos += [(ch, "Ponta para o macaco", 12.7, 2, pts) for ch, pts in pontas]
    for ch, linhas in inf.resumo_cabos(cord).items():
        ficha = fichas.get(ch)
        if ficha is not None:
            rep = int(ficha.get("repeticoes") or 1)
            total = [(f"Total dos {rep} pavimentos", "")] if rep > 1 else []
            ficha["grupos"].insert(1, ["Protensão", total + linhas])
    modelos = {t: {} for t in "AP"}
    for t in "AP":
        for mat, v, tri in a3.pecas_locais(t):
            m = modelos[t].setdefault(mat, ([], []))
            base = len(m[0]) // 3
            m[0].extend(float(x) for x in v.reshape(-1))
            m[1].extend(int(i) + base for i in tri.reshape(-1))
    mats = sorted({mat for t in modelos.values() for mat in t})
    return {"chaves": chaves, "k": [indice[t[0]] for t in tubos], "pos": [t[1] for t in tubos],
            "d": [float(t[2]) for t in tubos], "t": [t[3] for t in tubos], "n": [len(t[4]) for t in tubos],
            "p": _b64("f", [x for t in tubos for pt in t[4] for x in pt]), "capa": float(p3.D_CAPA) * 10.0,
            "cores": {"cordoalha": [round(c, 3) for c in a3.COR_CAPA], "ponta": [round(c, 3) for c in COR_ACO_NU],
                      **{m: [round(c, 3) for c in a3.CORES[m]] for m in mats}},
            "op": {m: a3.OPACIDADE.get(m, 1.0) for m in mats},
            "modelos": {t: {m: {"v": _b64("f", v), "i": _b64("I", i)} for m, (v, i) in mod.items()}
                        for t, mod in modelos.items()},
            "anc": {"k": [indice[por_cabo[(a.cabo_id, a.ocorrencia)]] for a in ancs], "tipo": "".join(a.tipo for a in ancs),
                    "o": _b64("f", [x for a in ancs for x in (*a.origem, *a.direcao[:2])])}}


def _data_uri(caminho: Path) -> str:
    tipo = mimetypes.guess_type(str(caminho))[0] or "application/octet-stream"
    return f"data:{tipo};base64," + base64.b64encode(Path(caminho).read_bytes()).decode("ascii")


def _ifc_embutido(edificio, projeto, armaduras: bool, barras=None) -> dict:
    """O IFC4 do edifício (o mesmo de Emitir › IFC) compactado em gzip dentro do viewer, para o botão «Baixar IFC»
    (pedido do Eng. Rodrigo, 04/12/2026)."""
    import gzip
    import tempfile

    from estructo.bim.exportar_ifc import exportar_edificio
    with tempfile.TemporaryDirectory() as pasta:
        caminho = Path(pasta) / "modelo.ifc"
        exportar_edificio(edificio, caminho, projeto, armaduras=armaduras, barras_prontas=barras)
        bruto = caminho.read_bytes()
    nome = (getattr(edificio, "nome", "") or "Edificio").replace(" ", "-") + ".ifc"
    return {"nome": nome, "tamanho": len(bruto),
            "gz": base64.b64encode(gzip.compress(bruto, mtime=0)).decode("ascii")}


def html_do_viewer(edificio, pranchas: Iterable[Prancha] = (), titulo: str = "", obra: str = "",
                   estilo: EstiloVisualizacao | None = None, projeto=None, armaduras: bool = False,
                   ifc: bool = False, avisos: list | None = None, pranchas_no_site: bool = False,
                   coordenacao: Sequence[str] = (), pasta_projeto: str = "",
                   relatorios: Iterable[Prancha] = ()) -> str:
    """`pranchas_no_site` (G14V.12, 08/12/2026): as folhas não vão dentro do arquivo; a aba «Pranchas» as pede ao
    site, depois do login (o 3D continua aberto a quem tem o link). `coordenacao` (G14V.13, 09/12/2026): ids dos IFC
    federados no edifício que vão junto, cada um como camada que o usuário liga, desliga, pinta e deixa transparente;
    `pasta_projeto` resolve os caminhos relativos dos IFC, como na vista 3D. `relatorios` (G14V.14, 22/12/2026): os PDF
    da aba «Relatórios» (resumo estrutural e relatório geral); com as pranchas no site, vão com elas, atrás da senha."""
    pranchas, relatorios = list(pranchas), list(relatorios)
    dados = dados_do_modelo(edificio, estilo, projeto, armaduras, avisos)
    from estructo.bim.exportar_ifc import Georreferencia
    from estructo.bim.viewer.coordenacao import camadas
    dados["coordenacao"] = camadas(edificio, coordenacao, pasta_projeto, Georreferencia.do_projeto(projeto),
                                   avisos) if coordenacao else []
    dados["titulo"] = titulo or dados["edificio"]
    dados["obra"] = obra
    if pranchas_no_site:
        from estructo.bim.viewer.publicar import LOGIN_OBRA as LOGIN_OBRA_SITE
        from estructo.bim.viewer.publicar import pranchas_no_site as _no_site
        publicados = [(pr, {"titulo": pr.titulo, "nome": nome, "pdf": True})
                      for pr, nome in _no_site([*pranchas, *relatorios])]
        dados["pranchas"] = [d for pr, d in publicados if not any(pr is r for r in relatorios)]
        dados["relatorios"] = [{**d, "arquivo": Path(pr.caminho).stem} for pr, d in publicados
                               if any(pr is r for r in relatorios)]
        dados["pranchas_site"] = True
        dados["login_obra"] = LOGIN_OBRA_SITE         # senha por obra: a tela pede só a senha
    else:
        dados["pranchas"] = [{"titulo": pr.titulo, "uri": _data_uri(pr.caminho),
                              "pdf": Path(pr.caminho).suffix.lower() == ".pdf"} for pr in pranchas]
        dados["relatorios"] = [{"titulo": pr.titulo, "uri": _data_uri(pr.caminho), "pdf": True,
                                "arquivo": Path(pr.caminho).stem} for pr in relatorios]
    barras = dados.pop("_barras_ifc", None)
    dados["ifc"] = _ifc_embutido(edificio, projeto, armaduras, barras) if ifc else None
    corpo = json.dumps(dados, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    modelo = MODELO_HTML.read_text(encoding="utf-8")
    return (modelo.replace("__TITULO__", html.escape(dados["titulo"]))
            .replace("/*__DADOS__*/null", corpo))


def exportar_viewer(edificio, destino: str | Path, pranchas: Iterable[Prancha] = (), titulo: str = "",
                    obra: str = "", estilo: EstiloVisualizacao | None = None, projeto=None,
                    armaduras: bool = False, ifc: bool = False, avisos: list | None = None,
                    pranchas_no_site: bool = False, coordenacao: Sequence[str] = (), pasta_projeto: str = "",
                    relatorios: Iterable[Prancha] = ()) -> Path:
    """Grava o viewer. `projeto`: estilo 3D, dados da obra e o IFC; `armaduras`: barras dos detalhes gerados no 3D
    (e no IFC embutido); `ifc`: o IFC4 compactado dentro do arquivo, para baixar."""
    destino = Path(destino)
    destino.write_text(html_do_viewer(edificio, pranchas, titulo, obra, estilo, projeto, armaduras, ifc, avisos,
                                      pranchas_no_site, coordenacao, pasta_projeto, relatorios), encoding="utf-8")
    return destino


def main(argv: Sequence[str] | None = None) -> None:
    """python -m estructo.bim.viewer projeto.estr saida.html [prancha.pdf ...] [--armaduras] [--ifc]"""
    import sys
    from estructo.modelo.arquivo import abrir
    args = list(sys.argv[1:] if argv is None else argv)
    projeto = abrir(args[0])
    obra = getattr(getattr(projeto, "obra", None), "nome", "") or ""
    pranchas = [Prancha(Path(a).stem, Path(a)) for a in args[2:] if not a.startswith("--")]
    saida = exportar_viewer(projeto.edificios[0], args[1], pranchas, obra=obra, projeto=projeto,
                            armaduras="--armaduras" in args, ifc="--ifc" in args)
    print(saida)
