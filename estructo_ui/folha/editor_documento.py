"""P.7c: o documento de desenho do projeto aberto pelo duplo clique numa vista da folha.

A janela edita uma cópia na vista do editor gráfico (`VistaDocumento`, com o desfazer dela); OK devolve a cópia e a
janela principal grava a mudança no projeto por um comando de domínio. P.7j (DOC-17): «Salvar e verificar» grava e
marca o detalhe como verificado e detalhado; o verificado mostra o cadeado (DOC-22) e a edição segue normal, com o
aviso ao salvar. P.4e2: «Ferros em 3D» abre os ferros do documento na vista 3D com o menu de avisos de colisão; a
seleção vai e volta entre as duas vistas e a proposta aceita entra como comando do documento (desfazer do editor).
P.3h: as mesmas barras de edição do editor de detalhe típico (níveis, desenho e edição, ferros, conferência), para
editar o detalhe gerado do pilar, do bloco ou da sapata com desfazer e a tabela refeita a cada mudança.
"""
from __future__ import annotations

import copy

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QComboBox,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from estructo_ui.desenho2d.documento_vista import VistaDocumento
from estructo_ui.folha.arquivo_editor import ArquivoEditor
from estructo_ui.folha.edicao_documento import EdicaoDocumento


def tipo_igualavel(doc) -> str | None:
    """O tipo do «Detalhar elementos» («blocos», «sapatas», «pilares») do detalhe que tem o botão «Igualar elementos
    similares»; None nos demais (pedido de 21/11/2026: sapatas, blocos e pilares)."""
    from estructo.aplicacoes.igualar import TIPO_DO_DETALHE
    a = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    return TIPO_DO_DETALHE.get(a.get("tipo"))


def elementos_da_grelha(doc) -> list[str]:
    """Os elementos da grelha do pavimento que o detalhe arma (lajes da planta, a viga), para o botão «Grelha e
    esforços» (pedido do Eng. Rodrigo, 22/11/2026); vazio nos detalhes que não vêm da grelha (fundações, pilares)."""
    a = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    if a.get("tipo") == "laje":
        return [str(i) for i in a.get("lajes", ())]
    if a.get("tipo") == "viga" and a.get("viga_id"):
        return [str(a["viga_id"])]
    return []


def pavimento_dos_elementos(edificio, ids) -> str | None:
    """O pavimento do edifício que tem as lajes ou vigas `ids` (o primeiro que tiver alguma)."""
    for pav in edificio.pavimentos:
        if any(e.id in ids for e in [*pav.lajes, *pav.vigas]):
            return pav.id
    return None


def _para_frente(janela) -> None:
    """Traz a janela para a frente e lhe dá o foco: restaura se estiver minimizada, sobe acima das irmãs e ativa."""
    if janela.isMinimized():
        janela.showNormal()
    janela.raise_()
    janela.activateWindow()


class JanelaDocumentoProjeto(ArquivoEditor, EdicaoDocumento, QDialog):
    TITULO_CONFIRMAR = "Detalhe do elemento"
    VISTA = VistaDocumento                       # o editor das peças metálicas (MET.30) tem a dele

    def __init__(self, doc, parent=None, projeto=None, edificio=None, rascunho: bool = False) -> None:
        super().__init__(parent)
        self.projeto, self.edificio = projeto, edificio
        # menu Arquivo (23/11/2026): o desenho novo fica em rascunho, fora do projeto, até ser salvo com pavimento e pasta
        self.rascunho = rascunho
        self.setObjectName("janelaDocumentoProjeto")
        self.setWindowTitle(f"{doc.nome} — " + ("rascunho (não salvo)" if rascunho else "documento do projeto"))
        self.resize(1280, 800)
        # Eng. Rodrigo, 23/11/2026: o editor de armaduras abre maximizado, como uma janela completa (mais área útil)
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint, True)
        self.setWindowFlag(Qt.WindowType.WindowMinimizeButtonHint, True)
        self.setWindowState(self.windowState() | Qt.WindowState.WindowMaximized)
        self.original = doc
        coluna = QVBoxLayout(self)
        self.montar_menu_arquivo(coluna)                              # Arquivo: Novo, Abrir... (23/11/2026)
        estado = getattr(doc, "verificacao", "Gerada")
        cadeado = "🔒 " if estado == "Verificada" else ""
        self.estado = QLabel(f"{cadeado}{doc.nome}, escala 1:{doc.escala} • {estado}. As folhas que mostram este "
                             f"documento mudam junto ao gravar.")
        self.estado.setObjectName("estadoVerificacao")
        if estado == "Verificada":
            self.estado.setStyleSheet("color:#2E7D32; font-weight:600;")
        coluna.addWidget(self.estado)
        copia = copy.deepcopy(doc)
        if edificio is not None:            # CD.4: as tags vivas com a descrição atual (o modelo pode ter mudado fora)
            from estructo.desenho import tag_inteligente as ti
            ti.tags_vivas_no_documento(copia, edificio)
        self.vista = self.VISTA(copia)
        self.vista.setObjectName("vistaDocumentoProjeto")
        self.vista.edificio_perspectiva = edificio        # 28/11/2026: a imagem da perspectiva no fundo do editor
        self.vista.redesenhar()
        topo = QHBoxLayout()
        self.montar_edicao(coluna, topo)                              # P.3h: níveis, ferramentas, ferros, conferência
        # os níveis travados ao abrir (pedido de 23/11/2026) são estado do editor, não edição: a comparação parte deles
        self._niveis_ao_abrir = copy.deepcopy(self.vista.doc.niveis)
        # Eng. Rodrigo, 22/11/2026: na mesma janela, um seletor troca a planta do pavimento (positivas, negativas,
        # montagem da treliçada, punção/cisalhamento) sem abrir outro desenho; o que foi editado é gravado antes
        self.trocar_planta_pedido = None
        self.seletor_planta = None
        plantas = []
        if edificio is not None:
            from estructo.lajes.visualizar import plantas_do_pavimento
            plantas = plantas_do_pavimento(edificio, doc)
        if len(plantas) > 1:
            self.seletor_planta = QComboBox()
            self.seletor_planta.setObjectName("seletorPlanta")
            self.seletor_planta.setToolTip("Outra planta do mesmo pavimento, nesta janela (grava o que foi editado)")
            for rot, ident in plantas:
                self.seletor_planta.addItem(rot, ident)
            self.seletor_planta.setCurrentIndex(max(0, self.seletor_planta.findData(doc.id)))
            self.seletor_planta.activated.connect(lambda _i: self.trocar_planta())
            topo.insertWidget(0, self.seletor_planta)
            topo.insertWidget(0, QLabel("Planta"))
        self.montar_seletor_detalhe(topo)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.verificar_pedido = False
        self.botao_verificar = QPushButton("Salvar e verificar")
        self.botao_verificar.setObjectName("verificarDetalhe")
        self.botao_verificar.setToolTip("Grava e marca o detalhe como verificado e detalhado (cadeado na miniatura)")
        self.botao_verificar.setEnabled(estado != "Verificada")
        botoes.addButton(self.botao_verificar, QDialogButtonBox.ButtonRole.ActionRole)
        self.botao_3d = QPushButton("Ferros em 3D")
        self.botao_3d.setObjectName("ferrosEm3d")
        self.botao_3d.setToolTip("Mostra os ferros do desenho em 3D, com os avisos de colisão e a seleção ligada")
        self.botao_3d.clicked.connect(self.abrir_3d)
        botoes.addButton(self.botao_3d, QDialogButtonBox.ButtonRole.ActionRole)
        # Eng. Rodrigo, 21/11/2026: por padrão nada é igualado; o botão junta os blocos, sapatas ou pilares com a mesma
        # geometria e armação (até 5 por grupo) e os igualados ganham a tarja «Elemento IGUALADO»
        self.igualar_pedido = False
        self.tipo_estribo_pedido = None        # janela do estribo: o tipo novo (quem abriu troca e refaz)
        self.juntar_pedido = None              # «Juntar ferros»/«Agrupar» na viga: a edição (quem abriu refaz)
        self.edicao_do_pedido = None           # o que se desenhou para o `juntar_pedido`: volta se o modelo recusar
        self.grampo_pedido = None              # «Adicionar grampo» no pilar: (pilar, lance, pedido)
        self.furo_pedido = None
        self.corte_pedido = None
        self.protensao_pedido = None           # aba «Protensão»: ação do editor de cabos; quem abriu grava e refaz
        self.diagramas_pedido = False          # «Diagramas» da aba Protensão
        self.copiar_lance_pedido = None        # «Copiar lance»: (pilar, lance de destino, campos); quem abriu refaz
        self.alojamento_pedido = None          # «Escolher alojamento»: (pilar, lance, arranjo); quem abriu refaz               # «Adicionar corte»: {"s", "nome"}; quem abriu grava na viga e refaz
        self.furo_editado_pedido = None        # «Editar furo»: (id do furo, campos); quem abriu altera e refaz                # furo desenhado na elevação: (FuroViga, pavimento_id); quem abriu cria
        self.botao_igualar = QPushButton("Igualar elementos similares")
        self.botao_igualar.setObjectName("igualarSimilares")
        self.botao_igualar.setToolTip("Iguala os elementos deste tipo com a mesma geometria e a mesma armação (até 5 "
                                      "por detalhe); os igualados ficam com a tarja «Elemento IGUALADO»")
        self.botao_igualar.setVisible(tipo_igualavel(doc) is not None)
        self.botao_igualar.clicked.connect(self.igualar_similares)
        botoes.addButton(self.botao_igualar, QDialogButtonBox.ButtonRole.ActionRole)
        # Eng. Rodrigo, 22/11/2026: no editor de armaduras, ver a grelha do pavimento e os esforços em planta (o
        # visualizador de grelha, com o elemento do detalhe escolhido)
        self.botao_grelha = QPushButton("Grelha e esforços")
        self.botao_grelha.setObjectName("grelhaEsforcos")
        self.botao_grelha.setToolTip("Mostra a grelha do pavimento deste detalhe e os esforços em planta (momento, "
                                     "cortante, torçor, deslocamentos e reações por combinação)")
        self.botao_grelha.clicked.connect(self.abrir_grelha)
        botoes.addButton(self.botao_grelha, QDialogButtonBox.ButtonRole.ActionRole)
        # depois do addButton: a caixa de botões mostra o que recebe
        self.botao_grelha.setVisible(bool(elementos_da_grelha(doc)) and edificio is not None)
        # fatia 4 de lajes (22/11/2026): faixas de esforços sobre a planta do pavimento, como o editor de lajes do TQS
        self.botao_faixas = QPushButton("Faixas de esforços")
        self.botao_faixas.setObjectName("faixasEsforcos")
        self.botao_faixas.setToolTip("Faixas de esforços das lajes sobre a planta do pavimento (M, As, B100, d e a "
                                     "armadura), com as propriedades de cada faixa")
        self.botao_faixas.clicked.connect(self.abrir_faixas)
        botoes.addButton(self.botao_faixas, QDialogButtonBox.ButtonRole.ActionRole)
        self.botao_faixas.setVisible(self._e_laje(doc) and edificio is not None)
        self.janela_grelha = None
        self.janela_faixas = None
        self.janela_3d = None
        self.vista.selecaoMudou.connect(self._selecao_para_3d)        # uma ligação só, viva com a janela 3D ou não
        self.vista.documentoMudou.connect(self._documento_mudou_3d)
        self.botao_verificar.clicked.connect(self.salvar_e_verificar)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        coluna.addWidget(botoes)
        self._listar_niveis()
        self._conferir()

    def showEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        """O detalhe abre enquadrado (fatia da viga, 17/11/2026: antes abria pequeno no meio da área)."""
        super().showEvent(evento)
        if not getattr(self, "_enquadrado", False):
            self._enquadrado = True
            QTimer.singleShot(0, self.vista.enquadrar)

    def documento(self):
        return self.vista.doc

    def alterado(self) -> bool:
        return self.campos_alterados() != {}

    def campos_alterados(self) -> dict:
        """P.3h: o que a edição mudou no documento (objetos e níveis), para o comando de domínio da janela principal."""
        antes = {"objetos": self.original.objetos, "niveis": getattr(self, "_niveis_ao_abrir", self.original.niveis),
                 "multiplicador": getattr(self.original, "multiplicador", 1),   # multiplicador: 23/11/2026
                 "escala": self.original.escala}                     # escala do detalhe (23/11/2026 19h26)
        if self.refeitos:                             # MET.28b: a escala escolhida fica na aplicação
            antes["aplicacao"] = self.original.aplicacao
        if getattr(self, "descartar_pedido", False):             # «Não salvar» no menu Arquivo
            return {}
        campos = {c: getattr(self.vista.doc, c) for c in antes if getattr(self.vista.doc, c) != antes[c]}
        if "objetos" in campos and "niveis" not in campos:
            # revisão de 27/11/2026: o nível «Desenho do usuário» nasce no editor (estado de abertura, fora da
            # comparação); o desenhado nele ia gravado sem o nível e o modelo recusava («nível 255 não existe»)
            existentes = {n.numero for n in self.original.niveis}
            usados = {o.nivel for o in campos["objetos"]}
            novos = [copy.deepcopy(n) for n in self.vista.doc.niveis if n.numero in usados - existentes]
            for n in novos:
                n.travado = False
            if novos:
                campos["niveis"] = copy.deepcopy(self.original.niveis) + novos
        return campos

    def reject(self) -> None:
        """Cancelar com edição feita pergunta antes de descartar (P.3h: a janela agora edita de verdade)."""
        if self.rascunho:                                        # o rascunho fecha como o Arquivo > Fechar
            self.arquivo_fechar()
            return
        if self.alterado() and not self.confirmar("Descartar as mudanças feitas no detalhe?"):
            return
        super().reject()

    def accept(self) -> None:
        """O rascunho com desenho só entra no projeto com pavimento e pasta (menu Arquivo, 23/11/2026): OK, «Salvar e
        verificar» e os botões que fecham pedem o destino antes."""
        if (getattr(self, "rascunho", False) and self.salvar_pedido is None and self.salvar_como_pedido is None
                and not self.descartar_pedido and self.alterado()):
            destino = self.perguntar_destino("Salvar desenho")
            if destino is None:
                self._esquecer_pedidos()
                return
            self.salvar_pedido = destino
        if not self.descartar_pedido and self.alterado():        # P.15d2: como na janela da sapata
            from estructo.aplicacoes import conferencia_armadura as conf
            falhas = conf.avisos(conf.conferir_documento(self.vista.doc))
            if falhas and not self.confirmar("A armadura adotada está abaixo da calculada:\n\n" + "\n".join(falhas)
                                             + "\n\nGravar no projeto assim mesmo? O erro ARM-01 fica na Central de "
                                             "avisos."):
                self.mensagem.setText("Não foi gravado: armadura abaixo da calculada")
                self._esquecer_pedidos()
                return
        super().accept()

    def _esquecer_pedidos(self) -> None:
        """A janela continua aberta: o que se pediu ao fechar (outra planta, novo, salvar como, igualar...) não fica para o
        OK seguinte."""
        for nome in ("verificar_pedido", "igualar_pedido", "reabrir_pedido", "descartar_pedido", "diagramas_pedido"):
            setattr(self, nome, False)
        for nome in ("novo_pedido", "abrir_pedido", "salvar_pedido", "salvar_como_pedido", "trocar_planta_pedido"):
            setattr(self, nome, None)
        if self.seletor_planta is not None:
            self.seletor_planta.setCurrentIndex(max(0, self.seletor_planta.findData(self.original.id)))
        if hasattr(self, "limpar_pedidos_do_modelo"):
            self.limpar_pedidos_do_modelo()

    def trocar_planta(self) -> None:
        """Pede à janela principal a outra planta (grava a edição desta e reabre o editor com a escolhida)."""
        ident = self.seletor_planta.currentData()
        if ident == self.original.id:
            return
        novo = next((d for d in getattr(self.edificio, "documentos", ()) if d.id == ident), None)
        gravar = getattr(self, "gravar_para_trocar", None)
        if (gravar is not None and novo is not None and novo.tipo == self.vista.doc.tipo
                and not getattr(self, "rascunho", False)):
            # na mesma janela, sem fechar (pedido do Eng. Rodrigo, 23/11/2026 19h41: «parece que a janela é fechada e
            # outra aberta»): quem abriu grava a edição desta planta e a outra entra no lugar, com o mesmo zoom
            if not gravar(self):
                self.seletor_planta.setCurrentIndex(max(0, self.seletor_planta.findData(self.original.id)))
                return
            novo = next(d for d in self.edificio.documentos if d.id == ident)
            self.trocar_documento(novo)
            return
        self.trocar_planta_pedido = ident
        self.vista_ao_trocar = self.estado_da_janela()
        self.accept()

    # --- Eng. Rodrigo, 24/11/2026 22h47: lista dos detalhes da pasta (as vigas do pavimento, os pilares...) com ▲/▼,
    # como o seletor de pavimentos, para trocar o detalhe em edição; com edição feita, pergunta se salva -------------
    def detalhes_da_pasta_no_editor(self) -> list:
        """(nome, id) dos detalhes da mesma pasta da árvore e do mesmo tipo do detalhe aberto, em ordem natural."""
        from estructo.desenho import arvore_detalhes as ad
        ed = self.edificio
        if ed is None or getattr(self, "rascunho", False):
            return []
        ids = {p.id for p in ed.pavimentos}
        pasta, pav = ad.pasta_do_documento(self.original, ids)
        tipos = {d.id: d.tipo for d in ed.documentos}
        return [(d.nome, d.documento_id) for d in ad.detalhes_da_pasta(ed, pasta, pav)
                if tipos.get(d.documento_id) == self.original.tipo]

    def montar_seletor_detalhe(self, topo: QHBoxLayout) -> None:
        from PySide6.QtCore import QSize
        from PySide6.QtWidgets import QToolButton

        from estructo_ui.tema.qt import icone
        self.seletor_detalhe = None
        self.botoes_detalhe = {}
        if len(self.detalhes_da_pasta_no_editor()) < 2:
            return
        combo = QComboBox()
        combo.setObjectName("seletorDetalhe")
        combo.setMinimumWidth(120)
        combo.setToolTip("Outro detalhe da mesma pasta, nesta janela (pergunta se salva o que foi editado)")
        combo.activated.connect(lambda _i: self.trocar_detalhe(combo.currentData()))
        self.seletor_detalhe = combo
        self._listar_detalhes()
        widgets = [QLabel("Detalhe"), combo]
        for passo, nome_icone, dica in ((-1, "pavimento_acima", "Detalhe anterior da lista"),
                                        (1, "pavimento_abaixo", "Próximo detalhe da lista")):
            botao = QToolButton()
            botao.setObjectName(f"detalhe_{'anterior' if passo < 0 else 'proximo'}")
            botao.setIcon(icone(nome_icone))
            botao.setIconSize(QSize(18, 18))
            botao.setAutoRaise(True)
            botao.setToolTip(dica)
            botao.clicked.connect(lambda _=False, p=passo: self.navegar_detalhe(p))
            self.botoes_detalhe[passo] = botao
            widgets.append(botao)
        for k, w in enumerate(widgets):
            topo.insertWidget(k, w)

    def _listar_detalhes(self) -> None:
        combo = getattr(self, "seletor_detalhe", None)
        if combo is None:
            return
        combo.blockSignals(True)
        combo.clear()
        for nome, ident in self.detalhes_da_pasta_no_editor():
            combo.addItem(nome, ident)
        combo.setCurrentIndex(max(0, combo.findData(self.original.id)))
        combo.blockSignals(False)

    def perguntar_salvar_alteracoes(self, nome: str):
        """«sim», «nao» ou None (cancelar). Gancho dos testes."""
        from PySide6.QtWidgets import QMessageBox
        b = QMessageBox.StandardButton
        r = QMessageBox.question(self, "Trocar de detalhe", f"Salvar as alterações feitas em {nome}?",
                                 b.Yes | b.No | b.Cancel, b.Yes)
        return {b.Yes: "sim", b.No: "nao"}.get(r)

    def navegar_detalhe(self, passo: int) -> bool:
        lista = [i for _n, i in self.detalhes_da_pasta_no_editor()]
        if self.original.id not in lista:
            return False
        k = lista.index(self.original.id) + passo
        if not 0 <= k < len(lista):
            self.mensagem.setText("Já está no " + ("primeiro" if passo < 0 else "último") + " detalhe da pasta")
            return False
        return self.trocar_detalhe(lista[k])

    def trocar_detalhe(self, ident) -> bool:
        """O detalhe `ident` entra nesta janela no lugar do atual; com edição feita, pergunta se salva antes."""
        if ident is None or ident == self.original.id:
            return False
        if self.edificio is None or not any(d.id == ident for d in self.edificio.documentos):
            return False
        if self.alterado():
            resposta = self.perguntar_salvar_alteracoes(self.original.nome)
            gravar = getattr(self, "gravar_para_trocar", None)
            if resposta is None or (resposta == "sim" and (gravar is None or not gravar(self))):
                self._listar_detalhes()                       # desistiu: fica no detalhe atual
                return False
        novo = next(d for d in self.edificio.documentos if d.id == ident)
        self.trocar_documento(novo)
        self.vista.enquadrar()                                # outro elemento: enquadra o desenho todo
        return True

    def trocar_documento(self, doc) -> None:
        """Põe o documento `doc` nesta janela no lugar do atual (já gravado), mantendo o zoom e o centro."""
        vista = self.vista.estado_da_vista()
        outro = doc.id != self.original.id
        self.original, self.refeitos = doc, ()
        self.vista.abrir(copy.deepcopy(doc))
        if hasattr(self, "preparar_documento_no_editor"):
            self.preparar_documento_no_editor()           # níveis travados como ao abrir (revisão de 27/11/2026)
        self._niveis_ao_abrir = copy.deepcopy(self.vista.doc.niveis)
        self.setWindowTitle(f"{doc.nome} — documento do projeto")
        estado = getattr(doc, "verificacao", "Gerada")
        cadeado = "🔒 " if estado == "Verificada" else ""
        self.estado.setText(f"{cadeado}{doc.nome}, escala 1:{doc.escala} • {estado}. As folhas que mostram este "
                            f"documento mudam junto ao gravar.")
        self.botao_verificar.setEnabled(estado != "Verificada")
        self.vista.restaurar_vista(vista)
        for refazer in ("mostrar_botoes_do_tqs", "_listar_niveis", "_conferir", "_mostrar_escala_do_detalhe", "_listar_detalhes"):
            if hasattr(self, refazer):
                getattr(self, refazer)()
        self.vista.documentoMudou.emit()
        if outro and hasattr(self, "_laje_estado"):
            self.planta_trocada()

    def estado_da_janela(self) -> tuple:
        """Geometria, maximizada e zoom/centro do desenho: a outra planta abre onde esta estava, como a troca de nível
        no modelador (pedido do Eng. Rodrigo, 23/11/2026 19h41)."""
        return (self.saveGeometry(), self.isMaximized(), self.vista.estado_da_vista())

    def continuar_de(self, estado) -> None:
        """Abre como a janela anterior estava (`estado_da_janela`): o tamanho e o lugar já, o zoom e o centro assim
        que o desenho aparece (o enquadramento inicial não roda)."""
        from PySide6.QtCore import QTimer
        geometria, maximizada, vista = estado
        self.restoreGeometry(geometria)
        if maximizada:
            self.setWindowState(self.windowState() | Qt.WindowState.WindowMaximized)
        self.vista.restaurar_vista(vista)
        QTimer.singleShot(0, lambda: self.vista.restaurar_vista(vista))

    def salvar_e_verificar(self) -> None:
        self.verificar_pedido = True
        self.accept()

    def igualar_similares(self) -> None:
        """Grava o que foi editado e pede à janela principal a igualação (comando de domínio, com desfazer)."""
        self.igualar_pedido = True
        self.accept()

    @staticmethod
    def _e_laje(doc) -> bool:
        a = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
        return a.get("tipo") == "laje" and bool(a.get("lajes"))

    def abrir_faixas(self):
        """As faixas de esforços das lajes do pavimento do detalhe, sobre a planta (janela filha desta)."""
        from estructo_ui.janelas.faixas_lajes import JanelaFaixas
        if self.janela_faixas is not None and self.janela_faixas.isVisible():
            self.janela_faixas.raise_()
            return self.janela_faixas
        ids = elementos_da_grelha(self.vista.doc)
        pav = pavimento_dos_elementos(self.edificio, ids) if self.edificio is not None else None
        if pav is None:
            self.vista.comandoRecusado.emit("Faixas de esforços: a laje do detalhe não está mais no modelo")
            return None
        proc = None
        if self.janela_grelha is not None and getattr(self.janela_grelha, "proc", None) is not None \
                and self.janela_grelha.pavimento.currentData() == pav:
            proc = self.janela_grelha.proc              # a grelha já resolvida no visualizador
        try:
            j = JanelaFaixas(self.projeto, self.edificio, pav, proc=proc, parent=self)
        except Exception as erro:
            self.vista.comandoRecusado.emit(f"Faixas de esforços não calculadas: {str(erro)[:140]}")
            return None
        j.destroyed.connect(lambda *_a, j=j: setattr(self, "janela_faixas", None) if self.janela_faixas is j else None)
        self.janela_faixas = j
        j.show()
        return j

    def abrir_grelha(self):
        """O visualizador de grelha do pavimento do detalhe, janela filha desta (usável com o editor aberto), já no
        momento fletor e com o elemento do detalhe escolhido."""
        from estructo_ui.janelas.visualizador_grelha import VisualizadorGrelha
        if self.janela_grelha is not None and self.janela_grelha.isVisible():
            self.janela_grelha.raise_()
            return self.janela_grelha
        ids = elementos_da_grelha(self.vista.doc)
        pav = pavimento_dos_elementos(self.edificio, ids) if self.edificio is not None else None
        if pav is None:
            self.vista.comandoRecusado.emit("Grelha e esforços: o elemento do detalhe não está mais no modelo")
            return None
        try:
            j = VisualizadorGrelha(self.projeto, self.edificio, pav, "M", parent=self)
        except Exception as erro:            # grelha que não monta: a mensagem do solver vai para a barra
            self.vista.comandoRecusado.emit(f"Grelha do pavimento não resolvida: {str(erro)[:140]}")
            return None
        j.escolher(ids[0])
        j.destroyed.connect(lambda *_a, j=j: setattr(self, "janela_grelha", None) if self.janela_grelha is j else None)
        self.janela_grelha = j
        j.show()
        return j

    # --- P.4e2: ferros em 3D ----------------------------------------------------------------------------------------
    def abrir_3d(self):
        """P.4e3: as barras vêm da colocação da aplicação que gerou o documento (sapata...), ligadas ao 2D pela marca;
        sem aplicação, os ferros no plano do desenho, um a um."""
        from estructo.colisao import colocacao as co
        from estructo_ui.vista3d.armaduras import JanelaArmaduras3D
        if self.janela_3d is not None and self.janela_3d.isVisible():
            _para_frente(self.janela_3d)
            return self.janela_3d
        from estructo.colisao import cena as cn, propostas as pr
        from estructo_ui.janelas import em_segundo_plano
        doc = self.vista.doc

        def montar():
            # IU.F18 (06/12/2026): a colocação, a verificação de colisões e os sólidos levavam ~7 s na linha da tela
            # (vigia de 05/12: 9,4 s num pilar de 6 lances); agora numa linha própria, com a janela de andamento
            c = co.do_documento(doc)
            sessao = pr.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos))
            cn.solidos(sessao.barras, sessao.hospedeiros)       # ficam guardados para a primeira cena
            return c, sessao
        try:
            self.colocacao, sessao = em_segundo_plano.executar(montar, "Montando os ferros e verificando colisões…",
                                                               self, titulo="Ferros em 3D")
        except ValueError as erro:
            self.vista.comandoRecusado.emit(f"Ferros em 3D: {erro}")
            return None
        c = self.colocacao
        # filha desta janela (Qt.Window): o editor abre modal (exec) e uma janela sem pai fica bloqueada atrás dele,
        # sem receber clique (Eng. Rodrigo, 24/11/2026: «a janela de ferros em 3D não está abrindo»)
        j = JanelaArmaduras3D(c.barras, c.hospedeiros, titulo=self.vista.doc.nome,
                              aplicar=self._aplicar_proposta, parent=self, contatos=c.contatos, pecas=c.pecas,
                              nos=getattr(c, "nos", ()), janela=getattr(c, "janela", None),
                              deslocar=self._deslocar_3d if getattr(c, "janela", None) else None, sessao=sessao)
        j.enviar_prancha = getattr(self, "enviar_detalhe_3d", None)     # Detalhe BIM → prancha (01/12/2026)
        j.salvar_detalhe_bim = getattr(self, "salvar_detalhe_bim", None)
        j.documento_origem = getattr(getattr(self, "original", None), "id", None) or self.vista.doc.id   # reabrir
        if not c.editavel:
            j.motivo_sem_aceitar = (f"O desenho é da aplicação ({c.origem}) e é refeito pelos dados dela: corrija nos "
                                    "dados da aplicação")
            j._preencher()
        j.barrasSelecionadas.connect(lambda ids: self.vista.selecionar(self.colocacao.objetos_de(ids)))
        j.destroyed.connect(lambda *_a, j=j: self._janela_3d_fechada() if self.janela_3d is j else None)
        j.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.janela_3d = j
        j.show()
        # Eng. Rodrigo, 24/11/2026 («ao abrir a janela com o 3D ela fica atrás de outras janelas»): a montagem do 3D
        # leva alguns segundos e o Windows não deixa uma janela nova roubar o foco; o show() sozinho a deixava atrás
        _para_frente(j)
        self._selecao_para_3d(list(self.vista.selecionados))
        return j

    def _deslocar_3d(self, inicio: float):
        """P.6h8e: a caixa deslizante da cortina andou; a colocação do pedaço novo (as ligações com o desenho também)."""
        from estructo.colisao import colocacao as co
        self.colocacao = co.do_documento(self.vista.doc, inicio=inicio)
        c = self.colocacao
        return c.barras, c.hospedeiros, c.contatos, c.pecas

    def _janela_3d_fechada(self, *_):
        self.janela_3d = None

    def _selecao_para_3d(self, ids):
        if self.janela_3d is not None and self.janela_3d.isVisible():
            self.janela_3d.selecionar_barras(self.colocacao.barras_de(ids))

    def _documento_mudou_3d(self):
        if self.janela_3d is not None and self.janela_3d.isVisible():
            from estructo.colisao import colocacao as co
            inicio = (getattr(self.janela_3d, "janela_cortina", None) or {}).get("inicio")
            try:
                self.colocacao = co.do_documento(self.vista.doc, inicio=inicio)
            except ValueError:
                return
            c = self.colocacao
            self.janela_3d.recarregar(c.barras, c.hospedeiros, c.contatos, c.pecas)

    def _aplicar_proposta(self, proposta) -> None:
        from estructo.colisao import cena as cn
        from estructo.desenho import comandos_documento as cd
        try:
            if not self.colocacao.editavel:
                raise cd.ComandoRecusado(f"o desenho é da aplicação ({self.colocacao.origem}) e é refeito pelos dados "
                                         "dela; corrija nos dados da aplicação")
            dif = cn.diferenca_no_documento(self.vista.doc, self.colocacao.plano, proposta)
        except cd.ComandoRecusado as erro:
            self.vista.comandoRecusado.emit(str(erro))
            if self.janela_3d is not None:
                self.janela_3d.proposta.setText(f"Recusado: {erro}")
            return
        self.vista.executar(dif)

    def done(self, r) -> None:
        if self.janela_3d is not None:
            self.janela_3d.close()
        super().done(r)


def janela_do_documento(doc, parent=None, **opcoes) -> JanelaDocumentoProjeto:
    """O editor do desenho: o das peças metálicas (MET.30) para os da estrutura metálica, o de armaduras para os outros."""
    from estructo.desenho.cotas_metalica import da_metalica
    if da_metalica(doc):
        from estructo_ui.folha.editor_metalica import JanelaDesenhoMetalica
        return JanelaDesenhoMetalica(doc, parent, **opcoes)
    return JanelaDocumentoProjeto(doc, parent, **opcoes)
