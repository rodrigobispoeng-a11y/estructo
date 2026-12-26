"""Apoios da escada (K.10b, pedido do Eng. Rodrigo de 13/11/2026 12h02): tabela com uma linha por apoio.

Abre pelo botão "Apoios…" do grupo Apoios do painel da escada. Cada linha: o elemento de apoio (escolhido numa lista dos
elementos da planta da escada e das plantas dos níveis onde ela nasce e morre: vigas, lajes, muros e os pilares que
passam por elas), o tipo (sai do elemento), o extremo (Início, Fim ou Patamar) e a ligação (Articulada ou Engastada).
K.10c: «Escolher na planta» fecha a janela com `ESCOLHER`; a janela principal espera o clique no elemento e a reabre com
a lista em edição (`apoios`) e o elemento clicado na linha escolhida (ou numa linha nova). A janela só monta a lista:
quem aplica é o painel, pelo comando de domínio `alterar` (uma ação só no Ctrl+Z). Nenhum cálculo aqui.
"""
from __future__ import annotations

import copy
from dataclasses import replace

from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QHeaderView, QLabel, QPushButton, QTableWidget, QVBoxLayout, QWidget,
)

from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo.escadas import validar_apoios_escada
from estructo_ui.entrada import BarraAplicarCancelar, CampoEscolha
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

COLUNAS = ("Elemento", "Tipo", "Extremo", "Ligação")
ESCOLHER = 2                       # K.10c: código do done() de «Escolher na planta»
NOTA = ("Uma linha por apoio. <b>Início</b>: o pé do lance; <b>Fim</b>: o topo; <b>Patamar</b>: apoio intermediário. "
        "Ligação <b>articulada</b> (padrão) libera a rotação em torno da aresta de apoio; <b>engastada</b> a impede. "
        "A entrada dos apoios no modelo de análise é da frente de Análise (viga e muro por elos rígidos, laje como apoio "
        "linear na grelha, pilar pontual).")


def candidatos(edificio, escada: el.Escada, pavimento_id: str) -> list[tuple[str, str, str]]:
    """[(rótulo, id, tipo)] dos elementos que podem apoiar a escada: vigas, lajes, muros e blocos (K.10f) da planta da escada e das
    plantas dos níveis vinculados dela (onde nasce e onde morre), e os pilares que passam por essas plantas."""
    ids_plantas = [pavimento_id] + [n.pavimento for n in (escada.nivel_inicio, escada.nivel_fim)
                                    if n is not None and n.pavimento and n.pavimento != pavimento_id]
    saida: list[tuple[str, str, str]] = []
    vistos: set[str] = set()
    for pid in dict.fromkeys(ids_plantas):
        pav = next((p for p in edificio.pavimentos if p.id == pid), None)
        if pav is None:
            continue
        for tipo, lista in (("Viga", pav.vigas), ("Laje", pav.lajes), ("Muro", pav.muros), ("Bloco", pav.blocos)):
            for x in lista:
                if x.id not in vistos:
                    vistos.add(x.id)
                    saida.append((f"{x.nome} ({tipo}, {pav.nome})", x.id, tipo))
        for pil in edificio.pilares:
            if pil.id not in vistos and pil.lance(pid) is not None:
                vistos.add(pil.id)
                saida.append((f"{pil.nome} (Pilar)", pil.id, "Pilar"))
    return saida


class JanelaApoiosEscada(QDialog):
    """`apoios()` devolve a lista editada (nova; a escada não muda aqui)."""

    def __init__(self, escada: el.Escada, edificio, pavimento_id: str, pai: QWidget | None = None,
                 apoios: list | None = None) -> None:
        """`apoios`: a lista em edição ao reabrir depois de «Escolher na planta» (K.10c); o «alterado» continua medido
        contra os apoios da escada."""
        super().__init__(pai)
        self.setObjectName("janelaApoiosEscada")
        self.setWindowTitle(f"Apoios da escada — {escada.nome}")
        self.resize(760, 340)
        self.escada, self.edificio = escada, edificio
        self._inicial = copy.deepcopy(list(escada.apoios))
        em_edicao = copy.deepcopy(list(apoios)) if apoios is not None else copy.deepcopy(self._inicial)
        self.linha_a_escolher: int | None = None
        self.opcoes = candidatos(edificio, escada, pavimento_id)
        self._tipos = {i: t for _r, i, t in self.opcoes}
        for a in self._inicial + em_edicao:            # apoio cujo elemento foi apagado: continua na lista, marcado
            if a.elemento_id not in self._tipos:
                try:
                    tipo, _p, _k, obj = cm.localizar(edificio, a.elemento_id)
                    tipo = el.tipo_de_apoio(tipo)
                    rotulo = f"{obj.nome} ({tipo})"
                except cm.ComandoRecusado:
                    tipo, rotulo = a.tipo, f"(apagado: {a.tipo})"
                self.opcoes.append((rotulo, a.elemento_id, tipo))
                self._tipos[a.elemento_id] = tipo
        self.linhas: list[dict[str, QWidget]] = []
        coluna = QVBoxLayout(self)
        self.tabela = QTableWidget(0, len(COLUNAS))
        self.tabela.setObjectName("tabelaApoiosEscada")
        self.tabela.setHorizontalHeaderLabels(COLUNAS)
        self.tabela.verticalHeader().setDefaultSectionSize(34)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        coluna.addWidget(self.tabela, 1)
        botoes = QHBoxLayout()
        self.botao_adicionar = QPushButton("Adicionar apoio")
        self.botao_adicionar.setObjectName("adicionarApoio")
        self.botao_remover = QPushButton("Remover apoio")
        self.botao_remover.setObjectName("removerApoio")
        self.botao_escolher = QPushButton("Escolher na planta")
        self.botao_escolher.setObjectName("escolherNaPlanta")
        self.botao_escolher.setToolTip("Fecha esta janela até você clicar no elemento de apoio na planta (ou no 3D); "
                                       "vale para a linha escolhida, ou cria uma linha nova. Clicar no vazio volta.")
        self.botao_adicionar.clicked.connect(lambda *_: self.adicionar())
        self.botao_remover.clicked.connect(lambda *_: self.remover())
        self.botao_escolher.clicked.connect(lambda *_: self.escolher_na_planta())
        botoes.addWidget(self.botao_adicionar)
        botoes.addWidget(self.botao_remover)
        botoes.addWidget(self.botao_escolher)
        botoes.addStretch(1)
        coluna.addLayout(botoes)
        nota = QLabel(NOTA)
        nota.setWordWrap(True)
        pintar(nota, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(nota)
        self.erros = QLabel()
        self.erros.setObjectName("errosApoiosEscada")
        pintar(self.erros, lambda: f"color:{CORES.vermelho};")
        self.erros.setWordWrap(True)
        coluna.addWidget(self.erros)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        for a in em_edicao:
            self._nova_linha(a)
        self._atualizar()

    # --- API ---------------------------------------------------------------------------
    def adicionar(self, elemento_id: str | None = None) -> None:
        """Linha nova com o elemento dado (ou o primeiro candidato), no início e articulada."""
        if not self.opcoes:
            return
        ident = elemento_id if elemento_id in self._tipos else self.opcoes[0][1]
        self._nova_linha(el.ApoioEscada(ident, self._tipos[ident]))
        self._atualizar()

    def escolher_na_planta(self) -> None:
        """K.10c: fecha com `ESCOLHER`; `linha_a_escolher` é a linha atual (−1: linha nova)."""
        self.linha_a_escolher = self.tabela.currentRow() if 0 <= self.tabela.currentRow() < len(self.linhas) else -1
        self.done(ESCOLHER)

    def ids_candidatos(self) -> set[str]:
        return set(self._tipos)

    def definir_elemento(self, linha: int, elemento_id: str) -> bool:
        """K.10c: põe o elemento clicado na linha (−1 ou fora da tabela: linha nova, no início e articulada). Falso se
        o elemento não pode apoiar a escada."""
        if elemento_id not in self._tipos:
            return False
        if 0 <= linha < len(self.linhas):
            self.linhas[linha]["elemento"].definir_valor(elemento_id)
            self._ao_trocar_elemento(self.linhas[linha])
            self.tabela.setCurrentCell(linha, 0)
        else:
            self.adicionar(elemento_id)
            self.tabela.setCurrentCell(len(self.linhas) - 1, 0)
        return True

    def remover(self, linha: int | None = None) -> None:
        if linha is None:
            linha = self.tabela.currentRow() if self.tabela.currentRow() >= 0 else len(self.linhas) - 1
        if 0 <= linha < len(self.linhas):
            self.tabela.removeRow(linha)
            del self.linhas[linha]
            self._atualizar()

    def apoios(self) -> list[el.ApoioEscada]:
        saida = []
        for c in self.linhas:
            ident = c["elemento"].valor()
            saida.append(el.ApoioEscada(ident, self._tipos.get(ident, ""), c["extremo"].valor(), c["ligacao"].valor()))
        return saida

    def alterado(self) -> bool:
        return self.apoios() != self._inicial

    # --- interno -----------------------------------------------------------------------
    def _nova_linha(self, a: el.ApoioEscada) -> None:
        linha = self.tabela.rowCount()
        self.tabela.insertRow(linha)
        campos: dict[str, QWidget] = {
            "elemento": CampoEscolha([(r, i) for r, i, _t in self.opcoes], a.elemento_id),
            "tipo": QLabel(self._tipos.get(a.elemento_id, a.tipo)),
            "extremo": CampoEscolha([(x, x) for x in el.EXTREMOS_APOIO_ESCADA], a.extremo),
            "ligacao": CampoEscolha([(x, x) for x in el.LIGACOES_APOIO_ESCADA], a.ligacao),
        }
        campos["elemento"].escolhaAlterada.connect(lambda *_, c=campos: self._ao_trocar_elemento(c))
        campos["extremo"].escolhaAlterada.connect(lambda *_: self._atualizar())
        campos["ligacao"].escolhaAlterada.connect(lambda *_: self._atualizar())
        for col, chave in enumerate(("elemento", "tipo", "extremo", "ligacao")):
            campos[chave].setObjectName(f"{chave}_{linha}")
            self.tabela.setCellWidget(linha, col, campos[chave])
        self.linhas.append(campos)

    def _ao_trocar_elemento(self, campos: dict[str, QWidget]) -> None:
        campos["tipo"].setText(self._tipos.get(campos["elemento"].valor(), ""))
        self._atualizar()

    def _atualizar(self) -> None:
        from estructo.modelo import ERRO
        erros = [p.mensagem for p in validar_apoios_escada(self.edificio, replace(self.escada, apoios=self.apoios()),
                                                           "escada") if p.severidade == ERRO]
        self.erros.setText("\n".join(erros))
        alterado = self.alterado()
        self.barra.botao_aplicar.setEnabled(alterado and not erros)
        self.barra.motivo.setText(f"Corrija {len(erros)} apoio(s)" if erros else ("" if alterado else "Nada alterado"))
        self.botao_remover.setEnabled(bool(self.linhas))
        self.botao_adicionar.setEnabled(bool(self.opcoes))
