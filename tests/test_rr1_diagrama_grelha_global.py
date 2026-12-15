"""RR.1 (15/12/2026, obra do Ronaldo): o Diagrama do detalhamento de lajes usa a grelha do último global (a da janela
principal, `_grelhas_do_global`, que confere as assinaturas do modelo) em vez de resolver a grelha de novo; sem ela,
resolve como antes.

Oráculo: a grelha devolvida é o próprio objeto do global (nada foi resolvido: `resolver_grelha` trocado por uma função
que falha) e as lajes saem iguais às montadas à mão com `processar_pavimento(proc=grelha)`."""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QWidget
from test_editor_laje_visualizar import caso  # noqa: F401  (fixture)

from estructo.desenho import documento as dc

pytestmark = pytest.mark.usefixtures("faixas_d444", "plastificado_antes_d2239")


class _Principal(QWidget):
    def __init__(self, projeto, grelhas):
        super().__init__()
        self.projeto, self._grelhas, self.pedidos = projeto, grelhas, []

    def _grelhas_do_global(self, edificio):
        self.pedidos.append(edificio.id)
        return self._grelhas


def _janela(qtbot, caso, grelhas, monkeypatch):  # noqa: F811
    proj, ed, ter, _g, _res = caso
    principal = _Principal(proj, grelhas)
    qtbot.addWidget(principal)
    from estructo.aplicacoes import laje_desenho as ld
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    doc = dc.DocumentoDesenho(tipo="armadura_laje", nome="Térreo - Armadura positiva", objetos=[],
                              niveis=[dc.NivelDesenho(n, t) for n, t in ld.NIVEIS])
    doc.aplicacao = {"tipo": "laje", "lajes": [la.id for la in ter.lajes], "face": "inferior"}
    j = JanelaDocumentoProjeto(doc, principal, projeto=proj, edificio=ed)      # como a tela_inicial abre
    monkeypatch.setattr(j, "_esperar", lambda _texto, funcao: funcao())
    return j, principal


def test_diagrama_usa_a_grelha_do_global(qtbot, caso, monkeypatch):  # noqa: F811
    from estructo.vigas import processamento as vp
    _proj, ed, ter, g, res = caso

    def nao_resolver(*_a, **_k):
        raise AssertionError("resolveu a grelha de novo")
    monkeypatch.setattr(vp, "resolver_grelha", nao_resolver)
    j, principal = _janela(qtbot, caso, {ter.id: g}, monkeypatch)
    grelha, lajes = j.processamento_lajes()
    assert grelha is g and principal.pedidos == [ed.id]
    assert sorted(lajes.lajes) == sorted(res.lajes)


def test_sem_global_resolve_como_antes(qtbot, caso, monkeypatch):  # noqa: F811
    from estructo.vigas import processamento as vp
    _proj, _ed, ter, g, _res = caso
    chamadas = []
    monkeypatch.setattr(vp, "resolver_grelha", lambda *a, **k: chamadas.append(a[2]) or g)
    j, _p = _janela(qtbot, caso, None, monkeypatch)
    grelha, _lajes = j.processamento_lajes()
    assert grelha is g and chamadas == [ter.id]
