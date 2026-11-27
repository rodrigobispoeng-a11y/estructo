"""Q.9g4b: viga alavanca lançada pelo motor do SapataCalc (`fundacoes.sapatas.motor_alavanca`).

Caso: test_fatia_pilar_2.caso (P1 e P2 de 50 × 20 cm a 5,00 m, V1 com 60 kN/m); S1 de divisa 1,40 × 2,60 (h 60/25)
encostada na face esquerda do P1, S2 1,80 × 1,80 × 0,50 no P2, VA1 30 × 80.

Oráculo manual (Bastos, 2019, 1.10, eq. 1.77 e 1.78):
- f = 0 (divisa na face do P1), z = 5,00 m, B1 = 1,40 m, A1 = 2,60 m;
- e1 = B1/2 − f − bp1/2 = 0,70 − 0 − 0,25 = 0,45 m;
- R1 = N1·z/(z − e1) = N1 × 5,00/4,55 em cada combinação (N1 e N2 = as normais do pórtico na base do P1 e do P2);
- distribuição de face a face: s = (A1 − 2c − ø)/(n − 1) = (2,60 − 0,06 − 0,010)/(n − 1).
"""
import pytest
from test_fatia_pilar_2 import caso

from estructo.aplicacoes import alavanca_desenho as avd
from estructo.aplicacoes import detalhar as dt
from estructo.fundacoes.sapatas import processamento as ps
from estructo.fundacoes.sapatas.sapatacalc import alavanca as lv
from estructo.modelo import sapatas as sm


@pytest.fixture(scope="module")
def montado():
    proj, ed = caso()
    for pav in ed.pavimentos[1:]:
        for v in pav.vigas:
            v.cargas[0].valor = 60.0
    fund = ed.pavimentos[0]
    s1o, s2 = fund.sapatas
    s1 = sm.sapata_sob_pilares(ed, fund.id, [s1o.pilares[0]], "Divisa", dimensoes=(1.4, 2.6), lado_divisa="Esquerda",
                               altura=0.6, altura_borda=0.25, nome="S1")
    s1.profundidade, s1.tensao_admissivel = 0.6, 300.0
    s2.contorno = [(-0.9, -0.9), (0.9, -0.9), (0.9, 0.9), (-0.9, 0.9)]
    s2.altura = s2.altura_borda = 0.5
    s2.profundidade, s2.tensao_admissivel = 0.6, 300.0
    fund.sapatas = [s1, s2]
    va = sm.viga_alavanca_entre(ed, fund, s1.id, s2.id, b=0.30, h=0.80)
    fund.vigas_alavanca = [va]
    return proj, ed, va, ps.processar(proj, ed)


def test_projeto_e_reacoes_pela_alavanca(montado):
    _proj, _ed, va, proc = montado
    item = proc.alavancas[va.id]
    assert item.ok, item.erro
    lever = item.calculo["projeto"]["lever"]
    assert lever["f"] == pytest.approx(0.0, abs=1e-9) and lever["z"] == pytest.approx(5.0)
    assert lever["footing1"]["B"] == pytest.approx(1.4) and lever["footing1"]["A"] == pytest.approx(2.6)
    assert lv.excentricidade(lever) == pytest.approx(0.45)
    for c, r in zip(lever["cases"], item.calculo["resultado"]["casos"]):
        assert r["R1"] == pytest.approx(c["N1"] * 5.0 / 4.55)
    assert any(c["nature"] == "De cálculo" for c in lever["cases"])


def test_detalhe_com_o_arranjo_calculado(montado):
    proj, ed, va, proc = montado
    item = proc.alavancas[va.id]
    res = item.calculo["resultado"]
    d = item.dados
    assert d.n_topo == res["viga"]["superior"]["n"] and d.n_fundo == res["viga"]["inferior"]["n"]
    assert d.estribos_sapata.s == pytest.approx(res["viga"]["estribos_sapata"]["s"])
    assert d.principal.n == res["sapata1"]["arranjo"]["n"]
    n = d.distribuicao.n
    assert d.distribuicao.s == pytest.approx((2.6 - 0.06 - 0.010) / (n - 1))
    assert item.dados_s2.malhas["inferior_x"].n > 0
    r = dt.detalhar(proj, ed, ("sapatas",), sapatas=proc)
    assert not any("armação de partida" in a for a in r.avisos)


def test_corte_sem_linha_de_junta(montado):
    """Peça monolítica (regras de desenho técnico): o corte longitudinal sai sem a face da sapata 1 (x = B1), e o topo
    da viga sai sem os trechos sob o P1 (0 a 0,50 m) e o P2 (4,75 a 5,25 m). Oráculo: contorno do topo em x = 0 a
    6,00 m → linhas de 0,50 a 4,75 e de 5,25 a 6,00."""
    from estructo.aplicacoes import sapata_desenho as sd
    _proj, _ed, va, proc = montado
    d = proc.alavancas[va.id].dados
    f = sd._Folha(25)
    avd._corte_longitudinal(f, d, proc.alavancas[va.id].dados_s2, *_niveis(d))
    linhas = [o.primitiva for o in f.objetos if o.primitiva is not None and o.primitiva.tipo == "Linha"
              and o.nivel in (sd.N_BARRA_SUP, sd.N_SECAO)]
    assert not any(abs(p.pontos[0][0] - d.B1) < 1e-9 and abs(p.pontos[1][0] - d.B1) < 1e-9 for p in linhas)
    g = sd._Folha(25)
    avd._contorno_sob_pilares(g, [(0.0, 0.8), (0.0, 0.0), (6.0, 0.0), (6.0, 0.8)], [(0.0, 0.5), (4.75, 5.25)])
    topo = sorted(tuple(x for x, _z in o.primitiva.pontos) for o in g.objetos if o.primitiva.tipo == "Linha")
    assert topo == [(0.5, 4.75), (5.25, 6.0)]


def _niveis(d):
    from estructo.aplicacoes import alavanca as av
    pos, _avisos = av.detalhar(d)
    por_tipo = {p.tipo: p for p in pos}
    return por_tipo, avd.niveis(d, por_tipo), 0.05
