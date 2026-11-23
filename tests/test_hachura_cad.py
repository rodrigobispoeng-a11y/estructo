"""Hachura no modelador (pedidos do Eng. Rodrigo, 22/11/2026 20h44 a 20h49 Cuiabá): «o comando adicionar hachura não
estava funcionando»; «retângulo, clicando no ponto inicial, o ponto final fica grudado no cursor até ser clicado»;
«faces de viga, pilar, linhas e qualquer elemento na tela são capturáveis»; «vários padrões: sólida, linhas inclinadas,
concreto, areia, madeira (iguais às hachuras do CAD)».

Oráculo das linhas inclinadas (cálculo à mão): o ANSI31 do acadiso.pat tem uma família de linhas a 45° com 3,175 mm
entre elas na escala 1 (1/8"). Na escala 1:50, no modelo em m: 3,175 × 50 / 1000 = 0,15875 m entre linhas. Num quadrado
de 1,00 m, as linhas a 45° cortam o quadrado se a distância perpendicular da linha à origem, d = (y − x)/√2, estiver entre
−1/√2 e 1/√2: dentro de 1,4142 m cabem 1,4142 / 0,15875 = 8,9 intervalos, logo 8 ou 9 linhas, e a distância entre
duas linhas vizinhas é exatamente 0,15875 m.
"""
import math

import pytest
from PySide6.QtCore import QPointF

from estructo.desenho import padroes_hachura as ph
from estructo.modelo.elementos import PADROES_HACHURA
from tests.test_cortes_edicao import _janela, _pixel

QUADRADO = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]


def test_todo_padrao_tem_o_do_cad_e_o_pedido_esta_na_lista():
    assert set(PADROES_HACHURA) == set(ph.PADROES_CAD) == set(ph.ORDEM)
    assert [ph.PADROES_CAD[n][0] for n in ("Sólida", "Diagonal", "Concreto", "Areia", "Madeira")] == \
        ["SOLID", "ANSI31", "AR-CONC", "AR-SAND", "WOOD1"]
    assert ph.rotulo("Diagonal") == "Linhas inclinadas (ANSI31)"
    assert ph.segmentos(QUADRADO, "Sólida", 50) == []


def test_linhas_inclinadas_a_45_graus_com_o_espacamento_do_ansi31():
    linhas = ph.segmentos(QUADRADO, "Diagonal", 50)
    assert len(linhas) in (8, 9)
    for (ax, ay), (bx, by) in linhas:
        assert math.degrees(math.atan2(by - ay, bx - ax)) % 180 == pytest.approx(45.0, abs=1e-6)
    d = sorted((ay - ax) / math.sqrt(2) for (ax, ay), _b in linhas)
    assert all(b - a == pytest.approx(0.15875, abs=1e-6) for a, b in zip(d, d[1:]))


@pytest.mark.parametrize("nome", ["Concreto", "Areia", "Madeira", "Terra", "Brita"])
def test_padroes_de_material_ficam_dentro_da_regiao(nome):
    linhas = ph.segmentos(QUADRADO, nome, 50)
    assert linhas
    for a, b in linhas:
        for x, y in (a, b):
            assert -0.01 <= x <= 1.01 and -0.01 <= y <= 1.01


def test_dxf_grava_o_padrao_do_cad_com_a_escala():
    from estructo.desenho import documento as dd
    from estructo.desenho import dxf_documento as dx
    from estructo.modelo.elementos import DesenhoPlanta
    doc = dd.DocumentoDesenho(objetos=[dd.ObjetoDesenho(anotacao=DesenhoPlanta(
        tipo="Hachura", pontos=QUADRADO, padrao_hachura=n), id=n) for n in ("Concreto", "Madeira", "Terra")])
    dxf, _ = dx.exportar(doc, unidade="cm")
    hachuras = {h.dxf.pattern_name: h.dxf.pattern_scale for h in dxf.modelspace().query("HATCH")}
    k = 100.0                                            # cm por m
    assert hachuras["AR-CONC"] == pytest.approx(0.04 * doc.escala * k / 1000)
    assert hachuras["WOOD1"] == pytest.approx(0.25 * doc.escala * k / 1000)
    assert hachuras["EARTH"] == pytest.approx(0.0005 * doc.escala * k)   # a Terra de antes (Q.9g2)


def test_janela_lista_os_padroes_com_amostra(qtbot):
    from estructo_ui.janelas.hachura import JanelaHachura
    j = JanelaHachura("Concreto")
    qtbot.addWidget(j)
    assert j.padrao.currentText() == "Concreto (AR-CONC)" and j.valores()[0] == "Concreto"
    assert not j.padrao.itemIcon(j.padrao.findData("Madeira")).isNull()
    assert j.padrao.count() == len(PADROES_HACHURA)


def test_hachura_retangular_canto_no_cursor_sem_enter(qtbot, monkeypatch):
    janela, planta, ed, tipo = _janela(qtbot)
    monkeypatch.setattr(janela, "perguntar_hachura", lambda: ("Concreto", "", 1.0))
    assert not planta.modo_plotagem
    janela.registro.executar("desenho.hachura_retangulo")       # fora do modo fôrmas: entra nele e segue
    assert planta.modo_plotagem and planta.comando == "hachura_retangulo"
    n = len(tipo.desenhos)
    planta.ponto_escolhido((1.0, 1.0))
    planta.ponto_cursor = (3.0, 2.5)                             # o canto oposto acompanha o cursor
    planta._desenhar_previa()
    r = planta.previa.path().boundingRect()
    assert (r.left(), r.top(), r.right(), r.bottom()) == pytest.approx((1.0, 1.0, 3.0, 2.5))
    planta.ponto_escolhido((3.0, 2.5))                           # o segundo clique já cria
    assert len(tipo.desenhos) == n + 1
    h = tipo.desenhos[-1]
    assert h.pontos == [(1.0, 1.0), (3.0, 1.0), (3.0, 2.5), (1.0, 2.5)] and h.padrao_hachura == "Concreto"
    assert planta.comando != "hachura_retangulo"
    itens = planta.itens_desenho[h.id]
    assert any(f.data(1) == "padrao_hachura" for i in itens for f in i.childItems())   # linhas do AR-CONC na tela


def test_hachura_por_contorno_fecha_com_c_e_captura_a_face_do_pilar(qtbot, monkeypatch):
    janela, planta, ed, tipo = _janela(qtbot)
    monkeypatch.setattr(janela, "perguntar_hachura", lambda: ("Madeira", "", 1.0))
    janela.registro.executar("desenho.hachura")
    assert planta.comando == "hachura"
    pilar = next(f for f in planta.figuras if f.tipo == "Pilar" and f.camada == "ativo")
    canto = pilar.contornos[0][0]
    planta.restaurar_vista((400.0, canto))                       # zoom de perto (400 px por m) no canto do pilar
    planta.mover_cursor(QPointF(_pixel(planta, canto[0] + 0.01, canto[1] + 0.01)))   # perto do canto do pilar
    assert planta.ultimo_snap is not None
    assert planta.ponto_cursor == pytest.approx(canto, abs=1e-6)
    n = len(tipo.desenhos)
    for q in (canto, (canto[0] + 2.0, canto[1]), (canto[0] + 1.0, canto[1] + 1.5)):
        planta.ponto_escolhido(q)
    assert planta.fechar_poligonal()                             # C fecha
    assert len(tipo.desenhos) == n + 1 and tipo.desenhos[-1].pontos[0] == pytest.approx(canto)


def test_hachura_captura_qualquer_ponto_da_face_da_viga(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    janela.registro.executar("desenho.hachura_retangulo")
    viga = next(f for f in planta.figuras if f.tipo == "Viga" and f.camada == "ativo")
    (ax, ay), (bx, by) = viga.contornos[0][0], viga.contornos[0][1]
    m = (ax * 0.3 + bx * 0.7, ay * 0.3 + by * 0.7)               # um ponto qualquer da face, longe dos vértices
    planta.restaurar_vista((400.0, m))
    planta.mover_cursor(QPointF(_pixel(planta, m[0], m[1] + 0.012)))   # 5 px fora da face
    assert planta.ultimo_snap is not None
    x, y = planta.ponto_cursor                                   # caiu sobre a face (a reta de a a b)
    assert abs((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / math.dist((ax, ay), (bx, by)) < 1e-6
