"""Impacto de veículo em pilar de estacionamento (22/11/2026, pedido do Eng. Rodrigo; D-465).

Oráculo: NBR 6120:2019, Tabela 14 (enviada pelo Eng. Rodrigo em 22/11/2026): sem proteção Fx = 200, Fy = 100 kN; guia
h ≤ 15 cm 150/75; guia 15 < h ≤ 50 cm 100/50; H = 1,0 m; redução linear com a distância à via, zero a 10 m.
- sem proteção a d = 2,5 m: fator 1 − 2,5/10 = 0,75 → Fx = 150, Fy = 75 kN;
- guia h ≤ 15 cm a d = 0: 150/75; a d = 12 m: 0;
- tráfego a 90° (ao longo de +y): Fx = 150 · (cos 90°, sen 90°) = (0; 150); Fy = 75 · (−sen 90°, cos 90°) = (−75; 0).
- pórtico do caso base com pilares 20 × 20 da Fundação (cota 0) ao Tipo (cota 3,0): impacto no piso da Fundação a
  z = 0 + 1,0 = 1,0 m, na barra do lance do P1, a 1,0 m do pé.
"""
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import portico
from estructo.cargas import impacto as imp
from estructo.modelo import ERRO, arquivo, validar
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el

from test_cargas_k4a import _caso, _pilares


def test_tabela_14_e_reducao():
    assert imp.forcas("Sem proteção", 0.0) == (200.0, 100.0)
    assert imp.forcas("Sem proteção", 2.5) == pytest.approx((150.0, 75.0), rel=1e-12)
    assert imp.forcas("Guia h ≤ 15 cm", 0.0) == (150.0, 75.0)
    assert imp.forcas("Guia 15 cm < h ≤ 50 cm", 0.0) == (100.0, 50.0)
    assert imp.forcas("Guia h ≤ 15 cm", 12.0) == (0.0, 0.0)
    assert imp.forcas("Barreira h > 50 cm", 0.0) == (0.0, 0.0)
    with pytest.raises(ValueError):
        imp.forcas("Sem proteção", -1.0)


def test_direcao_do_trafego():
    v = imp.vetores(el.ImpactoPilar("P1", protecao="Sem proteção", distancia=2.5, angulo=90.0))
    assert v["Impacto X"] == pytest.approx((0.0, 150.0, 0.0), abs=1e-9)
    assert v["Impacto Y"] == pytest.approx((-75.0, 0.0, 0.0), abs=1e-9)


def test_gravado_lido_validado_e_apagado(tmp_path):
    proj, ed, _tipo, _laje = _caso()
    _pilares(ed)
    fund = ed.pavimentos[0]
    p1 = ed.pilares[0]
    i = el.ImpactoPilar(p1.id, protecao="Guia h ≤ 15 cm", distancia=1.0, angulo=30.0)
    fund.impactos_pilar.append(i)
    assert not [p for p in validar(proj) if p.severidade == ERRO and p.caminho != "obra.nome"]
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "i.estr"))
    j = lido.edificios[0].pavimentos[0].impactos_pilar[0]
    assert (j.pilar_id, j.protecao, j.distancia, j.angulo) == (p1.id, "Guia h ≤ 15 cm", 1.0, 30.0)
    j.pilar_id = "nao-existe"
    assert [p for p in validar(lido) if p.severidade == ERRO and "impactos_pilar" in p.caminho]
    cmd.aplicar(ed, cmd.apagar(ed, [i.id]))
    assert fund.impactos_pilar == []


def test_no_portico_a_um_metro_do_piso():
    proj, ed, _tipo, _laje = _caso()
    _pilares(ed)
    p1 = ed.pilares[0]
    ed.pavimentos[0].impactos_pilar.append(el.ImpactoPilar(p1.id, protecao="Sem proteção", distancia=2.5))
    snap = portico.gerar(proj, ed)
    cargas = cg.cargas_de_impacto(ed, snap)
    assert sorted((c.caso, c.forca) for c in cargas) == [("Impacto X", (150.0, 0.0, 0.0)),
                                                         ("Impacto Y", (0.0, 75.0, 0.0))]
    barra = {b.id: b for b in snap.barras}[cargas[0].barra_id]
    assert barra.origem[0].elemento_id == p1.id
    a, d, comp = cg._Geometria(snap).trecho(barra.id)
    z_aplicado = a[2] + (d[2] - a[2]) * cargas[0].posicao / comp
    assert z_aplicado == pytest.approx(1.0, abs=1e-9)
    # D-471 (fatia 4b): o pórtico carregado traz o impacto nos casos excepcionais (combinações EXC)
    p = cg.carregar_portico(proj, ed, snap)
    assert sorted(c.caso for c in p.cargas_concentradas if c.origem[0].motivo == "impacto_pilar") == ["Impacto X",
                                                                                                    "Impacto Y"]


# --- tela ----------------------------------------------------------------------------------------------------------
def test_janela_do_impacto(qtbot):
    from estructo_ui.janelas.impacto import JanelaImpacto
    j = JanelaImpacto(el.ImpactoPilar("P1"), "P1", "TQS")
    qtbot.addWidget(j)
    j.distancia.setText("2,5")
    assert "Fx = 150,0 kN" in j.resultado.text() and "Fy = 75,0 kN" in j.resultado.text()
    j.distancia.setText("-1")
    assert not j.barra.botao_aplicar.isEnabled()
    j.distancia.setText("0")
    j.protecao.setCurrentIndex(j.protecao.findData("Guia h ≤ 15 cm"))
    j.angulo.setText("90")
    i = j.impacto()
    assert (i.pilar_id, i.protecao, i.distancia, i.angulo) == ("P1", "Guia h ≤ 15 cm", 0.0, 90.0)


def test_comando_no_pilar_cria_desenha_e_desfaz(qtbot):
    from PySide6.QtWidgets import QGraphicsSimpleTextItem

    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.planta import vista as vp
    _proj, ed, _tipo, _laje = _caso()
    _pilares(ed)
    fund = ed.pavimentos[0]
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    planta = vp.VistaPlanta()
    qtbot.addWidget(planta)
    planta.carregar(ed, fund.id)

    def responder(impacto, nome=""):
        impacto.protecao, impacto.distancia = "Sem proteção", 0.0
        return impacto
    jp.perguntar_impacto = responder
    jp._executar_dominio = lambda dif, _o=jp._executar_dominio: (_o(dif), planta.carregar(ed, fund.id, False))[0]
    assert not jp.criar_impacto(planta, (2.0, 1.0))                # fora de pilar
    assert jp.criar_impacto(planta, (4.02, 2.48))                   # no P3
    i, = fund.impactos_pilar
    assert i.pilar_id == ed.pilares[2].id
    textos = [x.text() for x in planta.itens_desenho[i.id] if isinstance(x, QGraphicsSimpleTextItem)]
    assert textos == ["IMP 20.39/10.20 tf"]                         # 200/9,80665 = 20,39; 100/9,80665 = 10,20
    jp.pilha_desfazer.undo()
    assert fund.impactos_pilar == []
