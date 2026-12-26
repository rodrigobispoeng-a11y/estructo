"""P.17g (Eng. Rodrigo, 21/11/2026, D-392 item 10): a referência externa na tela. Pasta «Referências externas» de
cada pavimento na árvore, painel Propriedades com as configurações (visível, cores originais, bloquear seleção, escala)
e recarga quando o DXF muda. O DXF e os oráculos de cor e geometria são os de `test_referencia_externa_ligada`."""
from __future__ import annotations

from estructo.desenho import referencia_externa as rx
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)
from tests.test_referencia_externa_ligada import _dxf


def _no_da_arvore(janela, dado):
    pilha = [janela.nos["Edifícios"]]
    while pilha:
        item = pilha.pop()
        if item.data() == dado:
            return item
        pilha.extend(item.child(i) for i in range(item.rowCount()))
    return None


def _inserir(janela, tmp_path):
    arquivo = tmp_path / "arquitetura.dxf"
    _dxf(arquivo)
    janela.comandos_modelador.pedir_referencia = lambda: (str(arquivo), "m")
    assert janela.registro.executar("modelagem.referencia") is not False
    return arquivo


def test_pasta_do_pavimento_lista_a_referencia_e_o_painel_configura(janela_planta, tmp_path):  # noqa: F811
    janela, planta, ed, tipo = janela_planta
    _inserir(janela, tmp_path)
    ref = tipo.desenhos[-1]
    janela._atualizar_no_edificios()
    pasta = _no_da_arvore(janela, ("grupo", ed.id, tipo.id, "referencias"))
    assert pasta is not None and pasta.text() == "Referências externas"
    assert [pasta.child(i).text() for i in range(pasta.rowCount())] == ["REF arquitetura"]
    # escolher na árvore mostra o painel da referência
    janela.selecionar_na_arvore(("referencia_externa", ed.id, tipo.id, ref.id))
    assert janela.inspector.objetos and janela.inspector.objetos[0].obj is ref
    assert janela.inspector.objetos[0].get("estado") == "Em dia"
    # oculta: sai da planta e a árvore diz «(oculta)»; Ctrl+Z volta
    janela._aplicar_propriedades({"visivel": False})
    assert not planta.itens_desenho.get(ref.id)
    janela._atualizar_no_edificios()
    pasta = _no_da_arvore(janela, ("grupo", ed.id, tipo.id, "referencias"))
    assert pasta.child(0).text() == "REF arquitetura (oculta)"
    janela.pilha_desfazer.undo()
    assert planta.itens_desenho.get(ref.id)


def test_cores_originais_e_selecao_bloqueada_na_planta(janela_planta, tmp_path):  # noqa: F811
    """Cores do DXF: #FF0000 (linha da camada ARQ), #00FF00 (círculo) e #0000FF (porta): três caminhos, um por cor.
    Bloqueada: nenhum item com o ID da referência (o clique e a janela não a pegam)."""
    janela, planta, ed, tipo = janela_planta
    _inserir(janela, tmp_path)
    ref = tipo.desenhos[-1]
    assert [i.pen().color().name().upper() for i in planta.itens_desenho[ref.id]] == [rx.COR_REFERENCIA]
    janela._configurar_referencias([_atributos(janela, ed, tipo, ref)], {"cores_originais": True})
    cores = sorted(i.pen().color().name().upper() for i in planta.itens_desenho[ref.id])
    assert cores == ["#0000FF", "#00FF00", "#FF0000"]
    janela._configurar_referencias([_atributos(janela, ed, tipo, tipo.desenhos[-1])], {"bloqueada": True})
    assert not planta.itens_desenho.get(ref.id) and len(planta.itens_referencia_bloqueada[ref.id]) == 3
    assert all(i.data(4) is None for i in planta.itens_referencia_bloqueada[ref.id])


def test_dxf_alterado_recarrega_na_tela(janela_planta, tmp_path):  # noqa: F811
    """Parede nova no DXF: a tela recarrega (4 primitivas), um Ctrl+Z volta à cópia anterior; «Trocar arquivo…»
    liga outro DXF com o nome dele."""
    janela, planta, ed, tipo = janela_planta
    arquivo = _inserir(janela, tmp_path)
    janela._atualizar_no_edificios()
    assert str(arquivo.resolve()) in janela._vigia_referencias.files()
    _dxf(arquivo, linha_extra=True)
    assert janela.recarregar_referencias_alteradas() == 1
    assert len(tipo.desenhos[-1].conteudo["primitivas"]) == 4
    assert janela.recarregar_referencias_alteradas() == 0                     # já em dia
    outro = tmp_path / "estrutura.dxf"
    _dxf(outro)
    janela.pedir_arquivo_referencia = lambda: str(outro)
    assert janela.recarregar_referencia(_atributos(janela, ed, tipo, tipo.desenhos[-1]), trocar=True)
    ref = tipo.desenhos[-1]
    assert ref.nome == "REF estrutura" and rx.config(ref)["arquivo"] == str(outro.resolve())
    assert len(ref.conteudo["primitivas"]) == 3


def _atributos(janela, ed, tipo, ref):
    from estructo_ui.referencias_externas import AtributosReferencia
    return AtributosReferencia(ref, ed, None)
