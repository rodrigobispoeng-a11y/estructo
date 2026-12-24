"""R.11: o resultado do elemento no alto do painel Propriedades. Oráculo: textos e razões escritos à mão sobre os números da
V1 da fatia (`test_fatia_viga_grelha`), os mesmos da página da viga, e valores montados à mão."""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from estructo import relatorios_resultados as rr
from estructo import resultado_do_elemento as rde
from estructo import resultados_grupos as rgp


def _ctx(*elementos, chave):
    c = rr.Contexto(NS(pavimentos=[], processamento=None), None)
    c.grupos = [rgp.GrupoConferido(chave, tuple(elementos), ())]
    return c


def _el(chave, valores=(), situacao=rgp.ATENDE, motivos=()):
    return rgp.ElementoConferido(chave, "e1", "X1", "Tipo", situacao, tuple(motivos), "", valores, ())


def test_viga_mostra_o_as_maximo_e_os_aproveitamentos():
    c = _ctx(_el(rgp.VIGAS), chave=rgp.VIGAS)
    secao = lambda rot, md, a: NS(rotulo=rot, md=md, as_adot=a)      # noqa: E731
    c._vigas["e1"] = NS(erro=None, secoes=[secao("Vão 1", 30.0, 1.72), secao("Vão 2", 40.0, 2.5),
                                           secao("Apoio P2", -50.0, 3.14)],
                        vsd_vrd2_max=0.25, torcao_max=None, flecha_rel_max=0.4)
    r = rde.do_elemento(c, "e1")
    assert [(x.rotulo, x.valor, x.fracao) for x in r.linhas] == [
        ("As positiva máx.", "2,50 cm², Vão 2", None), ("As negativa máx.", "3,14 cm², Apoio P2", None),
        ("Cortante, VSd/VRd2", "25 %", 0.25), ("Flecha / limite", "40 %", 0.4)]
    assert r.endereco == "viga/e1" and r.motivo == "" and r.outros_motivos == 0


def test_laje_sapata_e_motivo_na_unidade_da_tela():
    c = _ctx(_el(rgp.LAJES, ("maciça", 0.12, (("Negativo de borda y0 sobre V1", 5.0, 1.5, 2.0, "ø6,3 c/12"),))), chave=rgp.LAJES)
    assert [(x.rotulo, x.valor, x.fracao) for x in rde.do_elemento(c, "e1").linhas] == [("Negativo y0, V1", "ø6,3 c/12", 0.75)]
    v = ("S1", "P1", "120×150", 100.0, "150 / 300", "15 ø10", "—", "OK", "OK", "OK", "OK", "OK")
    c = _ctx(_el(rgp.SAPATAS, v, rgp.NAO_ATENDE, ("SAP-12: X1: Md = 98.0665 kN·m", "outro")), chave=rgp.SAPATAS)
    r = rde.do_elemento(c, "e1")
    assert [(x.rotulo, x.valor, x.fracao) for x in r.linhas] == [("σ solo / admissível", "50 %", 0.5), ("Inferior x", "15 ø10", None)]
    assert r.motivo.startswith("Md = 10,00") and r.outros_motivos == 1
    assert rde.do_elemento(c, "outro") is None


def test_cartao_mostra_avisa_e_abre_o_relatorio():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.inspector import Inspector
    painel = Inspector()
    cartao = painel.cartao
    assert cartao.isHidden()
    r = rde.ResultadoElemento("e1", rgp.COM_AVISOS, (rde.LinhaResultado("Flecha / limite", "40 %", 0.4),), "motivo", 2,
                              "viga/e1")
    cartao.mostrar(r)
    assert not cartao.isHidden() and "OK com avisos" in cartao.situacao.text() and cartao.motivo.text() == "motivo (+2)"
    assert cartao.mudou.isHidden()
    cartao.mostrar(r, modelo_mudou=True)
    assert not cartao.mudou.isHidden()
    abertos = []
    cartao.abrirRelatorio.connect(abertos.append)
    cartao.botao.click()
    assert abertos == ["viga/e1"]
    painel.limpar()                                 # sem seleção, o cartão sai
    assert cartao.isHidden()
    painel.deleteLater()
    app.processEvents()
