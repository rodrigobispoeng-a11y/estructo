"""IU.F157 (20/12/2026, cortar os tempos do modelador): a lista de Ocorrências é trocada só onde mudou e o «!» da barra
de estado é refeito uma vez. Oráculo independente: a lista montada do zero, item a item, como antes do IU.F157 (texto,
dica, dado dos dois cliques), e a contagem de erros e avisos feita aqui pelas entradas."""
from __future__ import annotations

import random

from PySide6.QtCore import Qt

from estructo_ui.janelas.janela_consistencia import contagem, texto_do_indicador
from tests.test_cortes_edicao import _janela


def _lista(janela):
    lista = janela.lista_ocorrencias
    return [(lista.item(i).text(), lista.item(i).toolTip(), lista.item(i).data(Qt.ItemDataRole.UserRole))
            for i in range(lista.count())]


def _esperado(entradas):
    return [(texto, dica, dado) for _icone, texto, dica, dado in entradas]


def _entradas(n, semente):
    r = random.Random(semente)
    return [("erro" if r.random() < 0.3 else "aviso", f"mensagem {r.randrange(40)}",
             f"caminho {k % 7}" + ("\nImpede o processamento" if r.random() < 0.3 else ""),
             ("pav", (f"id{k}",)) if r.random() < 0.5 else None) for k in range(n)]


def test_troca_parcial_igual_a_lista_montada_do_zero(qtbot):
    janela, _planta, _ed, _tipo = _janela(qtbot)
    contagens = []
    original = janela._atualizar_botao_ocorrencias
    janela._atualizar_botao_ocorrencias = lambda: (contagens.append(1), original())
    anterior = _entradas(30, 0)
    janela._trocar_ocorrencias(anterior)
    assert _lista(janela) == _esperado(anterior)
    r = random.Random(7)
    for passo in range(60):
        nova = list(anterior)
        for _ in range(r.randrange(4)):                    # tira, põe e muda entradas em lugares sorteados
            acao = r.randrange(3)
            if acao == 0 and nova:
                del nova[r.randrange(len(nova))]
            elif acao == 1:
                nova.insert(r.randrange(len(nova) + 1), _entradas(1, 1000 + passo)[0])
            elif nova:
                k = r.randrange(len(nova))
                nova[k] = (nova[k][0], nova[k][1] + " (mudou)", nova[k][2], nova[k][3])
        contagens.clear()
        janela._trocar_ocorrencias(nova)
        assert _lista(janela) == _esperado(nova)
        assert len(contagens) == (0 if nova == anterior else 1)       # o «!» uma vez, não uma por item
        lista = janela.lista_ocorrencias              # o «!» com a contagem da lista que ficou
        assert janela.botao_ocorrencias.text() == texto_do_indicador(
            *contagem([lista.item(i) for i in range(lista.count())]))
        anterior = nova


def test_lista_mexida_por_fora_e_refeita_inteira(qtbot):
    janela, _planta, _ed, _tipo = _janela(qtbot)
    entradas = _entradas(10, 3)
    janela._trocar_ocorrencias(entradas)
    janela.lista_ocorrencias.addItem("Há 1 cópia(s) de recuperação")      # como o aviso de recuperação
    janela._trocar_ocorrencias(entradas)
    assert _lista(janela) == _esperado(entradas)
    janela.lista_ocorrencias.clear()
    janela._trocar_ocorrencias([])
    assert _lista(janela) == [] and janela._entradas_ocorrencias == []


def test_estado_do_projeto_igual_ao_de_antes(qtbot):
    """A lista do projeto aberto, depois de `atualizar_estado_do_projeto` duas vezes, é a das entradas da validação."""
    janela, _planta, _ed, _tipo = _janela(qtbot)
    janela.atualizar_estado_do_projeto()
    primeira = _lista(janela)
    janela.atualizar_estado_do_projeto()
    assert _lista(janela) == primeira == _esperado(janela._entradas_ocorrencias)
