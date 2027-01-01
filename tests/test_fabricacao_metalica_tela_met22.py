"""MET.22 na tela: a pasta «Estrutura metálica» e a etapa do Gerar detalhamento, só no edifício metálico."""
import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QCheckBox, QDialog

from estructo.modelo import pre_moldado as pm
from tests.test_peca_pre_moldada_tela_pre4 import _janela_com, _pastas
from tests.test_fabricacao_metalica_met22 import galpao


def test_pasta_so_no_edificio_metalico(qtbot):
    p, e = galpao()
    j = _janela_com(qtbot, p)
    assert "Estrutura metálica" in _pastas(j, e)
    e.tipo_estrutura = pm.MOLDADA_NO_LOCAL
    j._atualizar_no_edificios()
    assert "Estrutura metálica" not in _pastas(j, e)


def test_gerar_detalhamento_monta_as_folhas(qtbot, monkeypatch):
    from estructo_ui.janelas import gerar_detalhamento as gd
    p, e = galpao()
    j = _janela_com(qtbot, p)

    def escolher(janela):
        janela.marcar({"metalicas"})
        return QDialog.DialogCode.Accepted
    monkeypatch.setattr(gd.JanelaGerarDetalhamento, "exec", escolher)
    r = j.gerar_detalhamento()
    assert {f.conteudo for f in r.novas} == {"Estrutura metálica"} and len(e.folhas) == len(r.novas) == 9     # AS.2z3: um assunto por folha
    # o pilar mudou: «Atualizar folhas» refaz o desenho dele
    for q in e.pilares:
        q.altura_fundacao = 0.80
    folha = e.folhas[0]
    folha.desatualizada = [["forma", "Pilar", "P1"]]
    j.atualizar_folhas(e, [folha.id])
    assert not folha.desatualizada


def test_etapa_nao_aparece_no_edificio_de_concreto(qtbot):
    from estructo_ui.janelas.gerar_detalhamento import JanelaGerarDetalhamento
    p, e = galpao()
    metalico = JanelaGerarDetalhamento(e)
    qtbot.addWidget(metalico)
    assert metalico.findChild(QCheckBox, "gerar_metalicas") is not None
    e.tipo_estrutura = pm.MOLDADA_NO_LOCAL
    comum = JanelaGerarDetalhamento(e)
    qtbot.addWidget(comum)
    assert comum.findChild(QCheckBox, "gerar_metalicas") is None
