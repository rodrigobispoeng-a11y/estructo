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


@pytest.mark.parametrize("campo, valor, msg", [("h", 0.0, "h deve"), ("acidental", -1.0, "negativos"),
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
    # RR.11b: pelo menu a janela aparece antes e calcula logo depois
    qtbot.waitUntil(lambda: c.estado.estado == ATUALIZADO, timeout=30000)
    assert c.estado.estado == ATUALIZADO and c.tabela.rowCount() == 6 and not c.estado.nao_atende
    assert c.resultado.md == pytest.approx(15.317258, rel=1e-3)
    c.h.setValue(0.14)
    assert c.estado.estado == DESATUALIZADO and c.calcular()
    assert not c.lado_patamar.isEnabled()
    c.patamar.setValue(1.2)
    assert c.lado_patamar.isEnabled() and c.calcular() and c.resultado.dados.vao_total == pytest.approx(4.2)
    assert "patamar" in c.resumo.text()
    c.h.setValue(0.12)
    assert c.calcular() and not c.resultado.flecha_ok
    assert c.estado.estado == ATUALIZADO and c.estado.nao_atende and c.estado.simbolo.text() == "✕"
    # P.12c-escada3: vínculo das pontas
    c.vinculo_pe.setCurrentIndex(c.vinculo_pe.findData("engastado"))
    assert c.estado.estado == DESATUALIZADO and c.calcular()
    assert c.resultado.negativos["pé"].vinculo == "engastado" and c.resultado.negativos["topo"].vinculo == "apoiado"
    assert "engastada" in c.tabela.item(2, 0).text() and "apoiada" in c.tabela.item(3, 0).text()
    assert "Momento nulo a" in c.tabela.item(2, 3).toolTip() and "ext." in c.tabela.item(2, 3).text()
    c.vao.setValue(15.0)
    assert not c.calcular() and "⚠" in c.erro.text()
    c.close()


# P.12c-escada2: patamar e flecha (hipóteses 6 e 7 do D-891). Oráculos [C]:
# 1. Patamar de 1,20 m no topo (h = 12 cm): p2 = 25·0,12 + 1 + 3 = 7,0 kN/m²; lance p1 = 9,725243 (de cima), ℓ = 4,20 m.
#    RA = [p1·3·(4,2 − 1,5) + p2·1,2·(4,2 − 3,6)]/4,2 = 19,955826 kN/m; V = 0 em x = RA/p1 = 2,051962 m (no lance);
#    Mmáx = RA²/(2·p1) = 20,474295 kN·m/m; RB = 29,175729 + 8,4 − RA = 17,619903. Patamar no pé: o mesmo Mmáx em
#    x = 4,2 − 2,051962 (simetria do espelhamento).
# 2. Flecha do lance padrão (17.3.2.1): Eci = 5600·√30 = 30672,46 MPa; αi = 0,8 + 0,2·30/80 = 0,875 (8.2.8);
#    Ecs = 26838,4 MPa; fctm = 0,3·30^(2/3) = 2,8965 MPa; Ic = 100·12³/12 = 14400 cm⁴; Mr = 1,5·0,28965·14400/6
#    = 1042,7 kN·cm; pqp = 5,725243 + 1 + 0,3·3 = 7,625243 kN/m²; Mqp = 7,625243·9/8 = 8,578398 kN·m < Mr (não
#    fissura): EI = 2683,84·14400 kN·cm²; ai = 5/48·857,8398·300²/EI = 0,2081 cm; ξ(1) = 0,68·0,996·1 = 0,67728
#    (17.3.2.1.2); αf = 1,32272; at = 0,2081·2,32272 = 0,4833 cm ≤ 300/250 = 1,20 cm.

def test_patamar_no_topo_contra_calculo_manual():
    p1, p2 = 9.725243, 7.0
    ra = (p1 * 3 * 2.7 + p2 * 1.2 * 0.6) / 4.2
    r = ec.calcular(ec.DadosEscadaLisa(patamar=1.2))
    assert r.carga_patamar == pytest.approx(p2)
    assert r.md == pytest.approx(1.4 * ra ** 2 / (2 * p1), rel=1e-6)
    assert r.x_md == pytest.approx(ra / p1, rel=1e-6)
    assert r.vd == pytest.approx(1.4 * ra, rel=1e-6)
    assert ec.reacoes(ec.trechos(r.dados, p1, p2), 4.2)[1] == pytest.approx(3 * p1 + 1.2 * p2 - ra, rel=1e-6)
    pe = ec.calcular(ec.DadosEscadaLisa(patamar=1.2, lado_patamar="pé"))
    assert pe.md == pytest.approx(r.md, rel=1e-9) and pe.x_md == pytest.approx(4.2 - ra / p1, rel=1e-6)


def test_beta_da_deformada_uniforme_e_5_48():
    d = ec.DadosEscadaLisa()
    assert ec.beta_da_deformada(ec.trechos(d, 1.0, 0.0), 3.0) == pytest.approx(5 / 48, rel=1e-5)


def test_flecha_do_lance_padrao_contra_calculo_manual():
    f = ec.calcular(ec.DadosEscadaLisa()).flecha
    ecs = 0.875 * 5600 * math.sqrt(30) / 10                       # kN/cm²
    assert f.mr == pytest.approx(1.5 * 0.3 * 30 ** (2 / 3) / 10 * 14400 / 6, rel=1e-4)
    assert f.m == pytest.approx(7.625243 * 9 / 8 * 100, rel=1e-6) and not f.fissurada
    assert f.ei_eq == pytest.approx(ecs * 14400, rel=1e-4)
    assert f.ai == pytest.approx(5 / 48 * 857.8398 * 300 ** 2 / (ecs * 14400), rel=1e-4)
    assert f.alpha_f == pytest.approx(2 - 0.68 * 0.996, rel=1e-6)
    assert f.at == pytest.approx(f.ai * (3 - 0.68 * 0.996), rel=1e-9) and f.lim == pytest.approx(1.2) and f.ok


def test_patamar_longo_fissura_e_avisa_flecha():
    r = ec.calcular(ec.DadosEscadaLisa(patamar=1.2))
    f = r.flecha
    assert f.fissurada and f.ei_eq < f.ei_bruta and f.lim == pytest.approx(420 / 250)
    assert not r.flecha_ok and not r.ok and any("flecha" in a for a in r.avisos)
    assert ec.calcular(ec.DadosEscadaLisa(patamar=1.2, h=0.15)).flecha_ok
