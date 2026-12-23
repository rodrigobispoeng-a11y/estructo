"""P.12e1a: a janela da calculadora de consolo. Oráculos: as medidas digitadas (cotas do 3D), o caso C3 da referência
(`test_consolo_p12e1.py`) e os comprimentos das barras contados à mão."""
import math

import ezdxf
import pytest

from estructo import unidades as un
from estructo.aplicacoes import calculadoras_detalhe as cdet
from estructo.concreto import consolo as cs
from estructo.desenho import dxf_documento as dx
from estructo_ui.janelas.calculadora_consolo import CalculadoraConsolo
from estructo_ui.janelas.esquema_3d import Esquema3D, Linha3D


def _janela(qtbot) -> CalculadoraConsolo:
    j = CalculadoraConsolo()
    qtbot.addWidget(j)
    return j


def test_botao_abre_a_calculadora(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.ribbon import ETAPAS
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    itens = {it.id: it for e in ETAPAS for a in e.abas for g in a.grupos for it in g.itens}
    assert itens["calculadora.consolo"].icone == "consolo"
    assert j.registro.implementado("calculadora.consolo")
    j.registro.executar("calculadora.consolo")
    qtbot.waitUntil(lambda: j._calculadora_consolo.resultado is not None, timeout=60000)
    qtbot.addWidget(j._calculadora_consolo)
    assert j._calculadora_consolo.resultado.ok


def test_tela_converte_as_unidades_e_calcula_o_caso_c3(qtbot):
    j = _janela(qtbot)
    for campo, kn in ((j.fg, 200.0), (j.fq, 0.0), (j.hg, 0.0), (j.hq, 30.0)):
        campo.setValue(un.de_interna(kn, "forca", j.u_forca))
    assert j.estado.estado == "desatualizado" and j.croqui.resultado is None
    assert j.calcular()
    r = j.resultado
    assert (r.n, r.phi) == (2, 20.0) and r.as_tir == pytest.approx(6.34, abs=0.01)
    assert j.ind_tirante.valor.text() == "2 ø20"
    assert j.tabela.rowCount() == len(r.verificacoes) and j.tabela_almofada.rowCount() == 11
    j.usar_almofada.setChecked(False)
    assert not j.pa.isEnabled() and j.dados().almofada is None
    assert j.calcular() and j.tabela_almofada.rowCount() == 0 and not j.abas.isTabEnabled(1)


def test_balanco_e_recusado_com_o_motivo(qtbot):
    j = _janela(qtbot)
    j.comprimento.setValue(70)
    j.a.setValue(50)
    assert not j.calcular()
    assert "balanço" in j.erro.text() and j.tabela.rowCount() == 0 and j.documentos_do_detalhe() == []


def test_esquema_3d_cota_as_medidas_digitadas(qtbot):
    j = _janela(qtbot)
    for campo, valor in ((j.b, 45), (j.comprimento, 50), (j.h_ponta, 30), (j.h_misula, 25), (j.a, 22), (j.pilar, 60)):
        campo.setValue(valor)
    q = j.findChild(Esquema3D)
    q.resize(460, 330)
    assert not q.grab().isNull()
    cena = q.montar()
    medidas = {c.texto: math.dist(c.a, c.b) for c in cena.cotas}
    assert medidas == {"b 45": pytest.approx(45), "50": pytest.approx(50), "30": pytest.approx(30),
                       "h 55": pytest.approx(55), "a 22": pytest.approx(22), "pilar 60": pytest.approx(60)}
    assert not [p for p in cena.pecas if isinstance(p, Linha3D)]            # sem cálculo em dia, sem barras
    assert j.calcular()
    barras = [p for p in q.montar().pecas if isinstance(p, Linha3D)]
    assert len(barras) == j.resultado.n + 2 * j.resultado.camadas_cost
    j.h_misula.setValue(0)
    assert {c.texto for c in q.montar().cotas} == {"b 45", "50", "h 30", "a 22", "pilar 60"}


def test_costura_e_estribos_dentro_do_consolo():
    """Costura nos 2/3·d junto do tirante; nenhum laço ou estribo sai pela mísula."""
    r = cs.calcular(cs.DadosConsolo())
    d = r.dados
    assert all(r.d / 3 < y < r.d for y in r.y_costura)
    for y in r.y_costura:
        x = r.fim_costura(y)
        assert 0 < x <= d.comprimento - d.cobrimento + 1e-9
        assert y - d.h_misula * x / d.comprimento >= d.cobrimento - 1e-9
    assert all(0 < x < d.comprimento for x in r.x_estribos)


def test_detalhe_em_dxf(tmp_path):
    """Sem mísula: N1 = 37 no pilar + 37 no consolo + a dobra; N2 = 2 × 74 + 34 = 182; N3 = 2 × (34 + 34) + 10 = 146."""
    r = cs.calcular(cs.DadosConsolo(h_ponta=0.40, h_misula=0.0))
    doc = cdet.documento_consolo(r)
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto]
    dobra = math.ceil(100 * (r.lb_nec - 0.37))
    assert dobra > 24                                       # maior que a mínima de 12φ
    assert {"CS1", "40/40", "N1", "N2", "N3", f"C={74 + dobra}", "C=182", "C=146"} <= set(textos)
    dx.exportar(doc, str(tmp_path / "d.dxf"))
    assert len(ezdxf.readfile(tmp_path / "d.dxf").modelspace()) > 0
    var = cdet.documento_consolo(cs.calcular(cs.DadosConsolo()))
    assert sum(o.anotacao is not None and o.anotacao.texto == "C=VAR" for o in var.objetos) == 2
