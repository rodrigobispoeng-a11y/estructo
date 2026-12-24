"""Cena 3D das armaduras e das colisões (P.4e1, PLANEJAMENTO 11.5 e 12.5). Só numpy: sem Qt e sem VTK.

Transforma o que o núcleo de colisão sabe (barras com a curva exata, hospedeiros, ocorrências) em sólidos de malha
(`geometria.solidos.SolidoMalha`) que a vista 3D VTK já desenha, escolhe e corta:

- barra: tubo de seção poligonal regular (`LADOS` lados, raio nominal) ao longo do eixo da `barra3d.curva`, com os
  arcos das dobras amostrados a cada `PASSO_ARCO` no máximo; ponta aberta fechada por tampa; estribo fechado sem tampa.
  O referencial de cada anel vem do transporte paralelo do anterior (o tubo não torce). A malha é só de exibição: a
  colisão continua nas cápsulas da curva exata (12.1);
- hospedeiro: o prisma do concreto, translúcido, com as arestas de contorno;
- ocorrência: um marcador (octaedro) no ponto da ocorrência, na cor da severidade;
- "ir para colisão" (12.5): câmera com alvo no ponto, a `3·RAIO_FOCO` dele na direção isométrica, e corte automático
  por uma caixa de lado `2·RAIO_FOCO` centrada no ponto.

`barras_do_documento` põe os ferros de um documento 2D no plano dado (origem + eixos), um por objeto, com o ID do
objeto: é o elo da seleção 2D ↔ 3D. Só o ferro desenhado; a repetição pela faixa e a posição real de cada vista do
elemento (elevação e seções) ficam para a colocação por aplicação.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.cena3d import CaixaCorte, Camera
from estructo.colisao import barra3d as b3
from estructo.colisao import hospedeiro as hp
from estructo.colisao import ocorrencias as oc
from estructo.geometria.solidos import SolidoMalha
from estructo.geometria.triangulacao import triangular

LADOS = 24                          # lados do polígono da seção do tubo (23/11/2026: 12 → 24, pedido «preciso»)
PASSO_ARCO = math.radians(7.5)      # ângulo máximo entre anéis numa dobra (23/11/2026: 15° → 7,5°)
RAIO_FOCO = 0.25                    # m: meio lado da caixa de corte do "ir para colisão"
TAMANHO_MARCADOR = 0.03             # m: meia diagonal do octaedro

TIPO_BARRA, TIPO_HOSPEDEIRO, TIPO_COLISAO = "Ferro", "Hospedeiro", "Colisão"
PREFIXO_HOSPEDEIRO, PREFIXO_COLISAO = "hosp:", "colisao:"
OPACIDADE_HOSPEDEIRO = 0.25
COR_BARRA = (0.70, 0.22, 0.16)       # aço: ocre avermelhado
# frente «Detalhe de armadura em 3D» (23/11/2026): visualização realista, a cor do vergalhão (cinza-aço com um tom de
# carepa), ou colorida por bitola com legenda (pedido do Eng. Rodrigo)
COR_ACO = (0.43, 0.42, 0.41)
# 27/11/2026 (Eng. Rodrigo: «cores mais vibrantes e um contraste maior ao ver as barras coloridas»): cores saturadas e
# matizes alternados, de modo que bitolas vizinhas nunca fiquem em tons próximos (azul ao lado de amarelo, verde ao lado
# de vermelho); sem cinza nem marrom apagados
CORES_BITOLA = {4.2: (1.00, 0.20, 0.65), 5.0: (0.62, 0.20, 1.00), 6.3: (0.00, 0.42, 1.00), 8.0: (1.00, 0.84, 0.00),
                10.0: (0.05, 0.90, 0.25), 12.5: (1.00, 0.08, 0.08), 16.0: (0.00, 0.88, 1.00), 20.0: (1.00, 0.48, 0.00),
                25.0: (1.00, 0.00, 0.85), 32.0: (0.55, 1.00, 0.00), 40.0: (0.85, 0.55, 0.20)}


def cor_da_bitola(phi: float) -> tuple:
    """Cor da bitola (mm) no 3D colorido; bitola fora da tabela fica com a da comercial mais próxima."""
    k = min(CORES_BITOLA, key=lambda b: abs(b - float(phi)))
    return CORES_BITOLA[k]


def legenda_bitolas(barras) -> list[tuple[float, tuple]]:
    """(bitola, cor) das bitolas presentes, em ordem crescente (cordoalhas fora: têm a cor da capa)."""
    return [(phi, cor_da_bitola(phi)) for phi in sorted({b.bitola for b in barras if b.uso != "cordoalha"})]
COR_HOSPEDEIRO = (0.74, 0.74, 0.72)
COR_ENCHIMENTO = (0.96, 0.96, 0.94)          # EPS, lajota, cubeta (P.4e3d2d)
OPACIDADE_ENCHIMENTO = 0.12
COR_PRE_MOLDADO = (0.55, 0.57, 0.60)         # base pré-moldada da vigota (P.4e3d2d)
OPACIDADE_PRE_MOLDADO = 0.45
CORES_SEVERIDADE = {"grave": (0.85, 0.10, 0.10), "média": (0.95, 0.55, 0.05), "leve": (0.95, 0.85, 0.10)}


@dataclass(frozen=True)
class Malha:
    vertices: np.ndarray            # (V, 3)
    triangulos: np.ndarray          # (T, 3), anti-horários vistos de fora
    arestas: np.ndarray             # (A, 2)


# --- tubo da barra ---------------------------------------------------------------------------------------------------
def _eixo(b: b3.Barra3D) -> tuple[list[np.ndarray], bool]:
    """Pontos do eixo (retos nas pontas, arcos amostrados) e se o eixo fecha."""
    pts: list[np.ndarray] = []

    def por(p):
        q = np.asarray(p, dtype=np.float64)
        if not pts or np.linalg.norm(q - pts[-1]) > 1e-9:
            pts.append(q)

    for t in b3.curva(b):
        if isinstance(t, b3.Reto):
            por(t.inicio)
            por(t.fim)
        else:
            n = max(1, math.ceil(t.angulo / PASSO_ARCO - 1e-12))
            por(t.inicio)
            for i in range(1, n):
                por(t.ponto(t.angulo * i / n))
            por(t.fim)
    fechado = bool(b.fechada) and len(pts) > 2 and np.linalg.norm(pts[0] - pts[-1]) <= 1e-9
    if fechado:
        pts.pop()
    return pts, fechado


def eixo_de_exibicao(b: b3.Barra3D) -> tuple[list[np.ndarray], bool]:
    """Os pontos do eixo que o `tubo` varre (retos e arcos das dobras a cada `PASSO_ARCO`) e se o eixo fecha: o viewer
    (G14V.14) monta o tubo dele sobre estes mesmos pontos, para a barra sair igual à da vista 3D."""
    return _eixo(b)


def _perpendicular(t: np.ndarray) -> np.ndarray:
    ref = np.array([0.0, 0.0, 1.0]) if abs(t[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    n = np.cross(ref, t)
    return n / np.linalg.norm(n)


def _transportar(v: np.ndarray, t0: np.ndarray, t1: np.ndarray) -> np.ndarray:
    """Gira v pela rotação mínima que leva t0 em t1 (Rodrigues)."""
    eixo = np.cross(t0, t1)
    s, c = np.linalg.norm(eixo), float(np.dot(t0, t1))
    if s < 1e-12:
        return v
    k = eixo / s
    return v * c + np.cross(k, v) * s + k * np.dot(k, v) * (1.0 - c)


def tubo(b: b3.Barra3D, lados: int = LADOS, envolvente: bool = False) -> Malha:
    """Malha fechada do tubo da barra (raio nominal ou envolvente)."""
    if lados < 3:
        raise ValueError("o tubo precisa de 3 lados ou mais")
    r = b.diametro(envolvente) / 2000.0
    pts, fechado = _eixo(b)
    m = len(pts)
    dirs = [pts[(i + 1) % m] - pts[i] for i in range(m if fechado else m - 1)]
    dirs = [d / np.linalg.norm(d) for d in dirs]
    tang = []
    for i in range(m):
        if fechado:
            a, z = dirs[i - 1], dirs[i]
        else:
            a, z = dirs[max(i - 1, 0)], dirs[min(i, m - 2)]
        t = a + z
        tang.append(t / np.linalg.norm(t) if np.linalg.norm(t) > 1e-12 else z)
    n1 = _perpendicular(tang[0])
    ang = np.arange(lados) * (2.0 * math.pi / lados)
    cos, sen = np.cos(ang)[:, None], np.sin(ang)[:, None]
    aneis = []
    for i in range(m):
        if i:
            n1 = _transportar(n1, tang[i - 1], tang[i])
            n1 = n1 - tang[i] * np.dot(n1, tang[i])
            n1 /= np.linalg.norm(n1)
        n2 = np.cross(tang[i], n1)
        aneis.append(pts[i] + r * (cos * n1 + sen * n2))
    vertices = np.vstack(aneis)
    tri = []
    pares = m if fechado else m - 1
    for i in range(pares):
        a0, b0 = i * lados, ((i + 1) % m) * lados
        for j in range(lados):
            k = (j + 1) % lados
            tri += [(a0 + j, a0 + k, b0 + k), (a0 + j, b0 + k, b0 + j)]
    if not fechado:
        c0, c1 = len(vertices), len(vertices) + 1
        vertices = np.vstack([vertices, pts[0], pts[-1]])
        u = (m - 1) * lados
        for j in range(lados):
            k = (j + 1) % lados
            tri += [(c0, k, j), (c1, u + j, u + k)]
    return Malha(vertices, np.asarray(tri, dtype=np.int64).reshape(-1, 3), np.zeros((0, 2), dtype=np.int64))


# --- hospedeiro e marcador -------------------------------------------------------------------------------------------
def malha_hospedeiro(h) -> Malha:
    """Prisma do hospedeiro (`hospedeiro.Prisma`) em coordenadas globais, com as arestas de contorno; a malha de vista, como está."""
    if isinstance(h, hp.MalhaDeVista):
        return Malha(np.asarray(h.vertices, dtype=np.float64), np.asarray(h.triangulos, dtype=np.int64),
                     np.asarray(h.arestas, dtype=np.int64).reshape(-1, 2))
    contorno = [tuple(map(float, p)) for p in h.contorno]
    area2 = sum(contorno[i][0] * contorno[(i + 1) % len(contorno)][1] - contorno[(i + 1) % len(contorno)][0] *
                contorno[i][1] for i in range(len(contorno)))
    if area2 < 0:
        contorno.reverse()
    planta, tampa = triangular(contorno)
    n = len(planta)
    L = float(h.comprimento)
    base = [h.global_((p[0], p[1], 0.0)) for p in planta]
    topo = [h.global_((p[0], p[1], L)) for p in planta]
    vertices = np.asarray(base + topo, dtype=np.float64)
    tri = [(a, c, b) for a, b, c in tampa] + [(a + n, b + n, c + n) for a, b, c in tampa]
    for i in range(n):
        k = (i + 1) % n
        tri += [(i, k, k + n), (i, k + n, i + n)]
    arestas = [(i, (i + 1) % n) for i in range(n)] + [(i + n, (i + 1) % n + n) for i in range(n)] + \
              [(i, i + n) for i in range(n)]
    return Malha(vertices, np.asarray(tri, dtype=np.int64), np.asarray(arestas, dtype=np.int64))


def malha_marcador(ponto, tamanho: float = TAMANHO_MARCADOR) -> Malha:
    """Octaedro de meia diagonal `tamanho` centrado no ponto."""
    p = np.asarray(ponto, dtype=np.float64)
    e = np.eye(3) * tamanho
    vertices = np.vstack([p + e[0], p - e[0], p + e[1], p - e[1], p + e[2], p - e[2]])
    tri = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
    return Malha(vertices, np.asarray(tri, dtype=np.int64), np.zeros((0, 2), dtype=np.int64))


def _solido(id_: str, elemento_id: str, tipo: str, malha: Malha, cor, opacidade: float = 1.0) -> SolidoMalha:
    v = malha.vertices
    x0, y0, z0 = v.min(axis=0)
    x1, y1, z1 = v.max(axis=0)
    if x1 - x0 < 1e-9:
        x1 = x0 + 1e-6
    if y1 - y0 < 1e-9:
        y1 = y0 + 1e-6
    return SolidoMalha(id=id_, elemento_id=elemento_id, tipo=tipo, pavimento_id="", ocorrencia=0,
                       contorno=((float(x0), float(y0)), (float(x1), float(y0)), (float(x1), float(y1)),
                                 (float(x0), float(y1))), z0=float(z0), z1=float(z1),
                       vertices=tuple(map(tuple, v.tolist())), triangulos=tuple(map(tuple, malha.triangulos.tolist())),
                       arestas=tuple(map(tuple, malha.arestas.tolist())), cor=tuple(cor), opacidade=opacidade)


def _ponto(item) -> tuple:
    return tuple(float(x) for x in item.ponto)


def _severidade(item) -> str:
    return "grave" if isinstance(item, oc.NoVigaPilar) else item.severidade


def _cor_hospedeiro(h) -> tuple:
    papel = getattr(h, "papel", "")
    if papel == oc.ENCHIMENTO:
        return COR_ENCHIMENTO, OPACIDADE_ENCHIMENTO
    if papel == oc.PRE_MOLDADO:
        return COR_PRE_MOLDADO, OPACIDADE_PRE_MOLDADO
    return COR_HOSPEDEIRO, OPACIDADE_HOSPEDEIRO


# IU.F18 (06/12/2026): o sólido de cada barra e de cada hospedeiro, feito uma vez. A janela de ferros em 3D refaz a
# cena a cada troca de cor, opacidade ou grupo visível (e a montagem em segundo plano já os deixa prontos); a barra e
# o hospedeiro são imutáveis, guardados pelo id do objeto e conferidos com `is` (igualdade de dataclass trataria
# 0,0 e −0,0 como iguais). O sólido é imutável (SolidoMalha congelado): quem muda cor ou opacidade usa `replace`.
_SOLIDOS: dict = {}
_MAX_SOLIDOS = 20000


def _guardado(obj, fazer) -> SolidoMalha:
    par = _SOLIDOS.get(id(obj))
    if par is not None and par[0] is obj:
        return par[1]
    x = fazer()
    if len(_SOLIDOS) >= _MAX_SOLIDOS:
        _SOLIDOS.clear()
    _SOLIDOS[id(obj)] = (obj, x)
    return x


def solidos(barras, hospedeiros=(), itens=()) -> list[SolidoMalha]:
    """Sólidos da cena: um tubo por barra (elemento_id = id da barra), um prisma por hospedeiro
    (`hosp:<id>`) e um marcador por item verificado (`colisao:<índice>`, na ordem recebida)."""
    saida = [_guardado(b, lambda b=b: _solido(b.id, b.id, TIPO_BARRA, tubo(b), COR_BARRA)) for b in barras]
    saida += [_guardado(h, lambda h=h: _solido(PREFIXO_HOSPEDEIRO + h.id, PREFIXO_HOSPEDEIRO + h.id, TIPO_HOSPEDEIRO,
                                               malha_hospedeiro(h), *_cor_hospedeiro(h))) for h in hospedeiros]
    for k, item in enumerate(itens):
        item = item[0] if isinstance(item, tuple) else item
        saida.append(_solido(f"{PREFIXO_COLISAO}{k}", f"{PREFIXO_COLISAO}{k}", TIPO_COLISAO,
                             malha_marcador(_ponto(item)), CORES_SEVERIDADE.get(_severidade(item), (0.9, 0.1, 0.1))))
    return saida


# --- ir para colisão -------------------------------------------------------------------------------------------------
def ir_para(item, raio: float = RAIO_FOCO, direcao=(1.0, -1.0, 1.0)) -> tuple[Camera, CaixaCorte]:
    """Câmera em perspectiva com alvo no ponto do item, a 3·raio dele na `direcao`, e a caixa de corte de meio lado
    `raio` centrada no ponto (12.5: "ir para colisão" com corte automático)."""
    p = _ponto(item)
    d = np.asarray(direcao, dtype=np.float64)
    d /= np.linalg.norm(d)
    posicao = tuple(float(p[k] + 3.0 * raio * d[k]) for k in range(3))
    camera = Camera(alvo=p, posicao=posicao, cima=(0.0, 0.0, 1.0), ortogonal=False, escala_ortogonal=2.2 * raio)
    caixa = CaixaCorte(tuple(c - raio for c in p), tuple(c + raio for c in p))
    return camera, caixa


def barras_do_item(item) -> tuple:
    """IDs das barras envolvidas no item (as do cruzamento, no nó viga–pilar)."""
    if isinstance(item, oc.NoVigaPilar):
        return tuple(dict.fromkeys(i for par in item.cruzamentos for i in par))
    return tuple(item.ids)


# --- documento 2D → barras -------------------------------------------------------------------------------------------
def barras_do_documento(doc, origem=(0.0, 0.0, 0.0), eixo_u=(1.0, 0.0, 0.0), eixo_v=(0.0, 1.0, 0.0),
                        elemento: str | None = None) -> list[b3.Barra3D]:
    """Os ferros visíveis do documento no plano (u, v) → origem + u·eixo_u + v·eixo_v, um por objeto, com o ID do
    objeto (o elo da seleção 2D ↔ 3D). Ferro inválido para a curva (dobra de 180° num canto, trecho curto) fica fora."""
    saida = []
    for o in doc.visiveis():
        if o.ferro is None or o.ferro.esquematico or o.ferro.ampliacao != 1.0:
            continue      # P.3i (D-390): croqui esquemático ou em vista ampliada não está na posição real da peça
        b = b3.de_ferro(o.ferro, id=o.id, origem=origem, eixo_u=eixo_u, eixo_v=eixo_v, elemento=elemento)
        try:
            b3.curva(b)
        except ValueError:
            continue
        saida.append(b)
    return saida


@dataclass(frozen=True)
class PlanoDocumento:
    """Onde o documento 2D fica no espaço: (u, v) → origem + u·eixo_u + v·eixo_v (eixos unitários e ortogonais)."""
    origem: tuple = (0.0, 0.0, 0.0)
    eixo_u: tuple = (1.0, 0.0, 0.0)
    eixo_v: tuple = (0.0, 1.0, 0.0)

    def para_2d(self, p) -> tuple[float, float, float]:
        """(u, v, fora do plano) do ponto 3D."""
        o, eu, ev = (np.asarray(x, dtype=np.float64) for x in (self.origem, self.eixo_u, self.eixo_v))
        eu, ev = eu / np.linalg.norm(eu), ev / np.linalg.norm(ev)
        d = np.asarray(p, dtype=np.float64) - o
        u, v = float(d @ eu), float(d @ ev)
        return u, v, float(np.linalg.norm(d - u * eu - v * ev))


def diferenca_no_documento(doc, plano: PlanoDocumento, proposta):
    """P.4e2: a proposta aceita no 3D (barra antes → depois) como comando do documento 2D, para entrar no desfazer do
    editor: a barra toda deslocada no plano vira `mover` (leva a faixa junto); outra mudança no plano, `editar_ferro`
    com os pontos novos. Recusa (`ComandoRecusado`) mudança para fora do plano do documento, que o desenho 2D não
    representa, e barra que não é de um objeto do documento. Várias barras mudadas viram um comando só."""
    from estructo.desenho import comandos_documento as cd
    ids = {o.id for o in doc.objetos if o.ferro is not None}
    difs = []
    for antes, depois in proposta.mudancas:
        if antes.id not in ids:
            raise cd.ComandoRecusado(f"a barra {antes.id} não é um ferro deste documento")
        pa = [plano.para_2d(p) for p in antes.pontos]
        pd = [plano.para_2d(p) for p in depois.pontos]
        if any(q[2] > 1e-6 for q in pd):
            raise cd.ComandoRecusado("a proposta tira a barra do plano do desenho; resolva no detalhe do elemento")
        deltas = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(pa, pd)]
        if len(pa) == len(pd) and all(math.dist(d, deltas[0]) <= 1e-9 for d in deltas):
            difs.append(cd.mover(doc, [antes.id], *deltas[0]))
        else:
            difs.append(cd.editar_ferro(doc, antes.id, pontos=[(q[0], q[1]) for q in pd]))
    alterados = tuple(e for d in difs for e in d.alterados)
    if not alterados:
        raise cd.ComandoRecusado("a proposta não muda nenhuma barra")
    # várias barras (descer os negativos de uma viga): um comando só, um passo do desfazer
    return cd.DiferencaDocumento(f"Colisão: {proposta.descricao}", doc.id,
                                 alterados=alterados)
