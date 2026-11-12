"""Editor de detalhe típico (P.2b, ADR-0007): abre um detalhe da biblioteca no documento de desenho, edita com as
ferramentas do núcleo 2D (Linha, Polilinha, Mover...) e grava de volta na biblioteca no mesmo lugar.

O desfazer vale até fechar a janela (o histórico é o do documento); Salvar grava a biblioteca na hora, como as outras
mudanças da janela Detalhes típicos. Os níveis do detalhe vão junto (D-137)."""
from __future__ import annotations

import copy
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QDialog, QHBoxLayout, QInputDialog, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton, QToolButton,
                               QVBoxLayout)

from estructo.desenho import comandos_documento as cd
from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import documento as dd
from estructo.desenho import ferramentas_documento as fd
from estructo_ui.desenho2d.documento_vista import VistaDocumento

BOTOES_DESENHO = ("Linha", "Polilinha", "Retângulo", "Círculo", "Arco", "Texto")
BOTOES_EDICAO = ("Mover", "Copiar", "Rodar", "Espelhar", "Escalar")
BOTOES_FERRO = ("Ferro reto", "Estribo", "Grampo", "Ferro genérico", "Faixa",      # P.3d3
                "Tabela de ferros", "Resumo de aço")                                # P.3g2
OPCOES_FERRO = ("bitola", "aco", "marca", "quantidade", "gancho_inicio", "gancho_fim", "lado", "gancho", "espacamento",
                "pino")


class JanelaEditorDetalhe(QDialog):
    def __init__(self, biblioteca: dt.BibliotecaDetalhes, caminho: str | Path, detalhe: dt.DetalheTipico,
                 parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("editorDetalhe")
        self.resize(1100, 720)
        self.biblioteca = biblioteca
        self.caminho = Path(caminho)
        self.original = detalhe
        self.alterado = False
        self.salvo: dt.DetalheTipico | None = None
        coluna = QVBoxLayout(self)

        topo = QHBoxLayout()
        topo.addWidget(QLabel("Nome"))
        self.nome = QLineEdit(detalhe.nome)
        self.nome.setObjectName("nomeDetalheEditado")
        self.nome.editingFinished.connect(self._renomear)
        topo.addWidget(self.nome, 1)
        topo.addWidget(QLabel(f"{detalhe.categoria}, escala 1:{detalhe.escala}"))
        topo.addWidget(QLabel("Nível"))
        self.nivel = QComboBox()
        self.nivel.setObjectName("nivelCorrente")
        self.nivel.setToolTip("Nível em que as ferramentas desenham")
        self.nivel.currentIndexChanged.connect(self._trocar_nivel)
        topo.addWidget(self.nivel)
        # P.2b2: níveis por comando de documento (desfazer)
        self.ver_nivel = QCheckBox("Visível")
        self.ver_nivel.setObjectName("nivelVisivel")
        self.ver_nivel.clicked.connect(lambda v: self._comando_nivel(cd.definir_nivel, visivel=v))
        self.travar_nivel = QCheckBox("Travado")
        self.travar_nivel.setObjectName("nivelTravado")
        self.travar_nivel.clicked.connect(lambda v: self._comando_nivel(cd.definir_nivel, travado=v))
        topo.addWidget(self.ver_nivel)
        topo.addWidget(self.travar_nivel)
        for texto, nome, acao in (("Novo nível", "novoNivel", self.novo_nivel),
                                  ("Renomear", "renomearNivel", self.renomear_nivel),
                                  ("Apagar", "apagarNivel", lambda: self._comando_nivel(cd.apagar_nivel)),
                                  ("Levar ao nível", "levarAoNivel", self.levar_ao_nivel)):
            b = QPushButton(texto)
            b.setObjectName(nome)
            b.clicked.connect(acao)
            topo.addWidget(b)
        coluna.addLayout(topo)

        barra = QHBoxLayout()
        self.botoes: dict[str, QToolButton] = {}
        self.grupo = QButtonGroup(self)
        self.grupo.setExclusive(True)
        sel = QToolButton()                        # QToolButton: o tema marca o comando em curso (:checked)
        sel.setText("Selecionar")
        sel.setObjectName("ferramentaSelecionar")
        sel.setCheckable(True)
        sel.setChecked(True)
        sel.clicked.connect(lambda: self.vista.ativar_selecionar())
        barra.addWidget(sel)
        self.grupo.addButton(sel)
        self.botao_selecionar = sel
        for nome in (*BOTOES_DESENHO, *BOTOES_EDICAO):
            b = QToolButton()
            b.setText(nome)
            b.setObjectName(f"ferramenta{nome}")
            b.setCheckable(True)                   # o botão do comando em curso fica marcado
            b.clicked.connect(lambda _c=False, n=nome: self.usar(n))
            barra.addWidget(b)
            self.grupo.addButton(b)
            self.botoes[nome] = b
        barra.addStretch(1)
        for texto, nome, acao in (("Desfazer", "desfazerDetalhe", lambda: self.vista.desfazer()),
                                  ("Refazer", "refazerDetalhe", lambda: self.vista.refazer()),
                                  ("Enquadrar", "enquadrarDetalhe", lambda: self.vista.enquadrar())):
            b = QPushButton(texto)
            b.setObjectName(nome)
            b.clicked.connect(acao)
            barra.addWidget(b)
        coluna.addLayout(barra)
        # P.3d3: ferros (as ferramentas usam as opções da janela do ferro)
        self.opcoes_ferro = {"bitola": 10.0, "aco": "50A", "marca": None, "quantidade": 1, "gancho_inicio": None,
                             "gancho_fim": None, "lado": 1, "gancho": 135, "espacamento": 0.15, "pino": None}
        barra_ferro = QHBoxLayout()
        barra_ferro.addWidget(QLabel("Ferros"))
        for nome in BOTOES_FERRO:
            b = QToolButton()
            b.setText(nome)
            b.setObjectName("ferramenta" + nome.replace(" ", "").replace("é", "e"))
            b.setCheckable(True)
            b.clicked.connect(lambda _c=False, n=nome: self.usar(n))
            barra_ferro.addWidget(b)
            self.grupo.addButton(b)
            self.botoes[nome] = b
        for texto, nome, acao in (("Linha em ferro", "linhaEmFerro", self.linha_em_ferro),
                                  ("Renumerar…", "renumerarFerros", self.renumerar_ferros),
                                  ("Opções do ferro…", "opcoesFerro", self.escolher_opcoes_ferro),
                                  ("Editar ferro…", "editarFerro", self.editar_ferro)):
            b = QPushButton(texto)
            b.setObjectName(nome)
            b.clicked.connect(acao)
            barra_ferro.addWidget(b)
        barra_ferro.addStretch(1)
        coluna.addLayout(barra_ferro)

        self.vista = VistaDocumento(dd.de_detalhe(detalhe))
        self.vista.setObjectName("vistaEditorDetalhe")
        self.vista.documentoMudou.connect(self._marcar)
        self.vista.documentoMudou.connect(self._listar_niveis)
        self.vista.documentoMudou.connect(lambda: self.nome.setText(self.vista.doc.nome))   # desfazer volta o nome
        self.vista.pedidoMudou.connect(self._mostrar_pedido)
        self.vista.comandoRecusado.connect(lambda m: self.mensagem.setText(m))
        # P.3g3: conferência contínua dos ferros ao lado do desenho, refeita a cada mudança do documento
        meio = QHBoxLayout()
        meio.addWidget(self.vista, 1)
        lateral = QVBoxLayout()
        self.titulo_conferencia = QLabel("Conferência")
        self.titulo_conferencia.setObjectName("tituloConferencia")
        lateral.addWidget(self.titulo_conferencia)
        self.conferencia = QListWidget()
        self.conferencia.setObjectName("conferenciaFerros")
        self.conferencia.setWordWrap(True)
        self.conferencia.setMaximumWidth(280)
        self.conferencia.itemClicked.connect(self._selecionar_aviso)
        lateral.addWidget(self.conferencia, 1)
        meio.addLayout(lateral)
        coluna.addLayout(meio, 1)
        self.vista.documentoMudou.connect(self._conferir)

        self.pedido = QLabel("Selecionar")
        self.pedido.setObjectName("pedidoComando")
        coluna.addWidget(self.pedido)
        self.mensagem = QLabel("")
        self.mensagem.setObjectName("mensagemEditorDetalhe")
        self.mensagem.setWordWrap(True)
        coluna.addWidget(self.mensagem)
        rodape = QHBoxLayout()
        exportar = QPushButton("Exportar DXF…")             # P.5a
        exportar.setObjectName("exportarDxf")
        exportar.clicked.connect(self.exportar_dxf)
        rodape.addWidget(exportar)
        rodape.addStretch(1)
        self.botao_salvar = QPushButton("Salvar na biblioteca")
        self.botao_salvar.setObjectName("salvarDetalhe")
        self.botao_salvar.clicked.connect(self.salvar)
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.reject)
        rodape.addWidget(self.botao_salvar)
        rodape.addWidget(fechar)
        coluna.addLayout(rodape)
        self._listar_niveis()
        self._conferir()
        self._titulo()
        self.vista.enquadrar()

    # --- conferência (P.3g3) --------------------------------------------------------------------------------------
    def _conferir(self) -> None:
        """Refaz a lista de avisos dos ferros (`relacao_ferros.conferir`); cada item guarda os objetos apontados."""
        from estructo.desenho.relacao_ferros import conferir
        avisos = conferir(self.vista.doc)
        self.conferencia.clear()
        for a in avisos:
            item = QListWidgetItem(a.mensagem)
            item.setData(Qt.ItemDataRole.UserRole, list(a.ids))
            item.setToolTip(a.codigo)
            self.conferencia.addItem(item)
        self.titulo_conferencia.setText(f"Conferência ({len(avisos)})" if avisos else "Conferência: sem avisos")

    def _selecionar_aviso(self, item: QListWidgetItem) -> None:
        ids = [k for k in item.data(Qt.ItemDataRole.UserRole) or [] if any(o.id == k for o in self.vista.doc.objetos)]
        self.vista.selecionar(ids)

    # --- ganchos dos testes --------------------------------------------------------------------------------------
    def perguntar_texto(self, titulo: str, atual: str = "") -> str | None:
        texto, ok = QInputDialog.getText(self, titulo, "Texto:", text=atual)
        return texto if ok and texto.strip() else None

    def perguntar_ferro(self, valores: dict, edicao: bool = False, ganchos_no_eixo: bool = False) -> dict | None:
        from estructo_ui.janelas.ferro import JanelaFerro
        janela = JanelaFerro(valores, edicao, self, ganchos_no_eixo=ganchos_no_eixo)
        return janela.valores() if janela.exec() == QDialog.DialogCode.Accepted else None

    def perguntar_renumeracao(self, proposta, descricoes) -> list | None:
        from estructo_ui.janelas.renumerar_ferros import JanelaRenumerarFerros
        janela = JanelaRenumerarFerros(proposta, descricoes, self)
        return janela.escolhidos() if janela.exec() == QDialog.DialogCode.Accepted else None

    def confirmar(self, texto: str) -> bool:
        return QMessageBox.question(self, "Editor de detalhe", texto) == QMessageBox.StandardButton.Yes

    # --- estado ----------------------------------------------------------------------------------------------------
    def _titulo(self) -> None:
        self.setWindowTitle(f"Editor de detalhe — {self.vista.doc.nome}"
                            + (" *" if self.alterado else ""))

    def _marcar(self) -> None:
        self.alterado = True
        self._titulo()

    def _renomear(self) -> bool:
        """O nome entra pelo histórico ao sair do campo (P.2b2); vazio é recusado e o campo volta."""
        if self.nome.text().strip() == self.vista.doc.nome:
            return True
        if not self.vista.comando_documento(cd.renomear_documento, self.nome.text()):
            self.nome.setText(self.vista.doc.nome)
            return False
        self._titulo()
        return True

    def _mostrar_pedido(self, texto: str) -> None:
        nome = self.vista.ferramenta.nome if self.vista.ferramenta is not None else ""
        (self.botoes.get(nome) or self.botao_selecionar).setChecked(True)
        self.pedido.setText(f"{nome}: {texto}" if texto else "Selecionar")
        if texto:
            self.mensagem.clear()

    def _listar_niveis(self) -> None:
        escolhido = self.nivel.currentData()
        self.nivel.blockSignals(True)
        self.nivel.clear()
        for n in self.vista.doc.niveis:
            marcas = ("" if n.visivel else " (escondido)") + (" (travado)" if n.travado else "")
            self.nivel.addItem(f"{n.numero} — {n.nome}{marcas}", n.numero)
        k = self.nivel.findData(escolhido if self.vista.doc.nivel(escolhido or -1) else self.vista.nivel_corrente())
        self.nivel.setCurrentIndex(max(k, 0))
        self.nivel.blockSignals(False)
        self._trocar_nivel(self.nivel.currentIndex())

    def _trocar_nivel(self, _k: int) -> None:
        """O nível escolhido é o corrente das ferramentas; as caixas mostram se está visível e travado."""
        numero = self.nivel.currentData()
        n = self.vista.doc.nivel(numero) if numero is not None else None
        if n is None:
            return
        self.vista.nivel_atual = numero
        self.ver_nivel.setChecked(n.visivel)
        self.travar_nivel.setChecked(n.travado)

    def _comando_nivel(self, planejar, *args, **kwargs) -> bool:
        numero = self.nivel.currentData()
        if numero is None:
            return False
        feito = self.vista.comando_documento(planejar, numero, *args, **kwargs)
        if not feito:
            self._trocar_nivel(self.nivel.currentIndex())        # recusado: as caixas voltam ao estado do nível
        return feito

    def novo_nivel(self) -> bool:
        nome = self.perguntar_texto("Nome do nível novo")
        if nome is None or not self.vista.comando_documento(cd.criar_nivel, nome):
            return False
        self.nivel.setCurrentIndex(self.nivel.count() - 1)        # o novo vira o corrente
        return True

    def renomear_nivel(self) -> bool:
        n = self.vista.doc.nivel(self.nivel.currentData() if self.nivel.currentData() is not None else -1)
        nome = self.perguntar_texto("Renomear nível", n.nome) if n is not None else None
        return nome is not None and self._comando_nivel(cd.renomear_nivel, nome)

    def levar_ao_nivel(self) -> bool:
        """A seleção vai para o nível escolhido (comando Levar ao nível, com desfazer)."""
        numero = self.nivel.currentData()
        return numero is not None and self.vista.comando(cd.trocar_nivel, numero)

    # --- ações -----------------------------------------------------------------------------------------------------
    def usar(self, nome: str) -> bool:
        """Liga a ferramenta (o Texto pergunta o texto antes do ponto)."""
        opcoes = {}
        if nome == "Texto":
            texto = self.perguntar_texto("Texto")
            if texto is None:
                self.botao_selecionar.setChecked(True)
                return False
            opcoes["texto"] = texto
        if nome in BOTOES_FERRO:
            opcoes.update({k: v for k, v in self.opcoes_ferro.items() if k in OPCOES_FERRO})
        if nome not in fd.FERRAMENTAS:
            return False
        self.vista.setFocus()
        if not self.vista.iniciar_ferramenta(nome, **opcoes):
            self.botao_selecionar.setChecked(True)
            return False
        return True

    def escolher_opcoes_ferro(self) -> bool:
        """Opções com que as ferramentas do ferro criam (valem até fechar a janela)."""
        novas = self.perguntar_ferro(dict(self.opcoes_ferro))
        if novas is None:
            return False
        self.opcoes_ferro.update(novas)
        return True

    def renumerar_ferros(self) -> bool:
        """P.3f: prévia da renumeração; os marcados mudam pelo comando (um Ctrl+Z volta)."""
        from estructo.desenho.ferro_desenho import texto_chamada
        prop = cd.proposta_renumeracao(self.vista.doc)
        if not any(p.atual != p.nova for p in prop):
            self.mensagem.setText("Os ferros já estão numerados" if prop else "Não há ferros para renumerar")
            return False
        descricoes = {o.id: texto_chamada(o.ferro) for o in self.vista.doc.objetos if o.ferro is not None}
        ids = self.perguntar_renumeracao(prop, descricoes)
        if not ids:
            return False
        return self.vista.comando_documento(cd.renumerar_ferros, ids)

    def linha_em_ferro(self) -> bool:
        """P.3e: as linhas e polilinhas selecionadas viram ferros com as opções do ferro (comando com desfazer)."""
        o = self.opcoes_ferro
        return self.vista.comando(cd.linha_em_ferro, bitola=o["bitola"], aco=o["aco"], quantidade=o["quantidade"],
                                  pino=o["pino"])

    def editar_ferro(self) -> bool:
        """O ferro selecionado (um só) na janela do ferro; as mudanças vão pelo comando `editar_ferro` (desfazer)."""
        sel = [o for o in self.vista.doc.objetos if o.id in set(self.vista.selecionados) and o.ferro is not None]
        if len(self.vista.selecionados) != 1 or len(sel) != 1:
            self.mensagem.setText("Selecione um ferro só para editar")
            return False
        f = sel[0].ferro
        valores = {"bitola": f.bitola, "aco": f.aco, "marca": f.marca, "quantidade": f.quantidade, "pino": f.pino,
                   "espacamento": f.faixa[2] if f.faixa is not None else 0.15}
        novos = self.perguntar_ferro(valores, edicao=True, ganchos_no_eixo=f.ganchos_no_eixo)
        if novos is None:
            return False
        campos = {k: novos[k] for k in ("bitola", "aco", "quantidade", "pino")}
        campos["marca"] = novos["marca"] or f.marca
        # D-153: a faixa com quantidade fixa (4º elemento) só volta à conta teto(L/s) + 1 se o espaçamento mudar
        if f.faixa is not None and abs(novos["espacamento"] - f.faixa[2]) > 1e-9:
            campos["faixa"] = [f.faixa[0], f.faixa[1], novos["espacamento"]]
        return self.vista.comando_documento(cd.editar_ferro, sel[0].id, **campos)

    def perguntar_destino_dxf(self) -> str | None:
        from PySide6.QtWidgets import QFileDialog
        sugestao = str(self.caminho.parent / f"{self.vista.doc.nome or 'detalhe'}.dxf")
        caminho, _ = QFileDialog.getSaveFileName(self, "Exportar DXF", sugestao, "Desenho DXF (*.dxf)")
        return caminho or None

    def exportar_dxf(self) -> bool:
        """P.5a: o documento em DXF por níveis (cm), com a identidade de cada objeto para reabrir com os ferros."""
        from estructo.desenho import dxf_documento as dx
        self.vista.ativar_selecionar()
        caminho = self.perguntar_destino_dxf()
        if not caminho:
            return False
        try:
            _dxf, rel = dx.exportar(self.vista.doc, caminho)
        except (OSError, ValueError) as erro:
            self.mensagem.setText(f"Não foi possível exportar: {erro}")
            return False
        self.mensagem.setText(f"DXF gravado em {caminho}. {rel.resumo()}")
        return True

    def salvar(self) -> bool:
        """Grava o detalhe editado no lugar do original (mesmo id e categoria); a biblioteca vai para o disco na hora.
        Falhou a gravação: a biblioteca volta como estava."""
        self.vista.ativar_selecionar()
        doc = self.vista.doc
        if not self._renomear():                                  # o nome ainda no campo (P.2b2)
            self.mensagem.setText(f"Não foi possível salvar: {self.mensagem.text()}")
            return False
        try:
            novo = dd.para_detalhe(doc, self.original.categoria, self.original.descricao)
        except dd.DocumentoInvalido as erro:
            self.mensagem.setText(f"Não foi possível salvar: {erro}")
            return False
        antes = list(self.biblioteca.detalhes), list(self.biblioteca.categorias)
        try:
            dt.substituir(self.biblioteca, novo)
            dt.gravar(self.biblioteca, self.caminho)
        except (OSError, ValueError) as erro:
            self.biblioteca.detalhes[:], self.biblioteca.categorias[:] = antes
            self.mensagem.setText(f"Não foi possível salvar: {erro}")
            return False
        self.salvo = copy.deepcopy(novo)
        self.alterado = False
        self._titulo()
        self.mensagem.setText(f"{novo.nome} gravado na biblioteca")
        return True

    def reject(self) -> None:  # noqa: D401
        """Fechar: com mudança não salva, pergunta antes de descartar."""
        if self.alterado and not self.confirmar("Descartar as mudanças não salvas do detalhe?"):
            return
        super().reject()
