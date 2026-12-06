"""AB.1 (06/12/2026, thread «APARÊNCIA E BOTÕES»): ícones em dois tons, tamanhos do ribbon pelos tokens e colunas de
botões pequenos equilibradas."""
from __future__ import annotations

from estructo_ui.ribbon import GRANDE, PEQUENO, _capacidades_pequenos
from estructo_ui.tema import ESPACOS, TEMAS
from estructo_ui.tema.qt import SEM_DOIS_TONS, dois_tons

SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#1E2633">'
       '<path d="M2 14l14-8 6 3-14 8z"/><path d="M2 14v3"/><rect x="1" y="1" width="3" height="3"/>'
       '<path d="M4 4h6v6z" stroke="#C0392B"/><circle cx="5" cy="5" r="2" fill="#FFFFFF"/></svg>')


def test_dois_tons_preenche_so_as_formas_fechadas_no_traco_padrao():
    novo = dois_tons(SVG, "#ABCDEF")
    assert '<path fill="#ABCDEF" d="M2 14l14-8 6 3-14 8z"/>' in novo        # fechada: ganha o preenchimento
    assert '<path d="M2 14v3"/>' in novo                                     # aberta: só traço
    assert '<rect fill="#ABCDEF"' in novo
    assert '<path d="M4 4h6v6z" stroke="#C0392B"/>' in novo                  # cor própria: fica
    assert '<circle cx="5" cy="5" r="2" fill="#FFFFFF"/>' in novo            # preenchimento próprio: fica


def test_dois_tons_nao_mexe_em_icone_de_outra_cor_e_nos_de_estado():
    vermelho = SVG.replace('stroke="#1E2633">', 'stroke="#C62828">', 1)
    assert dois_tons(vermelho, "#ABCDEF") == vermelho
    assert {"aviso", "erro", "ok", "info"} <= SEM_DOIS_TONS
    assert TEMAS["claro"].icone_preenchimento != TEMAS["escuro"].icone_preenchimento


def test_tamanhos_do_ribbon_maiores():
    assert (ESPACOS.icone_pequeno_px, ESPACOS.icone_grande_px) == (20, 32)


def test_colunas_de_pequenos_equilibradas():
    P, G = PEQUENO, GRANDE
    assert _capacidades_pequenos([P] * 4) == [2, 2, 2, 2]                  # antes 3 + 1
    assert _capacidades_pequenos([P] * 3) == [3, 3, 3]
    assert _capacidades_pequenos([G, P, P, P, P, P]) == [0, 3, 3, 3, 2, 2]
    assert _capacidades_pequenos([P] * 7) == [3, 3, 3, 2, 2, 2, 2]
    assert _capacidades_pequenos([P, G, P]) == [1, 0, 1]


def test_ribbon_monta_colunas_equilibradas(qtbot):
    from PySide6.QtWidgets import QToolButton

    from estructo_ui.ribbon import GrupoRibbon, ItemRibbon, _Grupo
    itens = tuple(ItemRibbon(f"t.{k}", f"Botão {k}", "linha", PEQUENO, (), "", "") for k in range(4))
    g = _Grupo(GrupoRibbon("Teste", itens), lambda _i: None)
    qtbot.addWidget(g)
    g.show()
    xs = sorted({b.mapTo(g, b.rect().topLeft()).x() for b in g.findChildren(QToolButton) if b.isVisible()
                 and b.objectName().startswith("t.")})
    assert len(xs) == 2                                                    # duas colunas de dois
