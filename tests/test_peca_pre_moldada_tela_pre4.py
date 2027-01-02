"""PRE.4a na tela: a pasta «Pré-moldados», a marca «Moldada no local», a etapa do Gerar detalhamento e o relatório."""
import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QCheckBox, QDialog

from estructo.modelo import pre_moldado as pm
from estructo_ui.janelas import elementos as jel
from tests.test_peca_pre_moldada_pre4 import portico


def _janela_com(qtbot, projeto):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(projeto)
    return j


def _pastas(j, e):
    from PySide6.QtCore import Qt
    achados = j.modelo_arvore.findItems("*", Qt.MatchFlag.MatchWildcard | Qt.MatchFlag.MatchRecursive)
    return [i.text() for i in achados if isinstance(i.data(), tuple) and i.data()[:2] == ("pasta_edificio", e.id)]


def test_pasta_so_no_edificio_pre_moldado(qtbot):
    p, e = portico()
    j = _janela_com(qtbot, p)
    assert "Pré-moldados" in _pastas(j, e)
    e.tipo_estrutura = pm.MOLDADA_NO_LOCAL
    j._atualizar_no_edificios()
    assert "Pré-moldados" not in _pastas(j, e)


def test_propriedade_moldada_no_local_so_no_pre_moldado():
    _p, e = portico()
    for descricao in (jel.descricao_pilar, jel.descricao_viga):
        assert "moldada_no_local" in {x.chave for x in descricao(e).propriedades}
        assert "moldada_no_local" not in {x.chave for x in descricao(portico(pm.MOLDADA_NO_LOCAL)[1]).propriedades}


def test_gerar_detalhamento_monta_a_folha_das_pecas(qtbot, monkeypatch):
    from estructo_ui.janelas import gerar_detalhamento as gd
    p, e = portico()
    j = _janela_com(qtbot, p)

    def escolher(janela):
        janela.marcar({"pre_moldados"})
        return QDialog.DialogCode.Accepted
    monkeypatch.setattr(gd.JanelaGerarDetalhamento, "exec", escolher)
    r = j.gerar_detalhamento()
    assert [f.conteudo for f in r.novas] == ["Peças pré-moldadas"] and len(e.vistas_folha) == 4      # P1, V1-1 e as plantas de montagem (PRE.17)
    # a peça mudou: «Atualizar folhas» refaz o desenho dela
    for q in e.pilares:
        q.altura_fundacao = 0.80
    folha, = e.folhas
    folha.desatualizada = [["forma", "Pilar", "P1"]]
    j.atualizar_folhas(e, [folha.id])
    assert not folha.desatualizada
    assert next(d for d in e.documentos if d.nome == "P1").aplicacao["comprimento"] == pytest.approx(4.80)


def test_etapa_nao_aparece_no_edificio_comum(qtbot):
    from estructo_ui.janelas.gerar_detalhamento import JanelaGerarDetalhamento
    comum, pre = JanelaGerarDetalhamento(portico(pm.MOLDADA_NO_LOCAL)[1]), JanelaGerarDetalhamento(portico()[1])
    qtbot.addWidget(comum), qtbot.addWidget(pre)
    assert comum.findChild(QCheckBox, "gerar_pre_moldados") is None
    assert pre.findChild(QCheckBox, "gerar_pre_moldados") is not None
