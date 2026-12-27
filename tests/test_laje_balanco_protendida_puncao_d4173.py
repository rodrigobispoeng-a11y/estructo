"""D-4173 e D-4174 (VI.11l8): γn na RPU e na punção da laje em balanço com menos de 19 cm (NBR 6118:2023, 13.2.4.1) e o cortante da laje
maciça sem armadura transversal (19.4.1). Oráculos à mão em cada teste."""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest
from shapely.geometry import box

from estructo.lajes import balanco as bl
from estructo.lajes import cortante_macica as cmc
from estructo.lajes import cortante_rpu as cr
from estructo.lajes import detalhar_rpus as dt
from estructo.lajes import elevacao_rpu as el
from estructo.lajes import memoria as mm
from estructo.lajes import processamento as lp
from estructo.modelo import Criterio, Laje, Pavimento, Viga
from estructo.modelo import protensao_lajes as pl
from estructo.puncao import do_modelo as dm
from estructo.vigas import processamento as vp
from test_laje_em_balanco_gama_n_d4172 import _sacada
from test_lajes_protendidas_cortante import _em, _env, _ev
from test_lajes_protendidas_detalhar import exemplo  # noqa: F401  (fixture)
from test_puncao_do_modelo import caso


# --- γn por estação da RPU -------------------------------------------------------------------------------------------
def _ret(nome, x0, x1, h, **k):
    return Laje(nome=nome, espessura=h, contorno=[(x0, 0.0), (x1, 0.0), (x1, 4.0), (x0, 4.0)], **k)


def _planta(*lajes, largura=2.0):
    pav = Pavimento(nome="Tipo", lajes=list(lajes), vigas=[Viga(nome="V1", b=0.3, h=0.5, pontos=[(5.0, 0.0), (5.0, 4.0)])])
    pav.rpus.append(pl.RegiaoProtensaoUniforme(nome="RPU 1", pontos=[(0.0, 2.0), (7.0, 2.0)], largura=largura))
    return pav


def _gamas(pav, gamas, passo=0.5):
    n = round(7.0 / passo) + 1
    env = SimpleNamespace(s=[passo * i for i in range(n)], pontos=[(passo * i, 2.0) for i in range(n)], tangentes=[(1.0, 0.0)] * n)
    return bl.gamas_da_rpu(pav, pav.rpus[0], env, gamas)


def test_gama_n_so_nas_estacoes_sobre_o_balanco_e_na_do_apoio():
    """L1 (20 cm) até x = 4,75 m, viga, e L2 (12 cm, γn = 1,95 − 0,05·12 = 1,35) de 5,15 m em diante. A estação 5,0 cai na viga e toma o γn da
    vizinha; a de 4,5, na L1, é a uma estação além."""
    l1, l2 = _ret("L1", 0.0, 4.75, 0.20), _ret("L2", 5.15, 7.0, 0.12)
    g = _gamas(_planta(l1, l2), {l2.id: 1.35})
    assert g == [1.0] * 9 + [1.35] * 6
    assert _gamas(_planta(l1, l2), {}) == [1.0] * 15


def test_laje_ao_lado_que_so_encosta_na_rpu_nao_conta():
    """A L2 corre ao lado da RPU, de y = 3,0 (a borda da faixa de 2 m) para cima."""
    l1 = _ret("L1", 0.0, 7.0, 0.20)
    l1.contorno = [(0.0, 0.0), (7.0, 0.0), (7.0, 3.0), (0.0, 3.0)]
    l2 = _ret("L2", 0.0, 7.0, 0.12)
    l2.contorno = [(0.0, 3.0), (7.0, 3.0), (7.0, 4.0), (0.0, 4.0)]
    assert _gamas(_planta(l1, l2), {l2.id: 1.35}) == [1.0] * 15
    assert _gamas(_planta(l1, l2, largura=2.4), {l2.id: 1.35}) == [1.35] * 15          # agora a faixa entra 0,2 m nela


def test_cortante_da_rpu_com_gama_n():
    """A faixa de test_lajes_protendidas_cortante em s = 1 m: Vd = 30 kN/m e Vp = 600·sen θ = 13,4966. Com γn = 1,35, Vd = 40,5: aliviando,
    40,5 − 0,9·13,4966 = 28,353; agravando, 1,35·(30 + 1,2·13,4966) = 62,365."""
    vp_ = 600.0 * 0.0225 / math.sqrt(1 + 0.0225 ** 2)
    for sinal, esperado in ((1.0, 40.5 - 0.9 * vp_), (-1.0, 1.35 * (30.0 + 1.2 * vp_))):
        ev = _ev(sinal=sinal)
        ev.gama_n = [1.35] * 81
        e = _em(cr.verificar(ev, _env(), ["ELU1"], 30.0), 1.0)
        assert e.vsd == pytest.approx(esperado, rel=1e-6) and e.gama_n == 1.35
        assert e.vrd1 == pytest.approx(138.51, abs=0.01)                                # a resistência não muda


def test_rpu_sobre_a_laje_em_balanco(exemplo):                                       # noqa: F811
    """A laje do edifício-exemplo com 12 cm e o critério em 0 (toda maciça fina vira balanço): a passiva de cálculo é a dos momentos × 1,35,
    a mínima não muda, e o aviso e o relatório dizem o γn."""
    proj, ed, pav, rpu, _g, central = exemplo
    pav.lajes[0].espessura = 0.12
    g = vp.resolver_grelha(proj, ed, pav.id)
    env, sem, _c = dt.elevacao_completa(g, ed, pav, rpu, {**central, bl.CRITERIO: 1.0})
    _env2, com, _c = dt.elevacao_completa(g, ed, pav, rpu, {**central, bl.CRITERIO: 0.0})
    assert sem.gama_n == [] and com.gama_n == pytest.approx([1.35] * len(env.s))
    assert not any("13.2.4.1" in a for a in sem.avisos) and any("13.2.4.1" in a and "1,35" in a for a in com.avisos)
    mx, mn = [40.0] * len(env.s), [-30.0] * len(env.s)
    a, b, ref = (el.armaduras_da_rpu(q, rpu, [f * m for m in mx], [f * m for m in mn], 30.0)
                 for q, f in ((sem, 1.0), (com, 1.0), (sem, 1.35)))
    assert b.as_inf == pytest.approx(ref.as_inf) and b.as_sup == pytest.approx(ref.as_sup) and max(b.as_inf) > max(a.as_inf)
    assert b.as_min_inf == pytest.approx(a.as_min_inf) and b.as_min_sup == pytest.approx(a.as_min_sup)
    res = dt.detalhar_todas(g, ed, pav, 0, {**central, bl.CRITERIO: 0.0}, "27/12/2026")
    assert "γn = 1,35" in dt.relatorio(res, ed.nome, pav.nome, "27/12/2026")


# --- punção ----------------------------------------------------------------------------------------------------------
def test_gama_n_no_pilar():
    """O γn é o da laje verificada; outra maciça fina em balanço que toca o pilar conta, a que não toca, não; laje de 19 cm ou mais, nunca."""
    a, b, c = _ret("L1", 0.0, 3.0, 0.12), _ret("L2", 3.0, 6.0, 0.10), _ret("L3", 0.0, 3.0, 0.20)
    pav = Pavimento(nome="Tipo", lajes=[a, b, c])
    no_eixo, longe = [(2.8, 1.8), (3.2, 1.8), (3.2, 2.2), (2.8, 2.2)], [(1.0, 1.8), (1.4, 1.8), (1.4, 2.2), (1.0, 2.2)]
    gamas = {a.id: 1.35, b.id: 1.45}
    assert bl.gama_n_no_pilar(a, pav, no_eixo, gamas) == 1.45
    assert bl.gama_n_no_pilar(a, pav, longe, gamas) == 1.35
    assert bl.gama_n_no_pilar(c, pav, no_eixo, gamas) == 1.0
    assert bl.gama_n_no_pilar(a, pav, no_eixo, {}) == 1.0


def test_puncao_da_laje_em_balanco():
    """Laje de 16 cm (γn = 1,95 − 0,8 = 1,15) sobre pilares, sem vigas: todo o contorno é livre. A mesma com o critério em 100 % (o trecho dos
    pilares da borda é apoiado) fica sem γn. FSd e os dois momentos saem × 1,15 em todas as combinações, e VRd não muda."""
    lados = []
    for fracao in (0.30, 1.0):
        proj, ed, tipo = caso(carga=3.0)
        tipo.lajes[0].espessura = 0.16
        proj.criterios.append(Criterio(bl.CRITERIO, fracao, "edifício", ed.id))
        res, avisos = dm.processar_pavimento(proj, ed, tipo.id)
        assert not avisos
        lados.append({r.nome: r for r in res})
    com, sem = lados
    for nome in ("P1", "P2", "P5"):
        for x, y in zip(com[nome].esforcos, sem[nome].esforcos):
            assert (x.f, x.m_dir_x, x.m_dir_y) == pytest.approx((1.15 * y.f, 1.15 * y.m_dir_x, 1.15 * y.m_dir_y), rel=1e-9, abs=1e-9)
        assert any("13.2.4.1" in a and "1,15" in a for a in com[nome].avisos)
        assert not any("13.2.4.1" in a for a in sem[nome].avisos)


# --- cortante da maciça (D-4174) -------------------------------------------------------------------------------------
def _vrd1(fck, d):
    return 0.25 * 0.7 * 0.3 * fck ** (2 / 3) / 1.4 * 1000.0 * max(1.6 - d, 1.0) * 1.2 * d


def test_cortante_da_sacada_a_mao(lajes_padrao_tqs_d2463):
    """Sacada de 1,0 m do eixo da viga (b = 0,20) à ponta, q = 25·0,10 + 3,0 = 5,5 kN/m². A d da face, V = 1,4·5,5·(1,0 − 0,10 − d) × 1,45, mais
    o que a torção leva às pontas do comprimento. Dentro da barra de 0,35 m o esforço da grelha sai até q × 0,35/4 abaixo do da laje contínua:
    a envoltória fica entre isso e 1,35 vez o valor à mão."""
    _l1, l2 = _sacada()
    c = l2.cortante
    assert c is not None and c.ok and c.direcao == "x"
    a_mao = 1.45 * 1.4 * 5.5 * (1.0 - 0.10 - c.d)
    assert a_mao - 1.45 * 1.4 * 5.5 * 0.35 / 4 <= c.v <= a_mao * 1.35
    assert c.vrd1 == pytest.approx(_vrd1(l2.dimensionamento.parametros.fck, c.d), rel=1e-6)
    assert c.d == pytest.approx(min(q.d for q in l2.dimensionamento.camadas))
    assert "19.4.1" in " ".join(t for item in mm.memoria_laje(l2) for t in item.linhas)


def _faixa(vao=4.0, comprimento=16.0, h=0.12, carga=3.0):
    """Laje armada em uma direção: vão de eixo a eixo de duas vigas de 20 cm, comprimento longo, sem viga nas pontas."""
    from test_fatia_laje_continuidade import caso_duas
    proj, ed, ter = caso_duas(l=vao, ly=comprimento, h=h, carga=carga)
    ter.lajes = ter.lajes[:1]
    ter.vigas = [v for v in ter.vigas if len({p[0] for p in v.pontos}) == 1 and v.pontos[0][0] <= vao + 1e-6]
    ed.pilares = [p for p in ed.pilares if p.x <= vao + 1e-6]
    return proj, ed, ter


def test_cortante_no_meio_do_comprimento_igual_a_faixa():
    """Longe das pontas a laje trabalha como faixa: V a s do eixo da viga = 1,4·q·(ℓ/2 − s). ℓ = 4 m, q = 25·0,12 + 3,0 = 6,0 kN/m²; em s = 0,30, no
    meio da barra de 0,20 a 0,40 (onde o esforço da grelha é o da laje contínua; nos nós ele salta): 1,4·6,0·1,70 = 14,28 kN/m. A grelha põe a carga
    dos 4,0 m nas barras de x (4,0 m) e de y (19 linhas de 0,2 = 3,8 m, sem as duas sobre as vigas), fator 4,0/3,9 (D-59): 14,646."""
    proj, ed, ter = _faixa()
    proj.criterios.append(Criterio("grelha_espacamento_macica", 0.20, "edifício", ed.id))
    proc, laje = vp.resolver_grelha(proj, ed, ter.id), ter.lajes[0]
    fora = box(-9, -9, 30, 30).difference(box(0.30, 7.4, 3.70, 8.6))                   # só o meio do comprimento
    c = cmc.verificar(proc, laje.id, 0.09, 30.0, fora)
    assert c.v == pytest.approx(14.28 * 4.0 / 3.9, rel=0.01) and c.direcao == "x" and c.ponto[0] in (pytest.approx(0.30, abs=2e-3), pytest.approx(3.70, abs=2e-3))
    assert c.vrd1 == pytest.approx(_vrd1(30.0, 0.09), rel=1e-9) and c.ok
    zonas = cmc.zonas_dos_apoios(ter, laje.contorno, [], [], 0.09)                     # as vigas de 20 cm no eixo, com d em volta
    assert zonas.bounds[0] == pytest.approx(-0.19) and box(0.191, 1, 3.809, 15).intersection(zonas).area == pytest.approx(0.0, abs=1e-6)
    assert cmc.verificar(proc, laje.id, 0.09, 30.0, box(-9, -9, 30, 30)) is None        # tudo sobre os apoios


def test_zona_do_pilar_e_de_2d():
    pilar = [(1.0, 1.0), (1.4, 1.0), (1.4, 1.4), (1.0, 1.4)]
    z = cmc.zonas_dos_apoios(Pavimento(nome="T"), [(0, 0), (4, 0), (4, 4), (0, 4)], [pilar], [], 0.10)
    assert z.bounds == pytest.approx((0.8, 0.8, 1.6, 1.6))
    assert cmc.zonas_dos_apoios(Pavimento(nome="T"), [(0, 0), (4, 0), (4, 4), (0, 4)], [], [], 0.10) is None


def test_laje_que_nao_atende_sai_com_aviso():
    """A faixa de 12 cm com 60 kN/m²: V perto da face ≈ 1,4·63·1,8 = 159 kN/m, acima do VRd1 (≈ 57 kN/m com C30, d = 9 cm)."""
    lida = SimpleNamespace(contorno=[(0, 0), (4, 0), (4, 16), (0, 16)], capiteis_macica=None)
    proj, ed, ter = _faixa(carga=60.0)
    item = SimpleNamespace(laje_id=ter.lajes[0].id, dimensionamento=SimpleNamespace(camadas=[SimpleNamespace(d=0.09)]), avisos=[], cortante=None)
    lp._cortante_da_macica(item, lida, ter, vp.resolver_grelha(proj, ed, ter.id), SimpleNamespace(fck=30.0), [])
    assert not item.cortante.ok and item.cortante.v == pytest.approx(1.4 * 63.0 * 1.81, rel=0.10)
    assert "19.4.1" in item.avisos[0] and "aumente a espessura" in item.avisos[0]
