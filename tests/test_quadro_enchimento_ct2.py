"""CT.2: quadro do bloco em 3D no catálogo de enchimentos. Medidas à mão, com itens sintéticos.

Cubeta: TM 45, EI 10, ES 20 na horizontal e TM 60, EI 8, ES 12 na vertical, altura 20 (cm). Horizontal: intereixo
45 + (10 + 20)/2 = 60, vazio em y embaixo 60 − 10 = 50 e em cima 60 − 20 = 40. Vertical: intereixo 60 + 10 = 70, vazio
em x embaixo 70 − 8 = 62 e em cima 70 − 12 = 58. Bloco: 36 embaixo, 40 em cima, 90 de comprimento, 8 de altura, base da
vigota 13: intereixo 36 + 13 = 49 e bl = 13 − (40 − 36) = 9."""
from dataclasses import replace

import pytest

from estructo.modelo import enchimentos as en
from estructo.tqs.catalogo_lajes import Enchimento


def _cubeta():
    # item_proprio(altura, x embaixo, x em cima, y embaixo, y em cima, passo em x, passo em y)
    return en.item_proprio("C", "Alfa", "Nervurada", 0.20, 0.62, 0.58, 0.50, 0.40, 0.70, 0.60)


def _bloco():
    return en.item_de_enchimento_tqs(Enchimento("EPS", "H08", 0.08, 0.36, 0.40, 0.90, 0.0, 0.18), 0.13)


def test_medidas_da_cubeta_nas_duas_direcoes():
    q = en.esquema_do_item(_cubeta(), 0.03)
    assert (q.x_inferior, q.x_superior, q.y_inferior, q.y_superior, q.altura, q.encaixe) == pytest.approx(
        (0.62, 0.58, 0.50, 0.40, 0.20, 0.0))
    h, v = q.horizontal, q.vertical
    assert (h.intereixo, h.medio, h.inferior, h.superior) == pytest.approx((0.60, 0.45, 0.10, 0.20))
    assert (v.intereixo, v.medio, v.inferior, v.superior) == pytest.approx((0.70, 0.60, 0.08, 0.12))


def test_medidas_do_bloco_da_trelicada_com_o_encaixe():
    q = en.esquema_do_item(_bloco(), 0.03)
    assert (q.x_inferior, q.x_superior, q.y_inferior, q.y_superior, q.altura, q.encaixe) == pytest.approx(
        (0.90, 0.90, 0.36, 0.40, 0.08, 0.03))
    assert (q.horizontal.intereixo, q.horizontal.inferior, q.horizontal.superior) == pytest.approx((0.49, 0.13, 0.09))
    assert q.vertical is None
    assert en.esquema_do_item(_bloco(), 0.10).encaixe == 0.0       # base mais alta que o bloco: sem encaixe


def test_medidas_incoerentes_ficam_sem_esquema():
    c = _cubeta()
    assert en.esquema_do_item(replace(c, forma=replace(c.forma, vazio_superior_y=0.90)), 0.03) is None


@pytest.mark.parametrize("item, medidas", [(_cubeta(), [0.62, 0.50, 0.20, 0.58, 0.40]),
                                           (_bloco(), [0.90, 0.36, 0.08, 0.40])])
def test_cada_cota_mede_o_comprimento_que_escreve(item, medidas):
    from estructo_ui.janelas.esquema_enchimento import cotas_do_bloco, faces_do_bloco
    q = en.esquema_do_item(item, 0.03)
    cotas = cotas_do_bloco(q)
    assert [c[0] for c in cotas] == pytest.approx(medidas)
    for valor, a, b, _s in cotas:
        assert sum((i - j) ** 2 for i, j in zip(a, b)) ** 0.5 == pytest.approx(valor)
    pontos = [v for _t, f in faces_do_bloco(q) for v in f]
    assert max(z for *_xy, z in pontos) == pytest.approx(q.altura) and min(z for *_xy, z in pontos) == 0


def test_quadro_acompanha_a_escolha_e_a_capa(qtbot):
    from estructo_ui.janelas.enchimentos import JanelaEnchimentos
    from estructo_ui.janelas.esquema_enchimento import SEM_ESQUEMA
    c = _cubeta()
    torta = replace(c, nome="torta", forma=replace(c.forma, vazio_superior_y=0.90))
    j = JanelaEnchimentos([c, torta, _bloco()], [], altura_vigota=0.03)
    qtbot.addWidget(j)
    j.show()
    d = j.quadro.desenho
    assert d.q.altura == pytest.approx(0.20) and not d.trelicada and "Alfa C" in j.quadro.titulo.text()
    assert "Vertical" in j.quadro.medidas.text()
    vazio = d.grab().toImage()
    j.capa.editor.setText("10")
    j.capa.editor.textEdited.emit("10")                            # como quem digita
    assert d.capa == pytest.approx(0.10) and d.grab().toImage() != vazio     # a seção redesenha com a capa
    outra = JanelaEnchimentos([c, _bloco()], [], atual=(_bloco(), 0.07, 0.0))
    qtbot.addWidget(outra)
    assert outra.quadro.desenho.capa == pytest.approx(0.07)        # reabre com a capa guardada
    assert j.escolher(torta.chave) and d.q is None and j.quadro.medidas.text() == SEM_ESQUEMA
    d.grab()
    j.tipo.setCurrentText("Treliçada")
    assert d.trelicada and d.q.encaixe == pytest.approx(0.03) and "49 cm" in j.quadro.medidas.text()
    d.grab()
