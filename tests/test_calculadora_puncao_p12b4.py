"""P.12b4: punção isolada da calculadora pelo motor do CalcPunc (o mesmo da punção do modelo, P.6d1).

Oráculo de bibliografia: MELGES, J. L. P. Punção em lajes: exemplos de cálculo e análise teórico-experimental.
Dissertação (Mestrado), EESC-USP, 1995, cap. 4, exemplo 4.1 (pilar interno), os mesmos números de
`tests/calcpunc/test_calcpunc_bibliografia.py`: pilar 20 × 15 cm (c1 = 20 em x), laje h = 10 cm, dx = 8, dy = 9 cm
(d = 8,5), fck = 25 MPa, ρx = 2,22 %, ρy = 1,59 %, FSd = 135 kN, momentos de cálculo 10 kN·m (excentricidade em x) e
12 kN·m (em y), γf = 1 (os esforços do exemplo já são de cálculo).
- u(C′) = 2·(20 + 15) + 2π·2·8,5 = 70 + 106,81 = 176,81 cm;
- Wp,x = c1²/2 + c1·c2 + 4·c2·d + 16·d² + 2π·d·c1 = 200 + 300 + 510 + 1156 + 1068,14 = 3234,14 cm²;
- τSd(C′) = 1,372 MPa (Melges).
"""
import math

import pytest

from estructo.puncao import calculadora as cp


def melges(**k):
    base = dict(nome="P", b=0.20, h=0.15, h_laje=0.10, dx=0.08, dy=0.09, fck=25.0, rho_x=2.22, rho_y=1.59,
                armadura="Conectores tipo stud", phi=6.3, gama_f=1.0,
                carregamentos=[cp.CarregamentoPuncao("C", 135.0, 10.0, 12.0)])
    return cp.DadosPuncaoIsolada(**(base | k))


def test_oraculo_a_mao():
    assert 2 * (20 + 15) + 2 * math.pi * 2 * 8.5 == pytest.approx(176.81, abs=0.01)
    assert 200 + 300 + 4 * 15 * 8.5 + 16 * 8.5 ** 2 + 2 * math.pi * 8.5 * 20 == pytest.approx(3234.14, abs=0.01)


def test_melges_4_1_pela_calculadora():
    pp = cp.calcular(melges())
    r = pp.resultado
    assert r.d == pytest.approx(8.5)
    assert r.c1.u == pytest.approx(176.81, abs=0.01)
    px = next(p for v in r.c1.verificacoes for p in v if p.eixo == "x")
    assert px.wp == pytest.approx(3234.14, abs=0.01)
    assert r.c1.tau_sd == pytest.approx(1.372, abs=5e-4)


def test_gama_f_majora_os_caracteristicos():
    """Os mesmos esforços como característicos com γf = 1,4: τSd(C′) cresce 1,4 vezes (linear em F e M)."""
    r1 = cp.calcular(melges()).resultado
    r14 = cp.calcular(melges(gama_f=1.4)).resultado
    assert r14.c1.tau_sd == pytest.approx(1.4 * r1.c1.tau_sd, rel=1e-9)


def test_d_pela_regra_do_calcpunc():
    """h = 20, c = 2,5, Ø flexão 12,5, estribo Ø 8: c efetivo 3,3; dx = 20 − 3,3 − 0,625 = 16,075;
    dy = 20 − 3,3 − 1,25 − 0,625 = 14,825 cm."""
    d = cp.DadosPuncaoIsolada()
    dx, dy = d.alturas_uteis()
    assert dx == pytest.approx(0.16075) and dy == pytest.approx(0.14825)
    e = cp.entrada(d)
    assert e.laje.dx == pytest.approx(16.075) and e.laje.dy == pytest.approx(14.825)


def test_padrao_calcula_e_detalha():
    pp = cp.calcular(cp.DadosPuncaoIsolada(carregamentos=[cp.CarregamentoPuncao("C1", 900.0, 20.0, 10.0)]))
    assert pp.resultado is not None and pp.detalhamento is not None


def test_desenho_e_o_do_detalhe_do_modelo():
    from estructo.aplicacoes import puncao_desenho as pd
    pp = cp.calcular(cp.DadosPuncaoIsolada(carregamentos=[cp.CarregamentoPuncao("C1", 900.0, 20.0, 10.0)]))
    doc = pd.documento(pp, 15)
    assert doc.objetos and doc.aplicacao["formato"] == "PunçãoCalc"


@pytest.mark.parametrize("campo, valor, msg", [
    ("h_laje", 0.0, "h_laje"), ("posicao", "meio", "posição"), ("phi", 7.0, "fora da lista"),
    ("rho_x", 0.0, "ρ"), ("carregamentos", [], "ao menos"), ("cobrimento", 0.30, "altura útil")])
def test_dados_invalidos(campo, valor, msg):
    with pytest.raises(ValueError, match=msg):
        cp.entrada(cp.DadosPuncaoIsolada(**{campo: valor}))


def test_circular_so_interno():
    with pytest.raises(ValueError, match="circular"):
        cp.entrada(cp.DadosPuncaoIsolada(diametro=0.5, posicao="borda_esquerda"))
    assert cp.entrada(cp.DadosPuncaoIsolada(diametro=0.5)).pilar.circular


# ------------------------------------------------------------------------------------------------- tela


def test_tela_calcula_com_unidades_do_projeto(qtbot):
    """A tabela de carregamentos na unidade do projeto (tf, tf·m): 900 kN digitados como 91,77 tf voltam a ~900 kN."""
    from estructo import unidades as un
    from estructo_ui.ferramenta_isolada import ATUALIZADO, DESATUALIZADO
    from estructo_ui.janelas.calculadora_puncao import CalculadoraPuncao
    c = CalculadoraPuncao()
    qtbot.addWidget(c)
    assert c.estado.estado == ATUALIZADO and c.resultado is not None
    f = un.de_interna(900.0, "forca", c.u_forca)
    c.cargas.item(0, 1).setText(un.formatar_numero(f, 2))
    assert c.estado.estado == DESATUALIZADO
    (carga,) = c.dados().carregamentos
    assert carga.f == pytest.approx(900.0, rel=1e-3)
    assert c.calcular() and c.tabela.rowCount() >= 3 and c.documento is not None
    assert "Dados Iniciais" in c.memoria.toPlainText()


def test_tela_melges_pela_entrada(qtbot):
    """O exemplo 4.1 de Melges digitado na tela dá τSd(C′) = 1,372 MPa (tolerância do arredondamento das unidades)."""
    from estructo import unidades as un
    from estructo_ui.janelas.calculadora_puncao import CalculadoraPuncao
    c = CalculadoraPuncao()
    qtbot.addWidget(c)
    c.b.setValue(0.20)
    c.h.setValue(0.15)
    c.h_laje.setValue(0.10)
    c.d_informado.setChecked(True)
    c.dx.setValue(0.08)
    c.dy.setValue(0.09)
    c.fck.setValue(25.0)
    c.rho_x.setValue(2.22)
    c.rho_y.setValue(1.59)
    c.armadura.setCurrentText("Conectores tipo stud")
    c.phi.setCurrentIndex(1)
    c.gama_f.setValue(1.0)
    for j, kn in ((1, ("forca", 135.0)), (2, ("momento", 10.0)), (3, ("momento", 12.0))):
        g, v = kn
        u = c.u_forca if g == "forca" else c.u_momento
        c.cargas.item(0, j).setText(un.formatar_numero(un.de_interna(v, g, u), 4))
    assert c.calcular()
    assert c.resultado.resultado.c1.tau_sd == pytest.approx(1.372, abs=2e-3)


def test_tela_recusa_e_marca_falha(qtbot):
    from estructo_ui.ferramenta_isolada import FALHA
    from estructo_ui.janelas.calculadora_puncao import CalculadoraPuncao
    c = CalculadoraPuncao()
    qtbot.addWidget(c)
    c.cargas.item(0, 1).setText("abc")
    assert not c.calcular() and c.estado.estado == FALHA and "linha 1" in c.erro.text()


def test_botao_da_calculadora_liberado(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    assert j.registro.implementado("calculadora.puncao")
    j.registro.executar("calculadora.puncao")
    qtbot.waitUntil(lambda: j._calculadora_puncao.resultado is not None, timeout=60000)  # JA.6: calcula logo após abrir
    assert j._calculadora_puncao.resultado is not None
    j._calculadora_puncao.close()


# ------------------------------------------------------------------------------------------------- P.12b5 positivo


def test_p12b5_colapso_progressivo_com_a_positiva():
    """[C] 19.5.4: fyd·As,ccp ≥ 1,5·FSd, FSd = 1,2·Fk. Fk = 700 kN: FSd = 840 kN; fyd = 500/1,15 = 43,478 kN/cm²;
    As,ccp,nec = 1,5·840/43,478 = 28,98 cm². Pilar 40 × 40 interno, positiva Ø 10 c/ 10: 40/10 = 4 barras por face,
    4 faces: 16 × π·1,0²/4 = 12,566 cm² < 28,98 (não atende); Ø 16 c/ 10: 16 × 2,0106 = 32,17 cm² (atende)."""
    assert 1.5 * 840.0 / (500.0 / 1.15 / 10.0) == pytest.approx(28.98, abs=0.005)
    carga = [cp.CarregamentoPuncao("C1", 700.0, 0.0, 0.0)]
    col = cp.calcular(cp.DadosPuncaoIsolada(carregamentos=carga, pos_phi=10.0, pos_s=0.10)).resultado.colapso
    assert col.as_nec == pytest.approx(28.98, abs=0.005)
    assert col.as_det == pytest.approx(16 * math.pi / 4, rel=1e-3) and not col.ok
    col = cp.calcular(cp.DadosPuncaoIsolada(carregamentos=carga, pos_phi=16.0, pos_s=0.10)).resultado.colapso
    assert col.as_det == pytest.approx(16 * math.pi * 1.6 ** 2 / 4, rel=1e-3) and col.ok


def test_p12b5_positiva_pela_metade_e_recusada():
    with pytest.raises(ValueError, match="positiva"):
        cp.entrada(cp.DadosPuncaoIsolada(pos_phi=10.0))


def test_p12b5_tela_com_a_positiva(qtbot):
    from estructo_ui.janelas.calculadora_puncao import CalculadoraPuncao
    c = CalculadoraPuncao()
    qtbot.addWidget(c)
    assert not c.pos_s.isEnabled() and c.dados().pos_phi is None
    c.com_positiva.setChecked(True)
    c.pos_phi.setCurrentIndex(c.pos_phi.findData(16.0))
    c.pos_s.setValue(0.10)
    assert c.calcular() and c.resultado.resultado.colapso.verificado
    assert any("Colapso" in c.tabela.item(i, 0).text() and c.tabela.item(i, 2).text() != "—"
               for i in range(c.tabela.rowCount()))


# ------------------------------------------------------------------------------------------------- P.12b6 L e furos


def test_p12b6_pilar_em_l_perimetros_a_mao():
    """[C] L 60 × 60 com abas de 20 cm (interno), d = 15 cm: u0 = bx + ty + √((bx − tx)² + (hy − ty)²) + tx + hy =
    60 + 20 + 56,569 + 20 + 60 = 216,569 cm (o contorno C pela diagonal da reentrância, D30 do CalcPunc);
    u(C′) = u0 + 2π·2d = 216,569 + 188,496 = 405,065 cm."""
    u0 = 60 + 20 + math.hypot(40, 40) + 20 + 60
    assert u0 == pytest.approx(216.569, abs=1e-3)
    d = cp.DadosPuncaoIsolada(b=0.60, h=0.60, tx=0.20, ty=0.20, h_laje=0.18, dx=0.15, dy=0.15,
                              carregamentos=[cp.CarregamentoPuncao("C1", 200.0, 0.0, 0.0)])
    r = cp.calcular(d).resultado
    assert r.entrada.pilar.em_l
    assert r.c.u == pytest.approx(u0, abs=1e-3)
    assert r.c1.u == pytest.approx(u0 + 2 * math.pi * 30.0, abs=1e-3)


def test_p12b6_abertura_junto_do_pilar_reduz_u_e_aumenta_tau():
    base = dict(carregamentos=[cp.CarregamentoPuncao("C1", 600.0, 0.0, 0.0)])
    sem = cp.calcular(cp.DadosPuncaoIsolada(**base)).resultado
    com = cp.calcular(cp.DadosPuncaoIsolada(furos=[(0.45, 0.0, 0.20, 0.30)], **base)).resultado
    assert com.c1.u < sem.c1.u and com.c1.tau_sd > sem.c1.tau_sd


@pytest.mark.parametrize("campo, msg", [(dict(tx=0.2), "duas abas"), (dict(tx=0.5, ty=0.2), "abas precisam"),
                                        (dict(tx=0.2, ty=0.2, orientacao="N"), "orientação"),
                                        (dict(furos=[(0.5, 0.0, 0.0, 0.2)]), "abertura")])
def test_p12b6_recusas(campo, msg):
    with pytest.raises(ValueError, match=msg):
        cp.entrada(cp.DadosPuncaoIsolada(**campo))


def test_p12b6_tela_l_e_abertura(qtbot):
    from estructo_ui.janelas.calculadora_puncao import CalculadoraPuncao
    c = CalculadoraPuncao()
    qtbot.addWidget(c)
    c.b.setValue(0.60)
    c.h.setValue(0.60)
    c.forma.setCurrentText("Em L")
    c._linha_furo()
    d = c.dados()
    assert d.tx == pytest.approx(0.20) and d.ty == pytest.approx(0.20) and d.orientacao == "NE"
    assert len(d.furos) == 1 and all(a == pytest.approx(b) for a, b in zip(d.furos[0], (0.60, 0.0, 0.20, 0.20)))
    assert c.calcular() and c.resultado.entrada.pilar.em_l and len(c.resultado.entrada.furos) == 1
    c.forma.setCurrentText("Circular")
    assert c.dados().tx is None and c.dados().diametro is not None and c.posicao.currentData() == "interno"
