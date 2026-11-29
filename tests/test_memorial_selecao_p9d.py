"""P.9d: memorial detalhado dos elementos escolhidos (árvore), fora da lista de emissão.

Regras: só os escolhidos entram, no nível Detalhado, sem revisão («Rev. --») e sem mudar o edifício; detalhe sem
memória (desenhado à mão) fica avisado; nenhum com memória → nada gravado.
"""
from __future__ import annotations

import copy

from estructo.desenho import emitir as emt
from tests.test_memorial_p9e_p9f import _com_elementos
from tests.test_verificar_p7j import _itens, janela  # noqa: F401 (fixture)


def test_memorial_dos_escolhidos(tmp_path):
    projeto, e, s, m = _com_elementos()
    antes = copy.deepcopy(e.folhas)
    mao = next(d for d in e.documentos if not d.aplicacao)
    avisos = emt.memorial_da_selecao(projeto, e, [s.id, mao.id], tmp_path / "x" / "memo.pdf", "14/11/2026")
    pdf = tmp_path / "x" / "memo.pdf"
    assert pdf.read_bytes().startswith(b"%PDF") and e.folhas == antes
    assert any("sem memória" in a for a in avisos)
    avisos = emt.memorial_da_selecao(projeto, e, [mao.id], tmp_path / "y.pdf")
    assert not (tmp_path / "y.pdf").exists() and avisos[-1].startswith("Nenhum elemento")


def test_menu_memorial_na_pasta(janela, tmp_path):  # noqa: F811
    projeto, e, s, m = _com_elementos()
    janela.definir_projeto(projeto)
    janela.selecionar_na_arvore(("pasta_edificio", e.id, "fundacoes"))
    itens = _itens(janela.itens.lista)
    alvo = next(i for i in itens if i.data(0, 0x0100).alvo.ref == s.id)
    acoes = dict(janela.itens.acoes_do_item(alvo))
    assert "Memorial intermediário…" in acoes and "Memorial completo…" in acoes      # níveis de 28/11/2026
    assert [a.ref for a in janela.itens.alvos_escolhidos(alvo)] == [s.id]
    avisos = janela.memorial_detalhado([s.id], str(tmp_path / "m.pdf"))
    assert avisos == [] and (tmp_path / "m.pdf").exists()
