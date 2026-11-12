"""Janela dos objetos paramétricos de volumetria (N.4c2, PLANEJAMENTO 15.4).

Escolhe o objeto na biblioteca (os exemplos de fábrica e a biblioteca do escritório, na pasta das bibliotecas das
Preferências), mostra os parâmetros com os limites, aceita os valores e o ângulo e devolve a `Insercao` que o clique na
planta ou no 3D insere pelo comando de domínio `inserir_parametrico`. "Importar…" junta outra biblioteca à do
escritório e grava (estructo.modelo.biblioteca_parametrica). Os valores aceitam vírgula decimal e expressões simples.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
                               QTableWidget, QTableWidgetItem, QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from estructo.geometria import volumetria as gv
from estructo.modelo import biblioteca_parametrica as bp
from estructo.modelo import parametricos as pm

NOME_ARQUIVO = "objetos-parametricos" + bp.EXTENSAO
ORIGEM_EXEMPLO, ORIGEM_ESCRITORIO = "Exemplo", "Escritório"


def _num(v: float) -> str:
    return f"{v:.6g}".replace(".", ",")


def caminho_da_biblioteca(preferencias) -> Path:
    """A biblioteca do escritório fica na pasta das bibliotecas (Configurações); sem pasta, na de recuperação do
    usuário (como os detalhes típicos, J.20)."""
    pasta = getattr(preferencias, "pasta_bibliotecas", "") or preferencias.pasta_recuperacao_efetiva()
    return Path(pasta) / NOME_ARQUIVO


class JanelaParametricos(QDialog):
    def __init__(self, caminho: str | Path, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Objetos paramétricos")
        self.setObjectName("janelaParametricos")
        self.resize(860, 520)
        self.caminho = Path(caminho)
        self.escolhido: pm.Insercao | None = None
        self.exemplos = bp.exemplos()
        try:
            self.escritorio = bp.abrir(self.caminho)
            self.erro_escritorio = ""
        except (bp.ArquivoInvalido, OSError) as erro:          # não grava por cima de um arquivo que não abriu
            self.escritorio = bp.BibliotecaParametrica()
            self.erro_escritorio = f"A biblioteca do escritório não abriu ({erro}); só os exemplos estão na lista."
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
                ("Novo", "novoParametrico", self.novo, "Cria um objeto na biblioteca do escritório"),
                ("Editar", "editarParametrico", self.editar,
                 "Edita o objeto do escritório; o exemplo de fábrica é copiado para o escritório e editado"),
                ("Apagar", "apagarParametrico", self.apagar, "Apaga o objeto da biblioteca do escritório")):
            b = QPushButton(texto)
            b.setObjectName(nome)
            b.setToolTip(dica)
            b.clicked.connect(lambda _c=False, a=acao: a())
            b.setEnabled(not self.erro_escritorio)
            self.botoes_edicao[texto] = b
            edicao.addWidget(b)
        esq.addLayout(edicao)
        esq.addWidget(importar)
        linha.addLayout(esq, 2)

        dir_ = QVBoxLayout()
        self.titulo = QLabel("")
        self.titulo.setObjectName("tituloParametrico")
        self.descricao = QLabel("")
        self.descricao.setWordWrap(True)
        dir_.addWidget(self.titulo)
        dir_.addWidget(self.descricao)
        self.tabela = QTableWidget(0, 4)
        self.tabela.setObjectName("parametrosParametrico")
        self.tabela.setHorizontalHeaderLabels(["Parâmetro", "Valor", "Limites", "Descrição"])
        self.tabela.horizontalHeader().setStretchLastSection(True)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.itemChanged.connect(lambda _i: self._conferir())
        dir_.addWidget(self.tabela, 1)
        angulo = QHBoxLayout()
        angulo.addWidget(QLabel("Ângulo (°)"))
        self.angulo = QLineEdit("0")
        self.angulo.setObjectName("anguloParametrico")
        self.angulo.textChanged.connect(lambda _t: self._conferir())
        angulo.addWidget(self.angulo)
        angulo.addStretch(1)
        dir_.addLayout(angulo)
        self.aviso = QLabel(self.erro_escritorio)
        self.aviso.setObjectName("avisoParametricos")
        self.aviso.setWordWrap(True)
        self.aviso.setVisible(bool(self.erro_escritorio))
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
        self._listar()

    # --- lista ---------------------------------------------------------------------------------------------------
    def _listar(self, escolher: str = "") -> None:
        self.arvore.clear()
        primeiro = alvo = None
        for origem, bib in ((ORIGEM_ESCRITORIO, self.escritorio), (ORIGEM_EXEMPLO, self.exemplos)):
            if not bib.itens:
                continue
            raiz = QTreeWidgetItem([f"{origem}" if origem == ORIGEM_ESCRITORIO else "Exemplos de fábrica"])
            self.arvore.addTopLevelItem(raiz)
            for categoria in bib.categorias:
                defs = bp.da_categoria(bib, categoria)
                if not defs:
                    continue
                pasta = QTreeWidgetItem([categoria])
                raiz.addChild(pasta)
                for d in defs:
                    item = QTreeWidgetItem([d.nome])
                    item.setData(0, Qt.UserRole, (origem, d.nome))
                    pasta.addChild(item)
                    primeiro = primeiro or item
                    if alvo is None and escolher and d.nome == escolher:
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
        return bp.procurar(self.escritorio if origem == ORIGEM_ESCRITORIO else self.exemplos, nome)

    def selecionar(self, nome: str) -> bool:
        """Escolhe o objeto pelo nome (gancho dos testes e da busca)."""
        for item in self._itens():
            if item.data(0, Qt.UserRole)[1] == nome:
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
                for c, texto in enumerate((p.nome, _num(p.valor), limites.strip(" a"), p.descricao)):
                    cel = QTableWidgetItem(texto)
                    if c != 1:
                        cel.setFlags(cel.flags() & ~Qt.ItemIsEditable)
                    self.tabela.setItem(r, c, cel)
        self.tabela.blockSignals(False)
        if hasattr(self, "botoes_edicao"):
            livre = not self.erro_escritorio
            self.botoes_edicao["Editar"].setEnabled(livre and d is not None)
            self.botoes_edicao["Apagar"].setEnabled(livre and self._origem_atual() == ORIGEM_ESCRITORIO)
        self._conferir()

    # --- valores ---------------------------------------------------------------------------------------------------
    def valores(self) -> dict[str, float]:
        """Os valores da tabela (ValueError com o parâmetro se um não lê)."""
        saida = {}
        for r in range(self.tabela.rowCount()):
            nome, texto = self.tabela.item(r, 0).text(), self.tabela.item(r, 1).text()
            try:
                saida[nome] = pm.avaliar(texto, {})
            except ValueError as erro:
                raise ValueError(f"{nome}: {erro}") from erro
        return saida

    def _conferir(self) -> list | None:
        """Monta os sólidos com os valores da tela; mostra o volume ou o motivo, e liga o Inserir só se monta."""
        d = self.definicao_atual()
        objetos = None
        if d is None:
            texto = ""
        else:
            try:
                angulo = math.radians(pm.avaliar(self.angulo.text(), {}))
                objetos = pm.instanciar(d, self.valores(), angulo=angulo)
                volume = sum(gv.volume(o) for o in objetos)
                texto = f"{len(objetos)} sólidos, volume {_num(round(volume, 4))} m³ (não estrutural)"
            except ValueError as erro:
                texto = f"Não monta: {erro}"
        self.resumo.setText(texto)
        self.botao_inserir.setEnabled(objetos is not None)
        return objetos

    def inserir(self) -> bool:
        d = self.definicao_atual()
        if d is None or self._conferir() is None:
            return False
        self.escolhido = pm.Insercao(pm.para_json(d), self.valores(), math.radians(pm.avaliar(self.angulo.text(), {})))
        self.accept()
        return True

    # --- importar --------------------------------------------------------------------------------------------------
    # --- editar (N.4c3) ----------------------------------------------------------------------------------------------
    def _gravar(self, nova: bp.BibliotecaParametrica, escolher: str = "") -> bool:
        """Grava a biblioteca nova do escritório e só então troca a da janela."""
        try:
            bp.gravar(nova, self.caminho)
        except (ValueError, OSError) as erro:
            QMessageBox.warning(self, "Objetos paramétricos", f"Não foi possível gravar: {erro}")
            return False
        self.escritorio = nova
        self._listar(escolher)
        return True

    def _copia_do_escritorio(self) -> bp.BibliotecaParametrica:
        return bp.de_dados(json.loads(json.dumps(_dados(self.escritorio))))

    def _origem_atual(self) -> str:
        item = self.arvore.currentItem()
        dado = item.data(0, Qt.UserRole) if item is not None else None
        return dado[0] if dado else ""

    def _categoria_atual(self) -> str:
        d = self.definicao_atual()
        bib = self.escritorio if self._origem_atual() == ORIGEM_ESCRITORIO else self.exemplos
        return next((i.categoria for i in bib.itens if d is not None and i.definicao.nome == d.nome), "Gerais")

    def novo(self) -> bool:
        if self.erro_escritorio:
            return False
        from estructo_ui import volumetria_editor as ve
        resultado = ve.editar(None, "Gerais", self.escritorio.categorias, self)
        if resultado is None:
            return False
        nova = self._copia_do_escritorio()
        item = bp.adicionar(nova, *resultado)
        return self._gravar(nova, item.definicao.nome)

    def editar(self) -> bool:
        """Objeto do escritório: troca no lugar (mesmo nome ou nome novo livre). Exemplo de fábrica: vira um objeto
        novo do escritório (os exemplos não mudam)."""
        d = self.definicao_atual()
        if d is None or self.erro_escritorio:
            return False
        from estructo_ui import volumetria_editor as ve
        resultado = ve.editar(d, self._categoria_atual(), self.escritorio.categorias or bp.CATEGORIAS_PADRAO, self)
        if resultado is None:
            return False
        nova = self._copia_do_escritorio()
        if self._origem_atual() == ORIGEM_ESCRITORIO:
            bp.remover(nova, d.nome)
        item = bp.adicionar(nova, *resultado)
        return self._gravar(nova, item.definicao.nome)

    def apagar(self, confirmar: bool = True) -> bool:
        d = self.definicao_atual()
        if d is None or self._origem_atual() != ORIGEM_ESCRITORIO or self.erro_escritorio:
            return False
        if confirmar and QMessageBox.question(self, "Apagar", f"Apagar {d.nome} da biblioteca do escritório?") \
                != QMessageBox.StandardButton.Yes:
            return False
        nova = self._copia_do_escritorio()
        bp.remover(nova, d.nome)
        return self._gravar(nova)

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
            nova = bp.de_dados(json.loads(json.dumps(_dados(self.escritorio))))   # cópia: só troca se gravar
            nomes = bp.importar(nova, bp.abrir(caminho))
            bp.gravar(nova, self.caminho)
        except (ValueError, OSError) as erro:
            QMessageBox.warning(self, "Importar", f"Não foi possível importar: {erro}")
            return []
        self.escritorio = nova
        self._listar(nomes[0] if nomes else "")
        return nomes


def _dados(bib: bp.BibliotecaParametrica) -> dict:
    return {"formato": bp.FORMATO, "versao_formato": bp.VERSAO_FORMATO, "categorias": list(bib.categorias),
            "itens": [{"categoria": i.categoria, "definicao": pm.para_json(i.definicao)} for i in bib.itens]}


def perguntar_parametrico(janela) -> pm.Insercao | None:
    """Abre a janela (gancho dos testes) e devolve o objeto escolhido com os valores e o ângulo, ou None."""
    dialogo = JanelaParametricos(caminho_da_biblioteca(janela.preferencias), janela)
    dialogo.exec()
    return dialogo.escolhido
