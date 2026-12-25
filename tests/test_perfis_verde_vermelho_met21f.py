"""MET.21f: o perfil de aço só em verde (passa) ou vermelho (não passa). Oráculo: situações e cores escritas à mão."""
from __future__ import annotations

from types import SimpleNamespace as NS

import pytest

from estructo import mapa_aproveitamento as ma
from estructo import relatorios_resultados as rr
from estructo import resultados_grupos as rgp

VERDE, VERMELHO, ROXO, LARANJA = "#3E9F52", "#D32F2F", "#8E5CC9", "#EE8A1D"


def _perfil(ident, fracao, situacao=rgp.ATENDE, lances=(), banzos=()):
    return NS(elemento_id=ident, situacao=situacao, aproveitamento=fracao, lances=lances)


def _mapa(*perfis, grupos=()):
    return ma.montar(NS(grupos=list(grupos), resultado=NS(metalicas=NS(perfis=perfis))))


ACO = (_perfil("folgado", 0.10), _perfil("justo", 0.99), _perfil("cheio", 1.0), _perfil("passou", 1.01, rgp.NAO_ATENDE),
       _perfil("esbelto", 0.30, rgp.NAO_ATENDE), _perfil("nao_sei", None, rgp.SEM_DIMENSIONAMENTO))


def test_perfil_so_tem_verde_e_vermelho():
    m = _mapa(*ACO)
    assert ma.cores(m.elementos, ma.APROVEITAMENTO, ma.DESLIGADAS[ma.APROVEITAMENTO]) == {
        "folgado": VERDE, "justo": VERDE, "cheio": VERDE, "passou": VERMELHO, "esbelto": VERMELHO, "nao_sei": ROXO}
    assert [(c.rotulo, c.cor) for c in m.classes(ma.APROVEITAMENTO)] == [
        ("Passa", VERDE), ("Não passa", VERMELHO), (ma.SEM_DIMENSIONAMENTO.rotulo, ROXO)]
    contagem = ma.contar(m.elementos.values(), ma.APROVEITAMENTO)
    assert (contagem[ma.PASSA], contagem[ma.ACIMA], contagem[rgp.SEM_DIMENSIONAMENTO]) == (3, 2, 1)


def test_pilar_de_aco_com_um_trecho_que_nao_passa_fica_vermelho_no_lance():
    m = _mapa(_perfil("p", 0.95, lances=(("tipo", 1),)), _perfil("p", 1.2, rgp.NAO_ATENDE, (("tipo", 1),)), _perfil("p", 0.95, lances=(("cob", 1),)))
    assert ma.cores(m.da_planta("tipo"), ma.APROVEITAMENTO) == {"p": VERMELHO}
    assert ma.cores(m.da_planta("cob"), ma.APROVEITAMENTO) == {"p": VERDE}


def test_concreto_com_aco_guarda_as_faixas_do_concreto():
    m = _mapa(_perfil("aco", 0.95))
    m.elementos["concreto"] = ma.Nota(rgp.ATENDE, 0.95)
    assert ma.cores(m.elementos, ma.APROVEITAMENTO) == {"aco": VERDE, "concreto": LARANJA}
    assert m.classes(ma.APROVEITAMENTO) == (ma.ACO_PASSA, *ma.CLASSES[ma.APROVEITAMENTO])
    del m.elementos["aco"]
    assert m.classes(ma.APROVEITAMENTO) == ma.CLASSES[ma.APROVEITAMENTO]             # só concreto: a legenda de sempre
    assert ma.Mapa().classes(ma.APROVEITAMENTO) == ma.CLASSES[ma.APROVEITAMENTO]


@pytest.mark.parametrize("fracao, chave", [(0.2, "ok"), (0.85, "ok"), (1.0, "ok"), (1.01, "erro"), (float("inf"), "erro")])
def test_barra_dos_relatorios(fracao, chave):
    assert rr.cor_do_perfil(fracao) == rr.COR[chave]


def test_legenda_troca_as_linhas_e_desliga_a_classe(qtbot):
    from PySide6.QtWidgets import QWidget

    from estructo_ui.legenda_mapa import LegendaMapa
    vista = QWidget()
    qtbot.addWidget(vista)
    legenda = LegendaMapa(vista, vista)
    m = _mapa(*ACO)
    legenda.mostrar(ma.APROVEITAMENTO, m.classes(ma.APROVEITAMENTO), ma.contar(m.elementos.values(), ma.APROVEITAMENTO), frozenset(), False)
    assert [(k, x[2].text()) for k, x in legenda.linhas.items()] == [(ma.PASSA, "3"), (ma.ACIMA, "2"), (rgp.SEM_DIMENSIONAMENTO, "1")]
    with qtbot.waitSignal(legenda.classeLigada) as sinal:
        legenda.linhas[ma.PASSA][1].click()
    assert sinal.args == [ma.PASSA, False]
    legenda.mostrar(ma.SITUACAO, m.classes(ma.SITUACAO), {}, frozenset(), False)
    assert list(legenda.linhas) == [c.chave for c in ma.CLASSES[ma.SITUACAO]]
