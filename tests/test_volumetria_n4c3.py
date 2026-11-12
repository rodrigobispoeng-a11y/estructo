"""N.4c3: editor da definição dos objetos paramétricos e o grupo inserido junto (selecionar, desagrupar, copiar).

Oráculos à mão:
- Objeto novo do editor: parâmetro L = 2 (de 1 a 5) e uma caixa L × 0,5 × 0,1 replicada 3 vezes com passo z 0,2:
  3 × (2 × 0,5 × 0,1) = 0,3 m³; com L = 4 (valor padrão trocado), 0,6 m³.
- Texto das partes: "max(a; b); 0; 1" são três valores (o ; dentro dos parênteses é da função, N.4a).
- Mesa (5 sólidos) inserida, copiada com deslocamento (10; 0): as 5 cópias formam um grupo novo, diferente do original.
"""
from __future__ import annotations

import pytest

from estructo.geometria import volumetria as gv
from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo import biblioteca_parametrica as bp
from estructo.modelo import comandos as cmd
from estructo.modelo import parametricos as pm
from estructo.modelo import volumetria as vol
from estructo_ui import volumetria_editor as ve
from estructo_ui import volumetria_parametricos as vp
from tests.test_cortes_edicao import _janela
from tests.test_elementos_fisicos import _modelo, _pav


# --- texto ↔ parte -------------------------------------------------------------------------------------------------
def test_dividir_respeita_parenteses():
    assert ve.dividir("max(a; b); 0; 1", ";") == ["max(a; b)", "0", "1"]
    assert ve.dividir(" largura = L | altura = min(H; 2) |", "|") == ["largura = L", "altura = min(H; 2)"]


def test_parte_vai_e_volta_pelo_texto():
    for d in bp.exemplos().itens:
        for parte in d.definicao.partes:
            assert ve.parte_do_texto(ve.texto_da_parte(parte)) == parte


@pytest.mark.parametrize("coluna, texto, trecho", [
    (1, "Esfera", "forma"), (3, "largura L", "dimensões"), (6, "0; 0", "posição"), (8, "2; 1", "replicar"),
    (10, "Ouro", "material"), (5, "0; 0 | 1", "caminho"),
])
def test_texto_ruim_e_recusado(coluna, texto, trecho):
    celulas = ve.texto_da_parte(pm.ParteParametrica("P", "Caixa", dimensoes={"largura": "1", "profundidade": "1",
                                                                              "altura": "1"}))
    celulas[coluna] = texto
    with pytest.raises(ValueError, match=trecho):
        ve.parte_do_texto(celulas)


# --- editor ----------------------------------------------------------------------------------------------------------
def _editor_com_prateleira(qtbot):
    ed = ve.EditorDefinicao(None, "Gerais", bp.CATEGORIAS_PADRAO)
    qtbot.addWidget(ed)
    ed.nome.setText("Prateleira")
    ed.parametros.item(0, 1).setText("2")
    ed.parametros.item(0, 2).setText("1")
    ed.parametros.item(0, 3).setText("5")
    ed.partes.item(0, 3).setText("largura = L | profundidade = 0,5 | altura = 0,1")
    ed.partes.item(0, 8).setText("3; 0; 0; 0,2")
    return ed


def test_editor_monta_e_mostra_o_volume(qtbot):
    ed = _editor_com_prateleira(qtbot)
    assert ed.conferir() and "0,3000 m³" in ed.estado.text()
    d = ed.definicao()
    assert sum(gv.volume(o) for o in pm.instanciar(d, {"L": 4.0})) == pytest.approx(0.6)
    ed.partes.item(0, 3).setText("largura = X | profundidade = 0,5 | altura = 0,1")   # X não existe
    assert not ed.conferir() and not ed.botao_ok.isEnabled() and "Não monta" in ed.estado.text()
    ed.partes.item(0, 3).setText("largura = L | profundidade = 0,5 | altura = 0,1")
    assert ed.aceitar() and ed.resultado[0].nome == "Prateleira" and ed.resultado[1] == "Gerais"


def test_janela_novo_editar_e_apagar_gravam_no_escritorio(qtbot, tmp_path, monkeypatch):
    caminho = tmp_path / vp.NOME_ARQUIVO
    janela = vp.JanelaParametricos(caminho)
    qtbot.addWidget(janela)
    prateleira = _editor_com_prateleira(qtbot).definicao()
    monkeypatch.setattr(ve, "editar", lambda d, c, cs, p=None: (prateleira, "Mobiliário"))
    assert janela.novo()
    assert [i.definicao.nome for i in bp.abrir(caminho).itens] == ["Prateleira"]
    assert janela.definicao_atual().nome == "Prateleira"
    # editar um exemplo de fábrica: vira objeto do escritório, o exemplo não muda
    assert janela.selecionar("Mesa")
    mesa = janela.definicao_atual()
    mesa_editada = pm.de_json({**pm.para_json(mesa), "nome": "Mesa grande"})
    monkeypatch.setattr(ve, "editar", lambda d, c, cs, p=None: (mesa_editada, c))
    assert janela.editar()
    assert [i.definicao.nome for i in bp.abrir(caminho).itens] == ["Prateleira", "Mesa grande"]
    assert bp.procurar(janela.exemplos, "Mesa") is not None
    # editar no escritório troca no lugar; apagar tira
    assert janela.selecionar("Prateleira")
    monkeypatch.setattr(ve, "editar", lambda d, c, cs, p=None: (pm.de_json({**pm.para_json(d), "descricao": "x"}), c))
    assert janela.editar()
    assert bp.procurar(bp.abrir(caminho), "Prateleira").descricao == "x"
    assert janela.selecionar("Prateleira") and janela.apagar(confirmar=False)
    assert [i.definicao.nome for i in bp.abrir(caminho).itens] == ["Mesa grande"]
    assert janela.selecionar("Mesa") and not janela.apagar(confirmar=False)        # exemplo não se apaga


# --- grupo -----------------------------------------------------------------------------------------------------------
@pytest.fixture
def ctx():
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    h = cmd.Historico(proj)
    tipo = _pav(e, "Tipo")
    h.executar(pm.inserir_parametrico(e, tipo.id, pm.para_json(bp.procurar(bp.exemplos(), "Mesa")), (0.0, 0.0)))
    h.executar(vol.criar_volumetria(e, tipo.id, "Caixa"))
    return e, h, tipo


def test_ids_do_grupo_e_desagrupar(ctx):
    e, h, tipo = ctx
    mesa, avulsa = tipo.volumetria[:5], tipo.volumetria[5]
    assert vol.ids_do_grupo(e, [mesa[2].id]) == {o.id for o in mesa}
    assert vol.ids_do_grupo(e, [avulsa.id]) == {avulsa.id}
    h.executar(vol.desagrupar_volumetria(e, [mesa[0].id]))
    assert all(o.grupo == "" and o.objeto_parametrico == "Mesa" for o in mesa)
    with pytest.raises(cmd.ComandoRecusado):
        vol.desagrupar_volumetria(e, [avulsa.id])
    h.desfazer()
    assert len({o.grupo for o in mesa}) == 1 and mesa[0].grupo


def test_copia_do_grupo_e_grupo_novo(ctx):
    e, h, tipo = ctx
    mesa = tipo.volumetria[:5]
    h.executar(cmd.copiar(e, [o.id for o in mesa], 10.0, 0.0))
    copias = tipo.volumetria[6:]
    assert len(copias) == 5 and len({o.grupo for o in copias}) == 1
    assert copias[0].grupo and copias[0].grupo != mesa[0].grupo


def test_selecionar_grupo_e_desagrupar_pela_janela(qtbot):
    janela, planta, ed, tipo = _janela(qtbot)
    janela._executar_dominio(pm.inserir_parametrico(ed, tipo.id, pm.para_json(bp.procurar(bp.exemplos(), "Mesa")),
                                                    (30.0, 0.0)))
    mesa = list(tipo.volumetria)
    janela._selecionar_do_3d(frozenset({mesa[0].id}))
    janela.registro.executar("volumetria.selecionar_grupo")
    assert set(janela._selecao_3d) == {o.id for o in mesa}
    janela.registro.executar("volumetria.desagrupar")
    assert all(o.grupo == "" for o in mesa)
    janela.pilha_desfazer.undo()
    assert len({o.grupo for o in mesa}) == 1 and mesa[0].grupo


def test_editor_nao_perde_opacidade_nem_casas(qtbot):
    d = pm.DefinicaoParametrica("Vidro", [pm.Parametro("L", 1 / 3, 0.1234567, 10.0, "lado")], [
        pm.ParteParametrica("Placa", "Caixa", dimensoes={"largura": "L", "profundidade": "L", "altura": "0,01"},
                            material="Vidro", opacidade=0.4)])
    ed = ve.EditorDefinicao(d, "Gerais", bp.CATEGORIAS_PADRAO)
    qtbot.addWidget(ed)
    assert ed.definicao() == d                                         # abrir e gravar sem mexer não muda nada


def test_editor_recusa_parametro_repetido(qtbot):
    ed = _editor_com_prateleira(qtbot)
    ed._linha(ed.parametros, ["L", "3", "", "", ""])
    assert not ed.conferir() and "repetido" in ed.estado.text()
