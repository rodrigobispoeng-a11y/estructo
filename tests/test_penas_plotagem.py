"""Tabela de penas da visualização de plotagem (pedido de 11/11/2026, Ctrl+P). Item de tela e de arquivo, sem
cálculo: o teste confere a leitura, a validação e a planta em modo plotagem."""
from __future__ import annotations

import json

import pytest
from PySide6.QtGui import QColor

from estructo.desenho import penas


def test_padrao_cobre_todos_os_elementos_em_preto_ou_cinza():
    tabela = penas.padrao()
    assert set(tabela) == set(penas.ELEMENTOS)
    assert tabela["Pilar"] == penas.Pena("#000000", 0.50)
    for p in tabela.values():
        r, g, b = (int(p.cor[i:i + 2], 16) for i in (1, 3, 5))
        assert r == g == b                                     # monocromática


def test_arquivo_do_usuario_por_cima_e_erros_juntos(tmp_path):
    arq = tmp_path / "penas.json"
    arq.write_text(json.dumps({"penas": {"Viga": {"cor": "#ff0000", "espessura_mm": 0.7}}}), encoding="utf-8")
    tabela = penas.abrir(arq)
    assert tabela["Viga"] == penas.Pena("#FF0000", 0.7) and tabela["Pilar"].cor == "#000000"
    with pytest.raises(penas.ArquivoPenasInvalido) as erro:
        penas.ler(json.dumps({"penas": {"Xyz": {}, "Laje": {"cor": "vermelho", "espessura_mm": 9}}}))
    texto = str(erro.value)
    assert "Xyz" in texto and "cor inválida" in texto and "espessura fora" in texto
    with pytest.raises(penas.ArquivoPenasInvalido):
        penas.ler("{")


def test_ctrl_p_liga_e_desliga_a_plotagem(qtbot):
    from PySide6.QtWidgets import QGraphicsSimpleTextItem

    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    planta.definir_fundo_escuro(True)
    assert not planta.modo_plotagem
    janela.registro.executar("ver.plotagem")
    assert planta.modo_plotagem and planta.fundo_pintado() == QColor("#FFFFFF") and not planta.grade_visivel()
    tabela = penas.padrao()
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    assert planta.itens[v1.id][0].pen().color() == QColor(tabela["Viga"].cor)
    textos = [i for i in planta.cena.items() if isinstance(i, QGraphicsSimpleTextItem) and i.isVisible()]
    assert textos and all(t.brush().color().saturation() == 0 for t in textos)    # nenhum texto colorido
    janela.registro.executar("ver.plotagem")
    assert not planta.modo_plotagem and planta.grade_visivel()
    assert planta.fundo_pintado() != QColor("#FFFFFF")
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()
