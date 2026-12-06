"""W.10 (D-289): calculadora de viga e de laje protendidas isoladas (seção, cabo e esforços na seção).

Oráculos à mão no próprio teste (NBR 6118:2023): σpi de 9.6.1.2.1, tensões no estádio I com os limites de 17.2.4.3.2 e
17.3.4, Δσp das cordoalhas não aderentes de 17.2.2, equilíbrio do bloco retangular com a ativa e a passiva, mínima da
Tabela 19.1 (ρmin da Tabela 17.3 para C35 = 0,164 %), cortante de 17.4.2.2 (modelo I com M0) e VRd1 de 19.4.1.
Perdas como frações informadas (hipótese D-895)."""
from __future__ import annotations

import math

import pytest

from estructo.protensao import calculadora as c

# Viga 30 × 70, C35, fckj = 25, 8 cordoalhas Ø12,7 (Ap = 0,987 cm²) a 8 cm do fundo, perdas 6 % e 12 %, nível 1
VIGA = c.DadosProtendida(mg1=157.5, mg2=120.0, mq=150.0, vg=150.0, vq=80.0, alfa_cabo=3.0)
# σpi = mín(0,80·1900; 0,88·1710) = 1504,8 MPa → Pi = 148,5238 kN por cordoalha
PI = 1504.8 * 0.987 / 10
P0 = 8 * PI * 0.94
PINF = P0 * 0.88
A, W, E = 30 * 70, 30 * 70 ** 2 / 6, 0.27          # cm², cm³, m


def _sig(P, M):
    """(σ embaixo, σ em cima) em MPa, compressão negativa, M em kN·m positivo tracionando embaixo."""
    s0 = -P / A * 10
    k = M * 100 / W * 10
    return s0 + k, s0 - k


def test_forcas_e_tensoes_a_mao():
    r = c.calcular(VIGA)
    assert r.p0 == pytest.approx(P0) and r.pinf == pytest.approx(PINF)
    assert r.e == pytest.approx(27.0)
    t = {(x.combo, x.fibra): x for x in r.tensoes}
    # ato: γp = 1,1, só o peso próprio (Mg1)
    si, ss = _sig(1.1 * P0, 157.5 - 1.1 * P0 * E)
    assert t["ato", "inf"].sigma_c == pytest.approx(si) and si == pytest.approx(-12.961, abs=1e-3)
    assert t["ato", "sup"].sigma_t == pytest.approx(ss) and ss == pytest.approx(1.261, abs=1e-3)
    assert t["ato", "sup"].limite_t == pytest.approx(1.2 * 0.3 * 25 ** (2 / 3))
    assert t["ato", "inf"].limite_c == pytest.approx(-0.7 * 25)
    # quase permanente com a variável (ψ2 = 0,3): ELS-F com α = 1,5 e fctk,inf = 0,7·fctm (nível 1)
    si_qp, _ = _sig(PINF, 277.5 + 0.3 * 150 - PINF * E)
    assert t["qp", "inf"].sigma_t == pytest.approx(si_qp) and si_qp == pytest.approx(-2.349, abs=1e-3)
    assert t["qp", "inf"].limite_t == pytest.approx(1.5 * 0.7 * 0.3 * 35 ** (2 / 3))
    # rara sem a variável dá a maior compressão embaixo; com a variável, a maior em cima
    si_r0, _ = _sig(PINF, 277.5 - PINF * E)
    _, ss_r = _sig(PINF, 427.5 - PINF * E)
    assert t["rara", "inf"].sigma_c == pytest.approx(si_r0)
    assert t["rara", "sup"].sigma_c == pytest.approx(ss_r)
    assert t["rara", "inf"].limite_t is None and t["rara", "sup"].limite_c == pytest.approx(-0.6 * 35)
    assert r.ok_servico and r.ok_ato


def test_n_minimo_a_mao():
    """Nível 1: só a quase permanente limita a tração embaixo. n = 5: σ = 3,468 > 3,370 MPa; n = 6: 1,529 MPa."""
    pinf1 = PINF / 8
    lim = 1.5 * 0.7 * 0.3 * 35 ** (2 / 3)
    assert _sig(5 * pinf1, 322.5 - 5 * pinf1 * E)[0] > lim
    assert _sig(6 * pinf1, 322.5 - 6 * pinf1 * E)[0] < lim
    assert c.calcular(VIGA).n_min == 6
    r3 = c.calcular(VIGA.__class__(**{**VIGA.__dict__, "n": 3.0}))
    assert not r3.ok_servico and r3.n_min == 6


def test_elu_com_ativa_nao_aderente_a_mao():
    """Md = 1,4·(157,5 + 120) + 1,4·150 = 598,5 kN·m. dp = 62 cm, ρp = 7,896/(30·62), Δσp = 70 + fck/(100ρp) ≤ 420
    (ℓ/dp ≤ 35); σpd = mín(σp∞ + Δσp; fpyd). Momentos na passiva (d = 66): 0,85·fcd·30·0,8x·(66 − 0,4x)
    − Np·(66 − 62) = Md → x; As = (Rc − Np)/fyd. Mínima: máx(ρmin − 0,5ρp; 0,5ρmin)·A = 0,5·0,164 %·2100."""
    r = c.calcular(VIGA)
    assert r.md_max == pytest.approx(598.5) and r.md_min == pytest.approx(157.5 + 120.0)
    ap = 8 * 0.987
    dsp = 70 + 35 / (100 * ap / (30 * 62))
    assert r.delta_sigma_p[0] == pytest.approx(dsp)
    sigma_pd = min(PINF / ap * 10 + dsp, 1710 / 1.15)
    np_ = ap * sigma_pd / 10
    b = 0.85 * 3.5 / 1.4 * 30 * 0.8                     # kN/cm por cm de x
    # b·x·(66 − 0,4x) = 59850 + 4·Np → 0,4b·x² − 66b·x + (59850 + 4Np) = 0
    qa, qb, qc = 0.4 * b, -66 * b, 59850 + 4 * np_
    x = (-qb - math.sqrt(qb * qb - 4 * qa * qc)) / (2 * qa)
    as_ = (b * x - np_) / (50 / 1.15)
    assert r.as_elu_inf == pytest.approx(as_, rel=1e-6) and as_ == pytest.approx(0.47, abs=0.01)
    assert r.as_min == pytest.approx(0.5 * 0.00164 * 2100)
    assert r.as_inf == pytest.approx(max(as_, r.as_min))
    # armadura do ato (17.2.4.3.2): o topo traciona 1,261 MPa no ato; a tração zera a 70·1,261/(1,261 + 12,961) do
    # topo; força = triângulo·bw; As = F/σs com σs = 250 MPa (barras nervuradas)
    si, ss = _sig(1.1 * P0, 157.5 - 1.1 * P0 * E)
    y0 = 70 * ss / (ss - si)
    assert r.as_sup == pytest.approx(0.5 * ss / 10 * y0 * 30 / 25.0, rel=2e-3)
    assert r.dutil and r.ok_elu


def test_cortante_viga_a_mao():
    """VSd = 1,4·(150 + 80) − 0,9·P∞·sen 3°; Vc0 = 0,6·fctd·bw·d (d = 66); M0 = 0,9·P∞·(e + W/A);
    Vc = Vc0·(1 + M0/Md,máx) ≤ 2Vc0 (17.4.2.2 b); VSd < Vc → Asw = mínima = 0,2·fctm/fywk·bw."""
    r = c.calcular(VIGA)
    cort = r.cortante
    assert cort.vsd == pytest.approx(322 - 0.9 * PINF * math.sin(math.radians(3)))
    fctm = 0.3 * 35 ** (2 / 3)
    vc0 = 0.6 * 0.7 * fctm / 1.4 / 10 * 30 * 66
    m0 = 0.9 * PINF * (0.27 + W / A / 100)
    assert cort.m0 == pytest.approx(m0)
    assert cort.vc == pytest.approx(vc0 * (1 + m0 / 598.5))
    assert cort.vrd2 == pytest.approx(0.27 * (1 - 35 / 250) * 2.5 * 30 * 66)
    assert cort.asw == pytest.approx(0.2 * fctm / 500 * 30 * 100)
    assert r.ok


def test_laje_faixa_de_um_metro_a_mao():
    """Laje h = 20 cm, 5 cordoalhas/m a 4 cm do fundo (e = 6 cm), esbelta (ℓ/dp > 35). Mg1 = 12, Mg2 = 8, Mq = 6 kN·m/m,
    Vg = 40, Vq = 10 kN/m. Mínima de 19.1: ρmin − 0,5ρp = 0,164 % − 0,5·4,935/2000 < 0,5ρmin → 0,5·0,164 %·2000;
    a ativa sozinha resiste ao Md = 36,4 (MRd0 = Np·(dp − 0,4x0)), sem passiva de ELU.
    VRd1 = [0,25·fctd·1·(1,2 + 40ρ1) + 0,15·σcp]·100·16, σcp = 0,9·P∞/A, ρ1 = As,mín/(100·16)."""
    d = c.DadosProtendida(elemento=c.LAJE, h=0.20, n=5.0, y_cabo=0.04, mg1=12, mg2=8, mq=6, vg=40, vq=10,
                          esbelta=True)
    r = c.calcular(d)
    pinf = 5 * PI * 0.94 * 0.88
    assert r.sp.sec.bw == 100 and r.pinf == pytest.approx(pinf)
    ap = 5 * 0.987
    dsp = 70 + 35 / (300 * ap / (100 * 16))
    assert r.delta_sigma_p[0] == pytest.approx(min(dsp, 210))
    np_ = ap * (pinf / ap * 10 + dsp) / 10
    x0 = np_ / (0.85 * 2.5 * 100 * 0.8)
    assert np_ * (16 - 0.4 * x0) / 100 > 36.4 and r.as_elu_inf == 0.0
    as_min = 0.5 * 0.00164 * 2000
    assert r.as_inf == pytest.approx(as_min)
    sigma_cp = 0.9 * pinf / 2000 * 10
    fctd = 0.7 * 0.3 * 35 ** (2 / 3) / 1.4 / 10
    vrd1 = (0.25 * fctd * (1.2 + 40 * as_min / 1600) + 0.15 * sigma_cp / 10) * 1600
    assert r.cortante.vrd1 == pytest.approx(vrd1) and r.cortante.vsd == pytest.approx(70.0)
    assert r.ok
    # laje alta demais de cortante: VSd > VRd1 pede armadura transversal
    r2 = c.calcular(c.DadosProtendida(**{**d.__dict__, "vg": 150.0}))
    assert not r2.ok and any("VRd1" in a for a in r2.avisos)


@pytest.mark.parametrize("campo, valor, msg", [("y_cabo", 0.8, "dentro da altura"), ("fckj", 40.0, "fckj"),
                                               ("perda_diferida", 0.6, "diferida"), ("n", 0.0, "cordoalha")])
def test_dados_invalidos(campo, valor, msg):
    with pytest.raises(c.ErroCalculadora, match=msg):
        c.calcular(c.DadosProtendida(**{**VIGA.__dict__, campo: valor}))


def test_tela_e_botoes(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    # W.10b (05/12/2026): o botão da viga abre a calculadora igual ao V-PRO (tests/test_vpro_w10b_tela.py); a janela
    # de seção da viga continua a mesma da laje
    from estructo_ui.janelas.calculadora_protendida import JanelaCalculadoraProtendida
    j.__dict__.setdefault("_calculadoras_protendidas", {})[c.VIGA] = JanelaCalculadoraProtendida(j, c.VIGA)
    for acao, elemento in (("calculadora.laje_protendida", c.LAJE),):
        assert j.registro.implementado(acao)
        j.registro.executar(acao)
    for elemento in (c.VIGA, c.LAJE):
        jan = j._calculadoras_protendidas[elemento]
        assert jan.resultado is not None, jan.erro
        assert jan.resultado.dados.elemento == elemento
        jan.close()
    jan = j._calculadoras_protendidas[c.VIGA]
    assert jan.resultado.ok and jan.resultado.n_min == 6          # o caso do oráculo acima, com o padrão da janela
    assert jan.resultado.p0 == pytest.approx(P0)

    def digitar(campo, texto):
        campo.editor.setText(texto)
        campo.editor.textEdited.emit(texto)
        janela = campo.window()
        # 06/12/2026 (Eng. Rodrigo): sem cálculo em tempo real; a mudança marca desatualizado e o Calcular refaz
        assert janela.faixa_estado.estado != "atualizado"
        janela.calcular_bt.click()

    digitar(jan.n, "3")
    assert jan.resultado is not None and not jan.resultado.ok_servico
    assert "NÃO atende" in jan.saida.toHtml() and jan.ind_situacao.valor.text() == "NÃO atende"
    digitar(jan.y_cabo, "90")                                     # cm no perfil TQS
    assert jan.resultado is None and "dentro da altura" in (jan.erro or "")
    laje = j._calculadoras_protendidas[c.LAJE]
    assert laje.resultado.dados.n == pytest.approx(4 / 0.8) and laje.resultado.ok
    digitar(laje.vg, "150" if laje.vg.unidade == "kN" else "15")
    assert not laje.resultado.ok and "VRd1" in laje.saida.toHtml()
