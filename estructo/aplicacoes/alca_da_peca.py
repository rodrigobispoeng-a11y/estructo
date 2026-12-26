"""PRE.23g (D-4100): a alça de içamento da viga e do pilar pré-moldados, em barra lisa A36: cálculo, detalhe e notas da prancha. Sem Qt.

Duas alças iguais por peça, nos lugares da fôrma, com o laço ao longo dela. Na viga ficam na face de cima; no pilar, na face da fôrma que mostra
as alças, porque ele é içado deitado (o levantamento é pelo furo). A mais carregada dimensiona as duas. A conta de cada alça é a de
`concreto.alca_icamento`, a mesma do painel π.
"""
from __future__ import annotations

import itertools
import math

from estructo.aplicacoes import peca_pre_moldada_desenho as pd
from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.concreto import alca_icamento as ai
from estructo.desenho.ferros import texto_bitola
from estructo.geometria import consolo_na_peca as cnp
from estructo.geometria import secoes_pecas as sp
from estructo.geometria import vista_3d_peca as v3
from estructo.geometria.poligonos import distancia_ponto_segmento

ALCAS = 2
TOL = 1e-6
ENTRE_AS_BARRAS = 0.002                 # m, do grampo ou da barra à perna, no pilar
CONCRETO_NO_FURO = 0.02                 # m, do furo ou da bainha à perna
PASSO = 0.005                           # m, dos desvios para o lado


# --- cálculo --------------------------------------------------------------------------------------------------------
def da_viga(peca, armada, angulo: float) -> tuple[ai.Alca | None, str]:
    """(alça, por que não há). `armada`: a `vigas.peca_unica.VigaArmada`."""
    d, L = armada.dados, peca.comprimento
    topo = max(b.prof for b in armada.baixo.barras) / 100.0 + armada.baixo.phi / 2000.0
    fck = min(d.fck_saque, d.fck_levantamento or d.fck_saque)
    dentes = [x[0] if x else 0.0 for x in peca.dentes]
    if any(t.secao == sp.CALHA for t in peca.trechos):
        return None, "na seção calha, a alça não tem altura para se ancorar: usar dispositivo de içamento do fabricante"
    try:
        livre = _ate_o_pino(peca, d.alca)
        a = _da_peca(peca, d.alca, _inteira(ai.descida(d.secao.h, topo)), fck, angulo, max(dentes), livre)
    except ai.SemAlca as erro:
        return None, str(erro)
    if not all(_cabe(peca, a, s, d.cobrimento) for s in (d.alca, L - d.alca)):
        return None, "embaixo dela a peça é mais estreita que a alça e os cobrimentos: usar dispositivo de içamento do fabricante"
    return a, ""


def _ate_o_pino(peca, alca: float) -> float:
    """m, da alça da viga ao furo do pino do consolo mais perto dela que cairia nas pernas."""
    livre = math.inf
    for s in (alca, peca.comprimento - alca):
        u = v3.lugar_da_alca(peca, next(t for t in peca.trechos if t.s0 - TOL <= s <= t.s1 + TOL))
        for onde, lado, diametro in peca.furos_pino:
            if abs(lado - u) < diametro / 2 + CONCRETO_NO_FURO + ai.BITOLAS[-1] / 2000.0:
                livre = min(livre, abs(onde - s) - diametro / 2 - CONCRETO_NO_FURO)
    return livre


def do_pilar(peca, saque, levantamento, cobrimento: float, arranjo, recuo_mm: float, angulo: float) -> tuple[ai.Alca | None, str, float]:
    """(alça, por que não há, m do meio da face a cada uma: a de baixo para +u e a de cima para −u). `saque`, `levantamento`: as
    `pilares.peca_unica.Fase`, com as alças e o furo; `recuo_mm`: a bitola do estribo que recua as barras."""
    t, alca = peca.trechos[0], saque.apoio
    topo = cobrimento + (recuo_mm + arranjo.bitola_mm) / 1000.0
    desce = _entre_os_grampos(_inteira(ai.descida(t.h, topo)), t.b, t.h, cobrimento, arranjo, recuo_mm)
    tubos = _tubos(peca, levantamento.apoio)

    def lugar(tubos):
        """(alça, desvio), ou None: a perna inteira ou, sem lugar ao lado, uma barra mais grossa que pare antes do tubo mais longe que der."""
        perto = {round(abs(s - onde) - d / 2 - CONCRETO_NO_FURO, 6) for s in (alca, peca.comprimento - alca) for onde, _e, _x, d, _n in tubos}
        for ate in (math.inf, *sorted(perto, reverse=True)):
            try:
                a = _da_peca(peca, alca, desce, saque.fck, angulo, ate=ate)
            except ai.SemAlca:
                if ate == math.inf:
                    raise
                return None
            fora = _entre_os_tubos(a, peca, alca, tubos, cobrimento, arranjo, recuo_mm)
            if fora is not None:
                return a, fora
        return None
    try:
        achado = lugar(tubos)
    except ai.SemAlca as erro:
        return None, str(erro), 0.0
    if achado is None:                                  # o nome de quem, sozinho, impede; sem um só, os dois
        nomes = list(dict.fromkeys(n for *_r, n in tubos))
        nome = next((n for n in nomes if lugar([x for x in tubos if x[-1] != n])), " e ".join(nomes))
        return None, f"as pernas dela encontram {nome}: mude a distância da alça nos critérios", 0.0
    a, fora = achado
    for c in cnp.do_pilar(peca):
        u0, u1 = c.na_vista("u")
        meio, meia = (t.u0 + t.u1) / 2, abs(fora) + a.phi / 2000.0
        na_face = min(v for _u, v in c.planta) < t.v0 - TOL and u0 < meio + meia and u1 > meio - meia
        if na_face and any(c.base < s + a.alcance and c.topo > s - a.alcance for s in (alca, peca.comprimento - alca)):
            return None, f"um consolo ocupa o lugar dela, a {round(alca * 100)} cm da ponta: mude a distância da alça nos critérios ou a face do consolo", 0.0
    return a, "", fora


def _tubos(peca, furo: float) -> list[tuple]:
    """[(s, eixo da seção que segue, posição no outro, diâmetro, nome)] do que atravessa o pilar: o furo de levantamento e as bainhas da capa."""
    t = peca.trechos[0]
    return [(peca.comprimento - furo, "v", (t.u0 + t.u1) / 2, pd.FURO, "o furo de levantamento"),
            *((*b, "as bainhas da armadura da capa") for b in peca.bainhas)]


def _entre_os_tubos(a: ai.Alca, peca, alca: float, tubos, cobrimento: float, arranjo, recuo_mm: float) -> float | None:
    """m, do meio da face às alças: 0 se nada atravessa as pernas, ou o menor desvio que passa ao lado dos `tubos` e entre as barras da face e
    os grampos delas; None sem lugar."""
    t, folga = peca.trechos[0], a.phi / 2000.0 + CONCRETO_NO_FURO
    meio, laterais = (t.u0 + t.u1) / 2, []             # (u do meio, sinal da alça, distância livre)
    for s, sinal in ((alca, 1.0), (peca.comprimento - alca, -1.0)):
        for onde, eixo, posicao, d, _nome in tubos:
            if abs(onde - s) >= a.alcance + d / 2 + CONCRETO_NO_FURO - TOL:
                continue
            if eixo == "v":
                laterais.append((posicao - meio, sinal, d / 2 + folga))
                continue
            q = abs(onde - s), t.v0 - posicao           # de lado, a bainha é um ponto no plano da alça
            linha = ai.metade(a, 1.0)
            if min(distancia_ponto_segmento(q, m, n) for m, n in itertools.pairwise(linha)) < d / 2 + folga:
                return None
    f, ft, meia = arranjo.bitola_mm / 1000.0, recuo_mm / 1000.0, a.phi / 2000.0 + ENTRE_AS_BARRAS
    n_x = 4 + 2 * max(arranjo.nx - 2, 0)
    da_face = {abs(q.x) for q in arranjo.barras(t.b, t.h, cobrimento=cobrimento, estribo_mm=recuo_mm)[:n_x]}

    def livre(v):
        return all(abs(sinal * v - u) >= d - TOL for u, sinal, d in laterais)
    if livre(0.0):
        return 0.0
    lugares = (sinal * k * PASSO for k in range(1, math.floor(max(da_face) / PASSO) + 1) for sinal in (1.0, -1.0))
    return next((round(v, 4) for v in lugares if livre(v) and all(not x - 1.5 * f - ft - meia < abs(v) < x + f / 2 + meia for x in da_face)), None)


def _da_peca(peca, alca: float, desce: float, fck: float, angulo: float, dente: float = 0.0, ate: float = math.inf) -> ai.Alca:
    """`ate`: m, até onde o gancho pode ir por causa do furo."""
    L = peca.comprimento
    carga = ai.carga_da_alca(peca.peso, L, alca, v3.centro_de_gravidade(peca)[0])
    return ai.dimensionar(carga, fck, angulo, desce, min(alca - dente - ai.ATE_A_PONTA, L / 2.0 - alca, ate))


def _cabe(peca, a: ai.Alca, s: float, cobrimento: float) -> bool:
    """A alça a `s` da ponta fica dentro do concreto, com o cobrimento dos dois lados, da face de cima às pernas deitadas?"""
    from shapely.geometry import LineString, Polygon
    aqui = next(t for t in peca.trechos if t.s0 - TOL <= s <= t.s1 + TOL)
    u, r = v3.lugar_da_alca(peca, aqui), cobrimento + a.phi / 2000.0
    perna = LineString([(u, aqui.v1 - a.desce), (u, aqui.v1 - r - TOL)])
    return all(Polygon(t.poligono).buffer(TOL - r, join_style=2).covers(perna) for t in peca.trechos
               if t.s0 < s + a.alcance - TOL and t.s1 > s - a.alcance + TOL)


def _entre_os_grampos(desce: float, b: float, h: float, cobrimento: float, arranjo, recuo_mm: float) -> float:
    """m: a perna deitada sobe o preciso para não cair num grampo das barras das faces laterais, que a cruza."""
    f, ft, meia = arranjo.bitola_mm / 1000.0, recuo_mm / 1000.0, ai.BITOLAS[-1] / 2000.0 + ENTRE_AS_BARRAS
    n_x = 4 + 2 * max(arranjo.nx - 2, 0)
    alturas = sorted({round(h / 2 + q.y, 6) for q in arranjo.barras(b, h, cobrimento=cobrimento, estribo_mm=recuo_mm)[n_x:]})
    fundo = h - desce
    for y in alturas:                                   # o grampo abraça a barra, ou as duas do traspasse, do lado do meio da seção
        dentro = 1.5 * f + ft
        de, ate = y - (dentro if y > h / 2 - TOL else ft / 2), y + (dentro if y < h / 2 + TOL else ft / 2)
        if de - meia < fundo < ate + meia:
            fundo = ate + meia
    return _inteira(h - fundo) if fundo < h / 2 else desce


def _inteira(v: float) -> float:
    """m, em centímetros inteiros para menos: a perna sobe."""
    return math.floor(v * 100.0 + 1e-6) / 100.0


# --- prancha --------------------------------------------------------------------------------------------------------
def detalhe(d, a: ai.Alca, altura: float, x0: float, topo: float) -> tuple[float, float]:
    """A alça de lado na peça de `altura`, na escala da seção, com o título em `topo` e a esquerda em `x0` (cm de papel); (direita, fundo)."""
    meia_largura = d.sec(a.abertura / 2 + a.perna + 0.10)
    x = x0 + 1.4 + meia_largura
    base = topo - pd.SUBTITULO_MM / 10.0 - 0.45 - d.sec(altura + ai.FORA)

    def p(u, v):
        return x + d.sec(u), base + d.sec(v)
    titulo = f"ALÇA {ALCAS}X"
    d.texto(pdt.N_INDICACAO, titulo, (x0, topo - pd.SUBTITULO_MM / 10.0), pd.SUBTITULO_MM / 10.0)
    for v in (0.0, altura):
        d.linha(pd.N_SECAO, (x - meia_largura, base + d.sec(v)), (x + meia_largura, base + d.sec(v)))
    for lado in (-1.0, 1.0):
        d.poli(pd.N_ALCA, [p(u, altura + v) for u, v in ai.metade(a, lado)])
    esquerda = x - meia_largura
    niveis = [base + d.sec(altura + v) for v in (-a.desce, 0.0, ai.FORA)]
    for (y0, y1), medida in zip(zip(niveis, niveis[1:]), (a.desce, ai.FORA)):
        d.cota((esquerda, y0), (esquerda, y1), (-1.0, 0.0), _cm(medida))
    for lado in (-1.0, 1.0):
        q0, q1 = sorted((lado * a.abertura / 2, lado * (a.abertura / 2 + a.perna)))
        d.cota((p(q0, 0.0)[0], base), (p(q1, 0.0)[0], base), (0.0, -1.0), _cm(a.perna))
    texto, fundo = f"ø {texto_bitola(a.phi)} A36 C={math.ceil(a.comprimento * 100 - 1e-6)}", base - 0.95
    d.texto(pdt.N_TEXTOS, texto, (x - pdt.largura(texto) / 2, fundo), pdt.T)
    return x + meia_largura, fundo


def notas(a: ai.Alca | None, motivo: str, onde: str, cabos: str = "", depois: str = "da montagem") -> list[str]:
    """As linhas da prancha. `cabos`: como içar; sem ele, pelo ângulo da conta. Vazias quando ninguém dimensionou."""
    if a is None:
        return [f"Alça NÃO DIMENSIONADA: {motivo}"] if motivo else []
    return [f"Alça: {ALCAS} ø {texto_bitola(a.phi)} em aço liso A36, {onde}; não usar CA-25, CA-50 ou CA-60",
            f"{cabos or f'Içar com os cabos a {_n(a.angulo)}° ou mais da peça'}; cortar as alças depois {depois}"]


def aviso(motivo: str) -> list[str]:
    return [f"sem alça de barra lisa: {motivo}"] if motivo else []


def _n(v: float) -> str:
    return f"{v:.1f}".replace(".", ",").removesuffix(",0")


def _cm(v: float) -> str:
    return _n(v * 100.0)
