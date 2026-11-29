"""PS.3b: lançar a parede na planta, criar a piscina com a seleção e editar no painel (comandos de domínio, Ctrl+Z)."""
import pytest

from estructo.modelo import comandos as cmd
from tests.test_lancamento import (
    janela_planta,  # noqa: F401  (fixture: Tipo do exemplo)
)


def _itens(modelo):
    pilha = [modelo.invisibleRootItem()]
    while pilha:
        it = pilha.pop()
        for i in range(it.rowCount()):
            pilha.append(it.child(i))
            yield it.child(i)


def test_parede_lancada_como_a_viga_e_piscina_da_selecao(janela_planta):  # noqa: F811
    janela, planta, _ed, tipo = janela_planta
    assert janela.iniciar_parede() and planta.comando == "parede"
    for p in ((30.0, 40.0), (34.0, 40.0), (34.0, 42.0), (30.0, 42.0), (30.0, 40.0)):
        planta.ponto_escolhido(p)
    assert planta.concluir_e_selecionar()
    (pa1,) = tipo.paredes
    assert pa1.nome == "PA1" and len(pa1.pontos) == 5
    assert any(f.tipo == "Parede" and f.furos for f in planta.figuras)
    laje = tipo.lajes[0]                          # a seleção só junta as referências (o cálculo confere a geometria)
    janela._selecionar_do_3d(frozenset({pa1.id, laje.id}))
    assert janela.criar_piscina()
    (pis,) = tipo.piscinas
    assert pis.nome == "PIS1" and pis.paredes == [pa1.id] and pis.lajes == [laje.id]
    pasta = next(it for it in _itens(janela.modelo_arvore) if it.data() and it.data()[0] == "pasta_edificio"
                 and it.data()[2] == "piscinas")
    assert [pasta.child(i).text() for i in range(pasta.rowCount())] == [f"PIS1 ({tipo.nome})"]
    janela.pilha_desfazer.undo()
    assert tipo.piscinas == []


def test_painel_da_parede_altera_pelo_dominio(janela_planta):  # noqa: F811
    from estructo.modelo.piscinas import Parede
    from estructo_ui.janelas import elementos as jel
    janela, _planta, ed, tipo = janela_planta
    pa = Parede(nome="PA1", pontos=[(30.0, 40.0), (34.0, 40.0)])
    assert janela._executar_dominio(cmd.criar(ed, pa, tipo.id))
    janela._ao_clicar_no_3d(pa.id, False)
    assert janela.inspector.descricao.tipo == jel.DESCRICAO_PAREDE.tipo
    o = janela.inspector.objetos[0]
    assert o.get("comprimento") == "4,00 m" and o.get("piscina").startswith("Nenhuma")
    janela._aplicar_propriedades({"espessura": 0.25, "dfs": 0.10})
    assert (tipo.paredes[0].espessura, tipo.paredes[0].dfs) == (pytest.approx(0.25), pytest.approx(0.10))
    janela.pilha_desfazer.undo()
    assert tipo.paredes[0].espessura == pytest.approx(0.20)
