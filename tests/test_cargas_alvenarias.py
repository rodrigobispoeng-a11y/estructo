"""Paredes pré-definidas da carga linear (22/11/2026, D-463).

Oráculo: NBR 6120:2019, Tabela 2, coluna «2 cm» de revestimento por face (lida na tabela que o Eng. Rodrigo enviou em
22/11/2026), PIOR CASO = alvenaria estrutural (decisão dele, 22/11/2026 23h53 de Cuiabá, D-463): cerâmico 14 → 2,7
(paredes maciças) e 19 → 3,1 kN/m² (paredes vazadas); concreto classes A e B 14 → 2,7 e 19 → 3,4 kN/m². Carga linear
= peso × altura: cerâmico 14 com h = 2,80 m → 2,7 × 2,80 = 7,56 kN/m; concreto 19 com h = 3,00 m → 3,4 × 3,00 =
10,20 kN/m.
Tabela 3 (divisórias e caixilhos, enviada no mesmo dia): drywall 0,5; caixilho alumínio 0,2, ferro 0,3, piso a piso
0,5 kN/m² (h ≤ 4,0 m). Parapeito em bloco de concreto 19 cm, h padrão 1,10 m → 3,4 × 1,10 = 3,74 kN/m.
"""
import pytest
from PySide6.QtCore import Qt

from estructo.cargas import alvenarias as alv
from estructo.modelo import elementos as el


def test_tabela_e_carga():
    assert [(a.codigo, a.peso) for a in alv.ALVENARIAS] == [("CER14", 2.7), ("CER19", 3.1), ("CON14", 2.7),
                                                            ("CON19", 3.4), ("PARAP", 3.4), ("DRY", 0.5),
                                                            ("CXALU", 0.2), ("CXFER", 0.3), ("CXPP", 0.5)]
    assert alv.carga_linear("CER14", 2.80) == pytest.approx(7.56, rel=1e-12)
    assert alv.carga_linear("CON19", 3.0) == pytest.approx(10.20, rel=1e-12)
    assert alv.descricao("CER14", 2.8) == "Bloco cerâmico 14 cm, h = 2,80 m"
    for ruim in (0.0, -1.0, float("nan")):
        with pytest.raises(ValueError):
            alv.carga_linear("CER14", ruim)
    with pytest.raises(ValueError):
        alv.carga_linear("XYZ", 2.8)


def test_origem_guarda_parede_e_altura():
    o = alv.origem("CON14", 2.6)
    assert o["peso"] == 2.7 and alv.da_origem(o) == ("CON14", 2.6)
    assert alv.da_origem(None) is None and alv.da_origem({"tabela": "x"}) is None
    c = el.CargaLinearLaje([(0, 0), (1, 0)], "Permanente", alv.carga_linear("CON14", 2.6), "parede", o)
    assert alv.da_origem(c.origem) == ("CON14", 2.6)


def test_parapeito_drywall_e_caixilhos():
    p = alv.alvenaria("PARAP")
    assert p.altura_padrao == 1.10 and alv.carga_linear("PARAP", p.altura_padrao) == pytest.approx(3.74, rel=1e-12)
    assert alv.carga_linear("DRY", 2.7) == pytest.approx(1.35, rel=1e-12)
    assert alv.carga_linear("CXALU", 1.2) == pytest.approx(0.24, rel=1e-12)
    assert "Tabela 3" in alv.origem("CXFER", 1.0)["fonte"]
    with pytest.raises(ValueError):
        alv.carga_linear("CXPP", 4.5)


# --- tela ----------------------------------------------------------------------------------------------------------
def test_janela_parede_altura_padrao_e_conta(qtbot):
    from estructo_ui.janelas.parede import JanelaParede
    j = JanelaParede()
    qtbot.addWidget(j)
    assert j.escolha() == ("CER14", 2.8)
    j.tipo.setCurrentIndex(j.tipo.findData("PARAP"))
    assert j.escolha() == ("PARAP", 1.1)                      # altura padrão do parapeito
    assert "3,74 kN/m" in j.conta.text()
    j.tipo.setCurrentIndex(j.tipo.findData("CXPP"))
    j.altura.setText("4,5")
    assert not j.barra.botao_aplicar.isEnabled()


def test_viga_e_laje_recebem_parede_e_reeditam(qtbot):
    from estructo_ui.janelas.cargas_elemento import JanelaCargasElemento
    from test_cargas_k4a import _caso
    _proj, ed, tipo, laje = _caso()
    viga = tipo.vigas[0]
    j = JanelaCargasElemento(viga, "Viga", "TQS")
    qtbot.addWidget(j)
    respostas = iter([("CER14", 2.8), ("CON19", 3.0)])
    j.perguntar_parede = lambda *a, **k: next(respostas)
    assert j.adicionar_parede()
    c, = j.cargas()
    assert (c.natureza, c.descricao) == ("Permanente", "Bloco cerâmico 14 cm, h = 2,80 m")
    assert c.valor == pytest.approx(7.56, rel=1e-12) and alv.da_origem(c.origem) == ("CER14", 2.8)
    assert not (j.tabela.item(0, 1).flags() & Qt.ItemFlag.ItemIsEditable)
    assert j.editar_parede(0)
    c, = j.cargas()
    assert c.valor == pytest.approx(10.20, rel=1e-12) and c.descricao == "Bloco de concreto 19 cm, h = 3,00 m"

    k = JanelaCargasElemento(laje, "Laje", "TQS")
    qtbot.addWidget(k)
    k.perguntar_parede = lambda *a, **kw: ("DRY", 2.7)
    assert k.adicionar_parede(linear=True)
    assert not k.barra.botao_aplicar.isEnabled()              # faltam os pontos
    k.tabela_lineares.item(0, 3).setText("1; 0 | 1; 2,5")
    p, = k.cargas_lineares()
    assert p.valor == pytest.approx(1.35, rel=1e-12) and p.pontos == [(1.0, 0.0), (1.0, 2.5)]
    assert alv.da_origem(p.origem) == ("DRY", 2.7)
