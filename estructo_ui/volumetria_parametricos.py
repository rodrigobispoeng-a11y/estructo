"""Janela dos objetos paramétricos de volumetria (N.4c2, PLANEJAMENTO 15.4).

Escolhe o objeto na biblioteca (os do projeto, que vão junto com o arquivo dele, N.4e; os do escritório, na pasta das
bibliotecas das Preferências; e os exemplos de fábrica), mostra os parâmetros com os limites, aceita os valores e o ângulo e devolve a `Insercao` que o clique na
planta ou no 3D insere pelo comando de domínio `inserir_parametrico`. "Importar…" junta outra biblioteca à do
escritório e grava (estructo.modelo.biblioteca_parametrica). Os valores aceitam vírgula decimal e expressões simples.
"""
from __future__ import annotations

import copy
import math
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QUndoCommand
from PySide6.QtWidgets import (QComboBox, QCompleter, QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
                               QTableWidget, QTableWidgetItem, QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from estructo.geometria import volumetria as gv
from estructo.modelo import biblioteca_parametrica as bp
from estructo.modelo import parametricos as pm
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import trelicas_cobertura as tc
from estructo_ui.volumetria_previa import PreviaParametrico

NOME_ARQUIVO = "objetos-parametricos" + bp.EXTENSAO
ORIGEM_EXEMPLO, ORIGEM_ESCRITORIO, ORIGEM_PROJETO = "Exemplo", "Escritório", "Projeto"
TITULOS_ORIGEM = {ORIGEM_PROJETO: "Neste projeto", ORIGEM_ESCRITORIO: "Escritório", ORIGEM_EXEMPLO: "Exemplos de fábrica"}


def _num(v: float) -> str:
    return f"{v:.6g}".replace(".", ",")


def caminho_da_biblioteca(preferencias) -> Path:
    """A biblioteca do escritório fica na pasta das bibliotecas (Configurações); sem pasta, na de recuperação do
    usuário (como os detalhes típicos, J.20)."""
    pasta = getattr(preferencias, "pasta_bibliotecas", "") or preferencias.pasta_recuperacao_efetiva()
    return Path(pasta) / NOME_ARQUIVO

LARGURA_DA_LISTA = 190                     # px: cabe o nome mais comprido do catálogo
PAPEL_ORIGEM = Qt.UserRole + 1            # a biblioteca de cada linha da árvore, também dos títulos e das categorias


class SubstituirObjetosDoProjeto(QUndoCommand):
    """N.4e: troca os objetos paramétricos guardados no projeto (configuração do projeto, como os títulos)."""

    def __init__(self, projeto, objetos: list[dict]) -> None:
        super().__init__("Objetos paramétricos do projeto")
        self.projeto = projeto
        self.antes, self.depois = copy.deepcopy(projeto.objetos_parametricos), copy.deepcopy(objetos)

    def _aplicar(self, objetos) -> None:
        self.projeto.objetos_parametricos = copy.deepcopy(objetos)
        self.projeto.registrar_alteracao()

    def redo(self) -> None:
        self._aplicar(self.depois)

    def undo(self) -> None:
        self._aplicar(self.antes)


class JanelaParametricos(QDialog):
    """`projeto` e `executar` (recebe o `QUndoCommand`) ligam os objetos do projeto; sem eles, só escritório e exemplos.
    `pontos` (N.7b): os dois apoios já clicados; a lista fica só com as treliças, e o vão e a direção vêm deles."""

    def __init__(self, caminho: str | Path, parent=None, projeto=None, executar=None, pontos=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Treliça" if pontos else "Objetos paramétricos")
        self.pontos = pontos
        self._ultima = pm.ultima_trelica() if pontos else None
        self._escolhas: dict[str, str] = {}      # N.8: o que se escolheu nas listas desta janela
        self.setObjectName("janelaParametricos")
        self.resize(1040, 800)
        self.caminho = Path(caminho)
        self.escolhido: pm.Insercao | None = None
        self.exemplos = bp.exemplos()
        try:
            self.escritorio = bp.abrir(self.caminho)
            self.erro_escritorio = ""
        except (bp.ArquivoInvalido, OSError) as erro:          # não grava por cima de um arquivo que não abriu
            self.escritorio = bp.BibliotecaParametrica()
            self.erro_escritorio = f"A biblioteca do escritório não abriu ({erro}); só os exemplos estão na lista."
        self.projeto, self.executar = projeto, executar
        self.do_projeto, self.erro_projeto = bp.BibliotecaParametrica(), ""
        if projeto is not None:
            try:
                self.do_projeto = bp.do_projeto(projeto)
            except bp.ArquivoInvalido as erro:                 # idem: não troca o que não leu
                self.erro_projeto = f"Os objetos do projeto não abriram ({erro})."
        coluna = QVBoxLayout(self)
        linha = QHBoxLayout()
        coluna.addLayout(linha, 1)

        esq = QVBoxLayout()
        esq.addWidget(QLabel("Objetos"))
        self.arvore = QTreeWidget()
        self.arvore.setObjectName("arvoreParametricos")
        self.arvore.setHeaderHidden(True)
        self.arvore.currentItemChanged.connect(lambda *_: self._mostrar())
        self.arvore.itemDoubleClicked.connect(lambda item, _c: item.data(0, Qt.UserRole) and self.inserir())
        esq.addWidget(self.arvore, 1)
        importar = QPushButton("Importar…")
        importar.setObjectName("importarParametricos")
        importar.setToolTip("Junta outra biblioteca de objetos paramétricos à do escritório")
        importar.clicked.connect(lambda: self.importar())
        importar.setEnabled(not self.erro_escritorio)
        self.botao_importar = importar
        edicao = QHBoxLayout()                  # N.4c3: a biblioteca do escritório se edita aqui
        self.botoes_edicao = {}
        for texto, nome, acao, dica in (
                ("Novo", "novoParametrico", self.novo, "Cria um objeto na biblioteca do objeto escolhido: a do projeto ou a do escritório"),
                ("Editar", "editarParametrico", self.editar,
                 "Edita o objeto do projeto ou do escritório; o exemplo de fábrica é copiado para o escritório e editado"),
                ("Apagar", "apagarParametrico", self.apagar, "Apaga o objeto da biblioteca do projeto ou do escritório")):
            b = QPushButton(texto)
            b.setObjectName(nome)
            b.setToolTip(dica)
            b.clicked.connect(lambda _c=False, a=acao: a())
            b.setEnabled(not self.erro_escritorio)
            self.botoes_edicao[texto] = b
            edicao.addWidget(b)
        esq.addLayout(edicao)
        self.botao_projeto = QPushButton("Guardar no projeto")                   # N.4e
        self.botao_projeto.setObjectName("guardarParametricoNoProjeto")
        self.botao_projeto.setToolTip("Copia o objeto para dentro do projeto: vai junto com o arquivo para outro computador")
        self.botao_projeto.clicked.connect(lambda: self.copiar_para(ORIGEM_PROJETO))
        self.botao_escritorio = QPushButton("Levar ao escritório")
        self.botao_escritorio.setObjectName("levarParametricoAoEscritorio")
        self.botao_escritorio.setToolTip("Copia o objeto do projeto para a biblioteca do escritório")
        self.botao_escritorio.clicked.connect(lambda: self.copiar_para(ORIGEM_ESCRITORIO))
        if projeto is not None:
            esq.addWidget(self.botao_projeto)                 # um por vez, conforme a origem do objeto escolhido
            esq.addWidget(self.botao_escritorio)
        esq.addWidget(importar)
        linha.addLayout(esq, 2)

        dir_ = QVBoxLayout()
        self.titulo = QLabel("")
        self.titulo.setObjectName("tituloParametrico")
        self.descricao = QLabel("")
        self.descricao.setWordWrap(True)
        dir_.addWidget(self.titulo)
        dir_.addWidget(self.descricao)
        self.previa = PreviaParametrico()          # N.7
        dir_.addWidget(self.previa, 1)
        self.tabela = QTableWidget(0, 4)
        self.tabela.setObjectName("parametrosParametrico")
        self.tabela.setHorizontalHeaderLabels(["Parâmetro", "Valor", "Limites", "Descrição"])
        self.tabela.horizontalHeader().setStretchLastSection(True)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.itemChanged.connect(self._mudou)
        dir_.addWidget(self.tabela, 1)
        angulo = QHBoxLayout()
        angulo.addWidget(QLabel("Ângulo (°)"))
        self.angulo = QLineEdit("0")
        self.angulo.setObjectName("anguloParametrico")
        self.angulo.textChanged.connect(lambda _t: self._conferir())
        angulo.addWidget(self.angulo)
        angulo.addWidget(QLabel("Altura da base (m)"))
        self.altura_base = QLineEdit("0")
        self.altura_base.setObjectName("alturaBaseParametrico")
        self.altura_base.setToolTip("Na planta, acima do piso do pavimento ativo; no 3D, acima do ponto clicado")
        self.altura_base.textChanged.connect(lambda _t: self._conferir())
        angulo.addWidget(self.altura_base)
        angulo.addStretch(1)
        dir_.addLayout(angulo)
        self.aviso = QLabel(" ".join(t for t in (self.erro_projeto, self.erro_escritorio) if t))
        self.aviso.setObjectName("avisoParametricos")
        self.aviso.setWordWrap(True)
        self.aviso.setVisible(bool(self.erro_escritorio or self.erro_projeto))
        dir_.addWidget(self.aviso)
        self.resumo = QLabel("")
        self.resumo.setObjectName("resumoParametrico")
        self.resumo.setWordWrap(True)
        dir_.addWidget(self.resumo)
        linha.addLayout(dir_, 3)

        botoes = QHBoxLayout()
        botoes.addStretch(1)
        self.botao_inserir = QPushButton("Inserir")
        self.botao_inserir.setObjectName("inserirParametrico")
        self.botao_inserir.setDefault(True)
        self.botao_inserir.clicked.connect(self.inserir)
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(self.reject)
        botoes.addWidget(self.botao_inserir)
        botoes.addWidget(cancelar)
        coluna.addLayout(botoes)
        if pontos:
            self.angulo.setText(_num(round(math.degrees(pm.vao_e_angulo(*pontos)[1]), 4)))
            self.angulo.setReadOnly(True)
            self.angulo.setToolTip("Direção do primeiro ao segundo apoio clicado")
            self.altura_base.setText(_num(self._ultima.cota_base))
            self.botoes_edicao["Novo"].setVisible(False)
        self._listar(self._ultima.definicao["nome"] if self._ultima else "")

    # --- lista ---------------------------------------------------------------------------------------------------
    def _biblioteca(self, origem: str) -> bp.BibliotecaParametrica:
        return {ORIGEM_PROJETO: self.do_projeto, ORIGEM_ESCRITORIO: self.escritorio}.get(origem, self.exemplos)

    def _erro(self, origem: str) -> str:
        """Motivo para a biblioteca da origem não se editar ("" = edita)."""
        if origem == ORIGEM_PROJETO:
            return self.erro_projeto if self.projeto is not None else "sem projeto"
        return self.erro_escritorio

    def _listar(self, escolher: str = "", na_origem: str = "") -> None:
        self.arvore.clear()
        primeiro = alvo = None
        for origem in TITULOS_ORIGEM:
            bib = self._biblioteca(origem)
            if self.pontos and not any(pm.parametro_do_vao(i.definicao) for i in bib.itens):
                continue
            if not bib.itens and (origem != ORIGEM_PROJETO or self._erro(origem)):
                continue                        # o do projeto aparece vazio: é onde o Novo cria direto nele
            raiz = QTreeWidgetItem([TITULOS_ORIGEM[origem]])
            raiz.setData(0, PAPEL_ORIGEM, origem)
            self.arvore.addTopLevelItem(raiz)
            for categoria in bib.categorias:
                defs = [d for d in bp.da_categoria(bib, categoria) if not self.pontos or pm.parametro_do_vao(d)]
                if not defs:
                    continue
                pasta = QTreeWidgetItem([categoria])
                pasta.setData(0, PAPEL_ORIGEM, origem)
                raiz.addChild(pasta)
                for d in defs:
                    item = QTreeWidgetItem([d.nome])
                    item.setData(0, Qt.UserRole, (origem, d.nome))
                    item.setData(0, PAPEL_ORIGEM, origem)
                    pasta.addChild(item)
                    primeiro = primeiro or item
                    if alvo is None and escolher and d.nome == escolher and na_origem in ("", origem):
                        alvo = item
            raiz.setExpanded(True)
            for k in range(raiz.childCount()):
                raiz.child(k).setExpanded(True)
        if (alvo or primeiro) is not None:
            self.arvore.setCurrentItem(alvo or primeiro)
        self._mostrar()

    def definicao_atual(self) -> pm.DefinicaoParametrica | None:
        item = self.arvore.currentItem()
        dado = item.data(0, Qt.UserRole) if item is not None else None
        if not dado:
            return None
        origem, nome = dado
        return bp.procurar(self._biblioteca(origem), nome)

    def selecionar(self, nome: str, origem: str = "") -> bool:
        """Escolhe o objeto pelo nome (gancho dos testes e da busca)."""
        for item in self._itens():
            if item.data(0, Qt.UserRole)[1] == nome and origem in ("", item.data(0, Qt.UserRole)[0]):
                self.arvore.setCurrentItem(item)
                return True
        return False

    def _itens(self):
        pilha = [self.arvore.topLevelItem(k) for k in range(self.arvore.topLevelItemCount())]
        while pilha:
            item = pilha.pop(0)
            if item.data(0, Qt.UserRole):
                yield item
            pilha.extend(item.child(k) for k in range(item.childCount()))

    def _mostrar(self) -> None:
        d = self.definicao_atual()
        self.tabela.blockSignals(True)
        self.tabela.setRowCount(0)
        self.titulo.setText(d.nome if d else "Escolha um objeto")
        self.descricao.setText(d.descricao if d else "")
        if d is not None:
            for p in d.parametros:
                r = self.tabela.rowCount()
                self.tabela.insertRow(r)
                limites = ("" if p.minimo is None else _num(p.minimo)) + " a " + \
                          ("" if p.maximo is None else _num(p.maximo))
                do_vao = bool(self.pontos) and p.nome == pm.parametro_do_vao(d)
                valor = p.valor
                if do_vao:
                    valor = pm.vao_e_angulo(*self.pontos)[0]
                elif self._ultima is not None and self._ultima.definicao["nome"] == d.nome:      # repete a anterior
                    valor = self._ultima.valores.get(p.nome, p.valor)
                if p.lista and self._escolhas.get(p.nome) in pf.opcoes(p.lista):     # trocar de treliça mantém os perfis
                    valor = self._escolhas[p.nome]
                for c, texto in enumerate((p.nome, valor if p.lista else _num(valor), limites.strip(" a"), p.descricao)):
                    cel = QTableWidgetItem(texto)
                    if c != 1 or do_vao:
                        cel.setFlags(cel.flags() & ~Qt.ItemIsEditable)
                    self.tabela.setItem(r, c, cel)
                if p.lista:
                    self.tabela.setCellWidget(r, 1, self._lista(p, valor, r))
        self.tabela.blockSignals(False)
        self.tabela.resizeColumnsToContents()
        if d is not None and any(p.lista for p in d.parametros):
            self.tabela.setColumnWidth(1, max(self.tabela.columnWidth(1), LARGURA_DA_LISTA))
        if hasattr(self, "botoes_edicao"):
            origem = self._origem_atual()
            livre = not self._erro(origem)
            self.botoes_edicao["Novo"].setEnabled(livre)
            self.botoes_edicao["Editar"].setEnabled(livre and d is not None)
            self.botoes_edicao["Apagar"].setEnabled(livre and d is not None and origem != ORIGEM_EXEMPLO)
            self.botao_projeto.setEnabled(d is not None and origem != ORIGEM_PROJETO and not self._erro(ORIGEM_PROJETO))
            self.botao_projeto.setVisible(self.projeto is not None and origem != ORIGEM_PROJETO)
            self.botao_escritorio.setVisible(origem == ORIGEM_PROJETO)
            self.botao_escritorio.setEnabled(d is not None and origem == ORIGEM_PROJETO and not self.erro_escritorio)
        self._conferir()

    def _lista(self, p: pm.Parametro, valor: str, r: int) -> QComboBox:
        """N.8: a escolha numa lista. O texto da célula continua sendo o valor; digitar procura por qualquer pedaço do nome."""
        lista = QComboBox()
        lista.setObjectName(f"lista_{p.nome}")
        opcoes = [n for n in pf.opcoes(p.lista) if n == valor or n not in pf.catalogo() or not pf.fora_de_uso(pf.catalogo()[n])]
        lista.addItems(opcoes)
        lista.setCurrentText(valor)
        if len(opcoes) > 10:
            lista.setEditable(True)
            lista.setInsertPolicy(QComboBox.NoInsert)
            lista.completer().setCompletionMode(QCompleter.PopupCompletion)
            lista.completer().setFilterMode(Qt.MatchContains)

            def fechar() -> None:                       # texto que não é um perfil volta ao que estava
                k = lista.findText(lista.currentText())
                lista.setCurrentIndex(k if k >= 0 else lista.currentIndex())
                lista.setEditText(lista.itemText(lista.currentIndex()))
            lista.lineEdit().editingFinished.connect(fechar)
        lista.currentIndexChanged.connect(lambda k: k >= 0 and self.tabela.item(r, 1).setText(lista.itemText(k)))
        return lista

    def _mudou(self, item) -> None:
        lista = self.tabela.cellWidget(item.row(), 1)
        if item.column() == 1 and lista is not None and lista.currentText() != item.text():
            lista.setCurrentIndex(lista.findText(item.text()))
        if item.column() == 1 and lista is not None:
            self._escolhas[self.tabela.item(item.row(), 0).text()] = item.text()
        self._conferir()

    def _so_os_que_valem(self, d: pm.DefinicaoParametrica) -> None:
        """N.8: na treliça, os lados do perfil quadrado ou os perfis do catálogo, conforme a geometria escolhida."""
        geometria = {p.nome: self.tabela.item(r, 1).text() for r, p in enumerate(d.parametros)}
        fora: set[str] = set()
        for parte in d.partes:
            escolha = geometria.get(str(parte.dimensoes.get("geometria", "")).strip())
            if parte.forma == pm.TRELICA and escolha is not None:
                fora |= {str(v).strip() for k, v in parte.dimensoes.items()
                         if k.startswith("lado_" if escolha == pf.REAIS else "perfil_")}
        for r, p in enumerate(d.parametros):
            self.tabela.setRowHidden(r, p.nome in fora)

    # --- valores ---------------------------------------------------------------------------------------------------
    def valores(self) -> dict[str, float | str]:
        """Os valores da tabela (ValueError com o parâmetro se um não lê)."""
        saida = {}
        for r in range(self.tabela.rowCount()):
            if self.tabela.isRowHidden(r):           # não vale nesta geometria: fica o padrão
                continue
            nome, texto = self.tabela.item(r, 0).text(), self.tabela.item(r, 1).text()
            if self.tabela.cellWidget(r, 1) is not None:
                saida[nome] = texto
                continue
            try:
                saida[nome] = pm.avaliar(texto, {})
            except ValueError as erro:
                raise ValueError(f"{nome}: {erro}") from erro
        d = self.definicao_atual()
        if self.pontos and d is not None:            # a distância exata dos pontos, sem o arredondamento da tela
            saida[pm.parametro_do_vao(d)] = pm.vao_e_angulo(*self.pontos)[0]
        return saida

    def _angulo_rad(self) -> float:
        return pm.vao_e_angulo(*self.pontos)[1] if self.pontos else math.radians(pm.avaliar(self.angulo.text(), {}))

    def _conferir(self) -> list | None:
        """Monta os sólidos com os valores da tela; mostra o volume ou o motivo, e liga o Inserir só se monta."""
        d = self.definicao_atual()
        objetos = None
        if d is None:
            texto = ""
        else:
            self._so_os_que_valem(d)
            try:
                angulo = 0.0 if self._e_trelica(d) else self._angulo_rad()      # a treliça se desenha de frente
                self._angulo_rad()                                             # ângulo que não lê para aqui
                objetos = pm.instanciar(d, self.valores(), angulo=angulo, cota_base=pm.avaliar(self.altura_base.text(), {}))
                volume = sum(gv.volume(o) for o in objetos)
                texto = f"{len(objetos)} sólidos, volume {_num(round(volume, 4))} m³ (não estrutural)" + self._inclinacao(d)
                massa = pm.massa_de_aco(objetos)
                texto += f"; aço {_num(round(massa, 1))} kg" if massa else ""
            except ValueError as erro:
                texto = f"Não monta: {erro}"
        self.resumo.setText(texto)
        if objetos is not None or d is None:             # valor que não monta: fica o último desenho, com o motivo embaixo
            self.previa.mostrar(objetos, d is not None and self._e_trelica(d),
                                self._cortes(d) if d is not None else ())
        self.botao_inserir.setEnabled(objetos is not None)
        return objetos

    @staticmethod
    def _e_trelica(d: pm.DefinicaoParametrica) -> bool:
        return any(p.forma == pm.TRELICA for p in d.partes)

    def _cortes(self, d: pm.DefinicaoParametrica) -> list:
        """N.8: os cortes do banzo com o que entra nele, na treliça de perfis reais."""
        parte = next((p for p in d.partes if p.forma == pm.TRELICA), None)
        if parte is None:
            return []
        vals = pm.valores_da_definicao(d, self.valores())
        dims = {k: pm.medida(v, vals) for k, v in parte.dimensoes.items()}
        return tc.secoes_do_no(dims) if dims.get("geometria") == pf.REAIS else []

    def _inclinacao(self, d: pm.DefinicaoParametrica) -> str:
        """N.7: a inclinação do banzo superior, que sai das alturas digitadas."""
        parte = next((p for p in d.partes if p.forma == pm.TRELICA), None)
        if parte is None:
            return ""
        vals = pm.valores_da_definicao(d, self.valores())
        i = tc.inclinacao(parte.secao, {k: pm.medida(v, vals) for k, v in parte.dimensoes.items()})
        return "" if i is None else f"; inclinação {_num(round(100 * i, 2))} % ({_num(round(math.degrees(math.atan(i)), 1))}°)"

    def inserir(self) -> bool:
        d = self.definicao_atual()
        if d is None or self._conferir() is None:
            return False
        self.escolhido = pm.Insercao(pm.para_json(d), self.valores(), self._angulo_rad(),
                                     pm.avaliar(self.altura_base.text(), {}))
        self.accept()
        return True

    # --- editar (N.4c3, N.4e) ----------------------------------------------------------------------------------------
    def _gravar(self, nova: bp.BibliotecaParametrica, escolher: str = "", origem: str = ORIGEM_ESCRITORIO) -> bool:
        """Grava a biblioteca nova (arquivo do escritório, ou o projeto) e só então troca a da janela."""
        if origem == ORIGEM_PROJETO:
            self.executar(SubstituirObjetosDoProjeto(self.projeto, bp.dados_dos_itens(nova)))
            self.do_projeto = bp.do_projeto(self.projeto)      # o que ficou (a licença só de leitura não muda)
            if bp.dados_dos_itens(self.do_projeto) != bp.dados_dos_itens(nova):
                QMessageBox.warning(self, "Objetos paramétricos", "O projeto não mudou: a licença atual é só de leitura.")
                return False
        else:
            try:
                bp.gravar(nova, self.caminho)
            except (ValueError, OSError) as erro:
                QMessageBox.warning(self, "Objetos paramétricos", f"Não foi possível gravar: {erro}")
                return False
            self.escritorio = nova
        self._listar(escolher, origem if escolher else "")
        return True

    def _origem_atual(self) -> str:
        item = self.arvore.currentItem()
        return (item.data(0, PAPEL_ORIGEM) or "") if item is not None else ""

    def _destino(self) -> str:
        """A biblioteca que se edita: a do objeto escolhido; o exemplo de fábrica vai para a do escritório."""
        return ORIGEM_PROJETO if self._origem_atual() == ORIGEM_PROJETO else ORIGEM_ESCRITORIO

    def _categoria_atual(self) -> str:
        d = self.definicao_atual()
        return next((i.categoria for i in self._biblioteca(self._origem_atual()).itens
                     if d is not None and i.definicao.nome == d.nome), "Gerais")

    def novo(self) -> bool:
        destino = self._destino()
        if self._erro(destino):
            return False
        from estructo_ui import volumetria_editor as ve
        resultado = ve.editar(None, "Gerais", self._biblioteca(destino).categorias, self)
        if resultado is None:
            return False
        nova = bp.copia(self._biblioteca(destino))
        item = bp.adicionar(nova, *resultado)
        return self._gravar(nova, item.definicao.nome, destino)

    def editar(self) -> bool:
        """Objeto do projeto ou do escritório: troca no lugar (mesmo nome ou nome novo livre). Exemplo de fábrica: vira
        um objeto novo do escritório (os exemplos não mudam)."""
        d, destino = self.definicao_atual(), self._destino()
        if d is None or self._erro(destino):
            return False
        from estructo_ui import volumetria_editor as ve
        resultado = ve.editar(d, self._categoria_atual(), self._biblioteca(destino).categorias or bp.CATEGORIAS_PADRAO,
                              self)
        if resultado is None:
            return False
        nova = bp.copia(self._biblioteca(destino))
        if self._origem_atual() == destino:
            bp.remover(nova, d.nome)
        item = bp.adicionar(nova, *resultado)
        return self._gravar(nova, item.definicao.nome, destino)

    def apagar(self, confirmar: bool = True) -> bool:
        d, origem = self.definicao_atual(), self._origem_atual()
        if d is None or origem == ORIGEM_EXEMPLO or self._erro(origem):
            return False
        de_onde = "do projeto" if origem == ORIGEM_PROJETO else "da biblioteca do escritório"
        if confirmar and QMessageBox.question(self, "Apagar", f"Apagar {d.nome} {de_onde}?") \
                != QMessageBox.StandardButton.Yes:
            return False
        nova = bp.copia(self._biblioteca(origem))
        bp.remover(nova, d.nome)
        return self._gravar(nova, origem=origem)

    def copiar_para(self, destino: str) -> bool:
        """N.4e: copia o objeto escolhido para o projeto ou para o escritório. Se lá já existe um igual com o mesmo nome,
        só o escolhe; se é diferente, a cópia ganha sufixo."""
        d = self.definicao_atual()
        if d is None or destino == self._origem_atual() or self._erro(destino):
            return False
        existente = bp.procurar(self._biblioteca(destino), d.nome)
        if existente is not None and pm.para_json(existente) == pm.para_json(d):
            return self.selecionar(d.nome, destino)
        nova = bp.copia(self._biblioteca(destino))
        item = bp.adicionar(nova, d, self._categoria_atual())
        return self._gravar(nova, item.definicao.nome, destino)

    # --- importar --------------------------------------------------------------------------------------------------
    def importar(self, caminho: str | Path | None = None) -> list[str]:
        """Junta a biblioteca do arquivo à do escritório e grava; devolve os nomes como ficaram."""
        if not caminho:
            caminho, _ = QFileDialog.getOpenFileName(self, "Importar objetos paramétricos", str(self.caminho.parent),
                                                     f"Objetos paramétricos (*{bp.EXTENSAO});;JSON (*.json)")
            if not caminho:
                return []
        if self.erro_escritorio:
            return []
        try:
            if not Path(caminho).is_file():
                raise ValueError(f"{caminho} não existe")
            nova = bp.copia(self.escritorio)   # cópia: só troca se gravar
            nomes = bp.importar(nova, bp.abrir(caminho))
            bp.gravar(nova, self.caminho)
        except (ValueError, OSError) as erro:
            QMessageBox.warning(self, "Importar", f"Não foi possível importar: {erro}")
            return []
        self.escritorio = nova
        self._listar(nomes[0] if nomes else "")
        return nomes


def perguntar_parametrico(janela, pontos=None) -> pm.Insercao | None:
    """Abre a janela (gancho dos testes) e devolve o objeto escolhido com os valores e o ângulo, ou None."""
    dialogo = JanelaParametricos(caminho_da_biblioteca(janela.preferencias), janela, janela.projeto, janela._configurar,
                                 pontos)
    dialogo.exec()
    return dialogo.escolhido
