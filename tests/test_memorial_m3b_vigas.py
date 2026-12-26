"""M.3b (28/11/2026): abertura de fissuras e ancoragem nos apoios extremos no memorial da viga (pedido do Eng. Rodrigo:
memória passo a passo, com o passo que não atende apontado). A memória escreve o resultado do processamento.

Oráculo à mão (caso A de `test_memorial_m3_vigas`: V1 20 × 50, C30, CA-50, c = 3,0 cm, estribo Ø5, 3 Ø16 no vão,
2 Ø16 nos apoios, CAA II):
- 17.3.1 e 8.2.5: fctm = 0,3·30^(2/3) = 2,896 MPa; Mr = 1,5·0,7·fctm·bw·h²/6 = 1,05·0,2896·20·50²/6 = 2534,4 kN·cm;
- 8.2.8 e 8.3.5: Ecs = (0,8 + 0,2·30/80)·5600·√30 = 26 838 MPa; αe = 210 000/Ecs = 7,825;
- estádio II no vão: d = 50 − 3,0 − 0,5 − 0,8 = 45,7 cm; As = 3·π·1,6²/4 = 6,032 cm²;
  10·x² = αe·As·(d − x) → x; I2 = bw·x³/3 + αe·As·(d − x)²; σs = αe·M·(d − x)/I2 (M = momento frequente do motor);
- 17.3.3.2: ρr = As/(bw·mín(h − d + 7,5φ; h − x)); η1 = 2,25; wk1 = φ/(12,5·η1)·σs/Es·(4/ρr + 45),
  wk2 = φ/(12,5·η1)·σs/Es·3σs/fctm; wk = mín; wk,lim = 0,3 mm (Tabela 13.4, CAA II);
- 9.3.2.1 e 9.4.2.4: fctd = 0,7·fctm/1,4 = 1,448 MPa; fbd = 2,25·fctd = 3,259 MPa (boa), 0,7 disso (má);
  ℓb = φ/4·fyd/fbd = 1,6/4·434,8/3,259 = 53,37 cm (boa), 76,25 cm (má);
- 9.4.2.5: ℓb,nec = máx(0,7·ℓb·As,calc/As,ef; 0,3·ℓb; 10φ; 10 cm) = 0,3·ℓb = 16,01 cm (boa), 22,87 cm (má).
"""
from __future__ import annotations

import dataclasses
import math

import pytest
from test_fatia_viga_grelha import caso

from estructo import memoria as me
from estructo.vigas import memoria_viga as mv
from estructo.vigas import processamento as pr

# D-2250/D-2251: oráculos à mão pela norma (wk = a menor; mínimo da T sobre Ac)
pytestmark = pytest.mark.usefixtures("vigas_norma_antes_d2250")

KN_TF = 9.80665
FCK, BW, H = 30.0, 20.0, 50.0
FCTM = 0.3 * FCK ** (2 / 3)                                  # MPa


@pytest.fixture(scope="module")
def caso_a():
    proj, ed, ter, v = caso(q=20.0)
    proc = pr.processar_pavimento(proj, ed, ter.id)
    vp = proc.vigas[v.id]
    return vp, mv.memoria_da_viga(vp, ter.id, ter.nome, ed.caa_projeto)


def _sec(m, inicio):
    return next(s for s in m.secoes if s.titulo.startswith(inicio))


def _verif(sec, nome):
    return next(b for b in sec.blocos if isinstance(b, me.Verificacao) and b.nome == nome)


def test_fissuras_no_vao_contra_a_conta_a_mao(caso_a):
    vp, m = caso_a
    sec = _sec(m, "Abertura de fissuras")
    v = _verif(sec, "Fissuras: Vão 1 (inferior)")
    m_freq = abs(next(s for s in vp.fissuracao.secoes if s.rotulo == "Vão 1").m_freq) * 100      # kN·cm
    mr = 1.5 * 0.7 * FCTM / 10 * BW * H ** 2 / 6
    assert mr == pytest.approx(2534.4, abs=0.1) and m_freq > mr
    ecs = (0.8 + 0.2 * FCK / 80) * 5600 * math.sqrt(FCK)
    ae = 210000 / ecs
    d, a_s, phi = H - 3.0 - 0.5 - 0.8, 3 * math.pi * 1.6 ** 2 / 4, 16.0
    x = (-ae * a_s + math.sqrt((ae * a_s) ** 2 + 4 * (BW / 2) * ae * a_s * d)) / BW
    i2 = BW * x ** 3 / 3 + ae * a_s * (d - x) ** 2
    sigma = ae * m_freq * (d - x) / i2                                                            # kN/cm²
    rho = a_s / (BW * min(H - d + 7.5 * phi / 10, H - x))
    base = phi / (12.5 * 2.25) * sigma / 21000
    wk = min(base * (4 / rho + 45), base * 3 * sigma / (FCTM / 10))
    assert v.solicitante == pytest.approx(wk, rel=1e-3) and v.resistente == pytest.approx(0.3)
    assert v.unidade == "mm" and v.situacao == me.ATENDE and not v.detalhe       # a pior seção fica no Intermediário
    assert f"σs = {sigma * 10:.1f}".replace(".", ",") in v.calculo
    assert f"Mr = {mr / 100 / KN_TF:.2f}".replace(".", ",") in v.calculo and "3 Ø16" in v.calculo
    apoio = _verif(sec, "Fissuras: Apoio P1 (superior)")
    assert apoio.solicitante == 0.0 and "estádio I" in apoio.calculo and apoio.detalhe
    assert "CAA II" in dict(next(b for b in sec.blocos if isinstance(b, me.ChaveValor)).pares)["Limite"]


def test_ancoragem_contra_a_conta_a_mao(caso_a):
    _vp, m = caso_a
    sec = _sec(m, "Ancoragem nos apoios")
    fctd = 0.7 * FCTM / 1.4
    for face, eta1, nome in (("inferior", 1.0, "Ancoragem: 2 Ø16 (inferior) em P1"),
                             ("superior", 0.7, "Ancoragem: 2 Ø16 (superior) em P2")):
        fbd = 2.25 * eta1 * fctd
        lb = 1.6 / 4 * 500 / 1.15 / fbd
        v = _verif(sec, nome)
        assert v.solicitante == pytest.approx(max(0.3 * lb, 16.0, 10.0), rel=1e-6), face
        assert v.unidade == "cm" and v.situacao == me.ATENDE
        assert f"ℓb = φ/4·fyd/fbd = {lb:.1f}".replace(".", ",") in v.calculo
        assert ("boa aderência" if face == "inferior" else "má aderência") in v.calculo
    assert lb == pytest.approx(76.25, abs=0.01)
    exibidas = [v for v in sec.blocos if isinstance(v, me.Verificacao) and not v.detalhe]
    assert [v.nome for v in exibidas] == ["Ancoragem: 2 Ø16 (superior) em P1"]   # 22,87/36 é a mais exigida


def test_fissura_que_nao_atende_aponta_o_passo(caso_a):
    vp, _m = caso_a
    fis = vp.fissuracao
    secoes = [dataclasses.replace(s, resultado=dataclasses.replace(s.resultado, wk_lim=0.1)) for s in fis.secoes]
    vp2 = dataclasses.replace(vp, fissuracao=dataclasses.replace(fis, secoes=secoes))
    m = mv.memoria_da_viga(vp2, "t", "Térreo", "IV")
    falhas = [(k, v.nome) for k, _t, v in m.falhas()]
    k = 1 + [s.titulo for s in m.secoes].index("Abertura de fissuras (17.3.3.2 e 13.4)")
    assert falhas == [(k, "Fissuras: Vão 1 (inferior)")] and m.situacao == me.NAO_ATENDE
    assert "> wk,lim = 0,1 mm" in m.falhas()[0][2].calculo


def test_sem_fissuracao_fica_pendente(caso_a):
    vp, _m = caso_a
    m = mv.memoria_da_viga(dataclasses.replace(vp, fissuracao=None))
    assert not any(s.titulo.startswith("Abertura") for s in m.secoes)
    assert any("fissuras não verificada" in p for p in m.pendencias)


def test_central_recebe_a_fissuracao(caso_a):
    vp, _m = caso_a
    assert vp.resultado_central("t").fissuracao is vp.fissuracao
