"""PRE.23g (D-4100): a alça de içamento da viga e do pilar pré-moldados, em barra lisa A36: cálculo, detalhe e notas da prancha. Sem Qt.

Duas alças iguais por peça, nos lugares da fôrma, com o laço ao longo dela. Na viga ficam na face de cima; no pilar, na face da fôrma que mostra
as alças, porque ele é içado deitado (o levantamento é pelo furo). A mais carregada dimensiona as duas. A conta de cada alça é a de
`concreto.alca_icamento`, a mesma do painel π.
"""
from __future__ import annotations

import math

from estructo.aplicacoes import peca_pre_moldada_desenho as pd
from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.concreto import alca_icamento as ai
from estructo.desenho.ferros import texto_bitola
from estructo.geometria import consolo_na_peca as cnp
from estructo.geometria import secoes_pecas as sp
from estructo.geometria import vista_3d_peca as v3

ALCAS = 2
TOL = 1e-6
ENTRE_AS_BARRAS = 0.002                 # m, do grampo ou da barra à perna, no pilar
CONCRETO_NO_FURO = 0.02                 # m, do furo de levantamento à perna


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
        a = _da_peca(peca, d.alca, ai.descida(d.secao.h, topo), fck, angulo, max(dentes))
    except ai.SemAlca as erro:
        return None, str(erro)
    if not all(_cabe(peca, a, s, d.cobrimento) for s in (d.alca, L - d.alca)):
        return None, "embaixo dela a peça é mais estreita que a alça e os cobrimentos: usar dispositivo de içamento do fabricante"
    return a, ""


def do_pilar(peca, saque, levantamento, cobrimento: float, arranjo, recuo_mm: float, angulo: float) -> tuple[ai.Alca | None, str, float]:
    """(alça, por que não há, m do meio da face a cada uma). `saque`, `levantamento`: as `pilares.peca_unica.Fase`, com as alças e o furo;
    `recuo_mm`: a bitola do estribo que recua as barras."""
    t, alca = peca.trechos[0], saque.apoio
    topo = cobrimento + (recuo_mm + arranjo.bitola_mm) / 1000.0
    desce = _entre_os_grampos(ai.descida(t.h, topo), t.b, t.h, cobrimento, arranjo, recuo_mm)
    ate_o_furo, fora = abs(levantamento.apoio - alca) - pd.FURO / 2 - CONCRETO_NO_FURO, 0.0
    try:
        a = _da_peca(peca, alca, desce, saque.fck, angulo)
        if a.alcance > ate_o_furo:                      # o furo atravessa o meio da face: as alças passam ao lado dele, uma para cada lado
            fora = _ao_lado_do_furo(a.phi, t.b, t.h, cobrimento, arranjo, recuo_mm)
            if fora is None:
                a, fora = _da_peca(peca, alca, desce, saque.fck, angulo, ate=ate_o_furo), 0.0
    except ai.SemAlca as erro:
        return None, str(erro) if fora is not None else "o furo de levantamento fica no caminho das pernas dela, e não há largura para desviar: afaste um do outro nos critérios", 0.0
    for c in cnp.do_pilar(peca):
        u0, u1 = c.na_vista("u")
        meio, meia = (t.u0 + t.u1) / 2, fora + a.phi / 2000.0
        na_face = min(v for _u, v in c.planta) < t.v0 - TOL and u0 < meio + meia and u1 > meio - meia
        if na_face and any(c.base < s + a.alcance and c.topo > s - a.alcance for s in (alca, peca.comprimento - alca)):
            return None, f"um consolo ocupa o lugar dela, a {round(alca * 100)} cm da ponta: mude a distância da alça nos critérios ou a face do consolo", 0.0
    return a, "", fora


def _ao_lado_do_furo(phi: float, b: float, h: float, cobrimento: float, arranjo, recuo_mm: float) -> float | None:
    """m, do meio da face à alça que passa ao lado do furo de levantamento e entre as barras da face e os grampos delas."""
    f, ft, meia = arranjo.bitola_mm / 1000.0, recuo_mm / 1000.0, phi / 2000.0 + ENTRE_AS_BARRAS
    n_x = 4 + 2 * max(arranjo.nx - 2, 0)
    da_face = {abs(q.x) for q in arranjo.barras(b, h, cobrimento=cobrimento, estribo_mm=recuo_mm)[:n_x]}
    menor = math.ceil((pd.FURO / 2 + CONCRETO_NO_FURO + phi / 2000.0) / 0.005 - TOL)
    lugares = (k * 0.005 for k in range(menor, math.floor((b / 2 - cobrimento) / 0.005)))
    return next((v for v in lugares if v < max(da_face) and all(not x - 1.5 * f - ft - meia < v < x + f / 2 + meia for x in da_face)), None)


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
    return h - fundo if fundo < h / 2 else desce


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
