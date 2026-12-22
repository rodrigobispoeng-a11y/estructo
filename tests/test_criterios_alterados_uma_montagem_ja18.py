"""JA.18 (20/12/2026): a Central aberta no filtro «Alterados do padrão» monta os cartões uma vez só (antes o
`_atualizar` do construtor já aplicava o filtro e o construtor aplicava de novo: 1,3 s no notebook)."""
from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto
from estructo_ui.janelas import criterios_cartoes
from estructo_ui.janelas.criterios import ALTERADOS, TODOS, JanelaCriterios


def _contar(monkeypatch):
    montagens = []
    original = criterios_cartoes.PainelCartoes.montar

    def montar(self, definicoes, *a, **k):
        montagens.append([d.chave for d in definicoes])
        return original(self, definicoes, *a, **k)
    monkeypatch.setattr(criterios_cartoes.PainelCartoes, "montar", montar)
    return montagens


def _projeto():
    e = Edificio("Torre A", pavimentos=[Pavimento("Tipo", 0.0, 3.0)])
    return Projeto(obra=Obra("X", autores=["Eng. Rodrigo"]), edificios=[e],
                   criterios=[Criterio("gama_c", 1.5, "escritório")])


def test_alterados_monta_uma_vez(qtbot, monkeypatch):
    montagens = _contar(monkeypatch)
    j = JanelaCriterios(_projeto(), so_alterados=True)
    qtbot.addWidget(j)
    assert j.filtro.currentData() == ALTERADOS
    assert montagens == [["gama_c"]]
    assert list(j.cartoes.linhas) == ["gama_c"]


def test_todos_monta_uma_vez(qtbot, monkeypatch):
    montagens = _contar(monkeypatch)
    j = JanelaCriterios(_projeto())
    qtbot.addWidget(j)
    assert j.filtro.currentData() == TODOS
    assert len(montagens) == 1
