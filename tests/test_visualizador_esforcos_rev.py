"""Revisão das telas (26/12/2026): o visualizador de esforços não deixa na tela cargas, retas, motivos nem tabelas de outra escolha.

Oráculo: o que uma janela aberta direto na escolha mostra, ou o conteúdo do próprio snapshot."""
from __future__ import annotations

import pytest

from estructo_ui.janelas import visualizador_esforcos as jv
from tests.test_visualizador_desatualizado_pre10e import _altear, _com_sapatas, _conferir, _grelha, nova  # noqa: F401


def _por_caso(j, caso):
    j.combinacao.setCurrentIndex(next(i for i in range(j.combinacao.count()) if tuple(j.combinacao.itemData(i)) == ("caso", caso)))


def _setas(j):
    return sorted((s.barra_id, s.q) for s in j.vista.cena_analitica.setas)


def _casos_com_carga(j):
    return list(dict.fromkeys(c.caso for c in j.dados[0].cargas))


def _exemplo(qtbot):
    """A grelha do pavimento-tipo do exemplo."""
    from estructo.analitico import vista as va
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Tipo")          # tem carga em mais de um caso
    chave = next(k for _r, k in va.modelos_do_edificio(ed) if k and va.chave_da_grelha(k)[0] == pav.id)
    j = jv.VisualizadorEsforcos(proj, ed, chave, "My", em_segundo_plano=False)
    qtbot.addWidget(j)
    return j


@pytest.mark.parametrize("ligar_antes", [True, False])
def test_cargas_do_caso_escolhido(qtbot, ligar_antes):
    j = _exemplo(qtbot)
    if ligar_antes:
        j.acoes_camadas["cargas"].setChecked(True)
    casos = _casos_com_carga(j)
    vistas = []
    for caso in casos[:2]:
        _por_caso(j, caso)
        j.acoes_camadas["cargas"].setChecked(True)
        com_carga = {c.barra_id for c in j.dados[0].cargas if c.caso == caso}
        assert {b for b, _v in _setas(j)} == com_carga
        vistas.append(_setas(j))
        if not ligar_antes:
            j.acoes_camadas["cargas"].setChecked(False)
    assert len(vistas) == 2 and vistas[0] != vistas[1]


def test_sem_a_camada_das_cargas_a_troca_de_caso_nao_remonta_o_modelo(qtbot):
    j = _exemplo(qtbot)
    cena = j.vista.cena_analitica
    for caso in _casos_com_carga(j)[:2]:
        _por_caso(j, caso)
    assert j.vista.cena_analitica is cena


def _com_reta(qtbot):
    j = _exemplo(qtbot)
    j.acao_flechas.setChecked(True)
    j.acao_reta.setChecked(True)
    xs = [p[:2] for p in j.flechas.nos.values()]
    j.definir_reta(min(xs), max(xs))
    return j


def test_reta_das_flechas_recalculada_com_o_modelo(qtbot):
    from estructo.analitico import flechas_grelha as fg
    j = _com_reta(qtbot)
    velha = j.linha_flechas
    _altear(j)
    _conferir(j)
    j.botao_recalcular.click()
    assert j.linha_flechas["w"] == fg.linha_entre_pontos(j.flechas, velha["a"], velha["b"])["w"] != velha["w"]


def test_reta_das_flechas_sai_com_o_pavimento(qtbot):
    j = _com_reta(qtbot)
    outra = next(i for i in range(j.modelo.count()) if i != j.modelo.currentIndex() and j.modelo.itemData(i)
                 and not str(j.modelo.itemData(i)).startswith("@"))
    j.modelo.setCurrentIndex(outra)
    assert j.acao_flechas.isChecked() and j.linha_flechas is None and "linha" not in j._atores


def test_motivo_das_flechas_nao_calculadas_fica_na_tela(nova, monkeypatch):  # noqa: F811
    j = nova()
    j.modelo.setCurrentIndex(_grelha(j))

    def falha(*_a):
        raise ValueError("laje sem armadura")
    monkeypatch.setattr(j, "_calcular_flechas", falha)
    monkeypatch.setattr("estructo.analitico.flechas_guardadas.guardadas", lambda *_a: None)
    j.acao_flechas.setChecked(True)
    assert not j.acao_flechas.isChecked() and j.titulo_dados.text() == "Flechas não calculadas: laje sem armadura"


def test_motivo_das_tensoes_nao_calculadas_fica_na_tela(nova, monkeypatch):  # noqa: F811
    from estructo.fundacoes.sapatas import tensoes_base as tb
    j = _com_sapatas(nova)
    j.escolher(j.edificio.pilares[0].id)

    def falha(*_a):
        raise ValueError("sapata sem solo")
    monkeypatch.setattr(tb, "tensoes_das_sapatas", falha)
    j.acao_tensoes_solo.setChecked(True)
    assert not j.acao_tensoes_solo.isChecked() and j.titulo_dados.text() == "Tensões no solo não calculadas: sapata sem solo"


@pytest.mark.parametrize("mapa", ["acao_tensoes_solo", "acao_recalques"])
def test_mapa_do_solo_desligado_leva_a_tabela(nova, mapa):  # noqa: F811
    from tests.test_portico_blocos_vizinhos_se3d import furo
    fund = nova().edificio.pavimentos[0]
    fund.sondagens.append(furo("SP-01", 0.0, 10, fund.cota))
    j = _com_sapatas(nova)
    acao = getattr(j, mapa)
    acao.setChecked(True)
    assert acao.isChecked() and j.tabela.rowCount() > 0, j.titulo_dados.text()
    acao.setChecked(False)
    assert j.titulo_dados.text() == jv.SEM_ELEMENTO and j.titulo_dados.toolTip() == "" and j.tabela.rowCount() == 0
    acao.setChecked(True)                                       # e volta inteira
    assert j.tabela.rowCount() > 0 and j.tabela.item(0, 0) is not None


def test_camada_ligada_com_as_flechas_nao_traz_as_barras_de_volta(qtbot):
    j = _com_reta(qtbot)
    j.acoes_camadas["cargas"].setChecked(True)
    barras = [a for k in ("laje", "viga", "pilar") for a in j.vista._atores_analiticos.get(k, [])]
    assert barras and not any(a.GetVisibility() for a in barras)
