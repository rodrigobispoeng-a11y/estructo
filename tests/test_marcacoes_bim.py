"""Marcações da vista 3D (nuvem, seta, linha, texto com chamada, desenho), pedido do Eng. Rodrigo de 27/11/2026.
Oráculos: geometria feita à mão em cada teste."""
import json
import math

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QToolButton

from estructo.desenho.marcacao_tela import chamada_texto, nuvem, ponta_seta
from estructo.modelo.anotacoes import Anotacao, Marcacao, validar_anotacao, validar_marcacao


def test_nuvem_em_volta_do_retangulo_com_arcos_para_fora():
    # retângulo 40 × 20 px, corda 10: 4 + 2 + 4 + 2 = 12 arcos de raio 5; cada arco é meio círculo sobre o lado
    pts = nuvem((0, 0), (40, 20), corda=10)
    assert pts[0] == pytest.approx((0.0, 0.0)) and pts[-1] == pytest.approx((0.0, 0.0), abs=1e-9)   # fechada
    # nada entra no retângulo: todo ponto está fora ou sobre a borda
    dentro = [p for p in pts if 1e-9 < p[0] < 40 - 1e-9 and 1e-9 < p[1] < 20 - 1e-9]
    assert dentro == []
    # o ponto mais afastado de cada arco do lado de baixo fica a um raio (5 px) abaixo do lado, no meio do trecho
    assert min(p[1] for p in pts) == pytest.approx(-5.0)
    assert max(p[1] for p in pts) == pytest.approx(25.0)
    assert min(p[0] for p in pts) == pytest.approx(-5.0) and max(p[0] for p in pts) == pytest.approx(45.0)
    assert (5.0, -5.0) in [pytest.approx(p) for p in pts]
    # cantos invertidos dão a mesma nuvem; retângulo sem altura não tem nuvem
    invertida = nuvem((40, 20), (0, 0), corda=10)            # pytest 9.2 não aceita approx de pares: achatado
    assert [c for p in invertida for c in p] == pytest.approx([c for p in pts for c in p])
    assert nuvem((0, 0), (40, 0)) == []


def test_ponta_da_seta_em_v_voltada_para_o_fim():
    # seta horizontal para +x terminando em (100, 0); abas de 10 px a 30°: (100 − 10 cos 30°, ± 10 sen 30°)
    a, b = ponta_seta((0, 0), (100, 0), tamanho=10, angulo=math.radians(30))
    esperado = {(round(100 - 10 * math.cos(math.radians(30)), 9), 5.0), (round(100 - 10 * math.cos(math.radians(30)), 9), -5.0)}
    assert {(round(a[0], 9), round(a[1], 9)), (round(b[0], 9), round(b[1], 9))} == esperado


def test_chamada_do_texto_chega_na_ponta_mais_perto_do_sublinhado():
    linha, canto, _ = chamada_texto((0, 0), (50, 30), 80)
    assert linha == [(0, 0), (50.0, 30.0), (130.0, 30.0)] and canto == (50.0, 30.0)
    linha, canto, _ = chamada_texto((0, 0), (-50, 30), 80)      # texto à esquerda: termina no ponto da chamada
    assert linha == [(0, 0), (-50.0, 30.0), (-130.0, 30.0)] and canto == (-130.0, 30.0)


def test_validacao_das_marcacoes():
    assert validar_marcacao(Marcacao("Nuvem", [(0, 0, 0), (1, 1, 1)])) == []
    assert validar_marcacao(Marcacao("Desenho", [(0, 0, 0), (1, 0, 0), (1, 1, 0)])) == []
    assert validar_marcacao(Marcacao("Seta", [(0, 0, 0)]))                       # faltou o fim
    assert validar_marcacao(Marcacao("Texto", [(0, 0, 0), (1, 1, 1)], ""))      # texto vazio
    assert validar_marcacao(Marcacao("Linha", [(0, 0, 0), (1, 1, 1)], cor="magenta"))
    assert validar_marcacao(Marcacao("Círculo", [(0, 0, 0), (1, 1, 1)]))
    a = Anotacao("Conferir viga", marcacoes=[Marcacao("Seta", [(0, 0, 0)])], camera={"foco": (0, 0, 0)})
    erros = validar_anotacao(a)
    assert any("seta" in e for e in erros) and any("Câmera" in e for e in erros)


def test_anotacao_com_marcacoes_vai_e_volta_do_arquivo():
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
    cam = {"foco": (1.0, 2.0, 3.0), "posicao": (10.0, -5.0, 8.0), "cima": (0.0, 0.0, 1.0), "campo": 49.0,
           "ortogonal": False}
    e = Edificio("Torre", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")])
    e.anotacoes.append(Anotacao("Verificar escada", origem="Vista 3D", disciplina="EST × ARQ", camera=cam,
                                marcacoes=[Marcacao("Nuvem", [(0.0, 0.0, 0.0), (2.0, 0.0, 3.0)]),
                                           Marcacao("Texto", [(1.0, 1.0, 1.0), (2.0, 2.0, 2.0)], "Conferir viga")]))
    p = Projeto(obra=Obra("X", autores=["Rodrigo"]), edificios=[e])
    texto = json.dumps(para_dicionario(p))
    lido = de_dicionario(json.loads(texto)).edificios[0].anotacoes[0]
    assert lido.camera == cam
    assert [m.tipo for m in lido.marcacoes] == ["Nuvem", "Texto"]
    assert lido.marcacoes[1].texto == "Conferir viga" and lido.marcacoes[0].pontos[1] == (2.0, 0.0, 3.0)
    assert validar_anotacao(lido) == []


# --- tela (janela 3D no estilo do Trimble) ---------------------------------------------------------------------------
@pytest.fixture
def janela(qtbot):
    from estructo.modelo import arquivo
    from estructo_ui.vista3d.janela import JanelaVista3D
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    j = JanelaVista3D(projeto.edificios[0])
    qtbot.addWidget(j)
    j.resize(1200, 800)
    j.show()
    qtbot.waitExposed(j)
    j.vista.desenhar_agora()
    return j


def _meio(vista):
    largura, altura = vista.renderer.ren.GetSize()
    return largura / 2, altura / 2


def test_janela_abre_na_selecao_sem_marcacao_ligada(janela):
    """Eng. Rodrigo, 01/12/2026: «ao clicar na tela automaticamente é inserida a nuvem de revisão ... clicar na tela
    ativa o botão de seleção (função padrão)». A janela nasce na seleção, com a marcação desligada."""
    assert janela.vista.modo_marcacao is None and janela.barra_marcacao.isHidden()
    assert janela.botoes["selecao"].isChecked()
    assert janela.barra_marcacao.acoes["Nuvem"].isChecked()      # a Nuvem fica escolhida para quando entrar


def test_barra_de_marcacao_toma_o_lugar_da_barra_do_alto(janela):
    janela.botoes["marcacao"].click()
    assert janela.barra_marcacao.isVisible() and not janela.barra.isVisible()
    assert janela.vista.modo_marcacao == "Nuvem"
    janela.barra_marcacao.acoes["Seta"].trigger()
    assert janela.vista.modo_marcacao == "Seta"
    janela.barra_marcacao.findChild(type(janela.botoes["marcacao"]), "tc_marcacao_concluida").click()
    assert janela.barra.isVisible() and not janela.barra_marcacao.isVisible()
    assert janela.vista.modo_marcacao is None


def test_arrasto_desenha_nuvem_presa_ao_modelo(janela):
    v = janela.vista
    janela.marcar(True)
    cx, cy = _meio(v)
    v.comecar_marcacao(cx - 60, cy - 40)
    v.continuar_marcacao(cx, cy)
    assert v.marcacoes().previa is not None                      # prévia enquanto arrasta
    m = v.terminar_marcacao(cx + 60, cy + 40)
    assert m is not None and m.tipo == "Nuvem" and len(m.pontos) == 2
    assert v.marcacoes().previa is None and v.marcacoes().marcacoes == [m]
    # os pontos 3D voltam à tela onde foram marcados (presos ao modelo: acompanham a câmera)
    for p, (x, y) in zip(m.pontos, ((cx - 60, cy - 40), (cx + 60, cy + 40))):
        assert v.marcacoes().na_tela(p) == pytest.approx((x, y), abs=1.0)
    v.desenhar_agora()
    assert len(v.marcacoes()._atores) == 1                       # uma polilinha magenta
    # clique sem arrasto não marca
    v.comecar_marcacao(cx, cy)
    assert v.terminar_marcacao(cx + 1, cy) is None


def test_texto_com_chamada_pede_o_texto(janela):
    v = janela.vista
    janela.marcar(True)
    janela.barra_marcacao.escolher("Texto")
    v.pedir_texto = lambda: "Verificar escada"
    cx, cy = _meio(v)
    v.comecar_marcacao(cx, cy)
    m = v.terminar_marcacao(cx + 80, cy + 60)
    assert m.texto == "Verificar escada"
    v.desenhar_agora()
    from vtkmodules.vtkRenderingCore import vtkTextActor
    assert any(isinstance(a, vtkTextActor) and a.GetInput() == "Verificar escada" for a in v.marcacoes()._atores)
    v.pedir_texto = lambda: ""                                   # sem texto: não marca
    v.comecar_marcacao(cx, cy)
    assert v.terminar_marcacao(cx + 80, cy - 60) is None


def test_captura_vira_anotacao_com_marcacoes_camera_e_imagem(janela):
    v = janela.vista
    janela.marcar(True)
    janela.barra_marcacao.definir_cor("#1E88E5")
    cx, cy = _meio(v)
    v.comecar_marcacao(cx - 50, cy - 50)
    v.terminar_marcacao(cx + 50, cy + 50)
    recebidas = []
    janela.anotacaoCriada.connect(lambda a, img: recebidas.append((a, img)))

    def pedir(marcacoes, camera):
        return Anotacao("Conferir viga", disciplina="EST × ARQ", origem="Vista 3D", marcacoes=list(marcacoes),
                        camera=camera)
    janela.pedir_anotacao = pedir
    a = janela.capturar_anotacao()
    assert recebidas and recebidas[0][0] is a
    assert [m.cor for m in a.marcacoes] == ["#1E88E5"] and validar_anotacao(a) == []
    assert a.camera["posicao"] == pytest.approx(v.renderer.ren.GetActiveCamera().GetPosition())
    img = recebidas[0][1]
    largura, altura = v.renderer.ren.GetSize()
    assert (img.width(), img.height()) == (largura, altura)
    # a marcação azul está na imagem: algum pixel azul sobre a borda de baixo da nuvem
    from PySide6.QtGui import QColor
    azuis = [x for x in range(int(cx - 50), int(cx + 50))
             if QColor(img.pixel(x, int(altura - (cy - 50)))).blue() > 180
             and QColor(img.pixel(x, int(altura - (cy - 50)))).red() < 120]
    assert azuis
    assert v.marcacoes().marcacoes == []                         # saem da vista e ficam na anotação


def test_janela_principal_grava_a_captura_e_a_anotacao(qtbot, tmp_path):
    from PySide6.QtGui import QImage

    from estructo_ui.janela_principal import JanelaPrincipal
    from tests.test_anotacoes import _projeto
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.projeto = _projeto()
    jp.caminho_projeto = str(tmp_path / "obra.estr")
    e = jp.projeto.edificios[0]
    img = QImage(40, 30, QImage.Format.Format_RGB888)
    img.fill(0xFF00FF)
    a = Anotacao("Conferir viga", disciplina="EST × HID", origem="Vista 3D")
    jp.anotacao_da_vista_3d(e, a, img)
    assert e.anotacoes[-1].titulo == "Conferir viga"
    assert (tmp_path / "obra-capturas" / f"anotacao-{a.id}.png").exists()
    assert e.anotacoes[-1].captura.endswith(f"anotacao-{a.id}.png")
    # a anotação de compatibilização refaz sozinha o relatório ao lado do projeto, com a captura
    relatorio = jp.caminho_relatorio_compatibilizacao(e)
    assert relatorio.parent == tmp_path and relatorio.exists()
    assert b"/Subtype /Image" in relatorio.read_bytes()
    assert jp.registro.implementado("bim.relatorio_compatibilizacao")


# --- relatório de compatibilização (G.11, automático) ------------------------------------------------------------------
def _edificio_com_anotacoes(captura=""):
    from estructo.modelo import Edificio, Pavimento
    e = Edificio("Torre", "Residencial", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")])
    e.anotacoes = [
        Anotacao("Furo na viga V12", disciplina="EST × HID", status="Resolvida"),
        Anotacao("Conferir viga sobre a escada", disciplina="EST × ARQ", captura=captura,
                 marcacoes=[Marcacao("Texto", [(0, 0, 0), (1, 1, 1)], "Verificar escada")]),
        Anotacao("Shaft do banheiro", disciplina="EST × HID", status="Pendente"),
        Anotacao("Rever cobrimento", disciplina=""),                       # interna: fora, salvo se pedir
        Anotacao("Pé-direito da garagem", disciplina="EST × ARQ", status="Em análise"),
    ]
    return e


def test_relatorio_junta_todas_as_anotacoes_por_disciplina_abertas_primeiro():
    from estructo.desenho.relatorio_compatibilizacao import areas, resumo
    e = _edificio_com_anotacoes()
    # oráculo: ordem de DISCIPLINAS (ARQ antes de HID); na HID a pendente antes da resolvida; internas fora
    assert [(d, [a.titulo for a in lista]) for d, lista in areas(e)] == [
        ("EST × ARQ", ["Conferir viga sobre a escada", "Pé-direito da garagem"]),
        ("EST × HID", ["Shaft do banheiro", "Furo na viga V12"])]
    assert [d for d, _ in areas(e, incluir_internas=True)][-1] == ""
    colunas, linhas, total = resumo(e)
    assert colunas == ["Área", "Pendente", "Em análise", "Resolvida", "Cancelada", "Total"]
    assert linhas == [["EST × ARQ (arquitetura)", 1, 1, 0, 0, 2], ["EST × HID (hidráulica)", 1, 0, 1, 0, 2]]
    assert total == ["Total", 2, 1, 1, 0, 4]


def test_relatorio_pdf_com_a_captura(tmp_path):
    import re

    from PIL import Image

    from estructo.desenho.relatorio_compatibilizacao import gerar_pdf
    from estructo.modelo import Obra, Projeto
    Image.new("RGB", (1200, 600), (236, 0, 182)).save(tmp_path / "cap.png")
    e = _edificio_com_anotacoes("cap.png")                               # caminho relativo à pasta do projeto
    p = Projeto(obra=Obra("Obra X", autores=["Rodrigo"]), edificios=[e])
    destino = tmp_path / "compat.pdf"
    assert gerar_pdf(p, e, destino, pasta_base=str(tmp_path), data="28/11/2026") == 4
    dados = destino.read_bytes()
    assert dados.startswith(b"%PDF")
    assert len(re.findall(rb"/Subtype /Image", dados)) == 1             # a captura entrou
    # capa + síntese e cada disciplina começando em folha própria: 3 folhas ou mais
    assert len(re.findall(rb"/Type /Page\b", dados)) >= 3
    assert b"/Outlines" in dados                                        # marcadores disciplina › item › comentário
    # captura ausente não derruba o relatório
    e2 = _edificio_com_anotacoes("nao-existe.png")
    assert gerar_pdf(p, e2, tmp_path / "b.pdf", pasta_base=str(tmp_path)) == 4


def test_roteiro_de_navegacao_do_relatorio():
    from estructo.desenho.relatorio_compatibilizacao import areas, navegacao
    e = _edificio_com_anotacoes()
    e.anotacoes[1].descricao = "Viga do patamar baixa"
    itens = navegacao(areas(e))
    assert [i["numero"] for i in itens] == ["2.1", "2.2", "3.1", "3.2"]
    assert itens[0]["anterior"] is None and itens[0]["proximo"] == "item-2-2"
    assert itens[2]["anterior"] == "item-2-2" and itens[-1]["proximo"] is None     # passa de uma disciplina à outra
    # comentários do 2.1: a descrição e o texto marcado
    assert itens[0]["comentarios"] == ["item-2-1-c1", "item-2-1-c2"]


# --- relatório na tela, em cartões (27/11/2026) --------------------------------------------------------------------
def test_disciplinas_principais_e_comentario_vai_e_volta():
    from estructo.desenho.relatorio_compatibilizacao import comentarios
    from estructo.modelo import Obra, Projeto
    from estructo.modelo.anotacoes import DISCIPLINAS, DISCIPLINAS_PRINCIPAIS, Comentario
    from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
    # pedido: est × arq, est × hid, est × san, est × ele são as principais e vêm primeiro
    assert DISCIPLINAS_PRINCIPAIS == ("EST × ARQ", "EST × HID", "EST × SAN", "EST × ELE")
    assert DISCIPLINAS[:4] == DISCIPLINAS_PRINCIPAIS
    e = _edificio_com_anotacoes()
    a = e.anotacoes[1]
    a.comentarios.append(Comentario("Arquitetura vai rebaixar o forro", "Rodrigo", "28/11/2026"))
    assert comentarios(a) == ["Verificar escada", "Arquitetura vai rebaixar o forro (Rodrigo, 28/11/2026)"]
    assert validar_anotacao(a) == []
    a.comentarios.append(Comentario("  "))
    assert any("comentário vazio" in m for m in validar_anotacao(a))
    a.comentarios.pop()
    # resolver e apagar: a descrição, o texto marcado e o comentário acrescentado
    from estructo.modelo.anotacoes import DESCRICAO, apagar_comentario, comentarios_do_item, resolver_comentario
    a.descricao = "Viga do patamar baixa"
    assert [k for k, *_ in comentarios_do_item(a)] == [DESCRICAO, a.marcacoes[0].id, a.comentarios[0].id]
    assert resolver_comentario(a, a.comentarios[0].id)
    assert comentarios(a)[-1] == "Arquitetura vai rebaixar o forro (Rodrigo, 28/11/2026) — resolvido"
    assert resolver_comentario(a, DESCRICAO) and a.descricao_resolvida
    assert apagar_comentario(a, DESCRICAO) and a.descricao == "" and not a.descricao_resolvida
    assert not resolver_comentario(a, "nao-existe")
    volta = de_dicionario(json.loads(json.dumps(para_dicionario(Projeto(obra=Obra("X"), edificios=[e])))))
    assert volta.edificios[0].anotacoes[1].comentarios == a.comentarios


def test_janela_em_cartoes_navega_disciplinas_itens_e_comenta(qtbot, tmp_path):
    from PIL import Image

    from estructo.modelo import Obra, Projeto
    from estructo_ui.janelas.relatorio_compatibilizacao import JanelaRelatorioCompatibilizacao
    Image.new("RGB", (400, 200), (236, 0, 182)).save(tmp_path / "cap.png")
    e = _edificio_com_anotacoes("cap.png")
    e.anotacoes[1].camera = {"foco": (0, 0, 0), "posicao": (10, -10, 10), "cima": (0, 0, 1)}
    p = Projeto(obra=Obra("Obra X", autores=["Rodrigo"]), edificios=[e])
    j = JanelaRelatorioCompatibilizacao(p, e, str(tmp_path))
    qtbot.addWidget(j)
    # cartões: as 4 principais sempre (SAN e ELE vazias), outras só com item
    assert [c.disciplina for c in j.cartoes_disciplina] == ["EST × ARQ", "EST × HID", "EST × SAN", "EST × ELE"]
    assert [c.abertos for c in j.cartoes_disciplina] == [2, 1, 0, 0]
    qtbot.mouseClick(j.cartoes_disciplina[0], Qt.MouseButton.LeftButton)
    assert j.paginas.currentIndex() == 1 and j.disciplina == "EST × ARQ"
    assert [c.anotacao.titulo for c in j.cartoes_item] == ["Conferir viga sobre a escada", "Pé-direito da garagem"]
    assert j.item.titulo == "Conferir viga sobre a escada" and not j.vista.pixmap().isNull()   # a vista capturada
    assert j.titulo_item.text().startswith("2.1")                      # numeração igual à do PDF
    assert not j.botao_item_anterior.isEnabled() and j.botao_3d.isEnabled()
    assert [j.lista_comentarios.item(k).data(Qt.ItemDataRole.UserRole) for k in range(j.lista_comentarios.count())] == ["1. Verificar escada"]
    # comentário novo com autor e data
    j.hoje = "28/11/2026"
    j.comentar("Arquitetura confirma")
    assert j.item.comentarios[-1].autor == "Rodrigo" and j.lista_comentarios.count() == 2
    # próximo item, status, próxima disciplina (HID: pendente antes da resolvida)
    # cada comentário com Resolver e Apagar (pedido de 27/11/2026)
    chave_texto = j.item.marcacoes[0].id
    assert list(j.linhas_comentario) == [chave_texto, j.item.comentarios[-1].id]
    j.linhas_comentario[chave_texto].findChild(QToolButton, "resolverComentario").click()
    assert j.item.marcacoes[0].resolvido
    assert j.lista_comentarios.item(0).data(Qt.ItemDataRole.UserRole).endswith("— resolvido")
    assert j.linhas_comentario[chave_texto].findChild(QToolButton, "resolverComentario").text() == "Reabrir"
    # ícones alinhados: botões de mesma largura e coluna «resolvido» fixa em todas as linhas
    larguras = {b.width() for linha in j.linhas_comentario.values() for b in linha.findChildren(QToolButton)}
    assert len(larguras) == 1
    j.linhas_comentario[j.item.comentarios[-1].id].findChild(QToolButton, "apagarComentario").click()
    assert j.item.comentarios == [] and j.lista_comentarios.count() == 1
    j.passar_item(+1)
    assert j.item.titulo == "Pé-direito da garagem" and not j.botao_item_proximo.isEnabled()
    assert not j.botao_3d.isEnabled()                                  # sem câmera
    j.trocar_status("Resolvida")
    assert j.item.status == "Resolvida"
    j.passar_disciplina(+1)
    assert j.disciplina == "EST × HID" and [c.anotacao.titulo for c in j.cartoes_item][0] == "Shaft do banheiro"
    j.filtro.setCurrentText("Resolvida")
    assert [c.anotacao.titulo for c in j.cartoes_item] == ["Furo na viga V12"]
    j.mostrar_disciplinas()
    assert j.paginas.currentIndex() == 0
    # Gerar PDF: todas ou uma disciplina (as sem item ficam desabilitadas)
    j._montar_menu_pdf(j.botao_pdf.menu())
    acoes = {a.objectName(): a for a in j.botao_pdf.menu().actions()}
    assert acoes["pdfTodas"].isEnabled() and acoes["pdf_EST × HID"].isEnabled()
    assert not acoes["pdf_EST × SAN"].isEnabled()
    # trabalha sobre cópia; o edifício só muda no OK da janela principal
    assert j.alterado() and e.anotacoes[4].status == "Em análise"
    acoes["pdf_EST × HID"].trigger()
    assert j.pedir_pdf and j.pdf_disciplina == "EST × HID"


def test_janela_principal_abre_o_relatorio_e_o_item_no_3d(qtbot, monkeypatch):
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import relatorio_compatibilizacao as rc
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    e = _edificio_com_anotacoes()
    e.anotacoes[1].camera = {"foco": (1.0, 2.0, 0.0), "posicao": (11.0, -8.0, 10.0), "cima": (0.0, 0.0, 1.0),
                             "ortogonal": False, "campo": 40.0, "escala": 10.0}
    jp.projeto = Projeto(obra=Obra("X", autores=["Rodrigo"]), edificios=[e])

    def exec_(self):
        self.abrir_disciplina("EST × ARQ")
        self.comentar("Ok da arquitetura")
        self.abrir_na_vista_3d()
        return 1
    monkeypatch.setattr(rc.JanelaRelatorioCompatibilizacao, "exec", exec_)
    jp.janela_compatibilizacao(e)
    assert e.anotacoes[1].comentarios[-1].texto == "Ok da arquitetura"     # gravou pelo comando (desfaz)
    janela = jp.janelas_3d[-1]
    cam = janela.vista.renderer.ren.GetActiveCamera()
    assert cam.GetFocalPoint() == pytest.approx((1.0, 2.0, 0.0)) and cam.GetViewAngle() == pytest.approx(40.0)
    assert [m.texto for m in janela.vista.marcacoes().marcacoes] == ["Verificar escada"]
    janela.close()


def test_pdf_de_uma_disciplina_em_arquivo_proprio(qtbot, monkeypatch, tmp_path):
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas import relatorio_compatibilizacao as rc
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    e = _edificio_com_anotacoes()
    jp.projeto = Projeto(obra=Obra("X"), edificios=[e])
    jp.caminho_projeto = str(tmp_path / "obra.estr")
    monkeypatch.setattr(rc.JanelaRelatorioCompatibilizacao, "exec", lambda self: (self.gerar_pdf("EST × HID"), 1)[1])
    monkeypatch.setattr("PySide6.QtGui.QDesktopServices.openUrl", lambda *_a: True)
    jp.janela_compatibilizacao(e)
    pdf = tmp_path / "obra-Torre-compatibilizacao-EST-HID.pdf"
    assert pdf.exists() and not (tmp_path / "obra-Torre-compatibilizacao.pdf").exists()
    # só a HID: 2 itens (oráculo: _edificio_com_anotacoes tem 2 em EST × HID e 2 em EST × ARQ)
    from estructo.desenho.relatorio_compatibilizacao import gerar_pdf
    assert gerar_pdf(jp.projeto, e, tmp_path / "x.pdf", disciplinas=["EST × HID"]) == 2
    assert gerar_pdf(jp.projeto, e, tmp_path / "y.pdf") == 4
