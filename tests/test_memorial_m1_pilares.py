"""M.1 (28/11/2026): memória de cálculo do pilar passo a passo, no estilo das memórias do CYPE 3D, com o passo que não
atende apontado no memorial (pedido do Eng. Rodrigo: «a indicação exatamente do passo que não atende»).

A memória não calcula: escreve o resultado do motor (`calculadora.ResultadoPilar`). Os oráculos abaixo são contas à
mão, feitas sem o código, que conferem se o que foi escrito é o que a norma manda:

Caso A (calculadora): pilar 20 × 50 cm, C30, CA-50, Nd = 1200 kN, cobrimento 3,0 cm.
- 13.2.3: b = 20 cm ≥ 14 cm; Ac = 1000 cm² ≥ 360 cm²; b ≥ 19 cm → γn = 1,00 (Tabela 13.1).
- 17.3.5.3.1: fyd = 500/1,15 = 434,78 MPa = 43,478 kN/cm²; 0,15·Nd/fyd = 0,15·1200/43,478 = 4,14 cm²;
  0,004·Ac = 4,00 cm² → As,mín = 4,14 cm².
- 17.3.5.3.2: As,máx = 0,08·Ac = 80,00 cm².
- Nd em tf (tela): 1200/9,80665 = 122,37 tf.
- 17.4.2.2, cortante em x (plano x-z: altura b = 0,20 m, bw = h = 0,50 m), com φt = 5 mm e φℓ = 10 mm:
  d = 0,20 − 0,03 − 0,005 − 0,005 = 0,16 m; fcd = 30/1,4 = 21,43 MPa;
  VRd2 = 0,27·(1 − 30/250)·21 428,6·0,50·0,16 = 407,3 kN = 41,53 tf.
- 18.4.3 com φℓ = 10 mm: φt ≥ máx(5; 10/4) = 5 mm; s ≤ mín(200; 200; 12·10) = 120 mm.

Caso B: o mesmo pilar com Vx = 600 kN > VRd2 = 407,3 kN → a biela em x NÃO ATENDE; o memorial aponta o item 4.1.8
(seção 4 «Memória por elemento», elemento 1, oitava seção da memória: força cortante). Com essa cortante nenhum
estribo cabe (o espaçamento cai abaixo de 10 mm), e o item 4.1.7 (estribos) também é apontado.
- 15.8.2: λ = ℓe·√12/h; λx (Ixx, h = 0,50 m em y) = 3,00·√12/0,50 = 20,8; λy (b = 0,20 m em x) = 3,00·√12/0,20 = 52,0.

Caso C (fatia de pilares, `test_fatia_pilar.caso`): P1 50 × 20 cm, Nd na base = 1,4·30·5/2 + 1,4·25·0,10·3 =
115,5 kN; 0,15·115,5/43,478 = 0,40 cm² < 0,004·1000 = 4,00 cm² → As,mín = 4,00 cm²; Nd máx = 115,5/9,80665 = 11,78 tf.
"""
from __future__ import annotations

import re

import pytest

from estructo import memoria as me
from estructo.pilares.calculadora import DadosPilar, calcular
from estructo.pilares.memoria_pilar import memoria_do_pilar
from estructo.pilares.processamento import LanceProcessado, PilarProcessado

# D-2238: oráculos à mão com a carga da viga também no trecho rígido (comportamento anterior)
pytestmark = pytest.mark.usefixtures("carga_viga_no_rigido_antes_d2238")

KN_TF = 9.80665


def _memoria(**kw):
    base = dict(b=0.20, h=0.50, comprimento=3.0, le_x=3.0, le_y=3.0, fck=30.0, cobrimento=0.03, n=1200.0,
                mx_topo=20.0, my_topo=10.0, vx=20.0, vy=30.0)
    d = DadosPilar(**{**base, **kw})
    la = LanceProcessado("T", "Térreo", 0.0, 3.0, 0.20, 0.50, [], calcular(d))
    return memoria_do_pilar(PilarProcessado("p1", "P1", [la]), fck=30.0, cobrimento=0.03)


def _verif(m, nome):
    return next(v for v in m.verificacoes() if v.nome == nome)


@pytest.fixture(scope="module")
def caso_a():
    return _memoria()


def test_secoes_na_ordem_do_passo_a_passo(caso_a):
    assert [s.titulo for s in caso_a.secoes] == [
        "Térreo: dados do lance", "Térreo: dimensões mínimas e γn (13.2.3)",
        "Térreo: esbeltez e 2ª ordem local (15.8)",
        "Térreo: solicitações de cálculo (11.3.3.4.3 e 15.8)", "Térreo: flexão composta oblíqua (17.2)",
        "Térreo: armadura longitudinal (17.3.5.3 e 18.4.2)", "Térreo: estribos (18.4.3)",
        "Térreo: força cortante (17.4.2.2 e 17.7.2.2)"]
    assert caso_a.categoria == "Pilares" and caso_a.elemento == "Pilar P1"


def test_dimensoes_minimas_13_2_3(caso_a):
    b = _verif(caso_a, "Menor dimensão da seção")
    a = _verif(caso_a, "Área mínima da seção")
    assert (b.solicitante, b.resistente, b.situacao) == (14.0, pytest.approx(20.0), me.ATENDE)
    assert (a.solicitante, a.resistente) == (360.0, pytest.approx(1000.0))
    assert b.expressao == "b ≥ 14 cm" and b.calculo == "b = 20,0 cm ≥ 14 cm"
    sec = caso_a.secoes[1]
    assert any(isinstance(x, me.Paragrafo) and "γn = 1,00" in x.texto for x in sec.blocos)


def test_armadura_minima_e_maxima_17_3_5_3(caso_a):
    fyd = 500.0 / 1.15 / 10.0                         # kN/cm²
    as_min = max(0.15 * 1200.0 / fyd, 0.004 * 1000.0)
    assert as_min == pytest.approx(4.14, abs=5e-3)
    v = _verif(caso_a, "Armadura longitudinal mínima")
    assert v.solicitante == pytest.approx(as_min, rel=1e-6) and v.unidade == "cm²"
    assert v.expressao == "As ≥ As,mín = máx(0,15·Nd/fyd; 0,004·Ac)"
    assert "As,mín = 4,14 cm²" in v.calculo and v.situacao == me.ATENDE
    vmax = _verif(caso_a, "Armadura longitudinal máxima")
    assert vmax.resistente == pytest.approx(80.0) and "As,máx = 80,00 cm²" in vmax.calculo
    sec = next(x for x in caso_a.secoes if "armadura longitudinal" in x.titulo)
    nd = next(b for b in sec.blocos if isinstance(b, me.Paragrafo))
    assert f"{1200.0 / KN_TF:.2f}".replace(".", ",") + " tf" in nd.texto      # 122,37 tf


def test_esbeltez_15_8_2(caso_a):
    import math
    sec = next(x for x in caso_a.secoes if x.titulo.startswith("Térreo: esbeltez"))
    pares = dict(next(b for b in sec.blocos if isinstance(b, me.ChaveValor)).pares)
    assert pares["λx = ℓe,x/ix"] == f"{3.0 * math.sqrt(12) / 0.50:.1f}".replace(".", ",")       # 20,8
    assert pares["λy = ℓe,y/iy"] == f"{3.0 * math.sqrt(12) / 0.20:.1f}".replace(".", ",")       # 52,0
    assert "curvatura aproximada" in pares["Método de 2ª ordem local"]


def test_estribos_18_4_3(caso_a):
    phi = _verif(caso_a, "Bitola do estribo")
    s = _verif(caso_a, "Espaçamento dos estribos")
    assert phi.solicitante == pytest.approx(5.0) and phi.situacao == me.ATENDE
    assert s.resistente == pytest.approx(min(200.0, 200.0, 12 * 10.0)) and s.situacao == me.ATENDE


def test_biela_17_4_2_2_em_tf(caso_a):
    d = 0.20 - 0.03 - 0.005 - 0.005
    vrd2 = 0.27 * (1 - 30 / 250) * (30e3 / 1.4) * 0.50 * d
    assert vrd2 == pytest.approx(407.31, abs=0.01)
    v = _verif(caso_a, "Compressão da biela, cortante em x")
    assert v.resistente == pytest.approx(vrd2 / KN_TF, rel=1e-9) and v.unidade == "tf"
    assert "VRd2 = 41,53 tf" in v.calculo and v.situacao == me.ATENDE
    assert caso_a.situacao == me.ATENDE and caso_a.falhas() == []


def test_passo_que_nao_atende_e_apontado():
    m = _memoria(vx=600.0)                            # VSd = 600 kN > VRd2 = 407,3 kN
    assert m.situacao == me.NAO_ATENDE
    # dois passos não atendem: o estribo (nenhuma bitola dá espaçamento possível) e a biela em x
    falhas = {k: (titulo, v) for k, titulo, v in m.falhas()}
    assert sorted(falhas) == [7, 8]
    assert falhas[7][1].nome == "Estribo do lance" and "φt = 5,0 mm recusado" in falhas[7][1].calculo
    titulo, v = falhas[8]
    assert titulo == "Térreo: força cortante (17.4.2.2 e 17.7.2.2)"
    assert v.nome == "Compressão da biela, cortante em x"
    assert f"VSd = {600 / KN_TF:.2f}".replace(".", ",") + " tf > VRd2 = 41,53 tf" in v.calculo
    linha = me.sintese([m]).linhas[0]
    assert linha[2] == "Estribo do lance" and linha[-1] == me.NAO_ATENDE      # o primeiro passo que não atende


def test_lance_sem_dimensionamento_fica_nao_verificado():
    la = LanceProcessado("T", "Térreo", 0.0, 3.0, 0.20, 0.50, [], ValueError("lance sem esforços de ELU"))
    m = memoria_do_pilar(PilarProcessado("p1", "P1", [la]), fck=30.0, cobrimento=0.03)
    assert m.situacao == me.NAO_VERIFICADO
    assert any("sem esforços de ELU" in p for p in m.pendencias)


def test_pdf_aponta_o_passo_que_nao_atende(tmp_path):
    from estructo.desenho import memorial_pdf as mp
    from estructo.modelo import emissao as em
    from tests.test_memorial_p9e_p9f import _com_elementos
    from tests.test_saida_folha_p7f import _conteudo_pdf
    projeto, e, _, _ = _com_elementos()
    folha = em.Folha("Memorial detalhado — P1", em.CONTEUDO_MEMORIAL, "A4")
    caminho = tmp_path / "m.pdf"
    mp.gerar_pdf(projeto, e, folha, [_memoria(vx=600.0)], caminho, mp.DETALHADO)
    conteudo = re.sub(rb"\\([0-7]{3})", lambda x: bytes([int(x.group(1), 8)]), _conteudo_pdf(caminho))
    texto = conteudo.decode("cp1252", errors="replace")
    for trecho in ("Passos que não atendem", "item 4.1.8", "Compressão da biela, cortante em x",
                   "4.1.6 Térreo: armadura longitudinal", "Não atende: Pilar P1"):
        assert trecho in texto, trecho


def test_memorial_do_edificio_com_o_processamento():
    from test_fatia_pilar import caso

    from estructo.aplicacoes import memorias as mm
    from estructo.pilares import processamento as pp
    proj, ed = caso()
    proc = pp.processar(proj, ed)
    sem, _ = mm.memorias_do_edificio(ed, projeto=proj)
    com, _ = mm.memorias_do_edificio(ed, processamentos={"pilares": proc}, projeto=proj)
    assert [m.elemento for m in com if m.categoria == "Pilares"] == ["Pilar P1", "Pilar P2"]
    assert len(com) == len(sem) + 2
    p1 = com[-2]
    fyd = 500.0 / 1.15 / 10.0
    n_base = 1.4 * 30.0 * 5.0 / 2 + 1.4 * 25.0 * 0.50 * 0.20 * 3.0
    as_min = max(0.15 * n_base / fyd, 0.004 * 50 * 20)
    v = _verif(p1, "Armadura longitudinal mínima")
    assert as_min == pytest.approx(4.0) and v.solicitante == pytest.approx(as_min, rel=1e-6)
    nd = next(b for s in p1.secoes if "armadura longitudinal" in s.titulo for b in s.blocos
              if isinstance(b, me.Paragrafo))
    assert f"{n_base / KN_TF:.2f}".replace(".", ",") + " tf" in nd.texto   # 11,78 tf
    assert mm.memorias_de_pilares(ed, {"pilares": proc}, ["P2"], proj)[0].elemento == "Pilar P2"
