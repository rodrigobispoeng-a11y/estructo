"""P.12f2 (pedido do Eng. Rodrigo, 23/12/2026): o esquema em 3D cotado na viga e na laje protendidas, na viga alavanca e
na seção oblíqua. Oráculo: as medidas digitadas; cada cota mede, em 3D, o que o texto dela diz."""
import dataclasses
import math

import pytest

from estructo_ui.janelas import cenas_calculadoras as cenas
from estructo_ui.janelas.esquema_3d import Esquema3D, Face, Linha3D, Ponto3D


def _conferir(cena) -> dict[str, float]:
    medidas = {}
    for c in cena.cotas:
        medidas[c.texto] = math.dist(c.a, c.b)
        assert medidas[c.texto] == pytest.approx(float(c.texto.split()[-1].replace(",", ".")), abs=0.051), c.texto
    return medidas


def _cena(j):
    q = j.findChild(Esquema3D)
    q.resize(460, 330)
    assert not q.grab().isNull()                         # pinta sem erro
    cena = q.montar()
    _conferir(cena)
    return cena


def _textos(cena) -> set[str]:
    return {c.texto for c in cena.cotas}


def test_viga_protendida_acompanha_os_campos(qtbot):
    from estructo_ui.janelas.calculadora_protendida import JanelaCalculadoraProtendida
    j = JanelaCalculadoraProtendida(perfil="TQS")
    qtbot.addWidget(j)
    assert _textos(_cena(j)) == {"bw 30", "h 70", "cabo 8"}
    j.secao_t.setChecked(True)
    j.y_cabo.editor.setText("11,5")
    j.y_cabo.editor.textEdited.emit("11,5")
    cena = _cena(j)
    assert _textos(cena) == {"bw 30", "h 70", "cabo 11,5", "bf 120", "hf 12"}
    assert [p.p[2] for p in cena.pecas if isinstance(p, Ponto3D)] == pytest.approx([11.5])


@pytest.mark.parametrize(("espacamento", "feixes"), ((0.80, 2), (0.30, 4), (0.20, 5), (1.50, 2)))
def test_laje_protendida_desenha_os_feixes_no_espacamento(espacamento, feixes):
    """Faixa de 100 cm com 5 cm livres em cada borda: cabem 90/s + 1 feixes; acima de 80 cm a figura alarga."""
    from estructo.protensao.calculadora import LAJE, DadosProtendida
    cena = cenas.laje_protendida(DadosProtendida(elemento=LAJE, h=0.2, y_cabo=0.04), espacamento)
    _conferir(cena)
    xs = [p.p[0] for p in cena.pecas if isinstance(p, Ponto3D)]
    assert len(xs) == feixes and sum(xs) == pytest.approx(0)
    assert [b - a for a, b in zip(xs, xs[1:])] == pytest.approx([espacamento * 100] * (feixes - 1))


def test_laje_protendida_na_janela(qtbot):
    from estructo.protensao.calculadora import LAJE
    from estructo_ui.janelas.calculadora_protendida import JanelaCalculadoraProtendida
    j = JanelaCalculadoraProtendida(elemento=LAJE, perfil="TQS")
    qtbot.addWidget(j)
    assert _textos(_cena(j)) == {"faixa 100", "h 20", "cabo 4", "feixes a cada 80"}


def test_viga_vpro_em_3d_no_botao_da_barra(qtbot):
    """Vão de 1000 cm entre eixos e pilares de 30: livre 970, total 1030; os cabos com as ordenadas do traçado."""
    from estructo.protensao import vpro
    from estructo_ui.janelas.calculadora_vpro import JanelaCalculadoraVPro
    v = vpro.viga_avulsa("V1", 1000, 30, 30, 25, 50, 25, 100, 40)
    j = JanelaCalculadoraVPro(v)
    qtbot.addWidget(j)
    assert j.pilha.currentWidget() is j.area
    j.a_3d.setChecked(True)
    assert j.pilha.currentWidget() is j.esquema
    cena = _cena(j)
    assert _textos(cena) == {"970", "30", "total 1030", "h 50", "bw 25"}
    zs = [p.a[2] for p in cena.pecas if isinstance(p, Linha3D)]
    assert min(zs) == pytest.approx(8, abs=0.05) and max(zs) == pytest.approx(25)
    j.a_3d.setChecked(False)
    assert j.pilha.currentWidget() is j.area


def test_alavanca_com_e_sem_a_sapata_do_p2(qtbot):
    from estructo_ui.janelas.alavanca import JanelaAlavanca
    j = JanelaAlavanca()
    qtbot.addWidget(j)
    cena = _cena(j)
    assert _textos(cena) == {"z 400", "B1 140", "A1 260", "h1 60", "h0 25", "B 120", "L 120", "h 50"}
    assert [t.texto for t in cena.textos] == ["P1 20 × 40, a 5 da divisa", "P2 30 × 30", "viga 30 × 80"]
    j.usar_s2.setChecked(False)
    j.geo["z"].setValue(350)
    assert _textos(_cena(j)) == {"z 350", "B1 140", "A1 260", "h1 60", "h0 25"}


def test_alavanca_a_viga_passa_do_topo_da_sapata_do_p2():
    """A viga (80) sai por cima da sapata do P2 (50) depois dela; sapata mais alta que a viga a cobre."""
    from estructo.aplicacoes import alavanca as av
    d = av.dados_iniciais()
    s2 = av.sapata2_inicial(d)
    acima = [p for p in cenas.alavanca(d, s2).pecas if isinstance(p, Face) and not p.borda]
    assert acima and {v[2] for p in acima for c in p.contornos for v in c} == {50, 80}
    alta = cenas.alavanca(d, dataclasses.replace(s2, h=0.9))
    assert all(p.borda for p in alta.pecas if isinstance(p, Face))
    assert cenas.alavanca(dataclasses.replace(d, hv=0.5), s2) is None        # hv < h1: dado recusado, sem figura


def test_secao_obliqua_com_as_barras(qtbot):
    from estructo_ui.janelas.secao_obliqua import JanelaSecaoObliqua
    j = JanelaSecaoObliqua(perfil="TQS")
    qtbot.addWidget(j)
    j._timer.stop()
    cena = _cena(j)
    assert _textos(cena) == {"b 20", "h 50"}
    assert sum(isinstance(p, Ponto3D) for p in cena.pecas) == len(j.secao.barras)
    assert cenas.secao_avulsa(None) is None
