"""PRE.11a (24/12/2026, D-2925, D-2926 e D-3347): a viga pré-moldada no saque, no içamento e na montagem, e a ligação com a capa.

Oráculos à mão. Peça 30 × 50 com capa de 10 cm na largura dela e mesa de 90 × 5 por cima (65 cm no total), vão de 8 m.
"""
import math

import pytest
from test_viga_peca_armadura_pre16c import _edificio, _ferros, _textos
from test_viga_peca_unica_pre16c import _dados, _uniforme

from estructo.aplicacoes import detalhar
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.vigas import peca_etapas as pe
from estructo.vigas import peca_unica as pv

CAPA = pe.Capa(((0.0, 0.3, 0.5, 0.6), (-0.3, 0.6, 0.6, 0.65)), 25.0)
SECAO = ((0.0, 0.0), (0.3, 0.0), (0.3, 0.5), (0.0, 0.5))
FYD = 500 / 1.15


def _fctd(fck):
    return 0.7 * 0.3 * fck ** (2 / 3) / 1.4


def _com_capa(q=40.0, g=12.0, capa=CAPA, secao=None, **outros):
    s = secao or pv.secao_da_peca(SECAO, "")
    base = dict(vao=8.0, peso=3.75, alca=1.6, fck_saque=20.0, fck_levantamento=28.0, dentes=(None, None), capa=capa,
                montagem=pv.biapoiados([_uniforme(g, 8.0)], 0.0, 0.0, 8.0))
    return _dados(s, q=q, **{**base, **outros})


# --- contas soltas ------------------------------------------------------------------------------------
def test_junta_rugosa_sem_aco_ate_o_beta_c():
    """fck 25: fctd = 1,2825 MPa; a junta sem aço leva 0,3 × 1,2825 = 0,385 MPa."""
    assert pe.taxa_necessaria(0.384, 25.0) == 0.0
    assert pe.ligar(1000.0, 4.0, 0.75, 25.0).taxa == 0.0                 # 0,333 MPa


def test_aco_da_junta():
    """Fmd = 1000 kN em 4,0 × 0,3 m: τSd = 0,8333 MPa. Com ρ = 0,002 + 0,003·k: 0,9·k·434,78·ρ + (0,3 + 0,3·k)·1,2825 = 0,8333, ou
    1,1739·k² + 1,1674·k − 0,4486 = 0, k = 0,2961, ρ = 0,002888 e As/s = 0,002888 × 30 × 100 = 8,66 cm²/m."""
    r = pe.ligar(1000.0, 4.0, 0.3, 25.0)
    assert r.tau_sd == pytest.approx(0.8333, abs=1e-4) and r.limite == pytest.approx(0.25 * 25 / 1.4)
    assert r.asw == pytest.approx(8.66, abs=0.01) and r.atende
    # acima de 0,5 %: ρ = (τ − 0,6·fctd)/(0,9·fyd)
    assert pe.ligar(3600.0, 4.0, 0.3, 25.0).taxa == pytest.approx((3.0 - 0.6 * _fctd(25)) / (0.9 * FYD))
    assert not pe.ligar(6000.0, 4.0, 0.3, 25.0).atende


def test_compressao_da_secao_composta():
    """Até 12 cm: mesa 0,90 × 0,05 e 7 cm de 0,30: 0,066 m², momento 0,045 × 0,025 + 0,021 × 0,085 = 0,00291."""
    da_peca = pv._comprimido(SECAO, 0.5, True)
    f = pe.comprimido_composto(da_peca, 0.5, CAPA)
    assert f(0.12) == pytest.approx((0.066, 0.00291 / 0.066))
    assert f(0.65)[0] == pytest.approx(0.045 + 0.03 + 0.15)


def test_modulo_inferior_da_composta():
    """Capa de 30 × 10 sobre 30 × 50 é uma seção de 30 × 60: 0,3 × 0,6²/6."""
    capa = pe.Capa(((0.0, 0.3, 0.5, 0.6),), 25.0)
    assert pe.modulo_inferior((0.15, 0.25, 0.3 * 0.5 ** 3 / 12), 0.5, capa) == pytest.approx(0.018)


def test_cortante_da_peca_suspensa():
    """10 kN/m em 8 m, alças a 1 m: 10 kN no balanço e 30 kN para dentro da alça."""
    def v(de, ate, alca=1.0):
        return pe.cortante_suspensa(10.0, 8.0, alca, de, ate)
    assert v(0.0, 8.0) == pytest.approx(30.0) and v(0.0, 0.9) == pytest.approx(9.0)
    assert v(2.0, 3.0) == pytest.approx(20.0) and v(6.0, 8.0) == pytest.approx(30.0)
    assert v(0.0, 8.0, 3.0) == pytest.approx(30.0)                       # aqui manda o balanço


def test_cortante_suspenso_igual_nas_duas_metades():
    """L = 3,01 m, alças a 0,2·L: 10 × (1,505 − 0,602) = 9,03 kN dos dois lados."""
    alca = 0.2 * 3.01
    assert pe.cortante_suspensa(10.0, 3.01, alca, 0.0, 1.5) == pytest.approx(9.03)
    assert pe.cortante_suspensa(10.0, 3.01, alca, 1.51, 3.01) == pytest.approx(9.03)


def test_espacamento_maximo_com_a_biela_carregada():
    """Montagem de 1,2 × 130 × 4 = 624 kN: acima de 0,67·VRd2 = 0,67 × 0,27 × 0,888 × 20 000 × 0,3 × 0,45 = 434 kN, s ≤ 0,3 × 45 = 13,5 cm."""
    d = _com_capa(g=130.0)
    assert pv._estribo_das_fases(d, 0.45, 0.3, 0.0, 4.0)[1] == pytest.approx(13.5)
    assert pv._estribo_das_fases(d, 0.45, 0.3, 2.0, 4.0)[1] == math.inf


def test_junta_acaba_na_ponta_da_peca():
    """Apoios 0,20 m além da peça de 7,6 m: do meio à ponta, 3,8 m, e não 4,0."""
    assert pe.distancia_ao_momento_nulo([-0.2, 3.8, 7.8], [0.0, 10.0, 0.0], 7.6) == pytest.approx((10.0, 3.8))


def test_tombamento_lateral():
    assert pe.tombamento(8.0, 0.30, 0.50) is None                        # 27 e 44
    assert pe.tombamento(10.0, 0.20, 0.50) is None                       # 50 e 125, nos limites
    assert pe.tombamento(11.0, 0.20, 0.50) and pe.tombamento(7.0, 0.15, 1.7)     # 55; 529


# --- a peça armada --------------------------------------------------------------------------------------
def test_uso_final_na_secao_composta():
    """MSd = 40 × 8²/8 = 320 kN·m, com o fck 25 da capa e d = 65 cm menos o centro das barras. As barras de
    cima da peça ficam abaixo da linha neutra, tracionadas, e escoam: 10 ‰ × (19 − 5)/(60 − 5) = 2,5 ‰ > 2,07 ‰."""
    r = pv.armar(_com_capa())
    d, dc, fcd = r.d + 0.15, 0.15 + r.cima.prof_cg / 100, 0.85 * 25 / 1.4 * 1000
    fs, fc = r.baixo.area * FYD / 10, r.cima.area * FYD / 10
    x = (fs + fc) / (fcd * 0.90)                                         # altura comprimida, toda na mesa de 5 cm
    assert r.msd == pytest.approx(320.0) and x < 0.05
    assert r.mrd == pytest.approx(fs * (d - x / 2) + fc * (dc - x / 2), rel=0.01) and r.mrd >= 320.0
    assert r.baixo.area < pv.armar(_com_capa(capa=None)).baixo.area


def test_ligacao_da_peca_armada():
    """Compressão na mesa: 0,9·a·fcd·(d − a/2) = 320, Fmd = 0,9·a·fcd, av = 4 m, b = 0,30 m."""
    r = pv.armar(_com_capa())
    d, fcd = r.d + 0.15, 0.85 * 25 / 1.4 * 1000
    a = d - math.sqrt(d * d - 2 * 320 / (0.9 * fcd))
    assert r.ligacao.fmd == pytest.approx(0.9 * a * fcd, rel=1e-3)
    assert r.ligacao.tau_sd == pytest.approx(0.9 * a * fcd / 1200, rel=1e-3) and r.ligacao.asw > 0.0
    assert all(2 * pv.pt.area(r.estribo_mm) * 100 / f.espacamento_cm >= r.ligacao.asw - 1e-6 for f in r.faixas)


def test_montagem_manda_na_flexao():
    """Final 28 × 8 = 224 kN·m na altura de 65; montagem 1,2 × 24 × 8 = 230,4 kN·m só na de 50."""
    sem = pv.armar(_com_capa(q=28.0, g=10.0))
    r = pv.armar(_com_capa(q=28.0, g=24.0))
    montagem = r.etapas[2]
    assert [e.nome for e in r.etapas] == [pe.SAQUE, pe.ICAMENTO, pe.MONTAGEM]
    assert montagem.msd[1] == pytest.approx(230.4) and montagem.mrd[1] >= 230.4 and montagem.fck == 28.0
    assert montagem.vsd == pytest.approx(1.2 * 24 * 4)
    z = r.d - r.baixo.area * FYD / 10 / (0.85 * 28 / 1.4 * 1000 * 0.3) / 2
    assert montagem.mrd[1] == pytest.approx(r.baixo.area * FYD / 10 * z, rel=0.04)
    assert r.baixo.area > sem.baixo.area


def test_montagem_manda_no_estribo():
    """No apoio, 1,2 × 40 × (4 − s0) só na altura de 50, com fck 28; a final é pequena."""
    r = pv.armar(_com_capa(q=20.0, g=40.0, capa=None))
    f = r.faixas[0]
    v = 1.2 * 40 * (4 - f.s0)
    asw = (v - 0.6 * _fctd(28) * 1000 * 0.3 * r.d) / (0.9 * r.d * FYD * 1000) * 1e4
    assert f.asw == pytest.approx(max(asw, 0.2 * 0.3 * 40 ** (2 / 3) / 500 * 30 * 100), rel=1e-3)


def _sigma(m, area, d, mesa, h_mesa, bw, ae, area_c, dc):
    """kN/cm² no estádio II, com as barras comprimidas; cm e kN·cm."""
    def estatico(x):
        s = bw * x * x / 2 + (mesa - bw) * min(x, h_mesa) * (x - min(x, h_mesa) / 2)
        return s + (ae - 1) * area_c * (x - dc) - ae * area * (d - x)
    a, b = 0.0, d
    for _ in range(60):
        x = (a + b) / 2
        a, b = (x, b) if estatico(x) < 0 else (a, x)
    t = min(x, h_mesa)
    inercia = bw * x ** 3 / 3 + (mesa - bw) * (t ** 3 / 12 + t * (x - t / 2) ** 2) + (ae - 1) * area_c * (x - dc) ** 2 + ae * area * (d - x) ** 2
    return ae * m * (d - x) / inercia


def test_fissura_soma_as_tensoes_das_duas_fases():
    """Frequente 40/1,8 × 8 = 177,8 kN·m, dos quais 96 na montagem. A abertura sai da soma das tensões: com σs proporcional, wk1 cresce
    na razão entre a soma e a tensão de tudo na composta."""
    d = _com_capa()
    r = pv.armar(d)
    ecs = {f: (0.8 + 0.2 * f / 80) * 5600 * math.sqrt(f) / 10 for f in (25, 40)}
    ae, h = 21000 / ecs[40], 65.0
    prof = min(b.prof for b in r.baixo.barras)
    assert max(b.prof for b in r.baixo.barras) == prof                   # uma camada só: d1 = d
    antes = _sigma(9600, r.baixo.area, 50 - prof, 30, 5, 30, ae, r.cima.area, r.cima.prof_cg)
    depois = _sigma(17777.8 - 9600, r.baixo.area, h - prof, 90 * ecs[25] / ecs[40], 5, 30, ae, r.cima.area, r.cima.prof_cg + 15)
    sigma, phi = antes + depois, r.baixo.phi
    fctm = 0.3 * 40 ** (2 / 3)
    rho = r.baixo.area / (30 * (prof + 0.75 * phi))
    base = phi / (12.5 * 2.25) * sigma / 21000
    assert r.wk == pytest.approx(max(base * (4 / rho + 45), base * 3 * sigma / (fctm / 10)), rel=0.02)


def test_armadura_minima_conta_a_capa():
    """0,15 % de 0,15 + 0,30 × 0,10 + 1,50 × 0,10 = 0,33 m²: 4,95 cm²."""
    capa = pe.Capa(((0.0, 0.3, 0.5, 0.6), (-0.6, 0.9, 0.6, 0.7)), 25.0)
    assert pv.armar(_com_capa(q=12.0, g=6.0, capa=capa)).baixo.area >= 4.95


def test_dente_leva_o_estribo_da_junta():
    """Peça 35 × 60 com dente de 25 × 35, 5 m de vão e 420 kN·m: no dente, As ≥ (As/s da junta) × 0,25."""
    s = pv.secao_da_peca(((0.0, 0.0), (0.35, 0.0), (0.35, 0.6), (0.0, 0.6)), "")
    capa = pe.Capa(((0.0, 0.35, 0.6, 0.7),), 25.0)
    r = pv.armar(_dados(s, q=134.4, vao=5.0, fck_levantamento=28.0, montagem=pv.biapoiados([_uniforme(8.0, 5.0)], 0.0, 0.0, 5.0), capa=capa))
    assert r.ligacao.asw > 0.0
    for p in r.pontas:
        assert 2 * p.estribos.quantidade * pv.pt.area(p.estribos.phi) >= r.ligacao.asw * 0.25 - 1e-6


def test_capa_mais_estreita_que_a_ponta_engrossada():
    """Alma de 30 com pontas de 40 cm, capa de 30."""
    with pytest.raises(pv.PecaNaoCoberta, match="estreita"):
        pv.armar(_com_capa(larguras=((0.4, 0.4), (0.4, 0.4)), engrossada=(1.2, 1.2)))


def test_capa_que_nao_recebe_os_estribos():
    with pytest.raises(pv.PecaNaoCoberta, match="fina"):
        pv.armar(_com_capa(capa=pe.Capa(((0.0, 0.3, 0.5, 0.54),), 25.0)))
    with pytest.raises(pv.PecaNaoCoberta, match="estreita"):
        pv.armar(_com_capa(capa=pe.Capa(((0.05, 0.25, 0.5, 0.65),), 25.0)))


# --- quando a junta fica sem armadura contada (6.3.5, D-3347) ------------------------------------------------
T_LARGO = ((0.35, 0.0), (0.55, 0.0), (0.55, 0.45), (0.9, 0.45), (0.9, 0.6), (0.0, 0.6), (0.0, 0.45), (0.35, 0.45))
CAPA_T = pe.Capa(((0.0, 0.9, 0.6, 0.7),), 25.0)


def _t_largo(contorno=T_LARGO, **outros):
    return pv.armar(_com_capa(**{"q": 30.0, "capa": CAPA_T, "secao": pv.secao_da_peca(contorno, "T"), **outros}))


def test_junta_estreita_leva_a_taxa_minima():
    """Alma de 30 cm e junta de 30 cm, com 12 kN/m: MSd = 96 kN·m, d de 61 cm nos 65 e z perto de 0,605 m: 159 kN em 4,0 × 0,3 m = 0,132 MPa,
    menos que
    0,3 × 1,2825 = 0,385. A junta não é larga: 0,2 % × 30 cm = 6,00 cm²/m, com 2 ramos."""
    r = pv.armar(_com_capa(q=12.0, g=6.0))
    assert r.ligacao.tau_sd == pytest.approx(0.132, abs=0.002) and not r.ligacao.sem_armadura
    assert r.ligacao.asw == pytest.approx(6.0)
    assert all(2 * pv.pt.area(r.estribo_mm) * 100 / f.espacamento_cm >= 6.0 - 1e-6 for f in r.faixas)
    assert pe.ligar(1000.0, 4.0, 0.3, 25.0).com_a_minima() == pe.ligar(1000.0, 4.0, 0.3, 25.0)      # a taxa maior continua


def test_junta_larga_leva_o_cortante_todo_no_estribo():
    """T com alma de 20 e mesa de 90 cm (junta de 4,5 almas): sem armadura contada na junta, e Asw/s = VSd/(0,9·d·fyd), sem Vc."""
    r = _t_largo()
    assert r.ligacao.sem_armadura and r.ligacao.asw == 0.0
    d = r.d + 0.10
    for f in r.faixas:
        inteiro = f.vsd / (0.9 * d * FYD * 1000) * 1e4
        assert f.asw >= inteiro - 1e-6
        assert 2 * pv.pt.area(r.estribo_mm) * 100 / f.espacamento_cm >= inteiro - 1e-6
    assert r.faixas[0].asw == pytest.approx(r.faixas[0].vsd / (0.9 * d * FYD * 1000) * 1e4)          # é ele que manda junto do apoio


def test_limite_de_duas_almas_da_junta_larga():
    """O limite é de duas almas: com alma de 46 cm na mesma mesa de 90, a junta é estreita."""
    alma = ((0.22, 0.0), (0.68, 0.0), (0.68, 0.45), (0.9, 0.45), (0.9, 0.6), (0.0, 0.6), (0.0, 0.45), (0.22, 0.45))
    larga = ((0.225, 0.0), (0.675, 0.0), (0.675, 0.45), (0.9, 0.45), (0.9, 0.6), (0.0, 0.6), (0.0, 0.45), (0.225, 0.45))
    assert _t_largo(larga).ligacao.sem_armadura
    assert _t_largo(alma).ligacao.asw == pytest.approx(0.002 * 90 * 100)


def test_peca_sem_capa_continua_igual():
    """Sem capa não há junta: o estribo continua com o mínimo da viga, 0,2·fctm/500 da NBR 6118, 17.4.1.1.1, com fck 40."""
    r = pv.armar(_com_capa(q=12.0, g=6.0, capa=None))
    assert r.ligacao is None and all(f.asw == pytest.approx(0.2 * 0.3 * 40 ** (2 / 3) / 500 * 30 * 100, rel=1e-3) for f in r.faixas)


def test_ponta_engrossada_estreita_a_junta():
    """I com alma de 20 e mesas de 50 cm: a junta tem 2,5 almas no corpo e uma só na ponta de 50. Vale a pior: 0,2 % × 50 = 10 cm²/m."""
    s = pv.secao_da_peca(((0.0, 0.0), (0.5, 0.0), (0.5, 0.15), (0.35, 0.15), (0.35, 0.45), (0.5, 0.45), (0.5, 0.6), (0.0, 0.6),
                          (0.0, 0.45), (0.15, 0.45), (0.15, 0.15), (0.0, 0.15)), "I")
    base = dict(q=30.0, capa=pe.Capa(((0.0, 0.5, 0.6, 0.7),), 25.0), secao=s)
    assert pv.armar(_com_capa(**base)).ligacao.sem_armadura
    r = pv.armar(_com_capa(**base, larguras=((0.5, 0.5), (0.5, 0.5)), engrossada=(1.0, 1.0)))
    assert r.ligacao.asw == pytest.approx(10.0) and all(f.asw >= 10.0 for f in r.faixas)


def test_dente_na_junta_larga_leva_o_cortante_todo():
    """Dente de 25 × 35 com capa de 10 e R = 40 × 8/2 = 160 kN: d = 35 − 2,5 − 0,5 − 0,8 = 31,2 cm (uma camada de ø16) mais 10;
    160/(0,9 × 0,412 × 43,478) = 9,92 cm²/m, em 25 cm = 2,48 cm²."""
    r = _t_largo(q=40.0, dentes=((0.25, 0.35), (0.25, 0.35)))
    assert r.ligacao.sem_armadura
    for p in r.pontas:
        assert p.dados.reacao == pytest.approx(160.0, rel=0.02)
        assert 2 * p.estribos.quantidade * pv.pt.area(p.estribos.phi) >= 2.48 * p.dados.reacao / 160.0 * 0.99


def test_ponta_sem_dente_na_junta_larga_leva_o_cortante_todo():
    """O estribo pedido na ponta é o do cortante todo, sem a parcela do concreto, com a altura da seção com a capa."""
    r = _t_largo()
    for p in r.pontas:
        assert p.dados.asw >= p.dados.reacao / (0.9 * (r.d + 0.10) * FYD * 1000) * 1e4 - 1e-6


def test_engaste_na_junta_larga_leva_a_taxa_minima():
    """A armadura negativa da capa é tração: mesa de 60 cm sobre alma de 20, 0,2 % × 60 = 12 cm²/m."""
    t = pv.secao_da_peca(((0.2, 0.0), (0.4, 0.0), (0.4, 0.45), (0.6, 0.45), (0.6, 0.6), (0.0, 0.6), (0.0, 0.45), (0.2, 0.45)), "T")
    elu = pv.do_portico([_uniforme(20.0, 8.0, -60.0, -60.0, n=800)], 0.0, 0.0, 8.0)
    base = dict(secao=t, capa=pe.Capa(((0.0, 0.6, 0.6, 0.7),), 25.0), elu=elu)
    assert pv.armar(_com_capa(**base)).ligacao.sem_armadura
    r = pv.armar(_com_capa(**base, negativas=((0.30, 0.60, 6.0), (0.30, 0.60, 6.0))))
    assert r.ligacao.asw == pytest.approx(12.0)


# --- no edifício -----------------------------------------------------------------------------------------
DO_MODELO = dict(capa_h=0.05, capa_b=0.90, capa_alma_h=0.15)


def test_peca_com_capa_sai_por_peca_com_as_etapas():
    """8 m entre eixos, com o peso da peça (0,15 × 25) e o da capa (0,075 × 25): 5,625 kN/m nos 7,95 m, perto de 44 kN·m."""
    p, e = _edificio((0.0, 8.0), 0.30, 0.50, **DO_MODELO)
    (doc,), avisos = detalhar.gerar(p, e, ("vigas",))
    assert doc.aplicacao["tipo"] == "viga_peca" and not any("NÃO EXECUTIVO" in t for t in _textos(doc))
    etapas = {x["nome"]: x for x in doc.aplicacao["etapas"]}
    assert (etapas[pe.SAQUE]["fck"], etapas[pe.ICAMENTO]["fck"]) == (20.0, 28.0)
    assert etapas[pe.MONTAGEM]["msd"][1] == pytest.approx(1.2 * 44, rel=0.03)
    assert doc.aplicacao["ligacao"]["tau"] > 0.0 and doc.aplicacao["ligacao"]["asw"] >= 6.0      # 0,2 % × 30 cm (D-3347)
    assert any("rugosa" in t for t in _textos(doc)) and any("armadura da capa" in a for a in avisos)
    assert any(f.tipo == "estribo" and f.comprimento_cm > 2 * (25 + 55) for f in _ferros(doc))
    assert "flechas por fase" in dict(pc.avisos(e))["PRE-11"]
