"""Redução de sobrecarga do edifício (C.13.2), janela própria aberta pela aba Cargas da janela Dados
do edifício.

Composição (Conceito A, mesmo arranjo do editor de vento): à esquerda, a caixa "Aplicar redução"
(desligada por padrão) com a faixa permanente da hipótese conservadora e da DUVIDAS D-12, a tabela
editável "número de pisos → redução (%)" com a origem de cada linha (adicionar, remover, carregar o
modelo da NBR 6120:1980 só para conferência) e as exclusões por tipo de pavimento e por pavimento; à
direita, as pendências da validação e o quadro somente leitura por ocorrência (elemento sob a
ocorrência, pisos que atuam, excluídos, contribuintes, n, redução e α, origem).

Nenhum cálculo aqui: contagem dos pisos, percentual e α vêm de
`estructo.cargas.reducao_sobrecarga.reducao_por_ocorrencia`; o modelo da 1980 e as origens padrão, de
`estructo.normas.reducao_6120`; validação, de `estructo.modelo.validar`. O percentual é guardado em %
(0 a 100) no domínio e mostrado em %, sem conversão.

A janela edita uma cópia: `reducao()` devolve a `ReducaoSobrecarga` montada e quem abriu (Dados do
edifício) inclui no próprio OK, num único passo de desfazer (`AplicarDadosEdificio`). O OK desta
janela fica bloqueado enquanto houver erro de validação na redução (ex.: linha sem origem).
"""
from __future__ import annotations

import copy

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QFrame, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QListWidget, QListWidgetItem,
    QPushButton, QScrollArea, QSizePolicy, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from estructo import unidades as u
from estructo.cargas.reducao_sobrecarga import reducao_por_ocorrencia
from estructo.modelo import (
    ERRO, TIPOS_EXCLUIDOS_REDUCAO_PADRAO, TIPOS_PAVIMENTO, Edificio, LinhaReducao, Projeto,
    ReducaoSobrecarga, validar,
)
from estructo.normas.reducao_6120 import (
    EDICAO_VIGENTE, ORIGEM_DESATIVADA, ORIGEM_MODELO_1980, ReducaoInvalida,
)
from estructo_ui.entrada import BarraAplicarCancelar, Coluna, TabelaEditavel
from estructo_ui.janela_principal_util import faixa_aviso
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone

TIPO_FUNDACAO = "Fundação"   # nunca é piso (C.13.1); o checkbox do tipo não aparece
FAIXA_PADRAO = (f"Padrão conservador: redução desligada (0 %) e tabela vazia. A edição vigente é a {EDICAO_VIGENTE}, "
                "ainda não conferida (DUVIDAS D-12): a tabela da NBR 6120:1980 2.2.1.8 serve só de modelo para "
                "conferência e nunca é aplicada sozinha. Exclusões padrão: "
                f"{', '.join(TIPOS_EXCLUIDOS_REDUCAO_PADRAO)} (uso excluído ou desconhecido).")
AVISO_MODELO_CARREGADO = ("Modelo da NBR 6120:1980 2.2.1.8 carregado só para conferência; a redução NÃO foi ligada. "
                          f"Confira cada linha na {EDICAO_VIGENTE} (DUVIDAS D-12) e troque a origem da linha conferida. "
                          "A tabela anterior foi substituída (Cancelar desfaz).")
FAIXA_RESULTADOS = ("Só o coeficiente: nenhuma carga é reduzida ainda. Contagem dos pisos pelas hipóteses "
                    "conservadoras da DUVIDAS D-12, validada só contra o oráculo manual dos testes.")
SEM_RESULTADOS = "Quadro não calculado: corrija as pendências acima."
NOTA_TABELA = ("Cada linha vale de n pisos até a linha seguinte; a última vale para n ou mais; abaixo da primeira, "
               "0 %. A redução incide sobre a soma das cargas variáveis dos pisos que contribuem; α = 1 − redução.")
NOTA_EXCLUSOES = ("Pisos excluídos não reduzem e não contam. Contam só os pisos do primeiro conjunto contínuo não "
                  "excluído acima do elemento; um piso excluído encerra o conjunto (D-12). A Fundação nunca é piso.")
COLUNAS_TABELA = [
    Coluna("pisos", "Pisos (a partir de)", grandeza="adimensional", casas=0, minimo=1.0, obrigatorio=True),
    Coluna("percentual", "Redução (%)", grandeza="adimensional", casas=1, minimo=0.0, maximo=100.0, obrigatorio=True),
    Coluna("origem", "Origem"),
]
NOTA_QUADRO = ("Elemento sob: lance de pilar logo abaixo da ocorrência (na Fundação, a própria fundação). De cima "
               "para baixo; listas longas abreviadas (primeira … última, quantidade; a lista inteira na dica da célula). Os "
               "pisos que atuam sobre o elemento estão na dica da primeira coluna.")
COLUNAS_QUADRO = ("Elemento sob", "Excluídos", "Contribuintes", "n", "Redução (%)", "α", "Origem")


def _fmt(valor: float, casas: int) -> str:
    return u.formatar_numero(valor, casas)


def _lista_curta(nomes) -> str:
    """Lista de ocorrências para uma célula: até 3 por extenso; mais que isso, primeira … última (n)."""
    nomes = list(nomes)
    if not nomes:
        return "—"
    if len(nomes) <= 3:
        return ", ".join(nomes)
    return f"{nomes[0]} … {nomes[-1]} ({len(nomes)})"


def resumo_reducao(r: ReducaoSobrecarga | None) -> str:
    """Uma linha para a aba Cargas: o que está informado (sem resultado de cálculo)."""
    if not isinstance(r, ReducaoSobrecarga):
        return "Redução de sobrecarga não informada."
    estado = "Redução ligada" if r.ativada is True else "Redução desligada (0 %, padrão conservador)"
    tabela = r.tabela if isinstance(r.tabela, list) else []
    n = len(tabela)
    partes = [estado, "tabela vazia" if n == 0 else f"tabela com {n} linha{'s' if n != 1 else ''}"]
    do_modelo = sum(1 for l in tabela if isinstance(l, LinhaReducao) and l.origem == ORIGEM_MODELO_1980)
    if do_modelo:
        partes[-1] += f" ({do_modelo} do modelo da 1980, a conferir)"
    tipos = r.tipos_excluidos if isinstance(r.tipos_excluidos, list) else []
    partes.append(f"tipos excluídos: {', '.join(tipos)}" if tipos else "nenhum tipo excluído")
    pavs = r.pavimentos_excluidos if isinstance(r.pavimentos_excluidos, list) else []
    if pavs:
        partes.append(f"{len(pavs)} pavimento{'s' if len(pavs) != 1 else ''} excluído{'s' if len(pavs) != 1 else ''}")
    return "; ".join(partes) + "."


class JanelaReducao(QDialog):
    """Redução de sobrecarga. `edificio` é a cópia de trabalho da janela Dados do edifício (pavimentos
    atuais, ainda não gravados); não é alterado. `reducao()` devolve a configuração editada."""

    def __init__(self, edificio: Edificio, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaReducao")
        self.setWindowTitle(f"Redução de sobrecarga (NBR 6120) — {edificio.nome}")
        self.edificio = copy.deepcopy(edificio)
        r = edificio.reducao_sobrecarga
        self.original = copy.deepcopy(r) if isinstance(r, ReducaoSobrecarga) else ReducaoSobrecarga()
        self.modelo_carregado = False
        self.resize(1340, 760)
        coluna = QVBoxLayout(self)
        self.divisor = QSplitter()
        esquerda = QScrollArea()
        esquerda.setWidgetResizable(True)
        esquerda.setFrameShape(QFrame.Shape.NoFrame)
        esquerda.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        esquerda.setWidget(self._dados())
        esquerda.setMinimumWidth(440)
        self.divisor.addWidget(esquerda)
        self.divisor.addWidget(self._grupo_resultados())
        self.divisor.setStretchFactor(0, 0)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([480, 860])
        coluna.addWidget(self.divisor, 1)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)

        self.ativar.toggled.connect(lambda *_: self._atualizar())
        self.tabela.dadosAlterados.connect(self._atualizar)
        self.botao_adicionar.clicked.connect(self.adicionar_linha)
        self.botao_remover.clicked.connect(self.remover_linha)
        self.botao_modelo.clicked.connect(self.carregar_modelo_1980)
        for caixa in self.caixas_tipo.values():
            caixa.toggled.connect(lambda *_: self._atualizar())
        self.lista_pavimentos.itemChanged.connect(lambda *_: self._atualizar())
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self._atualizar()

    # --- montagem ------------------------------------------------------------------------
    @staticmethod
    def _secundario(texto: str = "", nome: str = "") -> QLabel:
        rotulo = QLabel(texto)
        rotulo.setWordWrap(True)
        rotulo.setStyleSheet(f"color:{CORES.texto_secundario};")
        if nome:
            rotulo.setObjectName(nome)
        return rotulo

    @staticmethod
    def _faixa(texto: str, tipo: str, nome_icone: str, nome: str) -> QFrame:
        faixa = faixa_aviso(texto, tipo, nome_icone)
        faixa.setObjectName(nome)
        faixa.findChildren(QLabel)[1].setWordWrap(True)
        faixa.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        return faixa

    def _dados(self) -> QWidget:
        r = self.original
        conteudo = QWidget()
        coluna = QVBoxLayout(conteudo)

        g_ativar = QGroupBox("Redução das cargas variáveis em pilares e fundações")
        c = QVBoxLayout(g_ativar)
        self.ativar = QCheckBox("Aplicar redução")
        self.ativar.setObjectName("aplicarReducao")
        self.ativar.setChecked(r.ativada is True)
        self.ativar.setToolTip("Desligada: nenhuma redução (0 %), padrão conservador (DUVIDAS D-12).")
        c.addWidget(self.ativar)
        self.faixa_padrao = self._faixa(FAIXA_PADRAO, "ambar", "aviso", "faixaPadraoReducao")
        c.addWidget(self.faixa_padrao)
        coluna.addWidget(g_ativar)

        g_tabela = QGroupBox("Tabela do edifício: número de pisos → redução")
        c = QVBoxLayout(g_tabela)
        linhas = []
        for l in (r.tabela if isinstance(r.tabela, list) else []):
            if not isinstance(l, LinhaReducao):
                continue
            pisos = float(l.pisos) if isinstance(l.pisos, (int, float)) and not isinstance(l.pisos, bool) else l.pisos
            perc = float(l.percentual) if isinstance(l.percentual, (int, float)) and not isinstance(l.percentual, bool) \
                else l.percentual
            linhas.append({"pisos": pisos, "percentual": perc, "origem": l.origem})
        self.tabela = TabelaEditavel(COLUNAS_TABELA, linhas)
        self.tabela.setObjectName("tabelaReducao")
        cab = self.tabela.horizontalHeader()
        cab.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        cab.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tabela.setMinimumHeight(165)
        self.tabela.setMaximumHeight(165)
        c.addWidget(self.tabela)
        botoes = QHBoxLayout()
        self.botao_adicionar = QPushButton("Adicionar linha")
        self.botao_adicionar.setObjectName("adicionarLinhaReducao")
        self.botao_remover = QPushButton("Remover linha")
        self.botao_remover.setObjectName("removerLinhaReducao")
        self.botao_modelo = QPushButton(icone("info"), "Carregar modelo NBR 6120:1980 para conferência")
        self.botao_modelo.setObjectName("carregarModelo1980")
        self.botao_modelo.setToolTip("Troca a tabela pela da NBR 6120:1980 2.2.1.8 (origem marcada a conferir). "
                                     "Não liga a redução.")
        botoes.addWidget(self.botao_adicionar)
        botoes.addWidget(self.botao_remover)
        botoes.addStretch(1)
        c.addLayout(botoes)
        linha_modelo = QHBoxLayout()
        linha_modelo.addWidget(self.botao_modelo)
        linha_modelo.addStretch(1)
        c.addLayout(linha_modelo)
        self.aviso_modelo = self._faixa(AVISO_MODELO_CARREGADO, "ambar", "aviso", "avisoModeloCarregado")
        self.aviso_modelo.hide()
        c.addWidget(self.aviso_modelo)
        c.addWidget(self._secundario(NOTA_TABELA))
        coluna.addWidget(g_tabela)

        g_excl = QGroupBox("Exclusões")
        c = QVBoxLayout(g_excl)
        c.addWidget(QLabel("Por tipo de pavimento"))
        linha = QHBoxLayout()
        self.caixas_tipo: dict[str, QCheckBox] = {}
        tipos_orig = r.tipos_excluidos if isinstance(r.tipos_excluidos, list) else []
        # Fundação nunca é piso (não há o que excluir); tipo desconhecido do arquivo aparece para poder desmarcar
        tipos = [t for t in TIPOS_PAVIMENTO if t != TIPO_FUNDACAO]
        tipos += [t for t in tipos_orig if t not in TIPOS_PAVIMENTO and isinstance(t, str)]
        for tipo in tipos:
            caixa = QCheckBox(tipo if tipo in TIPOS_PAVIMENTO else f"{tipo} (desconhecido)")
            caixa.setObjectName(f"excluirTipo_{tipo}")
            caixa.setChecked(tipo in tipos_orig)
            self.caixas_tipo[tipo] = caixa
            linha.addWidget(caixa)
        linha.addStretch(1)
        c.addLayout(linha)
        c.addWidget(QLabel("Por pavimento (todas as ocorrências)"))
        self.lista_pavimentos = QListWidget()
        self.lista_pavimentos.setObjectName("pavimentosExcluidos")
        self.lista_pavimentos.setMaximumHeight(110)
        self._preencher_pavimentos()
        c.addWidget(self.lista_pavimentos)
        c.addWidget(self._secundario(NOTA_EXCLUSOES))
        coluna.addWidget(g_excl)
        coluna.addStretch(1)
        return conteudo

    def _preencher_pavimentos(self) -> None:
        """Pavimentos de cima para baixo (ordem do domínio, `instancias`); ids excluídos que não existem
        no edifício aparecem marcados, para o usuário poder desmarcar (a validação aponta o erro)."""
        excl = self.original.pavimentos_excluidos if isinstance(self.original.pavimentos_excluidos, list) else []
        por_id = {p.id: p for p in self.edificio.pavimentos}
        ordem: list[str] = []
        for inst in reversed(self.edificio.instancias()):
            if inst.pavimento_id not in ordem:
                ordem.append(inst.pavimento_id)
        ordem += [pid for pid in por_id if pid not in ordem]
        for pid in ordem:
            p = por_id[pid]
            texto = f"{p.nome} — {p.tipo}" + (f" ×{p.repeticoes}" if isinstance(p.repeticoes, int) and p.repeticoes > 1
                                               else "")
            item = QListWidgetItem(texto)
            item.setData(Qt.ItemDataRole.UserRole, pid)
            item.setData(Qt.ItemDataRole.UserRole + 1, texto)
            item.setData(Qt.ItemDataRole.UserRole + 2, p.tipo)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if pid in excl else Qt.CheckState.Unchecked)
            self.lista_pavimentos.addItem(item)
        for pid in excl:
            if pid not in por_id:
                texto = f"Pavimento não encontrado (id {pid})"
                item = QListWidgetItem(icone("erro"), texto)
                item.setData(Qt.ItemDataRole.UserRole, pid)
                item.setData(Qt.ItemDataRole.UserRole + 1, texto)
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Checked)
                self.lista_pavimentos.addItem(item)

    def _grupo_resultados(self) -> QWidget:
        grupo = QGroupBox("Quadro por ocorrência (somente leitura)")
        caixa = QVBoxLayout(grupo)
        self.faixa_resultados = self._faixa(FAIXA_RESULTADOS, "ambar", "aviso", "faixaResultadosReducao")
        caixa.addWidget(self.faixa_resultados)
        self.pendencias = QListWidget()
        self.pendencias.setObjectName("pendenciasReducao")
        self.pendencias.setMaximumHeight(120)
        caixa.addWidget(self.pendencias)
        self.sem_resultados = self._faixa(SEM_RESULTADOS, "erro", "erro", "semResultadosReducao")
        caixa.addWidget(self.sem_resultados)
        self.linha_estado = QWidget()
        le = QHBoxLayout(self.linha_estado)
        le.setContentsMargins(0, 0, 0, 0)
        self.estado_icone = QLabel()
        le.addWidget(self.estado_icone, 0, Qt.AlignmentFlag.AlignTop)
        self.estado = QLabel()
        self.estado.setObjectName("estadoReducao")
        self.estado.setWordWrap(True)
        le.addWidget(self.estado, 1)
        caixa.addWidget(self.linha_estado)
        t = QTableWidget()
        t.setObjectName("quadroReducao")
        t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        t.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        t.setAlternatingRowColors(True)
        t.verticalHeader().hide()
        t.setColumnCount(len(COLUNAS_QUADRO))
        t.setHorizontalHeaderLabels(list(COLUNAS_QUADRO))
        cab = t.horizontalHeader()
        for k in range(len(COLUNAS_QUADRO)):
            cab.setSectionResizeMode(k, QHeaderView.ResizeMode.ResizeToContents)
        cab.setSectionResizeMode(len(COLUNAS_QUADRO) - 1, QHeaderView.ResizeMode.Stretch)
        t.setWordWrap(True)   # a origem é longa: quebra na própria célula
        self.quadro = t
        caixa.addWidget(t, 1)
        self.nota_quadro = self._secundario(NOTA_QUADRO, "notaQuadroReducao")
        caixa.addWidget(self.nota_quadro)
        self.espaco_sem_resultados = QWidget()
        caixa.addWidget(self.espaco_sem_resultados, 1)
        return grupo

    # --- leitura da tela ------------------------------------------------------------------
    def _tabela(self) -> list:
        anteriores = self.original.tabela if isinstance(self.original.tabela, list) else []
        linhas = []
        for k, l in enumerate(self.tabela.modelo.linhas):
            pisos, perc, origem = l.get("pisos"), l.get("percentual"), l.get("origem")
            if isinstance(pisos, float) and pisos.is_integer():
                pisos = int(pisos)                      # o domínio exige inteiro; 2,5 segue e a validação aponta
            if perc is None:
                perc = float("nan")                    # vazio: a validação do domínio aponta
            linha = LinhaReducao(pisos, perc, origem if isinstance(origem, str) else "")
            if k < len(anteriores) and anteriores[k] == linha:
                linha = copy.deepcopy(anteriores[k])
            linhas.append(linha)
        return linhas

    def _tipos_excluidos(self) -> list:
        marcados = {t for t, c in self.caixas_tipo.items() if c.isChecked()}
        orig = self.original.tipos_excluidos
        if isinstance(orig, list):
            # Fundação (sem checkbox) e itens que não são texto passam do original intactos
            fixos = [t for t in orig if t not in self.caixas_tipo]
            if marcados | set(fixos) == set(orig) and len(set(orig)) == len(orig):
                return list(orig)
        else:
            fixos = []
        ordem = [t for t in TIPOS_PAVIMENTO if t in marcados or t in fixos]
        return ordem + [t for t in self.caixas_tipo if t not in TIPOS_PAVIMENTO and t in marcados]

    def _pavimentos_excluidos(self) -> list:
        marcados = []
        for k in range(self.lista_pavimentos.count()):
            item = self.lista_pavimentos.item(k)
            if item.checkState() == Qt.CheckState.Checked:
                marcados.append(item.data(Qt.ItemDataRole.UserRole))
        orig = self.original.pavimentos_excluidos
        if isinstance(orig, list) and set(marcados) == set(orig) and len(set(orig)) == len(orig):
            return list(orig)
        return marcados

    def reducao(self) -> ReducaoSobrecarga:
        """A configuração como está na tela (cópia nova; percentual em %). Campos que a tela não edita
        passam do original intactos."""
        r = copy.deepcopy(self.original)
        if not (self.ativar.isChecked() == (self.original.ativada is True) and not isinstance(r.ativada, bool)):
            r.ativada = self.ativar.isChecked()
        r.tabela = self._tabela()
        r.tipos_excluidos = self._tipos_excluidos()
        r.pavimentos_excluidos = self._pavimentos_excluidos()
        return r

    def edificio_com_reducao(self) -> Edificio:
        e = copy.deepcopy(self.edificio)
        e.reducao_sobrecarga = self.reducao()
        return e

    def alterado(self) -> bool:
        return self.reducao() != self.original

    def problemas(self) -> list[tuple[str, str]]:
        """(severidade, mensagem): validação do domínio da redução e erros dos pavimentos."""
        e = self.edificio_com_reducao()
        lista = []
        for p in validar(Projeto(edificios=[e])):
            if p.caminho.startswith("edificios[0].reducao_sobrecarga"):
                lista.append((p.severidade, p.mensagem))
            elif p.caminho.startswith("edificios[0].pavimentos") and p.severidade == ERRO:
                lista.append((ERRO, f"Pavimentos: {p.mensagem}"))
        if not self.tabela.valido():
            lista.insert(0, (ERRO, "Há célula com valor inválido na tabela (veja a mensagem na célula)."))
        return lista

    def erros_da_reducao(self) -> list[str]:
        """Erros que bloqueiam o OK desta janela (os dos pavimentos se corrigem na janela Dados do edifício)."""
        return [m for s, m in self.problemas() if s == ERRO and not m.startswith("Pavimentos: ")]

    # --- ações ---------------------------------------------------------------------------
    def adicionar_linha(self) -> None:
        pisos = [l.get("pisos") for l in self.tabela.modelo.linhas if isinstance(l.get("pisos"), float)]
        self.tabela.modelo.adicionar_linha({"pisos": max(pisos) + 1.0 if pisos else 1.0, "percentual": 0.0,
                                            "origem": ""})
        self.tabela.selectRow(self.tabela.modelo.rowCount() - 1)

    def remover_linha(self) -> None:
        r = self.tabela.currentIndex().row()
        if 0 <= r < self.tabela.modelo.rowCount():
            self.tabela.modelo.remover_linha(r)

    def carregar_modelo_1980(self) -> None:
        """Troca a tabela da tela pelo modelo da 1980 (domínio, `carregar_modelo_1980`). Não liga a redução."""
        modelo = ReducaoSobrecarga()
        modelo.carregar_modelo_1980()
        m = self.tabela.modelo
        for k in reversed(range(m.rowCount())):
            m.remover_linha(k)
        for l in modelo.tabela:
            m.adicionar_linha({"pisos": float(l.pisos), "percentual": float(l.percentual), "origem": l.origem})
        self.modelo_carregado = True
        self.aviso_modelo.show()
        self._atualizar()

    # --- estado --------------------------------------------------------------------------
    def _atualizar(self) -> None:
        if not hasattr(self, "barra"):
            return
        tipos = {t for t, c in self.caixas_tipo.items() if c.isChecked()}
        self.lista_pavimentos.blockSignals(True)
        for k in range(self.lista_pavimentos.count()):
            item = self.lista_pavimentos.item(k)
            tipo = item.data(Qt.ItemDataRole.UserRole + 2)
            texto = item.data(Qt.ItemDataRole.UserRole + 1)
            if tipo == TIPO_FUNDACAO:
                texto += " (não é piso)"
            elif tipo in tipos:
                texto += " (tipo já excluído)"
            item.setText(texto)
        self.lista_pavimentos.blockSignals(False)

        erros = self.erros_da_reducao()
        alterado = self.alterado()
        self.barra.botao_aplicar.setEnabled(not erros and alterado)
        if erros:
            self.barra.motivo.setText("Corrija os erros da redução (lista à direita)")
        elif not alterado:
            self.barra.motivo.setText("Nada alterado")
        else:
            self.barra.motivo.setText("Grava com o OK da janela Dados do edifício (um passo de desfazer).")
        self._mostrar_resultados()

    def _mostrar_resultados(self) -> None:
        problemas = self.problemas()
        self.pendencias.clear()
        for severidade, mensagem in problemas:
            QListWidgetItem(icone("erro" if severidade == ERRO else "aviso"),
                            ("Erro: " if severidade == ERRO else "Aviso: ") + mensagem, self.pendencias)
        self.pendencias.setVisible(bool(problemas))
        ocorrencias = None
        if not any(s == ERRO for s, _ in problemas):
            try:
                ocorrencias = reducao_por_ocorrencia(self.edificio_com_reducao())
            except ReducaoInvalida as erro:   # rede de segurança: a validação deveria ter apontado
                QListWidgetItem(icone("erro"), f"Erro: {erro}", self.pendencias)
                self.pendencias.show()
        valido = ocorrencias is not None
        self.sem_resultados.setVisible(not valido)
        self.quadro.setVisible(valido)
        self.espaco_sem_resultados.setVisible(not valido)
        self.linha_estado.setVisible(valido)
        self.nota_quadro.setVisible(valido)
        self.resultados_visiveis = valido
        if not valido:
            self.quadro.setRowCount(0)
            return
        if self.ativar.isChecked():
            self.estado_icone.setPixmap(icone("aviso").pixmap(16, 16))
            self.estado.setText("Redução ligada: percentuais pela tabela do edifício.")
        else:
            self.estado_icone.setPixmap(icone("info").pixmap(16, 16))
            self.estado.setText(f"Redução desligada: 0 % em todos os elementos ({ORIGEM_DESATIVADA}).")
        self._preencher_quadro(ocorrencias)

    @staticmethod
    def _item(texto: str, numero: bool = False, dica: str = "") -> QTableWidgetItem:
        item = QTableWidgetItem(texto)
        if numero:
            item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if dica:
            item.setToolTip(dica)
        return item

    def _preencher_quadro(self, ocorrencias) -> None:
        t = self.quadro
        linhas = list(reversed(ocorrencias))   # de cima para baixo, como a aba Pavimentos
        t.setRowCount(len(linhas))
        for r, o in enumerate(linhas):
            t.setItem(r, 0, self._item(o.nome, dica="Pisos que atuam: " + (", ".join(o.pisos_atuantes) or "nenhum")))
            t.setItem(r, 1, self._item(_lista_curta(o.excluidos), dica=", ".join(o.excluidos)))
            t.setItem(r, 2, self._item(_lista_curta(o.contribuintes), dica=", ".join(o.contribuintes)))
            t.setItem(r, 3, self._item(str(o.n_pisos), numero=True))
            t.setItem(r, 4, self._item(_fmt(o.percentual, 1), numero=True))
            t.setItem(r, 5, self._item(_fmt(o.multiplicador, 3), numero=True))
            origem = self._item(o.origem, dica=o.origem)
            if o.origem.endswith(ORIGEM_MODELO_1980):
                origem.setIcon(icone("aviso"))
            t.setItem(r, 6, origem)
        t.resizeRowsToContents()
