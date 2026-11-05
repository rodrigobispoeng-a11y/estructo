"""Janela "Camadas CAD (exportação)" (D.2.2): tabelas de conversão de camadas TQS → CAD.

Uma aba por tipo de desenho (formas, armaduras; PLANEJAMENTO 13.5). Importa um `LAYERST.DAT`
escolhendo o tipo, mostra as regras (camada CAD, nível TQS, campo 3, cor ACI com amostra e número),
a codificação usada com a nota da detecção e os problemas da leitura com o número da linha.

O arquivo é só lido, nunca gravado. As tabelas são preferência do usuário (só o caminho fica
guardado; ver `estructo_ui/camadas_cad.py`): as alterações valem na hora e não entram no desfazer
do projeto, como nas configurações do D.1. Nenhuma validação aqui: tudo vem do domínio
(`estructo.exportacao.camadas_tqs`).
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QFileDialog, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QMessageBox, QPushButton, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

from estructo.exportacao.camadas_tqs import ERRO, ProblemaLeitura, ResultadoLeitura, TipoDesenho
from estructo_ui.camadas_cad import CamadasCad, EstadoTabelaCamadas
from estructo_ui.janelas.configuracoes import EstadoCampo
from estructo_ui.preferencias import CODIFICACOES_CAMADAS
from estructo_ui.tema import CORES, ESPACOS
from estructo_ui.tema.aci import BRANCO_ACI_7, PRETO_ACI_7, hex_aci, texto_aci
from estructo_ui.tema.qt import icone

TITULO = "Camadas CAD (exportação)"
TIPOS = tuple(TipoDesenho)
COL_R_LINHA, COL_R_CAMADA, COL_R_NIVEL, COL_R_CAMPO3, COL_R_COR, COL_R_OBS = range(6)
COL_P_LINHA, COL_P_SITUACAO, COL_P_MENSAGEM, COL_P_CONTEUDO = range(4)
FILTRO_ARQUIVO = "Tabela de camadas TQS (*.dat *.DAT);;Todos os arquivos (*)"
TEXTO_CABECALHO = ("Tabelas de conversão das camadas do TQS para as camadas finais do CAD, uma por tipo de "
                   "desenho (o arquivo LAYERST.DAT não diz o tipo: escolha ao importar). Preferência deste "
                   "usuário neste computador: fica guardado só o caminho do arquivo, relido a cada abertura. "
                   "O arquivo é só lido, nunca alterado, e não é copiado para o projeto.")
DICA_CAMPO3 = "Significado não confirmado (hipótese: tipo de linha, 0 contínua, 2 tracejada); mostrado como lido."
DICA_COR = ("Índice de cor do AutoCAD (ACI, provável). A amostra é aproximada, da paleta padrão; "
            "o que vale é o número.")


def amostra_aci(indice: int, tamanho: int = 14) -> QIcon:
    """Quadradinho com a cor ACI e borda (a cor 7 mostra as metades preta e branca)."""
    imagem = QPixmap(tamanho, tamanho)
    imagem.fill(Qt.GlobalColor.transparent)
    pintor = QPainter(imagem)
    caixa = QRect(0, 0, tamanho - 1, tamanho - 1)
    if indice == 7:
        pintor.fillRect(QRect(0, 0, tamanho // 2, tamanho), QColor(PRETO_ACI_7))
        pintor.fillRect(QRect(tamanho // 2, 0, tamanho - tamanho // 2, tamanho), QColor(BRANCO_ACI_7))
    else:
        pintor.fillRect(caixa, QColor(hex_aci(indice)))
    pintor.setPen(QPen(QColor(CORES.borda_forte)))
    pintor.drawRect(caixa)
    pintor.end()
    return QIcon(imagem)


def _secundario(texto: str) -> QLabel:
    rotulo = QLabel(texto)
    rotulo.setWordWrap(True)
    rotulo.setProperty("papel", "secundario")
    return rotulo


def _tabela(colunas: list[str], nome: str, esticar: int) -> QTableWidget:
    t = QTableWidget(0, len(colunas))
    t.setObjectName(nome)
    t.setHorizontalHeaderLabels(colunas)
    t.verticalHeader().setVisible(False)
    t.verticalHeader().setDefaultSectionSize(ESPACOS.altura_campo_px)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setAlternatingRowColors(True)
    cab = t.horizontalHeader()
    for col in range(len(colunas)):
        cab.setSectionResizeMode(col, QHeaderView.ResizeMode.Stretch if col == esticar
                                 else QHeaderView.ResizeMode.ResizeToContents)
    return t


def _item(texto: str, nome_icone: str = "", alinhar_direita: bool = False) -> QTableWidgetItem:
    item = QTableWidgetItem(icone(nome_icone), texto) if nome_icone else QTableWidgetItem(texto)
    if alinhar_direita:
        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    return item


def caixa_confirmar(pai: QWidget | None, titulo: str, texto: str, rotulo_sim: str, rotulo_nao: str):
    """Caixa de pergunta com botões em português; o padrão (Enter/Esc) é o "não"."""
    caixa = QMessageBox(QMessageBox.Icon.Question, titulo, texto, QMessageBox.StandardButton.NoButton, pai)
    caixa.setObjectName("caixaConfirmarCamadas")
    sim = caixa.addButton(rotulo_sim, QMessageBox.ButtonRole.AcceptRole)
    nao = caixa.addButton(rotulo_nao, QMessageBox.ButtonRole.RejectRole)
    caixa.setDefaultButton(nao)
    caixa.setEscapeButton(nao)
    return caixa, sim


def confirmar(pai: QWidget | None, titulo: str, texto: str, rotulo_sim: str, rotulo_nao: str = "Cancelar") -> bool:
    caixa, sim = caixa_confirmar(pai, titulo, texto, rotulo_sim, rotulo_nao)
    caixa.exec()
    return caixa.clickedButton() is sim


def situacao_do_problema(p: ProblemaLeitura) -> tuple[str, str]:
    """(ícone, texto) da gravidade: nunca só por cor."""
    if p.gravidade == ERRO:
        return "erro", ("Erro: arquivo não lido" if p.linha == 0 else "Erro: linha recusada")
    return "aviso", "Aviso: linha importada, conferir"


def resumo_do_estado(estado: EstadoTabelaCamadas) -> tuple[str, str]:
    """(ícone, texto) do estado da tabela de um tipo."""
    rotulo = estado.tipo.rotulo.lower()
    if estado.origem is None:
        return "info", (f"Nenhuma tabela de {rotulo} importada. Escolha o tipo {estado.tipo.rotulo} e use o "
                        "botão Importar LAYERST.DAT… acima.")
    if estado.leitura is None:
        return "aviso", estado.aviso
    leitura = estado.leitura
    n_regras = len(leitura.tabela.regras)
    n_erros, n_avisos = len(leitura.erros), len(leitura.avisos)
    if not n_regras:
        return "erro", (f"Nenhuma regra válida no arquivo ({n_erros} erro(s)). A tabela de {rotulo} fica sem "
                        "efeito; veja Problemas da leitura.")
    camadas = len(leitura.tabela.camadas_cad())
    texto = f"Tabela de {rotulo} em uso: {n_regras} regra(s) para {camadas} camada(s) CAD."
    if n_erros:
        return "erro", texto + (f" {n_erros} linha(s) recusada(s) e {n_avisos} aviso(s): as linhas recusadas "
                                "não entram na tabela; veja Problemas da leitura.")
    if n_avisos:
        return "aviso", texto + f" {n_avisos} aviso(s) para conferir em Problemas da leitura."
    return "ok", texto + " Nenhum problema na leitura."


class PaginaTabelaCamadas(QWidget):
    """Aba de um tipo de desenho: arquivo, estado, codificação, regras e problemas."""

    def __init__(self, tipo: TipoDesenho) -> None:
        super().__init__()
        self.tipo = tipo
        self.setObjectName(f"pagina_{tipo.value}")
        coluna = QVBoxLayout(self)

        linha = QHBoxLayout()
        linha.addWidget(QLabel("Arquivo"))
        self.arquivo = QLineEdit()
        self.arquivo.setObjectName("arquivoCamadas")
        self.arquivo.setReadOnly(True)
        self.arquivo.setPlaceholderText("nenhum arquivo importado")
        linha.addWidget(self.arquivo, 1)
        self.botao_reler = QPushButton("Reler arquivo")
        self.botao_reler.setObjectName("relerCamadas")
        self.botao_reler.setToolTip("Lê de novo o arquivo (depois de editado ou de voltar a ficar acessível)")
        self.botao_remover = QPushButton(icone("fechar"), "Remover tabela")
        self.botao_remover.setObjectName("removerCamadas")
        self.botao_remover.setToolTip("Deixa de usar a tabela; o arquivo não é apagado nem alterado")
        linha.addWidget(self.botao_reler)
        linha.addWidget(self.botao_remover)
        coluna.addLayout(linha)

        self.estado = EstadoCampo()
        self.estado.setObjectName("estadoTabela")
        coluna.addWidget(self.estado)
        self.codificacao = EstadoCampo()
        self.codificacao.setObjectName("codificacaoUsada")
        coluna.addWidget(self.codificacao)

        divisor = QSplitter(Qt.Orientation.Vertical)
        divisor.setChildrenCollapsible(False)
        self.grupo_regras = QGroupBox("Regras")
        cr = QVBoxLayout(self.grupo_regras)
        self.regras = _tabela(["Linha", "Camada CAD", "Nível TQS", "Campo 3", "Cor ACI", "Observação"],
                              "tabelaRegras", COL_R_OBS)
        self.regras.horizontalHeaderItem(COL_R_CAMPO3).setToolTip(DICA_CAMPO3)
        self.regras.horizontalHeaderItem(COL_R_COR).setToolTip(DICA_COR)
        cr.addWidget(self.regras)
        divisor.addWidget(self.grupo_regras)
        self.grupo_problemas = QGroupBox("Problemas da leitura")
        cp = QVBoxLayout(self.grupo_problemas)
        self.problemas = _tabela(["Linha", "Situação", "Mensagem", "Conteúdo da linha"], "tabelaProblemas",
                                COL_P_MENSAGEM)
        cp.addWidget(self.problemas)
        divisor.addWidget(self.grupo_problemas)
        divisor.setStretchFactor(0, 3)
        divisor.setStretchFactor(1, 1)
        coluna.addWidget(divisor, 1)
        self.problemas.itemSelectionChanged.connect(self._localizar_regra)
        self._linha_da_regra: dict[int, int] = {}

    def mostrar(self, estado: EstadoTabelaCamadas) -> None:
        self.arquivo.setText(estado.origem.caminho if estado.origem else "")
        self.arquivo.setToolTip(self.arquivo.text())
        self.botao_reler.setEnabled(estado.origem is not None)
        self.botao_remover.setEnabled(estado.origem is not None)
        self.estado.mostrar(*resumo_do_estado(estado))
        leitura = estado.leitura
        if leitura is None:
            self.codificacao.mostrar("", "")
        else:
            usada = leitura.codificacao or "nenhuma (arquivo não decodificado)"
            nota = f" — {leitura.nota_codificacao}" if leitura.nota_codificacao else ""
            forcada = (f" Escolhida na importação: {CODIFICACOES_CAMADAS[estado.origem.codificacao]}."
                       if estado.origem and estado.origem.codificacao else "")
            self.codificacao.mostrar("info", f"Codificação usada: {usada}{nota}.{forcada}")
        self._mostrar_regras(leitura)
        self._mostrar_problemas(leitura)

    def _mostrar_regras(self, leitura: ResultadoLeitura | None) -> None:
        regras = leitura.tabela.regras if leitura else ()
        linhas_com_aviso = {p.linha for p in leitura.avisos} if leitura else set()
        self.regras.setRowCount(len(regras))
        self._linha_da_regra = {}
        for i, r in enumerate(regras):
            self._linha_da_regra[r.linha] = i
            self.regras.setItem(i, COL_R_LINHA, _item(str(r.linha), alinhar_direita=True))
            self.regras.setItem(i, COL_R_CAMADA, _item(r.camada_cad))
            self.regras.setItem(i, COL_R_NIVEL, _item(str(r.nivel_tqs), alinhar_direita=True))
            self.regras.setItem(i, COL_R_CAMPO3, _item(str(r.campo3), alinhar_direita=True))
            cor = QTableWidgetItem(amostra_aci(r.cor_aci), texto_aci(r.cor_aci))
            cor.setToolTip(DICA_COR)
            self.regras.setItem(i, COL_R_COR, cor)
            observacoes = []
            niveis = leitura.tabela.niveis_da_camada(r.camada_cad)
            if len(niveis) > 1:
                observacoes.append(f"camada recebe {len(niveis)} níveis ({', '.join(map(str, niveis))})")
            if r.linha in linhas_com_aviso:
                observacoes.insert(0, "aviso na leitura")
            obs = _item("; ".join(observacoes), "aviso" if r.linha in linhas_com_aviso else "")
            self.regras.setItem(i, COL_R_OBS, obs)
        n_camadas = len(leitura.tabela.camadas_cad()) if leitura else 0
        self.grupo_regras.setTitle(f"Regras ({len(regras)} regra(s), {n_camadas} camada(s) CAD)")

    def _mostrar_problemas(self, leitura: ResultadoLeitura | None) -> None:
        problemas = leitura.problemas if leitura else ()
        self.problemas.setRowCount(len(problemas))
        for i, p in enumerate(problemas):
            linha = _item(str(p.linha) if p.linha else "arquivo", alinhar_direita=bool(p.linha))
            linha.setData(Qt.ItemDataRole.UserRole, p.linha)
            self.problemas.setItem(i, COL_P_LINHA, linha)
            nome_icone, texto = situacao_do_problema(p)
            self.problemas.setItem(i, COL_P_SITUACAO, _item(texto, nome_icone))
            self.problemas.setItem(i, COL_P_MENSAGEM, _item(p.mensagem))
            self.problemas.setItem(i, COL_P_CONTEUDO, _item(p.conteudo))
        n_erros = len(leitura.erros) if leitura else 0
        n_avisos = len(leitura.avisos) if leitura else 0
        self.grupo_problemas.setTitle(f"Problemas da leitura ({n_erros} erro(s), {n_avisos} aviso(s))")

    def _localizar_regra(self) -> None:
        """Selecionar um aviso seleciona a regra da mesma linha (as linhas com erro não têm regra)."""
        selecionadas = self.problemas.selectionModel().selectedRows()
        if not selecionadas:
            return
        linha = self.problemas.item(selecionadas[0].row(), COL_P_LINHA).data(Qt.ItemDataRole.UserRole)
        if linha in self._linha_da_regra:
            self.regras.selectRow(self._linha_da_regra[linha])
            self.regras.scrollToItem(self.regras.item(self._linha_da_regra[linha], 0))


class JanelaCamadasCad(QDialog):
    def __init__(self, camadas: CamadasCad, pai: QWidget | None = None, *, pasta_inicial: str = "") -> None:
        super().__init__(pai)
        self.setObjectName("janelaCamadasCad")
        self.setWindowTitle(TITULO)
        self.resize(1000, 680)
        self.camadas = camadas
        self.pasta_inicial = pasta_inicial

        coluna = QVBoxLayout(self)
        coluna.addWidget(_secundario(TEXTO_CABECALHO))

        barra = QGroupBox("Importar tabela")
        linha = QHBoxLayout(barra)
        linha.addWidget(QLabel("Tipo de desenho"))
        self.tipo = QComboBox()
        self.tipo.setObjectName("tipoDesenho")
        for t in TIPOS:
            self.tipo.addItem(t.rotulo, t.value)
        linha.addWidget(self.tipo)
        linha.addSpacing(12)
        linha.addWidget(QLabel("Codificação"))
        self.codificacao = QComboBox()
        self.codificacao.setObjectName("codificacaoImportar")
        for chave, nome in CODIFICACOES_CAMADAS.items():
            self.codificacao.addItem(nome, chave)
        self.codificacao.setToolTip("Detectar: UTF-8 com marca, ASCII, UTF-8 ou cp1252, nessa ordem (a nota da "
                                    "detecção aparece na aba). Escolha uma codificação só se a detecção errar.")
        linha.addWidget(self.codificacao)
        linha.addStretch(1)
        self.botao_importar = QPushButton(icone("abrir"), "Importar LAYERST.DAT…")
        self.botao_importar.setObjectName("importarCamadas")
        self.botao_importar.setProperty("papel", "principal")
        linha.addWidget(self.botao_importar)
        coluna.addWidget(barra)

        self.abas = QTabWidget()
        self.abas.setObjectName("abasCamadas")
        self.paginas: dict[TipoDesenho, PaginaTabelaCamadas] = {}
        for t in TIPOS:
            pagina = PaginaTabelaCamadas(t)
            self.paginas[t] = pagina
            self.abas.addTab(pagina, t.rotulo)
            pagina.botao_reler.clicked.connect(lambda _=False, tp=t: self.reler(tp))
            pagina.botao_remover.clicked.connect(lambda _=False, tp=t: self.remover(tp))
        coluna.addWidget(self.abas, 1)

        rodape = QHBoxLayout()
        rodape.addWidget(_secundario("As alterações valem na hora e não entram no desfazer do projeto."), 1)
        self.botao_fechar = QPushButton("Fechar")
        self.botao_fechar.setObjectName("fecharCamadas")
        rodape.addWidget(self.botao_fechar)
        coluna.addLayout(rodape)

        self.botao_importar.clicked.connect(lambda: self.importar())
        self.botao_fechar.clicked.connect(self.accept)
        # o tipo de importação acompanha a aba aberta (e vice-versa), para não importar no tipo errado
        self.abas.currentChanged.connect(lambda i: self.tipo.setCurrentIndex(i))
        self.tipo.currentIndexChanged.connect(lambda i: self.abas.setCurrentIndex(i))
        self.atualizar()

    # --- consulta ---------------------------------------------------------------------
    def tipo_escolhido(self) -> TipoDesenho:
        return TipoDesenho(self.tipo.currentData())

    def mostrar_tipo(self, tipo: TipoDesenho) -> None:
        self.abas.setCurrentIndex(TIPOS.index(TipoDesenho(tipo)))

    def atualizar(self) -> None:
        for t, pagina in self.paginas.items():
            estado = self.camadas.estado(t)
            pagina.mostrar(estado)
            nome_icone, _ = resumo_do_estado(estado)
            indice = TIPOS.index(t)
            self.abas.setTabIcon(indice, icone(nome_icone))
            situacao = (f"{len(estado.leitura.tabela.regras)} regras" if estado.em_uso
                        else "arquivo não encontrado" if estado.aviso else "sem tabela")
            self.abas.setTabText(indice, f"{t.rotulo} ({situacao})")

    # --- ações ------------------------------------------------------------------------
    def _pasta_do_dialogo(self, tipo: TipoDesenho) -> str:
        origem = self.camadas.estado(tipo).origem
        if origem is not None and Path(origem.caminho).parent.is_dir():
            return str(Path(origem.caminho).parent)
        return self.pasta_inicial

    def importar(self, tipo: TipoDesenho | None = None, caminho: str | None = None) -> bool:
        """Lê o arquivo para o tipo escolhido. Sem regra válida: recusa. Com linhas recusadas:
        pergunta antes de adotar. Só o caminho vai para as preferências."""
        tipo = TipoDesenho(tipo) if tipo is not None else self.tipo_escolhido()
        self.mostrar_tipo(tipo)
        if caminho is None:
            caminho, _ = QFileDialog.getOpenFileName(self, f"Importar LAYERST.DAT — tabela de {tipo.rotulo.lower()}",
                                                     self._pasta_do_dialogo(tipo), FILTRO_ARQUIVO)
            if not caminho:
                return False
        codificacao = self.codificacao.currentData()
        leitura = self.camadas.ler(tipo, caminho, codificacao)
        nome = Path(caminho).name
        if not leitura.tabela.regras:
            detalhes = "\n".join(f"• {p}" for p in leitura.problemas[:6])
            mais = f"\n… e mais {len(leitura.problemas) - 6}." if len(leitura.problemas) > 6 else ""
            QMessageBox.critical(self, "Nenhuma regra válida",
                                 f"{nome} não tem nenhuma regra válida para a tabela de {tipo.rotulo.lower()}. "
                                 f"A tabela atual não foi alterada.\n\n{detalhes}{mais}")
            return False
        if leitura.erros:
            if not confirmar(
                    self, "Linhas recusadas",
                    f"{nome}: {len(leitura.erros)} linha(s) recusada(s) por erro e {len(leitura.tabela.regras)} "
                    f"regra(s) válida(s).\n\nUsar as regras válidas como tabela de {tipo.rotulo.lower()}? "
                    "As linhas recusadas ficam listadas em Problemas da leitura e não entram na tabela.",
                    f"Usar {len(leitura.tabela.regras)} regra(s) válida(s)"):
                return False
        self.camadas.adotar(leitura, codificacao)
        self.atualizar()
        return True

    def reler(self, tipo: TipoDesenho) -> None:
        self.camadas.reler(tipo)
        self.atualizar()

    def remover(self, tipo: TipoDesenho) -> bool:
        tipo = TipoDesenho(tipo)
        origem = self.camadas.estado(tipo).origem
        if origem is None:
            return False
        if not confirmar(self, "Remover tabela",
                         f"Deixar de usar a tabela de {tipo.rotulo.lower()} ({Path(origem.caminho).name})? "
                         "O arquivo não é apagado nem alterado; pode ser importado de novo.",
                         "Remover tabela"):
            return False
        self.camadas.remover(tipo)
        self.atualizar()
        return True


__all__ = ["JanelaCamadasCad", "PaginaTabelaCamadas", "TITULO", "caixa_confirmar", "confirmar", "amostra_aci", "resumo_do_estado",
           "situacao_do_problema"]
