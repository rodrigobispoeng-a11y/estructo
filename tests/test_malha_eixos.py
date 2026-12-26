"""J.3i: malha de eixos (pedido de 09/11/2026 22h42). Oráculos à mão."""
import math

import pytest

from estructo.geometria import malha_eixos as me


def test_espacamentos_e_nomes():
    assert me.ler_espacamentos("3*5 4,5") == [5.0, 5.0, 5.0, 4.5]
    assert me.ler_espacamentos("4;3,5") == [4.0, 3.5]
    with pytest.raises(ValueError):
        me.ler_espacamentos("0")
    assert me.nomes("A", 4) == ["A", "B", "C", "D"] and me.nomes("8", 3) == ["8", "9", "10"]
    assert me.proximo_nome("Z") == "AA" and me.proximo_nome("AZ") == "BA" and me.proximo_nome("P1") == "P1'"


def test_malha_reta_2_por_1_vaos():
    # X: 4 e 5 → eixos 1, 2, 3 em x = 0, 4, 9; Y: 6 → A, B em y = 0, 6; extensão 1
    eixos = me.malha((0.0, 0.0), [4.0, 5.0], [6.0], 0.0, 1.0)
    assert eixos == [("1", (0.0, -1.0), (0.0, 7.0)), ("2", (4.0, -1.0), (4.0, 7.0)), ("3", (9.0, -1.0), (9.0, 7.0)),
                     ("A", (-1.0, 0.0), (10.0, 0.0)), ("B", (-1.0, 6.0), (10.0, 6.0))]


def test_malha_girada_90_graus_em_volta_da_origem():
    # giro de 90° em volta de (10; 0): (x, y) → (10 − (y − 0), 0 + (x − 10)) com x, y relativos: (u, v) → (10 − v, u)
    eixos = me.malha((10.0, 0.0), [4.0], [], math.pi / 2, 0.5)
    assert eixos[1] == ("2", (10.5, 4.0), (9.5, 4.0))       # u = 4, v de −0,5 a 0,5
    assert eixos[2] == ("A", (10.0, -0.5), (10.0, 4.5))     # v = 0, u de −0,5 a 4,5


def _modelo():
    from estructo.modelo import Obra, Projeto
    from estructo.modelo import comandos as cm
    from tools.exemplo_3d import edificio_exemplo
    ed = edificio_exemplo()
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[ed])
    return projeto, ed, cm.Historico(projeto)


def test_eixo_no_modelo_mover_validar_e_arquivo(tmp_path):
    from estructo import processamento
    from estructo.modelo import Eixo, arquivo, validar
    from estructo.modelo import comandos as cm
    projeto, ed, hist = _modelo()
    tipo = next(p for p in ed.pavimentos if p.nome == "Tipo")
    antes = processamento.assinatura_edificio(ed)
    e1 = Eixo("1", pontos=[(0.0, -1.0), (0.0, 11.0)])
    hist.executar(cm.criar(ed, e1, tipo.id))                 # do edifício: o pavimento é ignorado
    assert ed.eixos == [e1] and processamento.assinatura_edificio(ed) == antes
    hist.executar(cm.mover(ed, [e1.id], 2.0, 0.0))
    assert e1.pontos == [(2.0, -1.0), (2.0, 11.0)]
    hist.desfazer()
    assert e1.pontos == [(0.0, -1.0), (0.0, 11.0)]
    ed.eixos.append(Eixo("1", pontos=[(5.0, 0.0), (5.0, 0.0)]))
    msgs = [p.mensagem for p in validar(projeto)]
    assert any("nome de eixo repetido" in m for m in msgs) and any("dois pontos diferentes" in m for m in msgs)
    ed.eixos.pop()
    lido = arquivo.abrir(arquivo.salvar(projeto, tmp_path / "p.estr"))
    assert lido.edificios[0].eixos[0].pontos == [(0.0, -1.0), (0.0, 11.0)]


def test_malha_e_eixo_na_planta(qtbot):
    from tests.test_cortes_edicao import _janela, _pixel
    janela, planta, ed, tipo = _janela(qtbot)
    janela.abrir_malha_eixos = lambda origem: {"origem": (0.0, 0.0), "espacos_x": [4.5, 5.0], "espacos_y": [5.0],
                                               "angulo": 0.0, "extensao": 1.0, "primeiro_x": "1", "primeiro_y": "A"}
    assert janela.registro.executar("desenho.malha_eixos") is not False
    assert [x.nome for x in ed.eixos] == ["1", "2", "3", "A", "B"]
    assert all(x.id in planta.itens_desenho for x in ed.eixos)
    assert (4.5, 5.0) in planta.referencias.pontos or any(
        s == ((4.5, -1.0), (4.5, 6.0)) for s in planta.referencias.segmentos)      # os eixos dão snap
    # repetir a malha com os mesmos nomes recusa
    assert janela.malha_de_eixos() is False and len(ed.eixos) == 5
    # um Ctrl+Z desfaz a malha toda
    janela.pilha_desfazer.undo()
    assert ed.eixos == []
    janela.pilha_desfazer.redo()
    # Eixo por dois pontos: o nome segue o último (B → C)
    janela.registro.executar("desenho.eixo")
    planta.ponto_escolhido((0.0, 12.0))
    planta.ponto_escolhido((10.0, 12.0))
    assert ed.eixos[-1].nome == "C" and ed.eixos[-1].pontos == [(0.0, 12.0), (10.0, 12.0)]
    # revisor m2: a cópia do eixo recebe o próximo nome (C → D)
    janela._selecionar_do_3d(frozenset({ed.eixos[-1].id}))
    janela.perguntar_apagar_originais = lambda: False
    janela.espelhar_selecao()
    planta.ponto_escolhido((0.0, 20.0))
    planta.ponto_escolhido((10.0, 20.0))
    assert ed.eixos[-1].nome == "D" and ed.eixos[-1].pontos == [(0.0, 28.0), (10.0, 28.0)]
    janela.pilha_desfazer.undo()
    # clique escolhe o eixo, o painel mostra o nome; em outra planta o eixo continua
    planta.ativar_selecionar()
    # IU.F88 (14/12/2026, como o TQS): sobre a viga, a viga vence o eixo que passa por cima; o eixo se escolhe fora
    # dos elementos (na bolha)
    bolha = next(i for i in planta.itens_desenho[ed.eixos[-1].id] if i.data(1) == "bolha_eixo")
    c = bolha.sceneBoundingRect().center()
    assert planta.elemento_em(_pixel(planta, c.x(), c.y())) == ed.eixos[-1].id
    janela._selecionar_do_3d(frozenset({ed.eixos[-1].id}))
    assert janela.inspector.objetos[0].eixo is ed.eixos[-1]
    outro = next(p.id for p in ed.pavimentos if p.id != planta.pavimento_ativo)
    planta.definir_pavimento(outro)
    planta.redesenhar()
    assert ed.eixos[-1].id in planta.itens_desenho
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_janela_da_malha_le_os_espacamentos_em_cm(qtbot):
    """10/11/2026: espaçamentos digitados em cm; "3*500" = três vãos de 5 m; "2*450 500" = 4,5; 4,5; 5,0 m."""
    import pytest
    from estructo_ui.janelas.malha_eixos import JanelaMalhaEixos
    j = JanelaMalhaEixos()
    qtbot.addWidget(j)
    assert j.pedido()["espacos_x"] == pytest.approx([5.0, 5.0, 5.0])
    j.espacos_y.setText("2*450 500")
    assert j.pedido()["espacos_y"] == pytest.approx([4.5, 4.5, 5.0])
