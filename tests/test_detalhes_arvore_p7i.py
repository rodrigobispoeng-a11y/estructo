"""P.7i: detalhes de armadura do projeto na árvore do edifício, por pavimento e categoria, com miniatura; duplo clique
abre o editor do detalhe (DOC-15, DOC-16).

Oráculo à mão: no edifício de teste (Fundação, Térreo, Tipo, Cobertura), V10 e V2 do Tipo ficam na pasta Vigas do
Tipo em ordem natural (V2, V10); V1 do Térreo só na do Térreo; a sapata S1 na pasta Fundações do edifício (qualquer
pavimento); a viga sem pavimento na seção Desenhos do edifício; a laje L1 e a punção PU1 do Tipo na pasta Lajes.
"""
from __future__ import annotations

import copy

import pytest

from estructo.desenho import arvore_detalhes as ad
from estructo.desenho import documento as dd
from estructo.desenho import folha as fl
from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo.emissao import Folha
from tests.test_folha_p7a import _doc


def _pav(e, nome):
    return next(p for p in e.pavimentos if p.nome == nome)


def _com_detalhes():
    from tests.test_elementos_fisicos import _edificio
    projeto = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(projeto, _edificio())
    tipo, terreo, fundacao = _pav(e, "Tipo"), _pav(e, "Térreo"), _pav(e, "Fundação")

    def doc(nome, tipo_doc, pav=""):
        d = _doc(nome)
        d.tipo, d.pavimento_id = tipo_doc, pav
        e.documentos.append(d)
        return d
    doc("V10", "armadura_viga", tipo.id)
    doc("V2", "armadura_viga", tipo.id)
    doc("V1", "armadura_viga", terreo.id)
    s1 = doc("S1", "armadura_fundacao", fundacao.id)
    doc("X", "armadura_viga")
    doc("L1", "armadura_laje", tipo.id)
    doc("PU1", "puncao", tipo.id)
    return projeto, e, s1


def test_pastas_por_pavimento_e_categoria():
    projeto, e, s1 = _com_detalhes()
    tipo = _pav(e, "Tipo")
    nomes = lambda pasta, pav="": [d.nome for d in ad.detalhes_da_pasta(e, pasta, pav)]   # noqa: E731
    assert nomes("vigas", tipo.id) == ["V2", "V10"]
    assert nomes("vigas", _pav(e, "Térreo").id) == ["V1"]
    assert nomes("lajes", tipo.id) == ["L1", "PU1"]
    assert nomes("fundacoes") == ["S1"]
    assert nomes(ad.SEM_PAVIMENTO) == ["X"]
    assert nomes("pilares") == [] and nomes("vigas", _pav(e, "Cobertura").id) == []
    d = ad.detalhes_da_pasta(e, "fundacoes")[0]
    assert (d.descricao, d.pavimento, d.em_folha) == ("Armadura de fundação • 1:50", "Fundação", False)
    e.folhas.append(Folha("F", "Armação de fundações"))
    from estructo.modelo import comandos as cm
    cm.aplicar(e, fl.inserir_vista(e, e.folhas[0].id, s1.id))
    assert ad.detalhes_da_pasta(e, "fundacoes")[0].em_folha
    e.pavimentos.remove(tipo)                                  # pavimento apagado: não some, vai para o edifício
    assert nomes(ad.SEM_PAVIMENTO) == ["L1", "PU1", "V2", "V10", "X"]


def test_pavimento_do_documento_no_arquivo():
    from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
    projeto, e, _ = _com_detalhes()
    volta = de_dicionario(para_dicionario(projeto))
    assert [d.pavimento_id for d in volta.edificios[0].documentos] == [d.pavimento_id for d in e.documentos]
    ruim = copy.deepcopy(e.documentos[0])
    ruim.pavimento_id = 3
    assert "pavimento do documento deve ser texto" in dd.validar(ruim)


def test_produtos_na_secao_de_armacao():
    from estructo_ui.navegador import EDITOR_ARMADURAS, produto_do_detalhe, produtos_da_pasta
    projeto, e, _ = _com_detalhes()
    tipo = _pav(e, "Tipo")
    rotulos = {e.id: "Torre", tipo.id: "Tipo"}
    dado = ("grupo", e.id, tipo.id, "vigas")
    produtos = [produto_do_detalhe(d, "Torre › Tipo") for d in ad.detalhes_da_pasta(e, "vigas", tipo.id)]
    secoes = produtos_da_pasta(dado, rotulos, (), produtos)
    armacao = next(x for x in secoes if x.titulo == "Armação de vigas")
    assert [p.titulo for p in armacao.produtos] == ["V2", "V10"]
    alvo = armacao.produtos[0].alvo
    assert (alvo.editor, alvo.ref, alvo.miniatura) == (EDITOR_ARMADURAS, e.documentos[1].id, "documento")
    assert alvo.chave == (EDITOR_ARMADURAS, e.documentos[1].id)
    desenhos = produtos_da_pasta(("edificio", e.id), rotulos, (), produtos[:1])
    assert [p.titulo for p in next(x for x in desenhos if x.titulo == "Desenhos").produtos] == ["V2"]


def test_miniatura_desenha_o_detalhe_com_o_ferro_azul(qtbot):
    from estructo.aplicacoes import sapata_desenho as sd
    from estructo_ui.folha.miniatura_documento import AZUL_FERRO, miniatura_do_documento
    from estructo_ui.janelas.sapata import dados_iniciais
    doc = sd.novo(dados_iniciais())
    figura = miniatura_do_documento(doc, 72)
    imagem = figura.toImage()
    cores = {imagem.pixelColor(x, y).name().upper() for x in range(0, imagem.width(), 2)
             for y in range(0, imagem.height(), 2)}
    # 23/11/2026 19h51: as cores da prévia (fundo preto, paleta da tela) no lugar do azul da folha
    assert "#000000" in cores and len(cores) > 3 and AZUL_FERRO
    assert miniatura_do_documento(doc, 72) is figura                       # guardada
    doc.revisao += 1
    assert miniatura_do_documento(doc, 72) is not figura                   # o histórico mudou: desenha de novo


@pytest.fixture
def janela(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    return j


def test_pasta_mostra_os_detalhes_e_o_duplo_clique_abre_a_sapata(janela):
    from estructo.aplicacoes import sapata_desenho as sd
    from estructo_ui.janelas.sapata import JanelaSapata, dados_iniciais
    from estructo_ui.navegador import Produto
    projeto, e, _ = _com_detalhes()
    dados = dados_iniciais()
    dados.nome = "S2"
    sapata = sd.novo(dados)
    e.documentos.append(sapata)
    janela.definir_projeto(projeto)
    janela.selecionar_na_arvore(("pasta_edificio", e.id, "fundacoes"))
    lista = janela.itens.lista
    produtos = [lista.topLevelItem(i).child(k).data(0, 0x0100) for i in range(lista.topLevelItemCount())
                for k in range(lista.topLevelItem(i).childCount())]
    detalhes = [p for p in produtos if isinstance(p, Produto) and p.alvo.ref]
    assert [p.titulo for p in detalhes] == ["S1", "S2"]
    item = next(lista.topLevelItem(i).child(k) for i in range(lista.topLevelItemCount())
                for k in range(lista.topLevelItem(i).childCount())
                if lista.topLevelItem(i).child(k).data(0, 0x0100) is detalhes[1])
    assert not item.icon(0).isNull()
    abertos = []
    janela.abrir_documento_do_projeto = lambda ed, ident: abertos.append((ed.id, ident))
    lista.itemDoubleClicked.emit(item, 0)                                  # DOC-16
    # pedido do Eng. Rodrigo (23/11/2026): a sapata abre no editor de armaduras comum, não mais na janela da aplicação
    assert abertos == [(e.id, sapata.id)]


def test_sapata_nova_grava_no_pavimento_de_trabalho(janela):
    projeto, e, _ = _com_detalhes()
    janela.definir_projeto(projeto)
    antes = len(e.documentos)
    assert janela.abrir_sapata()
    jan = janela._janela_sapata
    from PySide6.QtWidgets import QPushButton
    assert jan.findChild(QPushButton, "gravarNoProjetoSapata") is not None
    assert jan.gravar_no_projeto()
    novo = e.documentos[-1]
    assert len(e.documentos) == antes + 1 and novo.id == jan.vista.doc.id and novo is not jan.vista.doc
    assert novo.pavimento_id == janela.pavimento_atual
    assert jan.gravar_no_projeto() and "nada mudou" in jan.mensagem.text()   # o mesmo id: altera, não duplica
    assert len(e.documentos) == antes + 1


# --- P.7c2: arrastar o detalhe da árvore para a folha ----------------------------------------------------------------
def test_lista_da_pasta_leva_o_id_do_detalhe(qtbot):
    from PySide6.QtWidgets import QTreeWidgetItem
    from estructo_ui.navegador import MIME_DETALHE, Alvo, PainelItens, Produto, Secao
    painel = PainelItens()
    qtbot.addWidget(painel)
    detalhe = Produto("S1", "", Alvo("S1", "", "Editor de armaduras", 6, "documento", "abc123"))
    outro = Produto("Planta", "", Alvo("Planta", "", "Modelador estrutural", 2, "formas"))
    painel.mostrar([], [Secao("Armação", [detalhe, outro])])
    cab = painel.lista.topLevelItem(0)
    dados = painel.lista.mimeData([cab.child(0)])
    assert bytes(dados.data(MIME_DETALHE)).decode() == "abc123"
    assert painel.lista.mimeData([cab.child(1)]) is None                   # só o detalhe se arrasta
    assert isinstance(cab.child(0), QTreeWidgetItem)


def test_soltar_o_detalhe_na_folha_cria_a_vista_centrada(qtbot):
    """Oráculo: o documento 2 × 1 m a 1:50 mede 40 × 20 mm no papel; solto em (300, 300) mm, a vista fica com o canto
    em (300 − 20, 300 − 10) = (280, 290)."""
    from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt
    from PySide6.QtGui import QDropEvent
    from estructo.modelo import comandos as cm
    from estructo_ui.folha.vista_folha import AbaFolha
    from estructo_ui.navegador import MIME_DETALHE
    from tests.test_folha_p7a import _projeto
    projeto, ed, folha, hist = _projeto()
    s1 = _doc("S1")
    hist.executar(fl.documento_no_projeto(ed, s1))

    def executar(dif):
        hist.executar(dif)
        return True
    aba = AbaFolha(projeto, ed, folha.id, executar)
    qtbot.addWidget(aba)
    aba.resize(900, 700)
    aba.show()
    vista = aba.vista
    assert not vista.aceita_detalhe("nao-existe") and vista.aceita_detalhe(s1.id)
    assert vista.inserir_detalhe(s1.id, QPointF(300.0, 300.0))
    assert ed.vistas_folha[-1].posicao == pytest.approx((280.0, 290.0)) and vista.selecionada == ed.vistas_folha[-1].id
    hist.desfazer()
    assert ed.vistas_folha == []
    # o soltar de verdade, pelo evento do Qt: o centro cai no ponto da cena sob o cursor
    dados = QMimeData()
    dados.setData(MIME_DETALHE, s1.id.encode())
    pixel = QPoint(400, 300)
    ponto = vista.canvas.mapToScene(pixel)
    evento = QDropEvent(QPointF(pixel), Qt.DropAction.CopyAction, dados, Qt.MouseButton.LeftButton,
                        Qt.KeyboardModifier.NoModifier)
    vista.canvas.dropEvent(evento)
    v = ed.vistas_folha[-1]
    assert v.posicao == pytest.approx((round(ponto.x() - 20.0, 1), round(ponto.y() - 10.0, 1)), abs=0.06)
    assert isinstance(hist.desfazer_pilha[-1], cm.Diferenca)


def test_miniatura_com_as_cores_da_previa(qtbot):
    """Pedido do Eng. Rodrigo (23/11/2026 19h51): a miniatura com as cores da prévia principal: fundo preto e o ferro
    na cor de tela dele (ciano na viga, `cores_tela`)."""
    from estructo.desenho import documento as dd
    from estructo.desenho.cores_tela import aci_na_tela
    from estructo.desenho.esquema_plotagem import cor_aci
    from estructo.desenho.ferro_desenho import Ferro
    from estructo_ui.folha.miniatura_documento import miniatura_do_documento
    doc = dd.DocumentoDesenho(niveis=[dd.NivelDesenho(220, "Armaduras")])
    doc.aplicacao = {"tipo": "viga"}
    doc.objetos.append(dd.ObjetoDesenho(220, ferro=Ferro(pontos=[(0.0, 0.5), (4.0, 0.5)], marca=1), id="F"))
    imagem = miniatura_do_documento(doc, 72).toImage()
    assert imagem.pixelColor(20, 20).name() == "#000000"
    cores = {imagem.pixelColor(x, y).name() for x in range(imagem.width()) for y in range(imagem.height())}
    from PySide6.QtGui import QColor
    alvo = QColor(cor_aci(aci_na_tela("viga", "Armaduras", "ferro"), True))
    assert any(max(abs(QColor(c).red() - alvo.red()), abs(QColor(c).green() - alvo.green()),
                   abs(QColor(c).blue() - alvo.blue())) <= 40 for c in cores)       # o traço suavizado
