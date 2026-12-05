"""Chamadas e cotas do estilo «Detalhe BIM» nos ferros em 3D (pedido do Eng. Rodrigo de 30/11/2026 e 01/12/2026: as
imagens de BIM de referência têm as chamadas «ø@esp» das posições e as cotas presas ao modelo). Sem Qt.

- Chamada: uma por posição (marca N) de cada elemento: «40 N3 ø6,3 c/15» (quantidade, posição, bitola em mm e
  espaçamento em cm, como nas chamadas do 2D) ou «3 N1 ø16» (sem espaçamento uniforme). A âncora é o meio do trecho
  reto mais longo da barra do meio do grupo, então a chamada acompanha o modelo na órbita e no zoom.
- Espaçamento: as barras do grupo ordenadas pela direção em que os centros mais se afastam; espaçamento = mediana das
  distâncias entre centros vizinhos, só quando elas são uniformes (todas a menos de 10 % da mediana) e há 3 barras ou
  mais (critério de exibição, não de norma).
- Cota: as três medidas de cada peça de concreto (prisma): comprimento ao longo do eixo da extrusão e as duas medidas
  da seção, em cm, com a linha de cota afastada da peça (`AFASTAMENTO_COTA`) e as linhas de chamada até ela.
- Na tela (px, y para cima), `dispor_chamadas` põe os textos em colunas à esquerda e à direita do modelo, um abaixo do
  outro sem se cruzar, com o chamamento da âncora até o sublinhado do texto (texto afastado das linhas: regra geral do
  escritório de 22/11/2026); `cota_na_tela` dá os traços da cota (linha, chamadas e traços oblíquos a 45° nas pontas,
  NBR 10126 / NBR 12298 como no 2D) e o texto paralelo à linha, legível (nunca de cabeça para baixo).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.colisao import barra3d as b3

TOLERANCIA_UNIFORME = 0.10          # 10 % da mediana: espaçamento «uniforme» para mostrar o c/
AFASTAMENTO_COTA = 0.20             # m: linha de cota afastada da face da peça
FOLGA_CHAMADA_COTA = 0.03           # m: a linha de chamada começa afastada da peça e passa da linha de cota


@dataclass(frozen=True)
class Chamada3D:
    texto: str
    ancora: tuple                   # (x, y, z) m, no eixo da barra
    elemento: str = ""
    marca: int | None = None
    posicao: tuple | None = None    # (x, y, z) m: onde o usuário pôs o texto (chamada manual); None = automática
    vinculo: str = ""               # tag viva do Detalhe BIM (`tag_inteligente.vinculo_elemento`); "" = texto fixo


@dataclass(frozen=True)
class Cota3D:
    a: tuple                        # ponto medido na peça (m)
    b: tuple
    deslocamento: tuple             # vetor (m) da peça até a linha de cota
    texto: str
    peca: str = ""

    @property
    def linha(self) -> tuple[tuple, tuple]:
        d = self.deslocamento
        return (tuple(self.a[k] + d[k] for k in range(3)), tuple(self.b[k] + d[k] for k in range(3)))

    def chamadas(self) -> list[tuple[tuple, tuple]]:
        """As duas linhas de chamada: da peça (com folga) até um pouco além da linha de cota."""
        n = math.sqrt(sum(c * c for c in self.deslocamento)) or 1.0
        u = tuple(c / n for c in self.deslocamento)
        saida = []
        for p in (self.a, self.b):
            saida.append((tuple(p[k] + FOLGA_CHAMADA_COTA * u[k] for k in range(3)),
                          tuple(p[k] + (n + FOLGA_CHAMADA_COTA) * u[k] for k in range(3))))
        return saida


# --- números -------------------------------------------------------------------------------------------------------
def _num(v: float) -> str:
    return f"{v:g}".replace(".", ",")


def texto_cm(m: float) -> str:
    """Medida em cm, inteira quando é (448), senão com uma casa (12,5)."""
    cm = round(m * 100.0, 1)
    return str(int(round(cm))) if abs(cm - round(cm)) < 1e-6 else _num(cm)


# --- chamadas ------------------------------------------------------------------------------------------------------
def _centro(b: b3.Barra3D) -> tuple:
    pts = b.pontos
    return tuple(sum(p[k] for p in pts) / len(pts) for k in range(3))


def _meio_do_maior_reto(b: b3.Barra3D) -> tuple:
    pts = list(b.pontos) + ([b.pontos[0]] if b.fechada else [])
    i = max(range(len(pts) - 1), key=lambda j: math.dist(pts[j], pts[j + 1]))
    return tuple((pts[i][k] + pts[i + 1][k]) / 2 for k in range(3))


def _chave(b: b3.Barra3D):
    if b.marca is not None:
        return (b.elemento or "", b.marca)
    return (b.elemento or "", None, b.bitola, b.papel, round(b3.comprimento_desenvolvido(b), 2))


def espacamento(barras) -> float | None:
    """m: o espaçamento uniforme entre os centros das barras (mediana das distâncias vizinhas na direção em que os
    centros mais se afastam); None com menos de 3 barras ou distâncias desiguais."""
    if len(barras) < 3:
        return None
    centros = [_centro(b) for b in barras]
    a, b = max(((p, q) for i, p in enumerate(centros) for q in centros[i + 1:]), key=lambda pq: math.dist(*pq))
    n = math.dist(a, b)
    if n < 1e-9:
        return None
    d = tuple((b[k] - a[k]) / n for k in range(3))
    s = sorted(sum((c[k] - a[k]) * d[k] for k in range(3)) for c in centros)
    passos = [s[i + 1] - s[i] for i in range(len(s) - 1)]
    med = sorted(passos)[len(passos) // 2]
    if med < 1e-6 or any(abs(p - med) > TOLERANCIA_UNIFORME * med for p in passos):
        return None
    return med


def ordenadas(barras) -> list:
    """As barras na ordem em que se repetem (pela direção em que os centros mais se afastam)."""
    if len(barras) < 2:
        return list(barras)
    centros = [_centro(b) for b in barras]
    i, j = max(((i, j) for i in range(len(centros)) for j in range(i + 1, len(centros))),
               key=lambda ij: math.dist(centros[ij[0]], centros[ij[1]]))
    a, b = centros[i], centros[j]
    return [x for _s, x in sorted(((sum((c[k] - a[k]) * (b[k] - a[k]) for k in range(3)), x)
                                   for c, x in zip(centros, barras)), key=lambda t: t[0])]


def texto_da_chamada(barras) -> str:
    """«40 N3 ø6,3 c/15» ou «3 N1 ø16» (sem a marca: «3 ø16»)."""
    b0 = barras[0]
    partes = [str(len(barras))]
    if b0.marca is not None:
        partes.append(f"N{b0.marca}")
    partes.append(f"ø{_num(b0.bitola)}")
    s = espacamento(barras)
    if s is not None:
        partes.append(f"c/{texto_cm(s)}")
    return " ".join(partes)


def chamadas(barras) -> list[Chamada3D]:
    """Uma chamada por posição de cada elemento, na ordem das marcas."""
    grupos: dict = {}
    for b in barras:
        grupos.setdefault(_chave(b), []).append(b)
    saida = []
    for chave, grupo in grupos.items():
        meio = ordenadas(grupo)[len(grupo) // 2]
        saida.append(Chamada3D(texto_da_chamada(grupo), _meio_do_maior_reto(meio), chave[0], grupo[0].marca))
    saida.sort(key=lambda c: (c.elemento, c.marca if c.marca is not None else 10 ** 6, c.texto))
    return saida


def chamada_da_barra(barras, barra_id: str, posicao=None) -> Chamada3D | None:
    """Chamada manual (Eng. Rodrigo, 01/12/2026: «só manual»): a posição da barra clicada, com o texto do grupo todo
    («28 N2 ø5 c/12») e a âncora no meio do maior reto da barra clicada; `posicao` = onde vai o texto."""
    b = next((x for x in barras if x.id == barra_id), None)
    if b is None:
        return None
    grupo = [x for x in barras if _chave(x) == _chave(b)]
    return Chamada3D(texto_da_chamada(grupo), _meio_do_maior_reto(b), b.elemento or "", b.marca,
                     tuple(posicao) if posicao is not None else None)


# --- cotas ---------------------------------------------------------------------------------------------------------
def cotas_da_peca(h) -> list[Cota3D]:
    """As três medidas do prisma `h` (colisao.hospedeiro.Prisma): comprimento (eixo w) e as medidas u e v da seção, nas
    arestas de menor u e menor v, com a linha de cota afastada para fora (−u, −v)."""
    us = [p[0] for p in h.contorno]
    vs = [p[1] for p in h.contorno]
    u0, u1, v0, v1, L = min(us), max(us), min(vs), max(vs), h.comprimento
    u, v, _w = h.base
    e = AFASTAMENTO_COTA

    def fora(du, dv):
        return tuple(du * u[k] + dv * v[k] for k in range(3))
    g = h.global_
    return [
        Cota3D(g((u0, v0, 0.0)), g((u0, v0, L)), fora(-e, -e), texto_cm(L), h.id),
        Cota3D(g((u0, v0, 0.0)), g((u1, v0, 0.0)), fora(0.0, -e), texto_cm(u1 - u0), h.id),
        Cota3D(g((u0, v0, 0.0)), g((u0, v1, 0.0)), fora(-e, 0.0), texto_cm(v1 - v0), h.id),
    ]


def cotas(hospedeiros) -> list[Cota3D]:
    saida = []
    for h in hospedeiros:
        if hasattr(h, "contorno") and hasattr(h, "comprimento"):
            saida += cotas_da_peca(h)
    return saida


def cota_manual(a, b, p, texto: str | None = None) -> Cota3D | None:
    """Cota de três cliques (Detalhe BIM, Eng. Rodrigo 01/12/2026): mede de `a` a `b`; a linha de cota passa por `p`
    (o afastamento é a parte de p − a perpendicular a a→b). None se a = b."""
    ab = tuple(b[k] - a[k] for k in range(3))
    n2 = sum(c * c for c in ab)
    if n2 < 1e-12:
        return None
    ap = tuple(p[k] - a[k] for k in range(3))
    t = sum(ap[k] * ab[k] for k in range(3)) / n2
    d = tuple(ap[k] - t * ab[k] for k in range(3))
    return Cota3D(tuple(a), tuple(b), d, texto if texto is not None else texto_cm(math.sqrt(n2)))


# --- tela (px, y para cima) ----------------------------------------------------------------------------------------
@dataclass(frozen=True)
class ChamadaNaTela:
    texto_origem: tuple             # canto inferior esquerdo da base do texto (px)
    linha: tuple                    # polilinha: âncora → cotovelo → fim do sublinhado


def dispor_chamadas(ancoras, larguras, caixa, altura: float, folga: float = 12.0,
                    entrelinha: float = 1.9, largura_tela: float | None = None) -> list[ChamadaNaTela]:
    """Os textos das chamadas em duas colunas, à esquerda e à direita da `caixa` (x0, y0, x1, y1) do modelo na tela: o
    lado é o da âncora em relação ao meio da caixa; em cada coluna, de cima para baixo na ordem das âncoras, a base de
    cada texto fica na altura da âncora, empurrada para baixo o bastante para não encostar no texto de cima (passo de
    `entrelinha` × altura). O sublinhado do texto fica `0,4 · altura` abaixo da base (texto afastado da linha). Com
    `largura_tela`, o texto não sai da janela: a coluna encosta na borda (afastada `folga`)."""
    x0, _y0, x1, _y1 = caixa
    meio = (x0 + x1) / 2
    passo = entrelinha * altura
    saida: list[ChamadaNaTela | None] = [None] * len(ancoras)
    for direita in (False, True):
        ids = [i for i, a in enumerate(ancoras) if (a[0] >= meio) == direita]
        ids.sort(key=lambda i: -ancoras[i][1])
        y_ant = math.inf
        for i in ids:
            ax, ay = ancoras[i]
            y = min(ay, y_ant - passo)                  # a linha do sublinhado
            y_ant = y
            w = larguras[i]
            if direita:
                xa = x1 + folga
                if largura_tela is not None:
                    xa = max(min(xa, largura_tela - folga - w), ax + folga)
                xb = xa + w
                perto, longe = xa, xb
            else:
                xa = x0 - folga - w
                if largura_tela is not None:
                    xa = min(max(xa, folga), ax - folga - w)
                xb = xa + w
                perto, longe = xb, xa
            base = (xa, y + 0.4 * altura)
            saida[i] = ChamadaNaTela(base, ((ax, ay), (perto, y), (longe, y)))
    return saida  # type: ignore[return-value]


def chamada_na_tela(ancora, posicao, largura: float, altura: float) -> ChamadaNaTela:
    """Chamada manual na tela: a linha vai da âncora ao ponto escolhido e o sublinhado segue dele para o lado oposto ao
    da âncora (o texto nunca passa por cima da linha de chamada), com o texto `0,4 · altura` acima do sublinhado."""
    ax, ay = ancora
    px, py = posicao
    fim = px + largura if px >= ax else px - largura
    xa = min(px, fim)
    return ChamadaNaTela((xa, py + 0.4 * altura), ((ax, ay), (px, py), (fim, py)))


def caixa_do_texto(c: ChamadaNaTela, largura: float, altura: float) -> tuple[float, float, float, float]:
    """Retângulo (px) do texto com o sublinhado, para escolher a chamada pelo clique."""
    x0, y0 = c.texto_origem
    return (x0, c.linha[-1][1] - 0.2 * altura, x0 + largura, y0 + 1.2 * altura)


@dataclass(frozen=True)
class CotaNaTela:
    tracos: tuple                   # polilinhas (px)
    texto_origem: tuple             # início da base do texto (px)
    angulo: float                   # rad, do texto (−90°, 90°]


def cota_na_tela(a, b, chamadas_tela, largura_texto: float, altura: float, tique: float | None = None) -> CotaNaTela:
    """A cota na tela: linha a–b, linhas de chamada, traços oblíquos a 45° nas pontas e o texto paralelo à linha, no
    meio, afastado dela `0,5 · altura` para o lado de cima (legível: o ângulo fica em (−90°, 90°])."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy)
    ang = math.atan2(dy, dx) if n > 1e-9 else 0.0
    if ang > math.pi / 2 + 1e-9 or ang <= -math.pi / 2 + 1e-9:
        ang += math.pi if ang <= 0 else -math.pi
    c, s = math.cos(ang), math.sin(ang)
    t = (tique if tique is not None else 0.6 * altura) / 2
    # o tique a 45° da linha (sentido anti-horário a partir da direção do texto)
    k = (c * math.cos(math.pi / 4) - s * math.sin(math.pi / 4), s * math.cos(math.pi / 4) + c * math.sin(math.pi / 4))
    tracos = [(tuple(a), tuple(b)), *[tuple(map(tuple, ch)) for ch in chamadas_tela]]
    for p in (a, b):
        tracos.append(((p[0] - t * k[0], p[1] - t * k[1]), (p[0] + t * k[0], p[1] + t * k[1])))
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    nx, ny = -s, c                                    # normal «para cima» do texto
    afast = 0.5 * altura
    origem = (mx - c * largura_texto / 2 + nx * afast, my - s * largura_texto / 2 + ny * afast)
    return CotaNaTela(tuple(tracos), origem, ang)


def girar_tracos(polis, origem, angulo: float):
    """As polilinhas do texto (base em y = 0) giradas de `angulo` e levadas à `origem`."""
    c, s = math.cos(angulo), math.sin(angulo)
    return [[(origem[0] + x * c - y * s, origem[1] + x * s + y * c) for x, y in pl] for pl in polis]
