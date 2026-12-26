"""IU.TM2 (25/12/2026): Dividir peças, Unir peças, Ajustar ponta, Cortar e Copiar para pavimentos, na janela principal e nas
janelas do aço (vistas de trabalho e nós e barras). O modelo só muda pelos comandos de `modelo.edicao_especial`."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QFormLayout, QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem, QMenu, QPushButton,
                               QRadioButton, QSpinBox, QVBoxLayout)

from estructo.modelo import comandos as cm
from estructo.modelo import edicao_especial as ee
from estructo_ui.entrada import BarraAplicarCancelar, CampoNumerico

PECAS = ("Viga", "BarraMetalica")


class JanelaDividir(QDialog):
    """Partes iguais ou a distância de uma das pontas."""

    def __init__(self, nomes: list[str], menor: float, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaDividirPecas")
        self.setWindowTitle("Dividir peças")
        coluna = QVBoxLayout(self)
        texto = ", ".join(nomes[:6]) + (f" e mais {len(nomes) - 6}" if len(nomes) > 6 else "")
        tamanho = f"{menor:.2f}".replace(".", ",")
        rotulo = QLabel(f"<b>{texto}</b><br>{'Comprimento' if len(nomes) == 1 else 'Comprimento da menor'}: {tamanho} m")
        rotulo.setWordWrap(True)
        coluna.addWidget(rotulo)
        campos = QFormLayout()
        self.em_partes, self.por_distancia = QRadioButton("Partes iguais"), QRadioButton("Distância")
        self.partes = QSpinBox(minimum=2, maximum=ee.MAXIMO_DE_PARTES)
        self.distancia = CampoNumerico("coordenada", round(menor / 2, 3))
        self.do_fim = QCheckBox("A partir da ponta final")
        campos.addRow(self.em_partes, self.partes)
        campos.addRow(self.por_distancia, self.distancia)
        campos.addRow("", self.do_fim)
        coluna.addLayout(campos)
        self.em_partes.toggled.connect(self._ligar)
        self.em_partes.setChecked(True)
        self.barra = BarraAplicarCancelar()
        self.barra.motivo.clear()
        self.barra.botao_aplicar.setText("Dividir")
        self.barra.botao_aplicar.setEnabled(True)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        coluna.addWidget(self.barra)

    def _ligar(self, em_partes: bool) -> None:
        self.partes.setEnabled(em_partes)
        self.distancia.setEnabled(not em_partes)
        self.do_fim.setEnabled(not em_partes)

    def pedido(self) -> dict:
        if self.em_partes.isChecked():
            return {"partes": self.partes.value()}
        return {"distancia": self.distancia.valor() or 0.0, "do_fim": self.do_fim.isChecked()}


class JanelaPavimentos(QDialog):
    """Os pavimentos que recebem a cópia, do mais alto para o mais baixo."""

    def __init__(self, n: int, pavimentos: list[tuple[str, str, float]], origem_id: str, pai=None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaCopiarPavimentos")
        self.setWindowTitle("Copiar para pavimentos")
        self.resize(340, 420)
        coluna = QVBoxLayout(self)
        rotulo = QLabel(f"{n} elemento(s) nas mesmas coordenadas de cada pavimento marcado. Os pilares não entram: eles vão do "
                        "pavimento em que nascem ao em que morrem.")
        rotulo.setWordWrap(True)
        coluna.addWidget(rotulo)
        self.lista = QListWidget()
        for ident, nome, cota in pavimentos:
            item = QListWidgetItem(f"{nome}  ({cota:+.2f} m)".replace(".", ","))
            item.setData(Qt.ItemDataRole.UserRole, ident)
            if ident == origem_id:
                item.setText(item.text() + "  (o da seleção)")
                item.setFlags(Qt.ItemFlag.NoItemFlags)
            else:
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Unchecked)
            self.lista.addItem(item)
        self.lista.itemChanged.connect(lambda *_: self.barra.botao_aplicar.setEnabled(bool(self.destinos())))
        coluna.addWidget(self.lista, 1)
        linha = QHBoxLayout()
        for texto, estado in (("Todos", Qt.CheckState.Checked), ("Nenhum", Qt.CheckState.Unchecked)):
            botao = QPushButton(texto)
            botao.clicked.connect(lambda _=False, e=estado: self._marcar(e))
            linha.addWidget(botao)
        linha.addStretch(1)
        coluna.addLayout(linha)
        self.barra = BarraAplicarCancelar()
        self.barra.motivo.clear()
        self.barra.botao_aplicar.setText("Copiar")
        self.barra.botao_aplicar.setEnabled(False)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        coluna.addWidget(self.barra)

    def _itens(self) -> list[QListWidgetItem]:
        itens = (self.lista.item(k) for k in range(self.lista.count()))
        return [i for i in itens if i.flags() & Qt.ItemFlag.ItemIsUserCheckable]

    def _marcar(self, estado) -> None:
        for item in self._itens():
            item.setCheckState(estado)

    def destinos(self) -> list[str]:
        return [i.data(Qt.ItemDataRole.UserRole) for i in self._itens() if i.checkState() == Qt.CheckState.Checked]


class EdicaoEspecial:
    """Os comandos sobre a seleção de uma janela. `na_linha(comando)` começa o comando de cliques na planta; None nas janelas do
    aço, que não têm planta."""

    def __init__(self, pai, edificio, selecao, executar, avisar, na_linha=None) -> None:
        self.pai, self._edificio, self._selecao, self._executar, self.avisar = pai, edificio, selecao, executar, avisar
        self.na_linha = na_linha

    def acoes(self) -> dict:
        return {"editar.dividir": self.dividir, "editar.unir": self.unir, "editar.ajustar_ponta": self.ajustar_ponta,
                "editar.copiar_pavimentos": self.copiar_para_pavimentos}

    # --- a seleção ------------------------------------------------------------------------------------------------------
    def _escolhidos(self, tipos=None) -> list[tuple[str, object]]:
        """(tipo, objeto) dos escolhidos, na ordem dos nomes."""
        e, saida = self._edificio(), []
        for ident in self._selecao() if e is not None else ():
            try:
                tipo, _pav, _i, objeto = cm.localizar(e, ident)
            except cm.ComandoRecusado:
                continue
            if tipos is None or tipo in tipos:
                saida.append((tipo, objeto))
        return sorted(saida, key=lambda x: (x[0], cm._numero_do_titulo(x[1].nome), x[1].nome))  # noqa: SLF001

    def _pecas(self, rotulo: str) -> list:
        pecas = [o for _t, o in self._escolhidos(PECAS)]
        if not pecas:
            self.avisar(f"{rotulo}: escolha antes as vigas ou as barras metálicas")
        return pecas

    def _fazer(self, rotulo: str, comando) -> bool:
        try:
            dif = comando()
        except cm.ComandoRecusado as recusa:
            self.avisar(f"{rotulo}: {recusa}")
            return False
        if not self._executar(dif):
            return False
        self.avisar(f"{dif.descricao}; Ctrl+Z desfaz")
        return True

    def _nomear(self, objeto, usados):
        from estructo.modelo.titulos import padrao_do_tipo, proximo_titulo
        projeto = getattr(self.pai, "projeto", None)
        return proximo_titulo(padrao_do_tipo(projeto.padroes_titulo if projeto else [], "Viga"), usados)

    # --- comandos -------------------------------------------------------------------------------------------------------
    def executar_janela(self, janela) -> bool:
        """Gancho dos testes."""
        return bool(janela.exec())

    def dividir(self) -> bool:
        pecas = self._pecas("Dividir")
        if not pecas:
            return False
        janela = JanelaDividir([p.nome for p in pecas], min(map(ee.comprimento, pecas)), self.pai)
        if not self.executar_janela(janela):
            return False
        return self._fazer("Dividir", lambda: ee.dividir(self._edificio(), [p.id for p in pecas], nomear=self._nomear, **janela.pedido()))

    def unir(self) -> bool:
        pecas = self._pecas("Unir")
        return bool(pecas) and self._fazer("Unir", lambda: ee.unir(self._edificio(), [p.id for p in pecas]))

    def perguntar_peca(self, nomes: list[str]) -> str | None:
        """Gancho dos testes: até que peça vão as outras."""
        nome, ok = QInputDialog.getItem(self.pai, "Ajustar ponta", "As pontas das outras barras escolhidas vão até:", nomes, 0, False)
        return nome if ok else None

    def ajustar_ponta(self) -> bool:
        """Na planta, até uma linha de dois cliques; só com barras metálicas e a peça de referência, até o eixo dela."""
        escolhidos = self._escolhidos(("Pilar", *PECAS))
        barras = [o for t, o in escolhidos if t == "BarraMetalica"]
        if len(escolhidos) > 1 and barras and (self.na_linha is None or not any(t == "Viga" for t, _o in escolhidos)):
            return self.ajustar_ate_a_peca()
        if self.na_linha is None:
            self.avisar("Ajustar ponta: escolha as barras e a peça até onde elas vão")
            return False
        return bool(self._pecas("Ajustar ponta")) and self.na_linha("ajustar_pecas")

    def ajustar_ate_a_peca(self) -> bool:
        escolhidos = self._escolhidos(("Pilar", *PECAS))
        outras = [o for t, o in escolhidos if t != "BarraMetalica"]
        opcoes = {o.nome: o.id for o in (outras or [o for _t, o in escolhidos])}
        nome = next(iter(opcoes)) if len(opcoes) == 1 else self.perguntar_peca(list(opcoes))
        if nome is None:
            return False
        return self._fazer("Ajustar ponta", lambda: ee.ajustar_na_peca(self._edificio(), [o.id for _t, o in escolhidos], opcoes[nome]))

    def menu_cortar(self) -> QMenu:
        menu = QMenu(self.pai)
        menu.setObjectName("menuCortar")
        for comando, texto in (("cortar_linha", "Por linha…"), ("cortar_poligono", "Por contorno…"), ("cortar_peca", "Por outra peça…")):
            menu.addAction(texto, lambda c=comando: bool(self._pecas("Cortar")) and self.na_linha(c))
        return menu

    def na_planta(self, planta, tipo: str, pontos) -> bool:
        """Os cliques do comando na planta. True volta ao Selecionar."""
        e, ids = planta.edificio, list(self._selecao())
        if e is None:
            return False
        if tipo == "AjustarPecas":
            return self._fazer("Ajustar ponta", lambda: ee.ajustar_na_linha(e, ids, *pontos[:2]))
        if tipo == "CortarLinha":
            return self._fazer("Cortar", lambda: ee.cortar_por_linha(e, ids, *pontos[:3], nomear=self._nomear))
        if tipo == "CortarPoligono":
            if len(pontos) == 2:
                (x0, y0), (x1, y1) = pontos
                pontos = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            return self._fazer("Cortar", lambda: ee.cortar_por_poligono(e, ids, pontos, self._nomear))
        figura = self.pai._figura_no_ponto(planta, pontos[0], tipos=("Pilar", "Viga", "Laje"), fora=ids)  # noqa: SLF001
        if figura is None:
            self.avisar("Cortar: clique num pilar, numa viga ou numa laje que não esteja escolhida")
            return False
        return self._fazer("Cortar", lambda: ee.cortar_por_poligono(
            e, [i for i in ids if i != figura.elemento_id], ee.contorno_da_peca(e, figura.elemento_id, planta.pavimento_ativo), self._nomear))

    def copiar_para_pavimentos(self) -> bool:
        e = self._edificio()
        ids = [o.id for _t, o in self._escolhidos()]
        if not ids:
            self.avisar("Copiar para pavimentos: escolha antes os elementos")
            return False
        from estructo.modelo.barras_metalicas import pavimento_da_barra
        origens = {pavimento_da_barra(e, o) if t == "BarraMetalica" else cm.localizar(e, o.id)[1] for t, o in self._escolhidos()} - {""}
        pavimentos = [(p.id, p.nome, p.cota) for p in sorted(e.pavimentos, key=lambda p: -p.cota)]
        janela = JanelaPavimentos(len(ids), pavimentos, next(iter(origens)) if len(origens) == 1 else "", self.pai)
        return self.executar_janela(janela) and self._fazer("Copiar para pavimentos",
                                                             lambda: ee.copiar_para_pavimentos(e, ids, janela.destinos()))

    def menu_das_barras(self, pai) -> QMenu:
        """O menu das janelas do aço."""
        menu = QMenu(pai)
        menu.setObjectName("menuEditarPecas")
        for texto, acao in (("Dividir…", self.dividir), ("Unir", self.unir), ("Ajustar ponta até outra peça…", self.ajustar_ponta),
                            ("Copiar para pavimentos…", self.copiar_para_pavimentos)):
            menu.addAction(texto, acao)
        return menu
