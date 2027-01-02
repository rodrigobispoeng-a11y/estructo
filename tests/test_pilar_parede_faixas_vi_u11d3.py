"""U.11d3 (D-4532 a D-4534): o pilar-parede com «Inércia à torção aproximada» («DSC 1» do TQS) do Modelo VI é armado faixa a
faixa, com os esforços das barras verticais do pórtico com as lajes (D-2930).

Oráculos, todos à mão ou no próprio teste:
- esforços: o pórtico plano de duas colunas e seis travessas por lance do `test_vi_pilar_em_faixas_d2930` (matriz de barra de
  6 GL), lido aqui nas pontas de cada lance;
- resistência: faixa só tracionada, sem concreto: T1 + T2 = N e (T2 − T1)·d/2 = M, cada camada até As·fyd;
- 2ª ordem: αb = 0,6 + 0,4·MB/MA ≥ 0,4 (15.8.2) e M1d,mín = Nd·(0,015 + 0,03·h) (11.3.3.4.3)."""
from __future__ import annotations

import dataclasses
import math

import numpy as np
import pytest

from estructo.analitico import combinacoes as cbn
from estructo.analitico.solver import snapshot as ss
from estructo.concreto.secao.geometria import Barra
from estructo.concreto.secao.materiais import Concreto
from estructo.pilares import dimensionamento as dm
from estructo.pilares import pilar_parede as pp
from estructo.pilares.contrato import EsforcoLamina, EsforcoPilar
from estructo.pilares.opcoes import OpcoesPilar
from tests.test_pilar_dimensionamento_modelo import _modelo
from tests.test_vi_pilar_em_faixas_d2930 import TESTE, A, H, T, W, _barra, _com_forca, _faixas, _vi

FYD = 500.0 / 1.15 / 10.0                  # kN/cm²
DIREITA = (A, 0.0, 1.0, 0.0, W, T)


def _engastado(**k):
    snap, _nos, pid = _vi(so_p1=True, **k)
    return dataclasses.replace(snap, vinculos=tuple(dataclasses.replace(v, restricoes=(True,) * 6, molas=()) for v in snap.vinculos)), pid


def _no_portico(**k):
    snap, pid = _engastado(**k)
    c, s = math.cos(k.get("giro", 0.0)), math.sin(k.get("giro", 0.0))
    topo = next(n.id for n in snap.nos if math.hypot(n.x - A * c, n.y - A * s) < 1e-6 and abs(n.z - 2 * H) < 1e-6)
    return snap, pid, topo


def _plano(e, px, pz, no_nivel=(0.0, 0.0)):
    """{(coluna, lance, ponta): (N, M)} do pórtico plano com as forças no topo da coluna da direita e `no_nivel` no nó dela entre os
    dois lances; N de compressão > 0 e
    M > 0 comprimindo o lado +x."""
    n = 11
    nos = [(s * A, k * H / 5) for s in (-1, 1) for k in range(n)]
    col = [(c * n + q, c * n + q + 1, e * W * T, e * T * W ** 3 / 12) for c in range(2) for q in range(n - 1)]
    tra = [(5 * lc + q, n + 5 * lc + q, e * T * H / 6, e * T * (H / 6) ** 3 / 12) for lc in range(2) for q in range(6)]
    k = np.zeros((66, 66))
    for b in col + tra:
        _barra(k, nos, *b)
    livres = [g for g in range(66) if g // 3 not in (0, n)]
    f = np.zeros(66)
    f[3 * (2 * n - 1)], f[3 * (2 * n - 1) + 1] = px, pz
    f[3 * (n + 5)], f[3 * (n + 5) + 1] = no_nivel
    u = np.zeros(66)
    u[livres] = np.linalg.solve(k[np.ix_(livres, livres)], f[livres])
    out = {}
    for c in range(2):
        for lc in range(2):
            for ponta, q in (("base", 5 * lc), ("topo", 5 * lc + 4)):
                kb = np.zeros((66, 66))
                _barra(kb, nos, *col[c * 10 + q])
                g = kb @ u
                # força e momento (anti-horário) do nó na barra: embaixo, N = +Fz e, comprimindo +x, M = +giro; em cima, o oposto
                no = 3 * (c * n + q + (ponta == "topo"))
                sinal = 1.0 if ponta == "base" else -1.0
                out[c, lc, ponta] = (sinal * g[no + 1], sinal * g[no + 2])
    return out


@pytest.mark.parametrize("giro", [0.0, math.radians(30.0)])
def test_esforcos_de_cada_faixa_nas_pontas_do_lance(giro):
    snap, pid, topo = _no_portico(giro=giro)
    c, s = math.cos(giro), math.sin(giro)
    # 50 kN no plano, 400 para baixo e 8 kN para fora do plano, em +2
    snap = _com_forca(snap, topo, (50.0 * c - 8.0 * s, 50.0 * s + 8.0 * c, -400.0))
    r = ss.resolver_snapshot(snap, "Teste")
    es = cbn.esforcos_de_pilares(snap, {"Teste": r}, [TESTE])
    ref = _plano(r.modulos[_faixas(snap, pid)[0].material_id][0], 50.0, -400.0)
    assert len(es) == 4 and all(len(e.laminas) == 2 for e in es)
    for e in es:                                   # fora do plano, a soma: −8 kN × a altura até o topo (comprime a face +2)
        assert sum(x.M_fora for x in e.laminas) == pytest.approx(-8.0 * (2 * H - e.cota), abs=0.01)
    for e in es:
        for x in e.laminas:
            u, v, du, dv, w, t = x.faixa
            lado = c * u + s * v                                  # a posição no eixo da parede
            assert (abs(lado), -s * u + c * v) == pytest.approx((A, 0.0), abs=1e-6)
            assert (c * du + s * dv, w, t) == pytest.approx((1.0, W, T))
            n, m = ref[int(lado > 0), int(e.cota > H + 1e-6 or (e.estacao == "base" and e.cota > 1e-6)), e.estacao]
            assert (x.N, x.M_plano) == pytest.approx((n, m), rel=2e-3, abs=0.05), (e.estacao, e.cota, lado)


def test_uma_faixa_so_segue_como_barra_unica():
    snap, _pid = _engastado(b=0.70)
    topo = next(n.id for n in snap.nos if abs(n.z - 2 * H) < 1e-6)
    snap = _com_forca(snap, topo, (0.0, 0.0, -100.0))
    es = cbn.esforcos_de_pilares(snap, {"Teste": ss.resolver_snapshot(snap, "Teste")}, [TESTE])
    assert es and all(e.laminas is None for e in es)


def _lam(nome, est, n, mp=0.0, mf=0.0, faixa=DIREITA, comb="C1", pilar="P", lance="L", h=3.0):
    return EsforcoLamina(pilar, lance, nome, est, h if est == "topo" else 0.0, comb, N=n, M_plano=mp, M_fora=mf, faixa=faixa)


def test_demandas_de_uma_faixa_numa_combinacao():
    """Faixa 0,85 × 0,25, ℓ = 3,0 m (λ = 41,57), C30. Topo: 1000 kN, 60 no plano, 20 fora; base: 1040, −30 e 12.
    Pontas: os três esforços com o sinal (M_fora > 0 comprime a face −2, então −20 e −12). Meio: N = 1040 e, no plano,
    αb = 0,6 − 0,4·30/60 = 0,4, logo 24 kN·m. Na espessura, M1d,mín = 1040·(0,015 + 0,03·0,25) = 23,4 > 20, com αb = 0,6 + 0,4·12/20 = 0,84 >
    0,6: 0,6 (15.9.3). λ1 = máx(35; (25 + 12,5·e1/h)/αb) fica em 35 com αb = 0,84, e λ = 41,6 pede 2ª ordem."""
    fs = pp.demandas_da_faixa_do_portico("F2", _lam("F2", "topo", 1000.0, 60.0, 20.0), _lam("F2", "base", 1040.0, -30.0, 12.0),
                                         DIREITA, None, 30000 / 1.4, 3.0, 1.0)
    topo, base, meio = fs
    assert (topo.ni, topo.md_tot, topo.m_plano, topo.com_sinal) == (1000.0, -20.0, 60.0, True)
    assert (base.ni, base.md_tot, base.m_plano, base.com_sinal) == (1040.0, -12.0, -30.0, True)
    assert meio.lam == pytest.approx(3.0 * math.sqrt(12) / 0.25) and not meio.com_sinal
    assert meio.ni == 1040.0 and meio.m1d_min == pytest.approx(23.4) and meio.md_tot >= 23.4
    assert not meio.dispensada and meio.m_plano == pytest.approx(0.4 * 60.0)
    # com γn = 1,25, tudo × 1,25; tracionada, só as duas pontas
    t2, *_ = pp.demandas_da_faixa_do_portico("F2", _lam("F2", "topo", 1000.0, 60.0, 20.0), _lam("F2", "base", 1040.0, -30.0, 12.0),
                                             DIREITA, None, 30000 / 1.4, 3.0, 1.25)
    assert (t2.ni, t2.md_tot, t2.m_plano) == (1250.0, -25.0, 75.0)
    tracao = pp.demandas_da_faixa_do_portico("F2", _lam("F2", "topo", -10.0), _lam("F2", "base", -40.0), DIREITA, None, 3e4 / 1.4, 3.0, 1.0)
    assert [f.ni for f in tracao] == [-10.0, -40.0]


def test_aba_importada_mais_curta_que_a_espessura():
    """Parede de 0,25 com um trecho de aba de 0,12 (ao longo de x): a faixa importada vem 0,25 × 0,12 com a direção em y. Vira 0,12 × 0,25
    com a direção em −x, e o vetor momento não muda: M = (Mx, My) = M_fora·e1 + M_plano·e2, com e2 = e1 girado de +90°."""
    e = _lam("F1", "topo", 100.0, 7.0, 3.0, faixa=(0.2, 0.1, 0.0, 1.0, 0.25, 0.12))
    g = pp.faixa_ao_longo_da_parede(e, {0.25})
    assert g.faixa == pytest.approx((0.2, 0.1, -1.0, 0.0, 0.12, 0.25)) and g.N == 100.0

    def vetor(x):
        dx, dy = x.faixa[2:4]
        return x.M_fora * dx - x.M_plano * dy, x.M_fora * dy + x.M_plano * dx
    assert vetor(e) == pytest.approx((-7.0, 3.0)) and vetor(g) == pytest.approx((-7.0, 3.0))
    inteira = _lam("F1", "topo", 100.0, 7.0, 3.0)
    assert pp.faixa_ao_longo_da_parede(inteira, {0.25}) is inteira


def test_faixa_gira_so_quando_atravessada():
    """Décimos de milímetro a menos na espessura (vértice importado fora do lugar) não giram a faixa de 0,75 × 0,25, nem o
    trecho de 0,25 numa parede de 0,20; o de 0,30 de uma parede de 0,40 gira, mesmo com outra parede de 0,25 na seção."""
    def gira(w, t, *paredes):
        e = _lam("F1", "topo", 100.0, 7.0, 3.0, faixa=(0.0, 0.0, 1.0, 0.0, w, t))
        return pp.faixa_ao_longo_da_parede(e, set(paredes)).faixa[4:] == (t, w)
    assert not gira(0.75, 0.2495, 0.25)
    assert not gira(0.25, 0.20, 0.20, 0.25)
    assert gira(0.40, 0.30, 0.40, 0.25)


def test_gama_n_da_parede_com_a_aba_curta():
    """T de mesa 1,50 × 0,25 e alma de 0,25 × 0,12: γn = 1 (0,25 ≥ 0,19 m), mesmo com uma faixa de 0,12."""
    ed, p, pav = _modelo("Em T", abas=[(1.5, 0.25), (0.37, 0.25)])
    lances = {"F1": (0.0, 0.0, 1.0, 0.0, 0.9, 0.25), "F2": (0.0, -0.2, 1.0, 0.0, 0.25, 0.12)}
    por = {"C1": {est: {k: _lam(k, est, 100.0, faixa=v) for k, v in lances.items()} for est in ("topo", "base")}}
    fs = [d.faixa for d in dm.demandas_das_faixas_do_portico(p, p.lance(pav.id), por, None, 3e4 / 1.4, 3.0, OpcoesPilar(), 30.0)]
    assert {f.ni for f in fs} == {100.0} and {f.espessura for f in fs} == {0.25}


def _demanda(n, mf=0.0, mp=0.0, lugar=(0.0, 0.0, 1.0, 0.0, 0.75, 0.25)):
    return pp.DemandaFaixa("C1", pp.SegundaOrdemFaixa("F1", 1, lugar[4], lugar[5], 0.0, 0.0, n, mf, 0.0, 1.0, True, mf, m_plano=mp,
                                                      lugar=lugar, com_sinal=True))


def _passa(barras, *demandas):
    return pp.verificar_faixas([], barras, demandas, Concreto(25.0)) is None


def test_faixa_tracionada_com_momento_no_plano():
    """Faixa 0,75 × 0,25 com 4 φ20 nos cantos (sem concreto além delas, para a conta ser só do aço), tração de 400 kN. Cada
    camada dá 2·3,1416·43,478 = 273,18 kN; a outra fica com 126,82 kN, ainda tracionada: Mmáx = 0,375·(273,18 − 126,82) =
    54,89 kN·m. A verificação só na espessura aceitaria qualquer M no plano."""
    barras = [Barra(x, y, 20.0) for x in (-0.375, 0.375) for y in (-0.125, 0.125)]
    t = 2 * math.pi * FYD
    m_max = 0.375 * (t - (400.0 - t))
    assert m_max == pytest.approx(54.89, abs=0.01)
    assert _passa(barras, _demanda(-400.0, mp=0.99 * m_max)) and _passa(barras, _demanda(-400.0, mp=-0.99 * m_max))
    assert not _passa(barras, _demanda(-400.0, mp=1.01 * m_max))
    assert "no plano" in pp.verificar_faixas([], barras, [_demanda(-400.0, mp=1.01 * m_max)], Concreto(25.0))


@pytest.mark.parametrize("giro", [0.0, 90.0, 210.0])
def test_sinais_dos_dois_momentos_da_faixa(giro):
    """2 φ20 de um lado e 2 φ16 do outro, nos cantos, tração de 300 kN: T20 = 273,18 e T16 = 2·2,0106·43,478 = 174,83 kN.
    - no plano (φ20 na ponta +1): M > 0 comprime a ponta +1, a tração vai aos φ16: 0,375·(174,83 − 125,17) = 18,6 kN·m; M < 0:
      0,375·(273,18 − 26,82) = 92,4 kN·m;
    - na espessura (φ20 na face +2, braço 0,125): 6,21 e 30,8 kN·m.
    Vale com a faixa em qualquer posição e direção na seção."""
    c, s = math.cos(math.radians(giro)), math.sin(math.radians(giro))
    lugar = (0.3, -0.4, c, s, 0.75, 0.25)

    def na_secao(x, y, phi):
        return Barra(0.3 + c * x - s * y, -0.4 + s * x + c * y, phi)
    cantos = [(x, y) for x in (-0.375, 0.375) for y in (-0.125, 0.125)]
    plano = [na_secao(x, y, 20.0 if x > 0 else 16.0) for x, y in cantos]
    assert _passa(plano, _demanda(-300.0, mp=18.4, lugar=lugar)) and not _passa(plano, _demanda(-300.0, mp=18.9, lugar=lugar))
    assert _passa(plano, _demanda(-300.0, mp=-91.5, lugar=lugar)) and not _passa(plano, _demanda(-300.0, mp=-93.3, lugar=lugar))
    fora = [na_secao(x, y, 20.0 if y > 0 else 16.0) for x, y in cantos]
    assert _passa(fora, _demanda(-300.0, mf=6.1, lugar=lugar)) and not _passa(fora, _demanda(-300.0, mf=6.3, lugar=lugar))
    assert _passa(fora, _demanda(-300.0, mf=-30.5, lugar=lugar)) and not _passa(fora, _demanda(-300.0, mf=-31.1, lugar=lugar))


def test_barra_na_divisa_das_faixas_nao_entra_em_nenhuma():
    """D-4533. Parede 1,50 × 0,25 em duas faixas de 0,75: com 7 barras por face a do meio cai na divisa e cada faixa fica com 3
    por face; com 8 por face, 4."""
    lugares = [(x, 0.0, 1.0, 0.0, 0.75, 0.25) for x in (-0.375, 0.375)]
    for n, cada in ((7, 6), (8, 8)):
        barras = [Barra(-0.7 + 1.4 * i / (n - 1), y, 12.5) for i in range(n) for y in (-0.08, 0.08)]
        por = pp.barras_das_faixas_do_portico(lugares, barras)
        assert [len(por[k]) for k in lugares] == [cada, cada]
        assert sorted(b.x for b in por[lugares[0]])[0] == pytest.approx(-0.7 + 0.375)      # nos eixos da faixa


def _parede(n, mf, mp, dn=0.0, t=0.0, forma="Retangular", b=1.50, h=0.25, angulo=0.0, **opcoes):
    """Lance de 3,0 m da parede 1,50 × 0,25 com duas faixas de 0,75 e os esforços das faixas dados (os da seção inteira são a
    soma deles no centroide)."""
    ed, p, pav = _modelo(forma, b=b, h=h, angulo=angulo)
    p.cobrimento, p.pilar_parede = 0.03, "Inércia à torção aproximada"
    c, s = math.cos(angulo), math.sin(angulo)
    lugares = {f"F{i + 1}": (c * x, s * x, c, s, 0.75, 0.25) for i, x in enumerate((-0.375, 0.375))}
    es = []
    for est, sinal in (("base", 1.0), ("topo", -1.0)):
        lams = tuple(_lam(k, est, n / 2 + d, sinal * mp, sinal * mf, lugares[k], pilar=p.id, lance=pav.id)
                     for k, d in (("F1", -dn), ("F2", dn)))
        m2, m1 = sinal * 2 * mp + 2 * dn * 0.375, sinal * 2 * mf       # em torno dos eixos 2 e 1 da parede
        es.append(EsforcoPilar(p.id, pav.id, est, 3.0 if est == "topo" else 0.0, "C1", N=n, T=t, laminas=lams,
                               Mx=c * m1 - s * m2, My=s * m1 + c * m2))
    (r,) = dm.dimensionar_pilares(ed, es, opcoes=OpcoesPilar(**opcoes)).values()
    return r, p, pav, es


@pytest.mark.parametrize("angulo", [0.0, math.radians(30.0)])
def test_lance_armado_pela_faixa_tracionada(angulo):
    """N = 400 kN com ±700 kN entre as faixas: a F1 fica com −500 kN e a F2 com +900. Só de aço, a F1 pede 500/43,478 = 11,5 cm²
    (a metade da parede), e a seção inteira não mostra isso sozinha: a soma dá N = 400 com M no plano."""
    r, p, pav, _es = _parede(400.0, 2.0, 15.0, dn=700.0, angulo=angulo)
    antes, *_ = _parede(400.0, 2.0, 15.0, dn=700.0, angulo=angulo, faixas_do_portico=False)
    assert r.ok and antes.ok, r.pendencias
    assert {d.faixa.lugar[4:] for d in r.faixas} == {(0.75, 0.25)} and len(r.faixas) == 2 * 2 + 1
    barras = dm.filtro_do_lance(p, pav.id, r.faixas, r.escolha.secao.concreto)._barras(r.escolha.secao)
    f1 = pp.barras_das_faixas_do_portico([d.faixa.lugar for d in r.faixas], barras)[(-0.375, 0.0, 1.0, 0.0, 0.75, 0.25)]
    assert sum(math.pi * b.bitola_mm ** 2 / 400 for b in f1) > 500.0 / FYD
    filtro = dm.filtro_do_lance(p, pav.id, r.faixas, r.escolha.secao.concreto)
    assert filtro(r.escolha.secao) is None and "15.9.3" in filtro(antes.escolha.secao)
    assert r.escolha.arranjo.area > 1.1 * antes.escolha.arranjo.area


def test_torcao_ja_esta_nas_faixas():
    """D-4534 e D-4536: o pórtico já levou o torsor às faixas, como o TQS (equilíbrio do pórtico em faixas). A Asl não sai das barras
    delas nem das da seção inteira: o arranjo com T é o mesmo do lance sem T. O estribo continua com a torção."""
    r, *_ = _parede(1500.0, 5.0, 20.0, t=60.0)
    sem_t, *_ = _parede(1500.0, 5.0, 20.0)
    assert r.ok and r.faixas and r.torcao_no_arranjo == {}, r.pendencias
    assert r.escolha.arranjo == sem_t.escolha.arranjo
    assert r.transversal.asl_torcao > 0.0 and sem_t.transversal.asl_torcao == 0.0
    antes, *_ = _parede(1500.0, 5.0, 20.0, t=60.0, faixas_do_portico=False)
    assert antes.torcao_no_arranjo and antes.escolha.arranjo.area > r.escolha.arranjo.area


def test_torcao_da_combinacao_sem_faixas_segue_descontada():
    """A combinação com nó interno não tem as faixas do pórtico (D-4532): a Asl dela continua fora das barras, e só a dela."""
    _r, _p, _pav, es = _parede(1500.0, 5.0, 20.0, t=60.0)
    ed, p, pav = _modelo("Retangular", b=1.50, h=0.25)
    p.cobrimento, p.pilar_parede = 0.03, "Inércia à torção aproximada"
    todos = [dataclasses.replace(e, pilar=p.id, lance=pav.id) for e in es]
    outra = [dataclasses.replace(e, combinacao="C2") for e in todos]
    todos += [*outra, dataclasses.replace(outra[0], estacao="intermediaria", cota=1.5)]
    (r,) = dm.dimensionar_pilares(ed, todos, opcoes=OpcoesPilar()).values()
    assert r.torcao_nas_faixas == ("C1",) and set(r.torcao_no_arranjo) == {"C2"}
    assert "descontada das barras na" in r.destino_da_asl("C2") and "D-4536" in r.destino_da_asl("C1")


def test_torsor_arma_a_parede_pela_flexao_das_faixas():
    """Premissa da D-4536: T = V·0,75 com V oposto nas duas faixas; em 3,0 m, M na espessura = ±V·1,5. Com T = 60, V = 80 kN e
    M = 120 kN·m por faixa. Braço de no máximo 0,25 − 0,03 = 0,22 m: sem N, cada faixa pediria ao menos 120/(0,22·fyd) = 12,5 cm² na
    face tracionada; o N de 100 kN por faixa alivia no máximo 100/fyd = 2,3 cm²."""
    ed, p, pav = _modelo("Retangular", b=1.50, h=0.25)
    p.cobrimento, p.pilar_parede = 0.03, "Inércia à torção aproximada"
    es = [EsforcoPilar(p.id, pav.id, est, 3.0 if est == "topo" else 0.0, "C1", N=200.0, T=60.0, laminas=tuple(
        _lam(k, est, 100.0, mf=s * lado * 120.0, faixa=(x, 0.0, 1.0, 0.0, 0.75, 0.25))
        for k, x, lado in (("F1", -0.375, -1), ("F2", 0.375, 1)))) for est, s in (("base", 1), ("topo", -1))]
    (r,) = dm.dimensionar_pilares(ed, es, opcoes=OpcoesPilar()).values()
    assert r.ok and r.torcao_no_arranjo == {}, r.pendencias
    # as duas faces das duas faixas (o momento troca de sinal do topo para a base)
    assert r.escolha.arranjo.area * 1e4 > 4 * (120.0 / (0.22 * FYD) - 100.0 / FYD)


@pytest.mark.parametrize("b, parede", [(1.25, False), (1.27, True)])
def test_retangulo_ate_cinco_para_um_nao_tem_faixas(b, parede):
    """D-4535: 14.4.2.4 define o pilar-parede pela maior dimensão acima de cinco vezes a menor. Com 1,25 × 0,25 (5:1) o lance
    é armado só pela seção inteira, como o TQS; com 1,27 × 0,25, pelas faixas."""
    r, *_ = _parede(400.0, 2.0, 15.0, dn=700.0, b=b)
    antes, *_ = _parede(400.0, 2.0, 15.0, dn=700.0, b=b, faixas_do_portico=False)
    assert r.localizados.pilar_parede is parede and bool(r.faixas) is parede
    assert (r.escolha.arranjo == antes.escolha.arranjo) is not parede


def test_no_interno_ou_criterio_desligado_fica_com_a_secao_inteira():
    _r, _p, _pav, es = _parede(1500.0, 5.0, 20.0)
    assert set(dm._combinacoes_por_faixa(es, OpcoesPilar())) == {"C1"}
    assert dm._combinacoes_por_faixa(es, OpcoesPilar(faixas_do_portico=False)) == {}
    meio = dataclasses.replace(es[0], estacao="intermediaria", cota=1.5)
    assert dm._combinacoes_por_faixa([*es, meio], OpcoesPilar()) == {}
    sem = [dataclasses.replace(e, laminas=None) for e in es]
    assert dm._combinacoes_por_faixa(sem, OpcoesPilar()) == {}


def test_n_quase_permanente_de_cada_faixa():
    """D-3512: faixa de 0,75 × 0,10 com ℓ = 3,0 m (λ = 103,9): a fluência usa o N quase permanente da própria faixa."""
    lugar = (0.0, 0.0, 1.0, 0.0, 0.75, 0.10)
    es = [_lam("F1", e, 300.0, mf=2.0, faixa=lugar) for e in ("topo", "base")]
    def md(n_qp):
        return pp.demandas_da_faixa_do_portico("F1", *es, lugar, None, 3e4 / 1.4, 3.0, 1.0, n_qp, nm1r=True, fluencia_phi=2.5,
                                               fck=30.0)[-1].md_tot
    assert md(200.0) > md(50.0) > 0.0


def test_poligono_do_tqs_que_e_um_t():
    """D-2061: o polígono importado que é um T (parede 1,50 × 0,25 com um ressalto de 0,20 × 0,075) é armado como T, girado em
    relação ao desenho: as faixas, que vêm nos eixos globais, acompanham. Centroide a 0,015·0,1625/0,39 = 0,00625 m do eixo da
    parede. A F1, tracionada com 500 kN, pede 11,5 cm² do lado −x; a F2, comprimida, não."""
    ed, p, pav = _modelo("Retangular", b=1.50, h=0.25)
    p.cobrimento, p.pilar_parede = 0.03, "Inércia à torção aproximada"
    lc = p.lance(pav.id)
    lc.poligono = [(-0.75, -0.125), (0.75, -0.125), (0.75, 0.125), (0.10, 0.125), (0.10, 0.20), (-0.10, 0.20), (-0.10, 0.125), (-0.75, 0.125)]
    p.forma = "Poligonal"
    es = [EsforcoPilar(p.id, pav.id, est, z, "C1", N=400.0, My=525.0, laminas=(
        _lam("F1", est, -500.0, faixa=(-0.375, -0.00625, 1.0, 0.0, 0.75, 0.25)),
        _lam("F2", est, 900.0, faixa=(0.375, -0.00625, 1.0, 0.0, 0.75, 0.25))))
        for est, z in (("base", 0.0), ("topo", 3.0))]
    (r,) = dm.dimensionar_pilares(ed, es, opcoes=OpcoesPilar()).values()
    assert r.faixas and r.ok, r.pendencias
    filtro = dm.filtro_do_lance(p, pav.id, r.faixas, r.escolha.secao.concreto)
    assert filtro(r.escolha.secao) is None
    barras = filtro._barras(r.escolha.secao)
    por = pp.barras_das_faixas_do_portico([d.faixa.lugar for d in r.faixas], barras)
    f1 = next(d.faixa.lugar for d in r.faixas if d.faixa.lamina == "F1")
    assert sum(math.pi * b.bitola_mm ** 2 / 400 for b in por[f1]) > 500.0 / FYD


def test_cinco_para_um_exato_nao_e_pilar_parede():
    """D-4535: 1,80 > 5 · 0,36 em ponto flutuante, mas não na 14.4.2.4."""
    from types import SimpleNamespace
    assert not pp.eh_pilar_parede([SimpleNamespace(comprimento=1.80, espessura=0.36)])
    assert pp.eh_pilar_parede([SimpleNamespace(comprimento=1.81, espessura=0.36)])


def test_torcao_na_secao_nao_retangular():
    """D-4536 no L, no U e no T (parede 1,50 × 0,25 com um ressalto de 0,20 × 0,20; centroide a 0,04·0,225/0,415 = 0,0217 m do
    eixo da parede): o arranjo com T é o do lance sem T; com o critério desligado, a Asl sai das barras e ele cresce."""
    ed, p, pav = _modelo("Retangular", b=1.50, h=0.25)
    p.cobrimento, p.pilar_parede, p.forma = 0.03, "Inércia à torção aproximada", "Poligonal"
    p.lance(pav.id).poligono = [(-0.75, -0.125), (0.75, -0.125), (0.75, 0.125), (0.10, 0.125), (0.10, 0.325), (-0.10, 0.325),
                                (-0.10, 0.125), (-0.75, 0.125)]
    def lance(t, **opcoes):
        es = [EsforcoPilar(p.id, pav.id, est, z, "C1", N=1500.0, T=t, laminas=tuple(
            _lam(k, est, 750.0, faixa=(x, -0.0217, 1.0, 0.0, 0.75, 0.25)) for k, x in (("F1", -0.375), ("F2", 0.375))))
            for est, z in (("base", 0.0), ("topo", 3.0))]
        (r,) = dm.dimensionar_pilares(ed, es, opcoes=OpcoesPilar(**opcoes)).values()
        return r
    r, sem_t, antes = lance(40.0), lance(0.0), lance(40.0, faixas_do_portico=False)
    assert r.ok and r.faixas and r.torcao_no_arranjo == {} and any(c.torcoes for c in r.transversal.combinacoes), r.pendencias
    assert r.escolha.arranjo == sem_t.escolha.arranjo
    assert antes.torcao_no_arranjo and antes.escolha.arranjo.area > r.escolha.arranjo.area


def test_tela_diz_onde_entrou_a_asl(qtbot):
    from estructo_ui.janelas.calculadora_pilar import JanelaCalculadoraPilar
    j = JanelaCalculadoraPilar()
    qtbot.addWidget(j)
    j.resultado, j.erro = _parede(1500.0, 5.0, 20.0, t=60.0)[0], None
    assert "o torsor já está nos esforços das faixas" in j._html() and "(descontada das barras" not in j._html()
    j.resultado = _parede(1500.0, 5.0, 20.0, t=60.0, faixas_do_portico=False)[0]
    assert "(descontada das barras na verificação do arranjo" in j._html()
