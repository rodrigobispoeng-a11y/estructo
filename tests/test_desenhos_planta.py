"""J.3h: textos, símbolos de nível e de inclinação e caixas de nota gravados na planta (pedidos de 09/11/2026 22h39 a
22h52). Oráculos à mão: translação (x + dx, y + dy); giro de 90° em volta da origem (x, y) → (−y, x)."""
from __future__ import annotations

import math

import pytest

from estructo import processamento
from estructo.modelo import DesenhoPlanta, Obra, Projeto, validar
from estructo.modelo import arquivo
from estructo.modelo import comandos as cm
from tests.test_vista_planta import _pav
from tools.exemplo_3d import edificio_exemplo


def _modelo():
    ed = edificio_exemplo()
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[ed])
    return projeto, ed, _pav(ed, "Tipo"), cm.Historico(projeto)


def test_criar_mover_girar_e_desfazer_um_texto():
    projeto, ed, tipo, hist = _modelo()
    t = DesenhoPlanta("Texto", "T1", pontos=[(1.0, 2.0)], texto="Ver detalhe 3")
    assert hist.executar(cm.criar(ed, t, tipo.id))
    assert tipo.desenhos == [t]
    hist.executar(cm.mover(ed, [t.id], 0.5, -1.0))
    assert t.pontos == [(1.5, 1.0)]
    hist.executar(cm.girar(ed, [t.id], (0.0, 0.0), math.pi / 2))
    assert t.pontos[0] == pytest.approx((-1.0, 1.5)) and t.angulo == pytest.approx(math.pi / 2)
    hist.desfazer()
    hist.desfazer()
    assert t.pontos == [(1.0, 2.0)] and t.angulo == 0.0
    hist.desfazer()
    assert tipo.desenhos == []


def test_inclinacao_espelhada_e_copiada():
    projeto, ed, tipo, hist = _modelo()
    seta = DesenhoPlanta("Inclinação", "I1", pontos=[(1.0, 1.0), (3.0, 1.0)], texto="Rampa", inclinacao=8.33)
    hist.executar(cm.criar(ed, seta, tipo.id))
    hist.executar(cm.espelhar(ed, [seta.id], (5.0, 0.0), (5.0, 1.0)))          # por x = 5: (x, y) → (10 − x, y)
    copia = tipo.desenhos[-1]
    assert copia.id != seta.id and copia.pontos == [(9.0, 1.0), (7.0, 1.0)] and copia.inclinacao == 8.33
    assert seta.pontos == [(1.0, 1.0), (3.0, 1.0)]


def test_texto_espelhado_continua_legivel():
    """Revisor m2: por x = 5 (θ = 90°) o texto a 30° vira 2θ − α = 150°, de cabeça para baixo: fica −30° (330°); o
    texto a 0° fica a 0°, não a 180°."""
    projeto, ed, tipo, hist = _modelo()
    t = DesenhoPlanta("Texto", "T1", pontos=[(1.0, 1.0)], texto="A", angulo=math.radians(30.0))
    u = DesenhoPlanta("Nota", "NT1", pontos=[(2.0, 1.0)], texto="B")
    hist.executar(cm.criar(ed, t, tipo.id))
    hist.executar(cm.criar(ed, u, tipo.id))
    hist.executar(cm.espelhar(ed, [t.id, u.id], (5.0, 0.0), (5.0, 1.0), apagar_originais=True))
    assert t.pontos == [(9.0, 1.0)] and t.angulo == pytest.approx(math.radians(330.0))
    assert u.pontos == [(8.0, 1.0)] and u.angulo == 0.0


def test_editar_edificio_mantem_desenhos_e_cortes(qtbot):
    """Revisor M1: OK na janela Edifício e pavimentos não apaga os desenhos nem os cortes da planta."""
    from estructo.modelo import CortePlanta
    from estructo_ui.janelas.edificio import JanelaEdificio, SubstituirEdificio
    projeto, ed, tipo, hist = _modelo()
    tipo.desenhos.append(DesenhoPlanta("Texto", "T1", pontos=[(1.0, 1.0)], texto="A"))
    tipo.cortes.append(CortePlanta("A", (0.0, 0.0), (5.0, 0.0)))
    janela = JanelaEdificio(ed, None, projeto)
    qtbot.addWidget(janela)
    SubstituirEdificio(projeto, ed, janela.edificio()).redo()
    tipo = _pav(projeto.edificios[0], "Tipo")
    assert [d.nome for d in tipo.desenhos] == ["T1"] and len(tipo.cortes) == 1


def test_duplicar_edificio_renova_ids_dos_desenhos():
    from estructo.modelo import duplicar_edificio
    projeto, ed, tipo, hist = _modelo()
    tipo.desenhos.append(DesenhoPlanta("Texto", "T1", pontos=[(1.0, 1.0)], texto="A"))
    copia = duplicar_edificio(projeto, ed, "Cópia")
    assert _pav(copia, "Tipo").desenhos[0].id != tipo.desenhos[0].id


def test_validacao_dos_desenhos():
    projeto, ed, tipo, hist = _modelo()
    tipo.desenhos = [DesenhoPlanta("Nota", pontos=[(0.0, 0.0)], cor_fundo="amarelo", opacidade=1.5),
                     DesenhoPlanta("Inclinação", pontos=[(0.0, 0.0), (0.0, 0.0)]),
                     DesenhoPlanta("Círculo", pontos=[(0.0, 0.0)])]
    msgs = [p.mensagem for p in validar(projeto)]
    assert any("cor do fundo" in m for m in msgs) and any("opacidade" in m for m in msgs)
    assert any("dois pontos diferentes" in m for m in msgs) and any("tipo de desenho desconhecido" in m for m in msgs)
    tipo.desenhos = [DesenhoPlanta("Nível", pontos=[(0.0, 0.0)], estilo="vista")]
    assert not [m for m in (p.mensagem for p in validar(projeto)) if "Nível" in m]


def test_desenho_salvo_e_aberto_e_fora_da_assinatura(tmp_path):
    projeto, ed, tipo, hist = _modelo()
    antes = processamento.assinatura_formas(ed, tipo)
    tipo.desenhos.append(DesenhoPlanta("Nota", "N1", pontos=[(2.0, 3.0)], texto="Conferir\ncom arquitetura",
                                       cor_fundo="#80D8FF", opacidade=0.3, largura=60.0))
    assert processamento.assinatura_formas(ed, tipo) == antes      # desenho não muda o modelo (D-16)
    caminho = arquivo.salvar(projeto, tmp_path / "p.estr")
    lido = arquivo.abrir(caminho)
    nota = _pav(lido.edificios[0], "Tipo").desenhos[0]
    assert nota.pontos == [(2.0, 3.0)] and nota.texto == "Conferir\ncom arquitetura" and nota.cor_fundo == "#80D8FF"
    assert nota.opacidade == 0.3 and nota.largura == 60.0


def test_texto_simbolos_e_nota_na_planta(qtbot):
    from PySide6.QtWidgets import QGraphicsSimpleTextItem, QGraphicsTextItem

    from tests.test_cortes_edicao import _janela, _pixel
    janela, planta, ed, tipo = _janela(qtbot)
    # Texto: um clique e o texto perguntado; cancelar não cria
    janela.perguntar_texto = lambda titulo, atual="": None
    janela.registro.executar("desenho.texto")
    planta.ponto_escolhido((1.0, 1.0))
    assert tipo.desenhos == []
    janela.perguntar_texto = lambda titulo, atual="": "Shaft\nver detalhe"
    planta.ponto_escolhido((1.0, 1.0))
    texto = tipo.desenhos[-1]
    assert (texto.tipo, texto.nome, texto.pontos, texto.texto) == ("Texto", "T1", [(1.0, 1.0)], "Shaft\nver detalhe")
    itens = planta.itens_desenho[texto.id]
    assert any(isinstance(i, QGraphicsSimpleTextItem) and i.text() == "Shaft\nver detalhe" for i in itens)
    # Nível em planta e em vista: texto vazio = cota da planta (Tipo, 3,00 m)
    janela.registro.executar("desenho.nivel")
    planta.ponto_escolhido((3.0, 3.0))
    janela.registro.executar("desenho.nivel_vista")
    planta.ponto_escolhido((5.0, 3.0))
    nivel, nivel_vista = tipo.desenhos[-2:]
    assert (nivel.estilo, nivel_vista.estilo) == ("planta", "vista")
    textos = lambda d: [i.text() for i in planta.itens_desenho[d.id] if isinstance(i, QGraphicsSimpleTextItem)]  # noqa: E731
    assert textos(nivel) == ["+3,00"] and textos(nivel_vista) == ["N: +3,00m"]
    # Inclinação: dois pontos, texto em cima e "i = 8,33%" embaixo
    janela.perguntar_inclinacao = lambda: ("Rampa", 8.33)
    janela.registro.executar("desenho.inclinacao")
    planta.ponto_escolhido((6.0, 1.0))
    planta.ponto_escolhido((9.0, 1.0))
    seta = tipo.desenhos[-1]
    assert seta.pontos == [(6.0, 1.0), (9.0, 1.0)] and textos(seta) == ["Rampa", "i = 8,33%"]
    cima, baixo = [i for i in planta.itens_desenho[seta.id] if isinstance(i, QGraphicsSimpleTextItem)]
    assert cima.sceneBoundingRect().center().y() > 1.0 > baixo.sceneBoundingRect().center().y()
    # revisor m4: seta para a esquerda (9 → 6) e oblíqua a 120°: o texto digitado continua do lado de cima e legível
    janela.registro.executar("desenho.inclinacao")
    planta.ponto_escolhido((9.0, 4.0))
    planta.ponto_escolhido((6.0, 4.0))
    esquerda = tipo.desenhos[-1]
    cima, baixo = [i for i in planta.itens_desenho[esquerda.id] if isinstance(i, QGraphicsSimpleTextItem)]
    assert cima.sceneBoundingRect().center().y() > 4.0 > baixo.sceneBoundingRect().center().y()
    janela.registro.executar("desenho.inclinacao")
    planta.ponto_escolhido((12.0, 2.0))
    planta.ponto_escolhido((12.0 - 2 * math.cos(math.radians(60)), 2.0 + 2 * math.sin(math.radians(60))))
    obliqua = tipo.desenhos[-1]
    cima, baixo = [i for i in planta.itens_desenho[obliqua.id] if isinstance(i, QGraphicsSimpleTextItem)]
    # 120° vira −60° (legível); a normal para cima é +30°: o texto de cima fica à direita e acima do meio da seta
    meio = (12.0 - math.cos(math.radians(60)), 2.0 + math.sin(math.radians(60)))
    c = cima.sceneBoundingRect().center()
    assert (c.x() - meio[0]) * math.cos(math.radians(30)) + (c.y() - meio[1]) * math.sin(math.radians(30)) > 0
    b = baixo.sceneBoundingRect().center()
    assert (b.x() - meio[0]) * math.cos(math.radians(30)) + (b.y() - meio[1]) * math.sin(math.radians(30)) < 0
    # Nota: caixa com fundo translúcido na cor escolhida
    janela.perguntar_texto = lambda titulo, atual="": "Conferir com a arquitetura"
    janela.registro.executar("desenho.nota")
    planta.ponto_escolhido((2.0, 6.0))
    nota = tipo.desenhos[-1]
    fundo = next(i for i in planta.itens_desenho[nota.id] if i.data(1) == "fundo_nota")
    assert fundo.brush().color().name().upper() == nota.cor_fundo and 0.4 < fundo.brush().color().alphaF() < 0.5
    caixa = fundo.mapToScene(fundo.rect()).boundingRect()                # sem a caneta
    # canto de baixo à esquerda no ponto (no modelo y cresce para cima: o menor y do retângulo é o de baixo)
    assert (caixa.left(), caixa.top()) == pytest.approx((2.0, 6.0), abs=1e-6) and caixa.height() > 0
    assert any(isinstance(i, QGraphicsTextItem) for i in planta.itens_desenho[nota.id])
    # clique escolhe; Mover leva junto; Delete apaga; Ctrl+Z volta
    planta.ativar_selecionar()
    assert planta.elemento_em(_pixel(planta, 7.5, 1.0)) == seta.id
    janela._selecionar_do_3d(frozenset({seta.id}))
    assert janela.inspector.objetos and janela.inspector.objetos[0].desenho is seta
    janela._aplicar_propriedades({"texto": "Rampa | acesso"})             # o painel Propriedades
    assert seta.texto == "Rampa\nacesso" and textos(seta)[0] == "Rampa\nacesso"   # a planta redesenha
    janela._selecionar_do_3d(frozenset({seta.id}))     # aplicar no painel limpa a seleção (como na laje, hoje)
    janela._mover(planta, (0.0, 0.0), (0.0, 2.0))
    assert seta.pontos == [(6.0, 3.0), (9.0, 3.0)]
    janela._selecionar_do_3d(frozenset({seta.id}))
    janela.apagar_selecao()
    assert seta not in tipo.desenhos
    janela.pilha_desfazer.undo()
    assert seta in tipo.desenhos
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()
