"""U.11d4 (D-4635 a D-4637): momento torsor do pilar-parede de barra única convertido em N e M por faixa, como o TQS Pilar."""
import dataclasses
import math

import pytest

from estructo.pilares import dimensionamento as dm
from estructo.pilares import pilar_parede as pp
from estructo.pilares.contrato import EsforcoPilar
from estructo.pilares.opcoes import OpcoesPilar
from estructo.pilares.torcao_laminar import (
    Faixa,
    esforcos_por_torsor,
    rigidez_torcao,
)
from tests.test_pilar_dimensionamento_modelo import _modelo

OPCAO = "Inércia à torção aproximada"


def test_duas_faixas_a_mao():
    """Parede 1,00 × 0,20 em x, em duas faixas de 0,50, com lance de 0,50 m (um trecho só: as horizontais ficam nos nós rígidos da
    base e do topo). Cada faixa é uma coluna biengastada a r = 0,25 m do centro, e o torsor inteiro vai à flexão delas: T = 1 dá
    V = 1/(2r) = 2 kN em cada uma e M = V·L/2 = 0,5 kN·m na base e no topo. T > 0 (anti-horário) leva o topo da faixa de +x para
    +y: a base comprime o lado +y, a face +2, que é M_fora < 0. Não há normal nem momento no plano."""
    faixas = (Faixa(-0.25, 0.0, 1.0, 0.0, 0.5, 0.2), Faixa(0.25, 0.0, 1.0, 0.0, 0.5, 0.2))
    a, b = esforcos_por_torsor(faixas, 0.5)
    assert a == pytest.approx((0.0, 0.0, 0.5, 0.0, 0.5), abs=5e-4)
    assert b == pytest.approx((0.0, 0.0, -0.5, 0.0, -0.5), abs=5e-4)


def test_sinal_no_plano_a_mao():
    """Duas faixas paralelas a x, soltas (não se tocam), em y = ±0,5: T > 0 leva a de +y para −x. A base dela comprime a ponta −x
    (M no plano < 0) e a de −y a ponta +x. L = 3 m, V = 1/(2·0,5) = 1 kN e M = V·L/2 = 1,5 kN·m."""
    faixas = (Faixa(0.0, 0.5, 1.0, 0.0, 0.5, 0.2), Faixa(0.0, -0.5, 1.0, 0.0, 0.5, 0.2))
    a, b = esforcos_por_torsor(faixas, 3.0)
    assert a[0] == pytest.approx(0.0, abs=1e-6) and a[1] == pytest.approx(-1.5, rel=1e-3)
    assert b[1] == pytest.approx(1.5, rel=1e-3) and abs(a[2]) < 0.02 * abs(a[1])


def test_modelo_do_tqs():
    """Os esforços por giro unitário que o TQS V22 grava (PNUCRIG.DAT), em tf e m, com E = 1,1 × 3,188e6: parede 19 × 100 em duas
    faixas, L = 3,06 m (Mz 223,46; M fora 232,80; torção própria 24,10 em cada faixa) e núcleo em L 23 × 233 + 57 × 19, L = 3,26 m
    (Mz 9441,3; torções próprias 19,10, 23,07, 21,72 e 13,41), faixa a faixa, com o maior de cada componente na altura. Por
    unidade de torsor, com ele todo na flexão: esforço/(Mz − Σ torções próprias)."""
    e = 1.1 * 3.188e6
    parede = (Faixa(0.0, -0.25, 0.0, 1.0, 0.5, 0.19), Faixa(0.0, 0.25, 0.0, 1.0, 0.5, 0.19))
    assert rigidez_torcao(parede, 3.06, e) == pytest.approx(223.46, rel=1e-3)
    for f in esforcos_por_torsor(parede, 3.06):
        assert abs(f[4]) == pytest.approx(232.80 / (223.46 - 2 * 24.10), rel=1e-3) and f[0] == pytest.approx(0.0, abs=1e-9)
    v = 2.33 / 3
    nucleo = (*(Faixa(0.0, v * k, 0.0, 1.0, v, 0.23) for k in (1, 0, -1)), Faixa(0.40, v * 1.5 - 0.095, 1.0, 0.0, 0.57, 0.19))
    assert rigidez_torcao(nucleo, 3.26, e) == pytest.approx(9441.3, rel=1e-3)
    tqs = ((11664.8, 2703.8, 1666.9), (4241.9, 2418.3, 232.0), (6089.3, 1840.4, 1560.6), (21995.9, 6018.2, 706.6))
    flexao = 9441.3 - (19.10 + 23.07 + 21.72 + 13.41)
    for f, esperado in zip(esforcos_por_torsor(nucleo, 3.26), tqs, strict=True):
        assert (abs(f[0]), abs(f[3]), abs(f[4])) == tuple(pytest.approx(x / flexao, rel=5e-3) for x in esperado)


@pytest.mark.parametrize("giro", [0.0, math.radians(30.0)])
def test_faixas_somam_os_esforcos_da_secao(giro):
    """Equilíbrio na base do núcleo em L do teste anterior: a soma das faixas dá N, Mx e My do pilar (My = Σ N·x + momentos delas em
    torno de y), sem torsor. Com T, a parcela do topo é a oposta da da base."""
    v, c, s = 2.33 / 3, math.cos(giro), math.sin(giro)
    fs = [Faixa(0.0, v * k, 0.0, 1.0, v, 0.23) for k in (1, 0, -1)] + [Faixa(0.40, v * 1.5 - 0.095, 1.0, 0.0, 0.57, 0.19)]
    a = sum(f.w * f.t for f in fs)
    xc, yc = sum(f.w * f.t * f.x for f in fs) / a, sum(f.w * f.t * f.y for f in fs) / a
    fs = [Faixa(c * (f.x - xc) - s * (f.y - yc), s * (f.x - xc) + c * (f.y - yc), c * f.dx - s * f.dy, s * f.dx + c * f.dy, f.w, f.t) for f in fs]
    e = EsforcoPilar("P", "L", "base", 0.0, "C1", N=3000.0, Mx=180.0, My=-95.0, n_qp=2000.0)
    xs = pp.esforcos_da_barra_unica(e, fs, 3.26)
    assert sum(x.N for x in xs) == pytest.approx(3000.0) and sum(x.n_qp for x in xs) == pytest.approx(2000.0)
    # vetor momento da faixa: M_plano no eixo 2 (−dy, dx) e M_fora no eixo 1 (dx, dy); N em (x, y): Mx = −N·y, My = +N·x
    assert sum(-x.N * f.y - x.M_plano * f.dy + x.M_fora * f.dx for x, f in zip(xs, fs, strict=True)) == pytest.approx(180.0)
    assert sum(x.N * f.x + x.M_plano * f.dx + x.M_fora * f.dy for x, f in zip(xs, fs, strict=True)) == pytest.approx(-95.0)
    so_t = dataclasses.replace(e, N=0.0, Mx=0.0, My=0.0, T=70.0)
    base, topo = (pp.esforcos_da_barra_unica(dataclasses.replace(so_t, estacao=x), fs, 3.26) for x in ("base", "topo"))
    for b, t in zip(base, topo, strict=True):
        assert (b.N, b.M_plano, b.M_fora) == (pytest.approx(-t.N), pytest.approx(-t.M_plano), pytest.approx(-t.M_fora))


def _lance(t, opcao=OPCAO, n=1500.0, b=1.50, h=0.25, forma="Retangular", abas=None, **opcoes):
    ed, p, pav = _modelo(forma, b=b, h=h, abas=abas)
    p.cobrimento, p.pilar_parede = 0.03, opcao
    es = [EsforcoPilar(p.id, pav.id, est, z, "C1", N=n, T=t) for est, z in (("base", 0.0), ("topo", 3.0))]
    (r,) = dm.dimensionar_pilares(ed, es, opcoes=OpcoesPilar(**opcoes)).values()
    return r


def test_parede_de_barra_unica_com_torsor():
    """Parede 1,50 × 0,25 (duas faixas de 0,75), N = 1500 kN e T = 60 kN·m: o lance atende sem a Asl fora das barras, a demanda da base de
    cada faixa tem N = 750 kN (o torsor não muda a normal numa parede reta) e momentos opostos na espessura; o estribo segue
    com a torção. Com o critério desligado, a Asl continua saindo das barras."""
    r = _lance(60.0)
    assert r.ok and r.torcao_nas_faixas == ("C1",) and r.torcao_no_arranjo == {}, r.pendencias
    pontas = {d.faixa.lamina: d.faixa for d in r.faixas if d.faixa.lugar and d.faixa.com_sinal}
    assert {k: f.ni for k, f in pontas.items()} == pytest.approx({"F1": 750.0, "F2": 750.0})
    assert pontas["F1"].md_tot == pytest.approx(-pontas["F2"].md_tot) and abs(pontas["F1"].md_tot) > 5.0
    assert r.transversal.asl_torcao > 0.0 and "já está nos esforços das faixas" in r.destino_da_asl("C1")
    antes = _lance(60.0, faixas_do_portico=False)
    assert antes.torcao_nas_faixas == () and antes.torcao_no_arranjo


def test_torsor_arma_a_parede():
    """A faixa com T = 140 kN·m e N = 300 kN: o momento M na espessura sai da demanda. Com braço de no máximo 0,25 − 0,03 = 0,22 m, cada face
    de cada faixa pede ao menos M/(0,22·fyd) − N/fyd, com N = 150 kN na faixa e fyd = 43,48 kN/cm²."""
    r = _lance(140.0, n=300.0)
    m = max(abs(d.faixa.md_tot) for d in r.faixas if d.faixa.com_sinal)
    minimo = 4 * (m / (0.22 * 43.478) - 150.0 / 43.478)
    assert r.ok and minimo > 15.0 and r.escolha.arranjo.area * 1e4 > minimo


def test_nucleo_em_u_de_barra_unica():
    r = _lance(80.0, n=3000.0, forma="Em U", abas=[(2.0, 0.20), (1.2, 0.20), (1.2, 0.20)])
    assert r.ok and r.torcao_nas_faixas == ("C1",) and r.torcao_no_arranjo == {}, r.pendencias
    assert len({d.faixa.lamina for d in r.faixas}) >= 4


@pytest.mark.parametrize("forma, abas", [("Retangular", None), ("Em L", [(1.5, 0.2), (1.2, 0.2)])])
def test_parede_sem_a_opcao_desconta_a_asl_nas_faixas(forma, abas):
    """D-4636: com a torção da seção (opção «Não»), a Asl sai das barras também nas faixas da 15.9.3, e a pendência «pilar-parede com
    torção» some."""
    r = _lance(20.0, opcao="Não", forma=forma, abas=abas, h=0.20 if abas is None else 0.25)
    assert r.faixas and r.torcao_no_arranjo and r.torcao_nas_faixas == () and r.ok, r.pendencias


def test_retangulo_curto_e_no_interno_ficam_na_secao_inteira():
    """D-4535: 1,25 × 0,25 não é pilar-parede. Com esforço no meio do lance (nó interno), a combinação fica na seção inteira e nas
    faixas de 3h, com a Asl fora das barras, até o U.11d5."""
    r = _lance(20.0, b=1.25)
    assert not r.faixas and r.torcao_no_arranjo
    ed, p, pav = _modelo("Retangular", b=1.50, h=0.25)
    p.cobrimento, p.pilar_parede = 0.03, OPCAO
    es = [EsforcoPilar(p.id, pav.id, est, z, "C1", N=1500.0, T=20.0) for est, z in (("base", 0.0), ("intermediaria", 1.5), ("topo", 3.0))]
    (r,) = dm.dimensionar_pilares(ed, es, opcoes=OpcoesPilar()).values()
    assert r.ok and r.torcao_nas_faixas == () and r.torcao_no_arranjo and not any(d.faixa.lugar for d in r.faixas), r.pendencias
