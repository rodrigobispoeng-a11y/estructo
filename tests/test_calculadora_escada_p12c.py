"""P.12c-escada: motor da escada lisa (`aplicacoes.escada_lisa_calculo`, D-891) e a calculadora.

Oráculo [C], cálculo manual passo a passo (hipóteses do D-891; Pinheiro, EESC-USP, 2010, cap. 17 «Escadas»):
lance ℓ = 3,00 m em projeção, h = 12 cm, espelho 17,5 cm, piso 28 cm, g2 = 1,0 e q = 3,0 kN/m², C30, c = 2,5 cm.
- tg α = 0,175/0,28 = 0,625; 1/cos α = √(1 + 0,625²) = 1,179248; h/cos α = 0,141510; hm = 0,141510 + 0,0875 = 0,229010 m
- pp = 25·0,229010 = 5,725243 kN/m²; p = 9,725243 kN/m²
- Md = 1,4·9,725243·3²/8 = 15,317258 kN·m/m; Vd = 1,4·9,725243·3/2 = 20,423010 kN/m
- ø8: d = 0,12 − 0,025 − 0,004 = 0,091 m; fcd = 21,4286 MPa; x = 1,25·d·(1 − √(1 − Md/(0,425·b·d²·fcd)))
  = 0,012206 m (17.2.2, bloco 0,8x com 0,85fcd); As = Md/(fyd·(d − 0,4x)) = 4,0909 cm²/m
- As,mín = 0,15 %·12·100 = 1,80 cm²/m (Tabela 17.3 para C30); s ≤ mín(2h; 20) = 20 cm: ø5 c/4,8 e ø6,3 c/7,6 abaixo
  de 10 cm; ø8: 0,50265/4,0909 = 12,29 → ø8 c/12 (4,1888 cm²/m)
- distribuição: máx(0,2·4,1888; 0,9; 0,5·1,80) = 0,9 cm²/m → ø5: 0,19635/0,9 = 21,8 → ø5 c/21
- VRd1 (19.4.1): fctd = 0,7·0,3·30^(2/3)/1,4 = 1,44827 MPa; τRd = 0,25·fctd = 362,07 kN/m²; k = 1,6 − 0,091 = 1,509;
  ρ1 = 4,1888/(100·9,1) = 0,0046031; VRd1 = 362,07·1,509·(1,2 + 40·0,0046031)·0,091 = 68,82 kN/m ≥ Vd
"""
import math

import pytest

from estructo.aplicacoes import escada_lisa_calculo as ec


def test_oraculo_a_mao_consistente():
    um_cos = math.sqrt(1 + 0.625 ** 2)
    assert um_cos == pytest.approx(1.179248, rel=1e-6)
    assert 25 * (0.12 * um_cos + 0.0875) == pytest.approx(5.725243, rel=1e-6)


def test_escada_padrao_contra_calculo_manual():
    r = ec.calcular(ec.DadosEscadaLisa())
    assert r.hm == pytest.approx(0.229010, rel=1e-5)
    assert r.peso_proprio == pytest.approx(5.725243, rel=1e-6)
    assert r.md == pytest.approx(15.317258, rel=1e-6)
    assert r.vd == pytest.approx(20.423010, rel=1e-6)
    p = r.principal
    assert p.d == pytest.approx(0.091) and p.as_calc == pytest.approx(4.0909, rel=1e-4)
    assert p.as_min == pytest.approx(1.80) and (p.bitola, p.espacamento) == (8.0, 0.12)
    assert (r.distribuicao.bitola, r.distribuicao.espacamento) == (5.0, 0.21)
    assert r.distribuicao.as_min == pytest.approx(0.9)
    assert r.vrd1 == pytest.approx(68.82, rel=1e-3) and r.cortante_ok and r.ok
    assert r.reacao == pytest.approx(9.725243 * 1.5, rel=1e-6)


def test_lance_longo_nao_cabe():
    with pytest.raises(ValueError, match="armadura simples"):
        ec.calcular(ec.DadosEscadaLisa(vao=9.0, h=0.08))


@pytest.mark.parametrize("campo, valor, msg", [("h", 0.0, "h deve"), ("acidental", -1.0, "negativas"),
                                               ("cobrimento", 0.07, "h/2")])
def test_dados_invalidos(campo, valor, msg):
    with pytest.raises(ValueError, match=msg):
        ec.calcular(ec.DadosEscadaLisa(**{campo: valor}))


def test_tela_e_botao(qtbot):
    from estructo_ui.ferramenta_isolada import ATUALIZADO, DESATUALIZADO
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    assert j.registro.implementado("calculadora.escada")
    j.registro.executar("calculadora.escada")
    c = j._calculadora_escada
    assert c.estado.estado == ATUALIZADO and c.tabela.rowCount() == 3
    assert c.resultado.md == pytest.approx(15.317258, rel=1e-3)
    c.h.setValue(0.14)
    assert c.estado.estado == DESATUALIZADO and c.calcular()
    c.vao.setValue(15.0)
    assert not c.calcular() and "⚠" in c.erro.text()
    c.close()
