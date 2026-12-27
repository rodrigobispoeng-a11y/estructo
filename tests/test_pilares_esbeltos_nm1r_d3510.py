"""D-3510, D-3511 e D-3512 (VI.11g4): pilar e faixa de pilar-parede com λ entre 90 e 140 pelo N-M-1/r do TQS Pilar.

Oráculos (independentes do código):
- A. E. Kimura, «Pilares de Concreto Armado», curso «Master em Pilares», Exemplo 16, itens D e F (pp. 133 e 136) e o quadro da p. 137:
  35 × 65 cm, fck 20, 12 ø 20 com d' = 4,5 cm, ℓe = 7,5 m, NSd = 320 tf, αb·M1 = 0,524·10,5 tf·m;
- a 15.8.4 da NBR 6118 contada à mão;
- os arranjos que o TQS V26.8 aceita e recusa nos lances de 5,55 m da EST-OP-NUCLEO (METGERAL.LST, fck 40, 20 × 80 e 20 × 60)."""
import math
from dataclasses import replace

import pytest

from estructo.concreto.secao import Aco, Concreto, SecaoConcreto
from estructo.concreto.secao.elu import momento_resistente
from estructo.concreto.secao.geometria import Barra
from estructo.pilares import pilar_padrao
from estructo.pilares import pilar_parede as pp
from estructo.pilares.contrato import EsforcoPilar, LancePilar
from estructo.pilares.fluencia import momento_com_fluencia
from estructo.pilares.laminas import laminas_da_secao
from estructo.pilares.opcoes import ES_TQS
from estructo.pilares.pilar_padrao import ForaDoDominio, ei_secante, secante_nm1r
from estructo.pilares.secoes_lance import analisar_lance_pilar_padrao, maior_esbeltez

TF = 9.80665
MX = math.pi / 2.0                    # direção do momento Mx (`elu`)
FCK_KGF = 40.0 * 0.980665             # 400 kgf/cm², como o TQS (D-2431)


def _secao(b, h, d, n, phi, concreto, aco, **kw):
    """n barras, metade em cada face de comprimento b."""
    k = n // 2
    xs = [-b / 2 + d + (b - 2 * d) * i / (k - 1) for i in range(k)]
    return SecaoConcreto.retangular(concreto, b, h, [Barra(x, y, phi, aco) for x in xs for y in (h / 2 - d, d - h / 2)], **kw)


def _tqs(b, n, phi, estribo):
    return _secao(b, 0.20, (30 + estribo + phi / 2) / 1000, n, phi, Concreto(FCK_KGF), Aco(fyk=490.33, es=ES_TQS), divisoes_malha=20)


def test_exemplo_16_do_kimura_amplificacao(monkeypatch):
    """Item D, γf3 = 1,0: com a reta de 3130 tf·m², Md,tot = 5,502/(1 − 320·7,5²/(10·3130)) = 5,502/0,4249 = 12,9 tf·m."""
    monkeypatch.setattr(pilar_padrao, "ei_secante", lambda *_a: 3130.0 * TF)
    r = secante_nm1r(None, nd=320 * TF, beta=MX, le=7.5, lam=74.2, m1=0.524 * 10.5 * TF, gama_f3=1.0)
    assert r.md_tot / TF == pytest.approx(12.9, abs=0.06)


def test_exemplo_16_do_kimura_rigidez_da_secao():
    """MRd 14,8 tf·m, EIsec 3130 (γf3 = 1,0) e 3359 tf·m² (γf3 = 1,1). O texto não diz a posição das 12 barras; com 5 em cada face longa e
    1 em cada curta o MRd sai a 1 % do dele, e a rigidez, a 4 %."""
    d, b, h = 0.045, 0.65, 0.35
    aco = Aco(fyk=490.33)                # 5000 kgf/cm²
    s = _secao(b, h, d, 10, 20.0, Concreto(20.0), aco)
    s = replace(s, barras=(*s.barras, Barra(b / 2 - d, 0.0, 20.0, aco), Barra(d - b / 2, 0.0, 20.0, aco)))
    nd = 320 * TF
    assert momento_resistente(s, nd, MX).mx / TF == pytest.approx(14.8, rel=0.01)
    assert ei_secante(s, nd, MX, 1.0) / TF == pytest.approx(3130.0, rel=0.04)
    assert ei_secante(s, nd, MX, 1.1) / TF == pytest.approx(3359.0, rel=0.04)


def test_fluencia_da_combinacao_a_mao():
    """P2 da EST-OP-NUCLEO, 20 × 80, ℓe = 5,55 m: Ic = 0,8·0,2³/12 = 5,3333e-4 m⁴; Eci = 5600·√40 = 35 417,5 MPa;
    Ne = 10·Eci·Ic/ℓe² = 6132,4 kN; Nsg = 1003,6 kN; φ·Nsg/(Ne − Nsg) = 2,5·1003,6/5128,8 = 0,48920; e^0,48920 − 1 = 0,63101;
    ea = 555/600 = 0,925 cm; ecc = (1,158 + 0,925)·0,63101 = 1,3144 cm; e1 + ecc = 2,472 cm."""
    nd = 1524.25
    kw = {"m1": 0.01158 * nd, "nd": nd, "phi": 2.5, "fck": 40.0, "ic": 0.8 * 0.2 ** 3 / 12, "le": 5.55}
    assert momento_com_fluencia(n_qp=1003.6, **kw) / nd * 100 == pytest.approx(2.472, abs=2e-3)
    assert momento_com_fluencia(n_qp=0.0, **kw) == pytest.approx(kw["m1"])                     # sem N quase permanente
    assert momento_com_fluencia(n_qp=None, **kw) == pytest.approx(momento_com_fluencia(n_qp=nd / 1.4, **kw))   # D-229
    assert momento_com_fluencia(n_qp=1003.6, **{**kw, "m1": -kw["m1"]}) == pytest.approx(momento_com_fluencia(n_qp=1003.6, **kw))


# (largura, Nd e N quase permanente em tf, e1 da combinação em cm, ø, estribo, nº de barras que o TQS recusa e aceita)
ARRANJOS = [
    (0.80, 155.43, 102.34, 1.158, 12.5, 6.3, 16, 18), (0.80, 155.43, 102.34, 1.158, 16.0, 6.3, 10, 12),
    (0.80, 153.80, 101.26, 1.126, 12.5, 6.3, 14, 16),
    (0.60, 140.73, 93.16, 0.906, 16.0, 6.3, 12, 14), (0.60, 140.73, 93.16, 0.906, 20.0, 6.3, 8, 10),
    (0.60, 139.40, 92.28, 0.904, 16.0, 6.3, 12, 14), (0.60, 139.40, 92.28, 0.904, 20.0, 6.3, 8, 10)]


@pytest.mark.parametrize("b, n, nqp, e1, phi, est, recusa, aceita", ARRANJOS)
def test_mesmos_arranjos_do_tqs(b, n, nqp, e1, phi, est, recusa, aceita):
    nd = n * TF
    m1 = momento_com_fluencia(m1=e1 / 100 * nd, nd=nd, n_qp=nqp * TF, phi=2.5, fck=FCK_KGF, ic=b * 0.2 ** 3 / 12, le=5.55)

    def passa(barras):
        s = _tqs(b, barras, phi, est)
        md = max(secante_nm1r(s, nd=nd, beta=MX, le=5.55, lam=96.1, m1=m).md_tot for m in (m1, 0.021 * nd))
        return md <= momento_resistente(s, nd, MX).mx
    assert (passa(recusa), passa(aceita)) == (False, True)


def test_recusa_acima_de_140_e_sem_estabilidade(monkeypatch):
    monkeypatch.setattr(pilar_padrao, "ei_secante", lambda *_a: 1000.0)
    with pytest.raises(ForaDoDominio, match="140"):
        secante_nm1r(None, nd=100.0, beta=MX, le=5.0, lam=140.5, m1=10.0)
    with pytest.raises(ForaDoDominio, match="estabilidade"):               # Nd·ℓe²/(10·1,1·EI) = 500·25/11000 > 1
        secante_nm1r(None, nd=500.0, beta=MX, le=5.0, lam=100.0, m1=10.0)


def _lance(le):
    s = _tqs(0.80, 18, 12.5, 6.3)
    la = LancePilar("L1", le, 0.0, le, le, s)
    nd, m = 1524.25, 17.65
    return la, [EsforcoPilar("P2", "L1", e, z, "C1", N=nd, Mx=mx, My=0.0, n_qp=1003.6)
                for e, z, mx in (("topo", le, m), ("base", 0.0, m))]


def test_lance_esbelto_fica_no_pilar_padrao(monkeypatch):
    """λ = 5,55·√12/0,20 = 96,1: com a opção, a seção intermediária leva αb·M1 com a fluência, amplificado pela rigidez secante; sem ela, o
    método geral (D-1842). Momentos iguais nos extremos: αb = 1."""
    from estructo.pilares import lance_metodo_geral
    la, es = _lance(5.55)
    assert maior_esbeltez(la) == pytest.approx(96.13, abs=0.01)
    chamado = []
    monkeypatch.setattr(lance_metodo_geral, "analisar_lance_metodo_geral", lambda *a, **k: chamado.append(1) or ([], []))
    kw = {"minimo_so_envoltoria": True, "intermediaria_alfa_b": True}
    secoes, _ = analisar_lance_pilar_padrao(la, es, 0.0, metodo="kappa_direto", esbelto_nm1r=True, **kw)[:2]
    assert not chamado
    longo, es_longo = _lance(8.5)                                   # λ = 147: método geral mesmo com a opção
    analisar_lance_pilar_padrao(longo, es_longo, 0.0, metodo="kappa_direto", esbelto_nm1r=True, **kw)
    analisar_lance_pilar_padrao(la, es, 0.0, metodo="kappa_direto", **kw)
    assert len(chamado) == 2
    m1 = momento_com_fluencia(m1=17.65, nd=1524.25, n_qp=1003.6, phi=2.5, fck=FCK_KGF, ic=0.8 * 0.2 ** 3 / 12, le=5.55)
    esperado = m1 / (1 - 1524.25 * 5.55 ** 2 / (11.0 * ei_secante(la.secao, 1524.25, MX)))
    assert max(abs(s.mx) for s in secoes) == pytest.approx(esperado, rel=1e-6)


def _faixas(le, **kw):
    lams = laminas_da_secao("Retangular", 2.0, 0.20)
    nd = 196.25 * TF
    topo, base = (pp.esforcos_das_faixas(lams, nd, nd * e / 100, 0.0) for e in (1.48, -0.74))
    ver = pp.dispensa_efeitos_localizados(lams, le)
    return lams, pp.segunda_ordem_das_faixas(topo, base, ver, FCK_KGF / 1.4 * 1000, le, fluencia_phi=2.5, fck=FCK_KGF, n_qp=0.63 * nd, **kw)


def test_faixa_da_parede_com_lambda_96():
    """P5 da EST-OP-NUCLEO, 20 × 200, λ = 96,1 («ELZD N,M,1/r»): o TQS aceita 20 ø 10. Ni = 196,25/4 tf; M1d,mín = 2,1 cm·Ni > Myid →
    αb = 0,6 (15.9.3): 1,26 cm. Ic = 0,5·0,2³/12; Ne = 3832,8 kN; Nsg = 0,63·481,14 = 303,1 kN; e^(2,5·303,1/3529,7) − 1 = 0,2395;
    ecc = (1,26 + 0,925)·0,2395 = 0,523 cm; o momento a amplificar é 1,783 cm·Ni."""
    with pytest.raises(ForaDoDominio, match="λ = 96"):
        _faixas(5.55)
    lams, fs = _faixas(5.55, nm1r=True)
    f = fs[0]
    assert (len(fs), f.nm1r, f.alfa_b) == (4, True, pytest.approx(0.6))
    assert f.md_tot / f.ni * 100 == pytest.approx(1.783, abs=2e-3)
    s = _tqs(2.0, 20, 10.0, 5.0)
    demandas = [pp.DemandaFaixa("C1", x) for x in fs]
    assert pp.verificar_faixas(lams, s.barras, demandas, s.concreto) is None
    sec = pp._secoes_das_faixas(lams, s.barras, s.concreto)(f)
    ei = ei_secante(sec, f.ni, MX)
    assert pp.md_tot_da_faixa(sec, f) == pytest.approx(f.md_tot / (1 - f.ni * 5.55 ** 2 / (11.0 * ei)), rel=1e-6)
    # Ni três vezes maior: a faixa não resiste, e o motivo diz qual
    pesada = [pp.DemandaFaixa("C1", replace(x, ni=3 * x.ni, md_tot=3 * x.md_tot, m1d_a=3 * x.m1d_a)) for x in fs]
    assert "faixa L1-" in pp.verificar_faixas(lams, s.barras, pesada, s.concreto)


def test_longa_duracao_da_faixa_nao_cresce_com_o_vento():
    """A faixa da ponta comprimida pela flexão do vento, com o N de ELU aliviado: Nsg = N quase permanente do pilar × área da faixa sobre a
    da parede, 1250/4 = 312,5 kN, qualquer que seja o N de ELU. Ne = 10·35 417,5·10³·3,3333e-4/5,55² = 3832,8 kN;
    e^(2,5·312,5/3520,3) − 1 = 0,2485."""
    lams = laminas_da_secao("Retangular", 2.0, 0.20)
    ver = pp.dispensa_efeitos_localizados(lams, 5.55)
    for n in (1900.0, 400.0, 100.0):
        fs = pp.esforcos_das_faixas(lams, n, 0.0, 700.0)
        so = pp.segunda_ordem_das_faixas(fs, fs, ver, FCK_KGF / 1.4 * 1000, 5.55, nm1r=True, fluencia_phi=2.5, fck=FCK_KGF, n_qp=1250.0)
        for f in so:
            e1 = f.alfa_b * f.m1d_a / f.ni
            assert f.md_tot / f.ni == pytest.approx(e1 + (e1 + 5.55 / 600) * 0.24850, rel=1e-3)


def test_faixa_acima_de_140_continua_recusada():
    with pytest.raises(ForaDoDominio):
        _faixas(8.5, nm1r=True)                       # λ = 147


def test_quase_permanente_por_estacao(monkeypatch):
    """O maior N das combinações quase permanentes na mesma estação; as outras finalidades não entram; sem nenhuma, nada muda."""
    from types import SimpleNamespace as NS

    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos.cargas import ELU, QUASE_PERMANENTE
    from estructo.pilares.dimensionamento import com_o_quase_permanente

    def esf(comb, estacao, n):
        return EsforcoPilar("P1", "L1", estacao, 3.0 if estacao == "topo" else 0.0, comb, N=n, Mx=0.0, My=0.0)
    tabela = {"Q1": 600.0, "Q2": 650.0, "E1": 1400.0}
    monkeypatch.setattr(cm, "esforcos_de_pilares", lambda _s, _r, combs, *_a: [
        esf(c.id, e, tabela[c.id] + (10.0 if e == "base" else 0.0)) for c in combs for e in ("topo", "base")])
    combs = [NS(id="E1", finalidade=ELU), NS(id="Q1", finalidade=QUASE_PERMANENTE), NS(id="Q2", finalidade=QUASE_PERMANENTE)]
    elu = [esf("E1", "topo", 1400.0), esf("E1", "base", 1410.0)]
    assert [e.n_qp for e in com_o_quase_permanente(None, None, combs, elu)] == [650.0, 660.0]
    assert com_o_quase_permanente(None, None, combs[:1], elu) is elu
