"""AS.4c: verificação do perfil curvo (D-3505). Oráculos: soluções fechadas de Timoshenko e Gere refeitas aqui, integrais feitas à mão e o limite reto."""
from __future__ import annotations

import dataclasses
import math

import numpy as np
import pytest

from estructo.aco import barras as ba
from estructo.aco import perfil_curvo as pc
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import E, G, aco
from estructo.aco.secoes import secao
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import elementos as el
from estructo.modelo.perfis_metalicos import catalogo
from tests.test_barras_no_portico_met20c2 import _barra
from tests.test_vistas_de_trabalho_met20c import HP, W, _galpao
from tests.test_verificacao_metalica_met21 import _de, _v, _verificar

GR50 = aco("ASTM A572 Gr. 50")
TR, TC = "TR 150 × 50 × 3,75", "TC 168,30 × 6,30"


# --- as forças críticas -------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("graus", [10, 60, 90, 150])
@pytest.mark.parametrize("razao", [0.05, 1.0, 20.0])
def test_flambagem_do_anel_para_fora_do_plano(graus, razao):
    """Timoshenko e Gere, 7.9: segmento de anel comprimido por pressão uniforme, pontas simplesmente apoiadas e seguras à torção:
    q·R³/B = (π² − α²)²/(α²·(π² + α²·B/C)), com N = q·R. O giro sem inércia (r0 → 0) é a hipótese dela."""
    a, r, c = math.radians(graus), 7.0, 3.0
    b = razao * c
    livro = b / r ** 2 * (math.pi ** 2 - a * a) ** 2 / (a * a * (math.pi ** 2 + a * a * b / c))
    assert pc.forca_critica(b, c, 1e-6, a * r, r) == pytest.approx(livro, rel=1e-6)


@pytest.mark.parametrize("graus", [10, 60, 90, 150])
def test_flambagem_lateral_do_anel_em_flexao(graus):
    """Timoshenko e Gere, 7.8: M = (B + C)/(2R) ± √(((B − C)/(2R))² + B·C·π²/(R²·α²)); aqui, a raiz de menor módulo."""
    a, r, b, c = math.radians(graus), 7.0, 5.0, 2.0
    raizes = [(b + c) / (2 * r) + k * math.sqrt(((b - c) / (2 * r)) ** 2 + b * c * math.pi ** 2 / (r * a) ** 2) for k in (1, -1)]
    assert pc.momento_critico(b, c, a * r, r) == pytest.approx(min(map(abs, raizes)), rel=1e-9)
    assert pc.momento_critico(b, c, math.pi * r, r) == pytest.approx(0.0, abs=1e-12)          # na semicircunferência gira solto em volta da corda


def test_a_curva_suave_tende_a_barra_reta():
    s, lb = secao(W), 4.0
    k = math.pi / lb
    b, c = pc.rigidezes(s, True, lb)
    assert pc.forca_critica(b, c, s.r0, lb, 1e6) == pytest.approx(min(b * k * k, (G * s.j + k * k * E * s.cw) / s.r0 ** 2), rel=1e-4)
    assert pc.momento_critico(b, c, lb, 1e6) == pytest.approx(k * math.sqrt(E * s.iy * (G * s.j + k * k * E * s.cw)), rel=1e-4)
    assert pc.comprimento_destravado(s, lb, 1e6) == pytest.approx(lb, rel=1e-4)
    for nome in (W, TR, TC):
        s = secao(nome)
        for no_alma in (True, False):
            for raio in (5.0, 20.0):
                assert pc.comprimento_de_flambagem(s, no_alma, lb, raio) >= lb - 1e-9
            assert pc.comprimento_destravado(s, lb, 20.0) > lb


# --- a seção --------------------------------------------------------------------------------------------------------------
def test_mesa_em_balanco_a_mao():
    """W 310 × 38,7, R = 10 m, 200 MPa na mesa de 165 × 9,7: p = 200·0,0097/10 = 0,194 MPa, m = p·c²/2 com c = (165 − 5,8)/2 = 79,6 mm,
    σt = 6·m/t² = 39,2 MPa."""
    s = secao(W)
    c, p = (s.b - s.tw) / 2, 200 * s.tf / 10
    achado = pc.tensao_transversal(s, True, 10.0, np.array([50.0]), np.array([150.0]), np.array([0.0]))[0]
    assert achado == pytest.approx(6 * p * c * c / 2 / s.tf ** 2) == pytest.approx(39.2, abs=0.1)


def test_anel_do_tubo_circular():
    """Anel com a força p·sen φ para baixo em cima e para cima embaixo: a integral à mão, M(φ) = p·r²·(sen²φ/2 − 1/4), dá p·r²/4 no máximo.
    Aqui, por somas finitas do equilíbrio, com a constante do giro nulo nas simetrias."""
    s, raio = secao(TC), 8.0
    r = (s.h - s.tw) / 2
    p = 150.0 * s.tw / raio
    f = np.linspace(0, math.pi / 2, 4001)
    d = f[1] - f[0]
    forca = np.cumsum(p * np.sin(f) * r * d) - p * np.sin(f) * r * d / 2
    momento_da_carga = np.cumsum(p * np.sin(f) * r * d * r * np.cos(f)) - np.cos(f) * r * forca
    m = p * r * r * (1 - np.cos(f)) - momento_da_carga
    m -= np.trapezoid(m, f) / (math.pi / 2)
    achado = pc.tensao_transversal(s, True, raio, np.array([0.0]), np.array([150.0]), np.array([0.0]))[0]
    assert achado == pytest.approx(6 * np.abs(m).max() / s.tw ** 2, rel=2e-3)


def test_placa_da_alma_na_curva_em_planta():
    """Alma apoiada nas mesas com a carga que varia de +q a −q: cada metade é uma viga de h/2 com carga triangular, M = q·(h/2)²/(9·√3)."""
    s, raio, zero = secao(W), 10.0, np.array([0.0])
    h = s.h - 2 * s.tf
    q = 100 * s.tw / raio
    assert pc.tensao_transversal(s, False, raio, zero, np.array([100.0]), zero)[0] == pytest.approx(6 * q * (h / 2) ** 2 / (9 * math.sqrt(3)) / s.tw ** 2)
    assert pc.tensao_transversal(s, False, raio, np.array([100.0]), zero, zero)[0] == pytest.approx(6 * q * h * h / 8 / s.tw ** 2)


@pytest.mark.parametrize("st", [0.0, 0.2, 0.7, 0.95])
def test_o_que_sobra_fica_na_curva_de_von_mises(st):
    s, fyd = secao(W), GR50.fy / 1.1
    raio = 3 * fyd * ((s.b - s.tw) / 2) ** 2 / (max(st, 1e-9) * fyd * s.tf)
    f = pc.reducao_das_paredes(s, GR50, True, raio, np.array([fyd]), np.array([0.0]), np.array([0.0]))[0]
    assert f * f + f * st + st * st == pytest.approx(1.0, abs=1e-6)


@pytest.mark.parametrize("nome", [W, HP, TR, TC])
@pytest.mark.parametrize("no_alma", [True, False])
@pytest.mark.parametrize("razao", [5.0, 10.0, 30.0])
def test_a_reducao_cobre_a_tensao_da_barra_curva(nome, no_alma, razao):
    """Winkler e Bach: σ = M·(rn − r)/(A·e·r), com rn = A/∫dA/r e e = rc − rn. A tensão de dentro sobre M/W não passa de 1/(1 − h/2R)."""
    from shapely.geometry import Polygon, box

    from estructo.modelo.perfis_metalicos import contorno, perfil, vazio
    s = secao(nome)
    h = pc.altura_na_curva(s, no_alma)
    raio = razao * h
    corpo = Polygon(contorno(perfil(nome)), [vazio(perfil(nome))] if vazio(perfil(nome)) else [])
    k = 1 if no_alma else 0
    ys = np.linspace(-h / 2, h / 2, 401)
    meio = (ys[1:] + ys[:-1]) / 2
    faixas = [corpo.intersection(box(-1, a, 1, b) if k else box(a, -1, b, 1)).area for a, b in zip(ys, ys[1:])]
    area, soma = sum(faixas), sum(f / (raio + y) for f, y in zip(faixas, meio))
    rn, ri = area / soma, raio - h / 2
    inercia = sum(f * y * y for f, y in zip(faixas, meio))
    dentro = (rn - ri) / (area * (raio - rn) * ri)
    assert dentro / (h / 2 / inercia) <= 1.02 / pc.reducao_da_curvatura(s, no_alma, raio)


def test_torcao_dos_tubos_a_mao():
    s = secao(TR)
    wt = 2 * (s.b - s.tw) * (s.h - s.tw) * s.tw - 4.5 * (4 - math.pi) * s.tw ** 3
    assert (s.h - 2 * s.raio) / s.tw < 2.45 * math.sqrt(E / 250)
    assert pc.torcao_do_tubo(s, aco("ASTM A36"), 6.0).rd == pytest.approx(0.6 * 250 * wt / 1.1 * 1e3)
    c = secao(TC)
    assert pc.torcao_do_tubo(c, aco("ASTM A36"), 6.0).rd <= 0.6 * 250 * math.pi * (c.h - c.tw) ** 2 * c.tw / 2 / 1.1 * 1e3 + 1e-9


# --- a barra ---------------------------------------------------------------------------------------------------------------
def _verificada(nome, esf_, raio, no_alma=True, S=5.0, lx=None, ly=None):
    x = np.linspace(0, S, 9)
    esf = np.zeros((1, 9, 6))
    for k, v in esf_.items():
        esf[0, :, k] = v
    pior = ve._Pior()                                                                           # noqa: SLF001
    pc.verificar(pior, secao(nome), GR50, ["C1"], x, esf, raio=raio, no_alma=no_alma, desenvolvimento=S, lx=lx or S, ly=ly or S, trechos=[(0.0, S)],
                 viga=False, axial_de_viga=0.05)
    return pior


@pytest.mark.parametrize("no_alma", [True, False])
@pytest.mark.parametrize("nome", [W, TR, TC])
def test_raio_enorme_da_o_da_barra_reta(nome, no_alma):
    from tests.test_verificacao_metalica_met21 import _peca
    esf = {0: -15.0, 4: 6.0, 5: 1.0, 2: 10.0}
    curvo = _verificada(nome, esf, 1e7, no_alma)
    x, m = np.linspace(0, 5, 9), np.zeros((1, 9, 6))
    for k, v in esf.items():
        m[0, :, k] = v
    reto, _a = ve._verificar_peca(_peca(nome, 5.0), GR50, ["C1"], x, m)                          # noqa: SLF001
    for n in reto:
        if nome == W and not no_alma:                    # fora do plano governa a torção: a curva suave herda a menor das duas forças críticas
            assert curvo[n].aproveitamento >= reto[n].aproveitamento * 0.998, n
        else:
            assert curvo[n].aproveitamento == pytest.approx(reto[n].aproveitamento, rel=2e-3), n


def test_quanto_mais_curvo_menos_resiste():
    esf = {0: -60.0, 4: 20.0}
    ultimo = 0.0
    for raio in (1e6, 40.0, 15.0, 6.0, 3.0):
        r = _verificada(W, esf, raio, S=4.0)["Axial com flexão"].aproveitamento
        assert r > ultimo
        ultimo = r


def test_curva_em_planta_flete_as_mesas():
    """M = 30 kN·m, Lb = 4 m, R = 20 m: mesa com M/h0 desviada, M·Lb²/(8·R·h0)/(1 − M/Mcr)."""
    s = secao(W)
    v = _verificada(W, {4: 30.0}, 20.0, no_alma=False, S=4.0)["Flexão lateral das mesas com a torção"]
    k = math.pi / 4
    mcr = k * math.sqrt(E * s.iy * (G * s.j + k * k * E * s.cw)) * 1e3
    assert v.solicitante == pytest.approx(30 * 16 / (8 * 20 * (s.h - s.tf)) / (1 - 30 / mcr), rel=5e-3)


def test_o_que_nao_se_verifica():
    with pytest.raises(ba.NaoPrevisto, match="5 vezes"):
        _verificada(W, {4: 10.0}, 1.2, S=1.0)
    with pytest.raises(ba.NaoPrevisto, match="semicírculo"):
        _verificada(W, {4: 10.0}, 3.0, S=3 * math.pi)
    u = next(n for n, p in catalogo().items() if p.forma == "U" and not secao(n).raio)
    with pytest.raises(ba.NaoPrevisto, match="simetria"):
        _verificada(u, {4: 10.0}, 10.0)


def _arco(**k):
    """Viga curva biapoiada entre dois pilares, flecha 1 m em 6 m, 2 kN/m de variável."""
    p, e = _galpao()
    return p, e, _barra(e, (0.0, 0.0, 2.0), (6.0, 0.0, 2.0), articulada_inicio=True, articulada_fim=True, carga_variavel=2.0,
                        perfil=k.pop("perfil", HP), flecha=1.0, **k)


def test_no_edificio():
    p, e, b = _arco()
    q, = _de(_verificar(p, e), b)
    S = 10 * math.asin(0.6)
    assert q.verificado and q.comprimento == pytest.approx(S, rel=1e-3)
    assert _v(q, "Flecha").resistente == pytest.approx(6000 / 350)                       # o vão é a corda
    # na ponta a tangente sobe com seno 3/5: o normal é 0,6·V mais 0,8 do empuxo, que comprime; V é metade da carga, pelo desenvolvimento
    v = (1.25 * 77.0 * secao(HP).area + 1.5 * 2.0) * S / 2
    assert _v(q, "Compressão").solicitante > 0.6 * v * 0.98
    assert q.flambagem == pytest.approx((S, S), rel=1e-3)
    s, raio = secao(HP), 5.0
    assert _v(q, "Compressão").resistente <= ba.compressao(s, GR50, S, pc.comprimento_de_flambagem(s, True, S, raio)).rd * 1.001
    assert any("a frio" in a for a in q.avisos) == (s.h / 2 / raio > 0.02)


def test_viga_curva_em_planta_entre_pilares():
    p, e, b = _arco(curva_para=bm.DIREITA, perfil=W)
    q, = _de(_verificar(p, e), b)
    assert q.verificado and _v(q, "Flexão lateral das mesas com a torção").solicitante > 0


def test_a_curva_que_segue_reta_flamba_com_ela():
    """O trecho reto que sai tangente do arco, sem nada mais no nó, não é apoio dele (D-3181)."""
    p, e = _galpao()
    f, _m, c = e.pavimentos
    for k, x in enumerate((30.0, 40.0)):
        q = el.Pilar(nome=f"P{7 + k}", x=x, y=0.0, nasce_pavimento_id=f.id, morre_pavimento_id=c.id)
        q.lances = [el.LancePilar(z.id, perfil=HP) for z in e.pavimentos[1:]]
        e.pilares.append(q)
    # arco de 30° com R = 10: corda 10·2·sen 15°; a tangente no topo é horizontal
    L, h = 10 * math.sin(math.radians(30)), 10 * (1 - math.cos(math.radians(30)))
    arco = _barra(e, (30.0, 0.0, 2.0), (30.0 + L, 0.0, 2.0 + h), flecha=10 * (1 - math.cos(math.radians(15))), carga_variavel=2.0)
    reta = _barra(e, (30.0 + L, 0.0, 2.0 + h), (40.0, 0.0, 2.0 + h), carga_variavel=2.0)
    assert bm.eixos_em(arco, bm.desenvolvimento(arco))[0] == pytest.approx((1.0, 0.0, 0.0), abs=1e-9)
    r = _verificar(p, e)
    total = 10 * math.radians(30) + 5.0
    assert _de(r, arco)[0].flambagem[0] == pytest.approx(total, rel=2e-3) and _de(r, reta)[0].flambagem[0] == pytest.approx(total, rel=2e-3)


# --- a barra que segue noutro arco ---------------------------------------------------------------------------------------
def _entre_pilares(raio: float, graus: float, partes: int, reta: float = 0.0, pilares: int = 2):
    """Arco de `graus` em planta de pórtico, lançado em `partes` barras tangentes entre dois pilares; `reta`: trecho tangente a mais na ponta."""
    p, e = _galpao()
    f, _m, c = e.pavimentos
    a = math.radians(graus)
    pts = [(30 + raio * (math.sin(-a / 2 + a * k / partes) + math.sin(a / 2)), 0.0, 2 + raio * (math.cos(-a / 2 + a * k / partes) - math.cos(a / 2)))
           for k in range(partes + 1)]
    for k, x in enumerate((pts[0][0], pts[-1][0])[:pilares]):
        q = el.Pilar(nome=f"P{20 + k}", x=x, y=0.0, nasce_pavimento_id=f.id, morre_pavimento_id=c.id)
        q.lances = [el.LancePilar(z.id, perfil=HP) for z in e.pavimentos[1:]]
        e.pilares.append(q)
    bs = [_barra(e, u, v, flecha=raio * (1 - math.cos(a / partes / 2)), perfil=TC, carga_variavel=2.0) for u, v in zip(pts, pts[1:])]
    if reta:
        fim = pts[-1]
        bs.append(_barra(e, fim, (fim[0] + reta * math.cos(a / 2), 0.0, fim[2] - reta * math.sin(a / 2)), perfil=TC, carga_variavel=2.0))
    return p, e, bs


@pytest.mark.parametrize("partes", [2, 3])
def test_o_arco_lancado_em_partes_resiste_como_o_inteiro(partes):
    """A peça física é a mesma: dividir o arco em barras tangentes, sem nada que as segure na emenda, não muda a resistência à compressão. Compara-se
    sem a redução pelas paredes, que depende do momento em cada barra."""
    def sem_as_paredes(r, b) -> float:
        v = _v(_de(r, b)[0], "Compressão")
        return v.resistente / next(q.valor for q in v.passos if q.simbolo == "Redução pelas paredes")
    p, e, (b,) = _entre_pilares(3.0, 120, 1)
    inteiro = sem_as_paredes(_verificar(p, e), b)
    p, e, bs = _entre_pilares(3.0, 120, partes)
    r = _verificar(p, e)
    for b in bs:
        assert sem_as_paredes(r, b) == pytest.approx(inteiro, rel=1e-6)


def test_semicirculo_em_duas_barras_tambem_gira_em_volta_da_corda():
    p, e, bs = _entre_pilares(3.0, 180, 2)
    q, = _de(_verificar(p, e), bs[0])
    assert not q.verificado and "semicírculo" in q.motivo


def test_marquise_curva():
    """Arco de 40° preso a um pilar, com e sem uma reta tangente na ponta: a linha inteira flamba com K = 2,1 e o dobro da curvatura."""
    for reta in (0.0, 1.0):
        p, e, bs = _entre_pilares(6.0, 40, 1, reta=reta, pilares=1)
        r, linha = _verificar(p, e), 6.0 * math.radians(40) + reta
        for b in bs:
            q, = _de(r, b)
            assert q.verificado, q.motivo
            assert q.flambagem == pytest.approx((2.1 * linha, 2.1 * linha), rel=2e-3)
    q, = _de(r, bs[0])
    lb = next(x.valor for x in _v(q, "Flexão no plano da alma (Mx)").passos if x.simbolo == "Lb equivalente")
    raio = linha / math.radians(40)
    assert lb == pytest.approx(pc.comprimento_destravado(secao(TC), 2.1 * linha, raio), rel=2e-3)


def test_marquise_de_um_quarto_de_volta_fica_sem_verificacao():
    p, e, (b,) = _entre_pilares(3.0, 90, 1, pilares=1)
    q, = _de(_verificar(p, e), b)
    assert not q.verificado and "balanço" in q.motivo


def test_a_reta_que_segue_num_arco_flamba_com_ele():
    """Comprimento equivalente maior que o físico: a força crítica da linha com um arco é menor que a da linha reta de mesmo comprimento."""
    p, e, bs = _entre_pilares(6.0, 60, 1, reta=2.0)
    e.pilares[-1].x = bs[-1].fim[0]
    q, = _de(_verificar(p, e), bs[-1])
    linha = bm.desenvolvimento(bs[0]) + 2.0
    s = secao(TC)
    b, c = pc.rigidezes(s, True, linha)
    leq = math.pi * math.sqrt(b / pc.forca_critica(b, c, s.r0, linha, linha / math.radians(60)))
    assert leq > linha
    assert _v(q, "Compressão").resistente == pytest.approx(ba.compressao(s, aco(q.aco), linha, leq).rd, rel=2e-2)


def test_mesa_do_i_com_momento_nos_dois_planos():
    """Balanço da mesa, da alma à ponta: q(y) = σ(y)·t/R, com σ(y) = σx + σy·y/c. Momento no engaste por soma de faixas, σt = 6·m/t²."""
    s, raio = secao(W), 3.0
    c, sx, sy, n = (s.b - s.tw) / 2, 72.0, 113.0, 4000
    y = (np.arange(n) + 0.5) * c / n
    m = ((sx + sy * y / c) * s.tf / raio * y).sum() * c / n
    achado = pc.tensao_transversal(s, True, raio, np.array([0.0]), np.array([sx]), np.array([sy]))[0]
    assert achado == pytest.approx(6 * m / s.tf ** 2, rel=1e-5)


# --- o balanço curvo ------------------------------------------------------------------------------------------------------
def _fator_critico_do_balanco(b_no, b_fora, c, comprimento, giro, carga, ponta):
    """Multiplicador das cargas mortas que flamba a barra curva engastada numa ponta e livre na outra, sem supor plano nem forma: energia da barra
    inextensível, R = exp(w)·R0, w(0) = 0, até a segunda ordem em w: Q = ½∫w′·K·w′ − ½∫m·(w × w′) − ½∫n·(w × (w × t)), com n′ + q = 0 e m′ + t × n = 0.
    Rigidezes no plano da curva, fora dele e à torção; o arco começa na horizontal e sobe. Ritz com potências de s e quadratura de Gauss."""
    g, pesos = np.polynomial.legendre.leggauss(40)
    s, pesos = (g + 1) / 2 * comprimento, pesos / 2 * comprimento
    a = giro * s / comprimento
    zero, um = np.zeros_like(a), np.ones_like(a)
    t, m_no, fora = (np.stack(v, 1) for v in ((np.cos(a), zero, np.sin(a)), (-np.sin(a), zero, np.cos(a)), (zero, um, zero)))
    carga, ponta = np.array(carga, float), np.array(ponta, float)
    n = ponta + carga * (comprimento - s)[:, None]

    def linha(v):
        k = giro / comprimento
        return np.stack([np.sin(k * v) / k, 0 * v, (1 - np.cos(k * v)) / k], -1)
    m = []
    for si, p in zip(s, linha(s)):                                                # momento do que está além, em volta de s
        u = si + (g + 1) / 2 * (comprimento - si)
        m.append(np.cross(linha(np.array([comprimento]))[0] - p, ponta)
                 + (np.cross(linha(u) - p, carga) * (np.polynomial.legendre.leggauss(40)[1] / 2 * (comprimento - si))[:, None]).sum(0))
    graus, eixos = 9, np.eye(3)
    w = np.stack([np.outer((s / comprimento) ** k, e) for k in range(1, graus + 1) for e in eixos])
    d = np.stack([np.outer(k * (s / comprimento) ** (k - 1) / comprimento, e) for k in range(1, graus + 1) for e in eixos])
    rigidez = sum(r * np.einsum("iq,jq,q->ij", np.einsum("iqx,qx->iq", d, e), np.einsum("iqx,qx->iq", d, e), pesos)
                  for r, e in ((c, t), (b_fora, m_no), (b_no, fora)))
    dos_m = np.einsum("qx,ijqx,q->ij", np.array(m), np.cross(w[:, None], d[None]), pesos)
    dos_n = np.einsum("qx,ijqx,q->ij", n, np.cross(w[:, None], np.cross(w, t)[None]), pesos)
    carga_ = (dos_m + dos_m.T) / 2 + (dos_n + dos_n.T) / 2
    raiz = np.linalg.inv(np.linalg.cholesky(rigidez))
    maior = np.linalg.eigvalsh(raiz @ carga_ @ raiz.T)[-1]
    return 1 / maior, n, np.array(m), t


def test_o_oraculo_do_balanco_da_as_solucoes_classicas():
    """Timoshenko e Gere: coluna engastada e livre, π²·EI/(4·L²) (2.1); viga em balanço de seção estreita, 4,013·√(EIy·GJ)/L² com a carga na ponta
    e 12,85·√(EIy·GJ)/L² no total da distribuída (6.3 e 6.4); com EIx muito maior."""
    b, c, n = 3.0, 2.0, 5.0
    assert _fator_critico_do_balanco(1e5, b, c, n, 1e-6, (0, 0, 0), (-1, 0, 0))[0] == pytest.approx(math.pi ** 2 * b / 4 / n ** 2, rel=1e-4)
    assert _fator_critico_do_balanco(1e6, b, c, n, 1e-6, (0, 0, 0), (0, 0, -1))[0] == pytest.approx(4.013 * math.sqrt(b * c) / n ** 2, rel=1e-3)
    assert _fator_critico_do_balanco(1e6, b, c, n, 1e-6, (0, 0, -1 / n), (0, 0, 0))[0] == pytest.approx(12.85 * math.sqrt(b * c) / n ** 2, rel=2e-3)


@pytest.mark.parametrize("nome", [TR, TC, W, HP])
@pytest.mark.parametrize("graus", [5, 20, 40, 60, 80])
def test_o_balanco_curvo_fica_do_lado_seguro(nome, graus):
    """Na carga que flamba a barra pelo oráculo, a conta do programa, N/Ncr + M/Mcr com a linha de 2,1·L e a mesma curvatura, já passou de 1."""
    s, a, comprimento = secao(nome), math.radians(graus), 4.0
    raio, kl = comprimento / a, 2.1 * comprimento
    b, c = pc.rigidezes(s, True, kl)
    ncr = min(pc.forca_critica(b, c, s.r0, kl, raio), math.pi ** 2 * E * s.ix / kl ** 2)
    mcr = pc.momento_critico(b, c, kl, raio)
    baixo, nada = (0, 0, -1), (0, 0, 0)
    for carga, ponta in ((baixo, nada), ((0, 0, 1), nada), (nada, baixo), (nada, (0, 0, 1)), (nada, (-1, 0, 0)), (nada, (1, 0, 0)),
                         (nada, (-math.cos(a), 0, -math.sin(a)))):
        fator, n, m, t = _fator_critico_do_balanco(E * s.ix, E * s.iy, G * s.j, comprimento, a, carga, ponta)
        if fator > 0.0:
            comprime = max(0.0, -(n * t).sum(1).min())
            assert fator * (comprime / ncr + np.abs(m[:, 1]).max() / mcr) >= 1.0


def _diagramas(comprimento, giro, carga, ponta, n=161):
    """(x, N, M) do balanço que sobe em arco, para `momento_critico_do_balanco`: M > 0 traciona a face de dentro, a de cima aqui."""
    x, k = np.linspace(0.0, comprimento, n), giro / comprimento
    g, pesos = np.polynomial.legendre.leggauss(20)

    def ponto(v):
        return np.stack([np.sin(k * v) / k, (1 - np.cos(k * v)) / k], -1)
    axial, momento = [], []
    for s in x:
        u, resta = s + (g + 1) / 2 * (comprimento - s), comprimento - s
        alem = ponto(np.array([comprimento]))[0] - ponto(np.array([s]))[0]
        braco = ponto(u) - ponto(np.array([s]))[0]
        # para baixo, além da seção, traciona em cima
        momento.append(alem[1] * ponta[0] - alem[0] * ponta[2] + float((braco[:, 1] * carga[0] - braco[:, 0] * carga[2]) @ pesos) * resta / 2)
        axial.append((ponta[0] + carga[0] * resta) * math.cos(k * s) + (ponta[2] + carga[2] * resta) * math.sin(k * s))
    return x, np.array(axial), np.array(momento)


CARGAS = (((0, 0, -1), (0, 0, 0)), ((0, 0, 1), (0, 0, 0)), ((0, 0, 0), (0, 0, -1)), ((0, 0, 0), (0, 0, 1)), ((0, 0, 0), (1, 0, 0)))


@pytest.mark.parametrize("carga, ponta", CARGAS)
@pytest.mark.parametrize("graus", [2, 20, 38, 60])
def test_momento_critico_do_balanco_pelo_diagrama(graus, carga, ponta):
    """O do programa, com os diagramas, contra o oráculo no espaço, com as cargas; sem o empenamento, que o oráculo não tem."""
    s, a, comprimento = dataclasses.replace(secao(W), cw=0.0), math.radians(graus), 4.0
    x, n, m = _diagramas(comprimento, a, carga, ponta)
    fator = _fator_critico_do_balanco(1e6, E * s.iy, G * s.j, comprimento, a, carga, ponta)[0]
    # a força horizontal na barra quase reta não a flamba: o fator é o do momento que quase não há
    assert pc.momento_critico_do_balanco(s, comprimento / a, comprimento, x, n, m) == pytest.approx(fator * np.abs(m).max(), rel=2e-2 if graus == 2 else 5e-3)
    com = pc.momento_critico_do_balanco(secao(W), comprimento / a, comprimento, x, n, m)
    assert com > fator * np.abs(m).max()                                           # o empenamento só ajuda


def _energia_em_rotacoes_finitas(b, c, comprimento, giro, carga, ponta, campos):
    """(rigidez, carga) da mesma barra sem expandir nada à mão: corrente de trechos com rotações finitas exatas, energia de ½Δκ·K·Δκ + m·Δκ por
    comprimento (m, os momentos que equilibram as cargas mortas na forma dada) menos o trabalho delas, e as derivadas segundas por diferenças."""
    from scipy.spatial.transform import Rotation as Giro
    n = 400
    h = comprimento / n
    meio, junta = (np.arange(n) + 0.5) * h, np.arange(n) * h
    k = giro / comprimento
    base = Giro.from_rotvec(np.outer(-k * np.concatenate([[0.0], meio]), (0, 1, 0)))          # t = R·x, para dentro da curva R·z, fora do plano y
    x, _n, m = _diagramas(comprimento, giro, carga, ponta, 801)
    em_y = np.interp(junta, x, m)                                                  # tração em cima: giro positivo em volta de y
    passo = np.concatenate([[h / 2], np.full(n - 1, h)])
    resta = np.concatenate([carga]) * (comprimento - meio)[:, None] + ponta
    campos = np.stack([np.concatenate([np.zeros((1, 3)), f(meio)]) for f in campos])
    k0 = (base[:-1].inv() * base[1:]).as_rotvec()

    def energia(q):
        r = Giro.from_rotvec(np.tensordot(q, campos, 1)) * base
        muda = ((r[:-1].inv() * r[1:]).as_rotvec() - k0) / passo[:, None]
        t = r[1:].apply((1.0, 0.0, 0.0))
        return (np.array([(c * muda[:, 0] ** 2 + 1e6 * muda[:, 1] ** 2 + b * muda[:, 2] ** 2) @ passo / 2, (em_y * muda[:, 1]) @ passo - (t * resta).sum() * h]))
    d, um = 1e-3, np.eye(len(campos))
    h2 = np.array([[(energia(d * (p + q)) - energia(d * (p - q)) - energia(d * (q - p)) + energia(-d * (p + q))) / (4 * d * d) for q in um] for p in um])
    return h2[..., 0], h2[..., 1]


@pytest.mark.parametrize("carga, ponta", CARGAS[:4])
def test_o_oraculo_do_balanco_em_rotacoes_finitas(carga, ponta):
    b, c, comprimento, a = 3.0, 0.4, 4.0, math.radians(40)
    campos = [lambda s, i=i, e=e: np.outer((s / comprimento) ** i, e) for i in range(1, 6) for e in ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0))]
    rigidez, geometrica = _energia_em_rotacoes_finitas(b, c, comprimento, a, np.array(carga, float), np.array(ponta, float), campos)
    raiz = np.linalg.inv(np.linalg.cholesky((rigidez + rigidez.T) / 2))
    fator = 1 / np.linalg.eigvalsh(-raiz @ (geometrica + geometrica.T) / 2 @ raiz.T)[-1]
    assert _fator_critico_do_balanco(1e6, b, c, comprimento, a, carga, ponta)[0] == pytest.approx(fator, rel=0.01)


@pytest.mark.parametrize("lado", [bm.ACIMA, bm.ABAIXO])
@pytest.mark.parametrize("invertida", [False, True])
def test_marquise_conta_o_sentido_da_carga(lado, invertida):
    """Com o centro da curva embaixo a carga da cobertura empurra o balanço contra ele e quase não o flamba: Lb é o balanço, como na reta. Com o centro
    em cima, o Lb é o da carga que se afasta dele, pelo oráculo; a tangente no engaste desce ou sobe metade do ângulo."""
    p, e = _galpao()
    raio, a = 4.0, math.radians(50)
    corda = 2 * raio * math.sin(a / 2)
    pontas = ((12.0, 0.0, 2.0), (12.0 + corda, 0.0, 2.0))
    b = _barra(e, *(pontas[::-1] if invertida else pontas), perfil=W, flecha=raio * (1 - math.cos(a / 2)), curva_para=lado, carga_permanente=2.0)
    q, = _de(_verificar(p, e), b)
    assert q.verificado, q.motivo
    lb = next(x.valor for x in _v(q, "Flexão no plano da alma (Mx)").passos if x.simbolo == "Lb equivalente")
    L = raio * a
    if lado == bm.ACIMA:
        assert lb == pytest.approx(L, abs=0.011)
    else:
        x, n, m = _diagramas(L, a, (math.sin(a / 2), 0, -math.cos(a / 2)), (0, 0, 0))
        critico = pc.momento_critico_do_balanco(secao(W), raio, L, x, np.maximum(n, 0.0), m)
        s = secao(W)
        k = math.pi / lb
        assert math.sqrt(E * s.iy * (G * s.j + E * s.cw * k * k)) * k == pytest.approx(critico, rel=0.02) and lb > 1.2 * L


def _compressao_por_elementos_finitos(s, raio, comprimento, partes=40):
    """MN: o mesmo caso no deslocamento lateral u e no giro φ do arco circular (Vlasov): flexão φ/R − u″, torção φ′ + u′/R, e o encurtamento
    u′² + r0²·(φ′ + u′/R)² da compressão. Elementos de Hermite; no engaste u = u′ = φ = 0 e o empenamento livre."""
    from scipy.linalg import eigh
    h, k, kg = comprimento / partes, np.zeros((4 * partes + 4,) * 2), np.zeros((4 * partes + 4,) * 2)
    for z, p in zip(*np.polynomial.legendre.leggauss(5)):
        t, p, nada = (z + 1) / 2, p * h / 2, np.zeros(4)
        f = np.array([1 - 3 * t * t + 2 * t ** 3, h * (t - 2 * t * t + t ** 3), 3 * t * t - 2 * t ** 3, h * (t ** 3 - t * t)])
        d = np.array([-6 * t + 6 * t * t, h * (1 - 4 * t + 3 * t * t), 6 * t - 6 * t * t, h * (3 * t * t - 2 * t)]) / h
        c = np.array([-6 + 12 * t, h * (-4 + 6 * t), 6 - 12 * t, h * (6 * t - 2)]) / h ** 2
        flete, torce, empena, gira = np.r_[-c, f / raio], np.r_[d / raio, d], np.r_[c / raio, c], np.r_[d, nada]
        ke = p * (E * s.iy * np.outer(flete, flete) + G * s.j * np.outer(torce, torce) + E * s.cw * np.outer(empena, empena))
        ge = p * (np.outer(gira, gira) + s.r0 ** 2 * np.outer(torce, torce))
        for e in range(partes):
            onde = np.ix_(*[[4 * e, 4 * e + 1, 4 * e + 4, 4 * e + 5, 4 * e + 2, 4 * e + 3, 4 * e + 6, 4 * e + 7]] * 2)
            k[onde] += ke
            kg[onde] += ge
    return 1 / eigh(kg[3:, 3:], k[3:, 3:], eigvals_only=True)[-1]


@pytest.mark.parametrize("nome", [TR, W, HP])
@pytest.mark.parametrize("graus", [0.1, 20, 50, 80])
def test_forca_critica_do_balanco(nome, graus):
    """Contra os elementos finitos em u e φ; reta, também Euler com 2·L (Timoshenko e Gere, 2.1)."""
    s, raio, comprimento = secao(nome), 4.0 / math.radians(graus), 4.0
    ncr = pc.forca_critica_do_balanco(s, raio, comprimento)
    assert ncr == pytest.approx(_compressao_por_elementos_finitos(s, raio, comprimento), rel=2e-3)
    if graus < 1:
        assert ncr == pytest.approx(math.pi ** 2 * E * s.iy / (2 * comprimento) ** 2, rel=2e-3)


@pytest.mark.parametrize("nome", [TR, W, HP])
@pytest.mark.parametrize("graus", [5, 20, 40, 60, 80])
def test_as_duas_razoes_do_balanco_somadas_ficam_do_lado_seguro(nome, graus):
    """N/Ncr + M/Mcr, cada um com a sua parte do diagrama, já passou de 1 na carga que flamba a barra pelo oráculo, que tem as duas juntas."""
    s, a, comprimento = dataclasses.replace(secao(nome), cw=0.0), math.radians(graus), 4.0
    ncr = pc.forca_critica_do_balanco(s, comprimento / a, comprimento)
    for carga, ponta in (*CARGAS, ((0, 0, 0), (-1, 0, 0)), ((-0.6, 0, -0.8), (0, 0, 0)), ((0, 0, 0), (-0.7, 0, 0.7))):
        fator = _fator_critico_do_balanco(1e6, E * s.iy, G * s.j, comprimento, a, carga, ponta)[0]
        if fator > 0.0:
            x, n, m = _diagramas(comprimento, a, carga, ponta)
            mcr = pc.momento_critico_do_balanco(s, comprimento / a, comprimento, x, np.maximum(n, 0.0), m)
            assert fator * (max(0.0, -n.min()) / ncr + np.abs(m).max() / mcr) >= 0.999


def _momento_critico_da_reta_com_o_arco(s, reta, raio, graus, sobe, partes=60):
    """MN·m no engaste, com carga morta por metro: a mesma energia, w(0) = 0, nas componentes de w em eixos fixos, por elementos finitos de Hermite
    na linha de curvatura variável (reta no engaste, arco para a ponta)."""
    from scipy.linalg import eigh
    total = reta + raio * math.radians(graus)
    h, u = total / partes, np.linspace(0.0, total, 6001)

    def giro(v):
        return np.where(v > reta, sobe * (v - reta) / raio, 0.0)

    def soma(y):
        return np.concatenate([[0.0], np.cumsum((y[1:] + y[:-1]) / 2 * np.diff(u))])
    x = soma(np.cos(giro(u)))
    m = soma(x)[-1] - soma(x) - x * (total - u)
    n = 2 * (partes + 1)
    k, kg = np.zeros((2 * n, 2 * n)), np.zeros((2 * n, 2 * n))
    for e in range(partes):
        onde = np.r_[2 * e:2 * e + 4, n + 2 * e:n + 2 * e + 4]
        for z, p in zip(*np.polynomial.legendre.leggauss(4)):
            r, p = (z + 1) / 2, p * h / 2
            v = (e + r) * h
            f = np.array([1 - 3 * r * r + 2 * r ** 3, h * (r - 2 * r * r + r ** 3), 3 * r * r - 2 * r ** 3, h * (r ** 3 - r * r)])
            d = np.array([-6 * r + 6 * r * r, h * (1 - 4 * r + 3 * r * r), 6 * r - 6 * r * r, h * (3 * r * r - 2 * r)]) / h
            c = np.array([-6 + 12 * r, h * (-4 + 6 * r), 6 - 12 * r, h * (6 * r - 2)]) / h ** 2
            co, se, nada = math.cos(giro(v)), math.sin(giro(v)), np.zeros(4)
            torce, flete = np.r_[d * co, d * se], np.r_[-d * se, d * co]
            empena = np.r_[c * co, c * se] + (sobe / raio if v > reta else 0.0) * flete
            wx, wz, dx, dz = np.r_[f, nada], np.r_[nada, f], np.r_[d, nada], np.r_[nada, d]
            forca = -(total - v)
            k[np.ix_(onde, onde)] += p * (E * s.iy * np.outer(flete, flete) + G * s.j * np.outer(torce, torce) + E * s.cw * np.outer(empena, empena))
            kg[np.ix_(onde, onde)] += p * (np.interp(v, u, m) * (np.outer(wz, dx) - np.outer(wx, dz)) + np.outer(forca * wz, co * wx + se * wz)
                                           - forca * se * (np.outer(wx, wx) + np.outer(wz, wz)))
    livres = [i for i in range(2 * n) if i not in (0, n)]
    k, kg = k[np.ix_(livres, livres)], kg[np.ix_(livres, livres)]
    return m[0] / eigh((kg + kg.T) / 2, k, eigvals_only=True)[-1]


@pytest.mark.parametrize("reta, raio, graus", [(3, 4, 45), (5, 6, 40), (4, 2, 60), (6, 15, 8)])
@pytest.mark.parametrize("lado", [bm.ABAIXO, bm.ACIMA])
def test_a_reta_que_segue_num_balanco_curvo_nao_passa_do_critico(reta, raio, graus, lado):
    s, sobe = secao(W), 1 if lado == bm.ABAIXO else -1
    classico = _momento_critico_da_reta_com_o_arco(dataclasses.replace(s, cw=0.0), 3.9999, 1.0, 0.006, 1)
    assert classico == pytest.approx(12.85 / 2 * math.sqrt(E * s.iy * G * s.j) / 4.0, rel=3e-3)       # Timoshenko e Gere, 6.4
    a = math.radians(graus)
    p, e = _galpao()
    f, _m, c = e.pavimentos
    k = el.Pilar(nome="P20", x=30, y=0, nasce_pavimento_id=f.id, morre_pavimento_id=c.id)
    k.lances = [el.LancePilar(z.id, perfil=HP) for z in e.pavimentos[1:]]
    e.pilares.append(k)
    b = _barra(e, (30, 0, 2), (30 + reta, 0, 2), perfil=W, carga_variavel=2.0)
    _barra(e, (30 + reta, 0, 2), (30 + reta + raio * math.sin(a), 0, 2 + sobe * raio * (1 - math.cos(a))), perfil=W, flecha=raio * (1 - math.cos(a / 2)),
           curva_para=lado, carga_variavel=2.0)
    q, = _de(_verificar(p, e), b)
    assert q.verificado, q.motivo
    assert _v(q, "Flexão no plano da alma (Mx)").resistente <= 1000 * _momento_critico_da_reta_com_o_arco(s, reta, raio, graus, sobe) / 1.1
