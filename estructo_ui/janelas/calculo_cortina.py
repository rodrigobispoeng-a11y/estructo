"""P.6h3: calcular uma cortina de estacas lançada no modelo (Geotecnia › Processar › Calcular contenção, com a cortina
selecionada), como o «Calcular muro» (P.6c8d1).

A cortina já tem tudo o que o cálculo usa (linha, tipologia, ø, espaçamento, H, solo, NA, sobrecarga), então a janela
calcula ao abrir pelo motor do MuroCalc (`fundacoes.cortinas.dimensionamento.dimensionar_cortina`) e mostra, por
trecho, a ficha, a estaca, a armadura e a viga, as verificações do app (geotecnia, ELU, ELS, deslocamento), as
hipóteses e os avisos. Só leitura: para mudar o cálculo, mude a cortina no painel de propriedades ou os critérios
«Cortinas de estacas» na Central e clique em Recalcular. A tela não calcula: chama o domínio e converte na borda.
"""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from estructo import unidades as un
from estructo.fundacoes.cortinas import dimensionamento as dc
from estructo_ui.textos_tela import nas_unidades_da_tela

CABECALHO = ("Trecho", "Item", "Valor", "Situação")


def _n(v, casas=2) -> str:
    return un.formatar_numero(float(v), casas)


def linhas_do_trecho(t: dc.TrechoDimensionado) -> list[tuple[str, str, str, str, str]]:
    """(trecho, item, valor, situação, dica) da tabela: o que o motor deu para o trecho, nas unidades da tela (m, cm,
    kN, kN·m por estaca), e os grupos de verificação do app com os avisos deles na dica."""
    r = t.analise.get("resumo", {}) if isinstance(t.analise, dict) else {}
    a = t.armadura or {}
    esp = a.get("espiral") or {}
    saida = [
        (t.nome, "Estacas", f"{t.n_estacas} × ø{_n(100 * r.get('D', 0.0), 0)} cm, s = {_n(100 * t.s_real, 1)} cm "
                            f"({r.get('tipo', '').lower()})", "", ""),
        (t.nome, "Ficha", f"{_n(t.ficha)} m (Blum, informativo: {_n(r.get('ficha_blum_informativo', 0.0))} m)",
         r.get("estado_ficha", ""), f"método {r.get('metodo_ficha', '')}"),
        (t.nome, "Comprimento da estaca", f"{_n(t.comprimento_estaca)} m (pé na cota {_n(t.cota_pe)})", "", ""),
        (t.nome, "Esforços por estaca", f"Md = {_n(t.Md, 1)} kN·m; Vd = {_n(t.Vd, 1)} kN", "", ""),
        (t.nome, "Armadura da estaca",
         f"{a.get('n', 0)} ø{_n(a.get('diameter', 0.0), 1)} + espiral ø{_n(esp.get('diameter', 0.0), 1)} "
         f"c/ {_n(100 * float(esp.get('passo', 0.0) or 0.0), 1)} cm", "", ""),
    ]
    desl = r.get("deslocamento") or {}
    if desl:
        saida.append((t.nome, "Deslocamento do topo",
                      f"δ = {_n(1000 * desl.get('delta', 0.0), 1)} mm (limite {_n(1000 * desl.get('limite', 0.0), 1)} mm)",
                      desl.get("estado", ""), ""))
    for g in (r.get("status") or {}).values():
        saida.append((t.nome, g.get("rotulo", ""), f"{g.get('n', 0)} verificação(ões)", g.get("estado", ""),
                      "\n".join(g.get("avisos") or ())))
    return saida


SUGESTAO, FORA_DA_TABELA = "Sugestão", "Fora da tabela"
CABECALHO_ESTRONCAS = ("Trecho", "Laje", "Profundidade", "Reação por metro", "Seção sugerida")


def linhas_das_estroncas(sugestoes) -> list[tuple[str, str, str, str, str, str, str]]:
    """FR.9a (França 9505, D-1244): uma linha por laje que trava cada trecho: (trecho, laje, profundidade, reação
    característica por metro na unidade da tela, seção sugerida, situação, dica); fora da tabela em vermelho."""
    from estructo.fundacoes.cortinas import estroncas as es
    saida = []
    for s in sugestoes:
        rk = un.formatar_grandeza(s.rk_m, "forca_por_comprimento", 2, com_unidade=True)
        if s.tracao:
            rk += " (tração)"
        texto = s.texto + (" tracionada: prever a ligação à cortina" if s.tracao and not s.fora_da_tabela else "")
        saida.append((s.trecho, s.laje, f"z = {_n(s.z)} m", rk, texto,
                      FORA_DA_TABELA if s.fora_da_tabela else SUGESTAO,
                      "Reação característica da laje por metro de cortina na fase final (empuxo em repouso), a mesma "
                      "que vai ao pórtico" + ("; tração: a laje puxa a cortina" if s.tracao else "") +
                      f". Pré-dimensionamento pela tabela do {es.FONTE}; limites e seções nos critérios «Cortinas de "
                      "estacas». Só sugestão: não muda o modelo nem a prancha."))
    return saida


class JanelaCalculoCortina(QWidget):
    """Cálculo da cortina do modelo. `calculado(ResultadoCortina)` sai a cada cálculo."""
    calculado = Signal(object)

    def __init__(self, projeto, edificio, pavimento_id: str, cortina, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("janelaCalculoCortina")
        self.setWindowTitle(f"Cortina {cortina.nome} — cálculo")
        self.resize(1200, 760)
        self.projeto, self.edificio, self.pavimento_id, self.cortina = projeto, edificio, pavimento_id, cortina
        self.resultado: dc.ResultadoCortina | None = None
        col = QVBoxLayout(self)
        from estructo_ui.janelas import veredito_cortina as jvr
        self.faixa_veredito = jvr.FaixaVeredito()              # P.6h9c: passa ou não, no topo
        self.faixa_veredito.clicada.connect(lambda: self.abrir_analise().abas.setCurrentIndex(1))
        col.addWidget(self.faixa_veredito)
        self.resumo = QLabel()
        self.resumo.setWordWrap(True)
        col.addWidget(self.resumo)
        self.tabela = QTableWidget(0, len(CABECALHO))
        self.tabela.setObjectName("tabelaCalculoCortina")
        self.tabela.setHorizontalHeaderLabels(CABECALHO)
        self.tabela.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela.verticalHeader().setVisible(False)
        cab = self.tabela.horizontalHeader()
        cab.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        cab.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        col.addWidget(self.tabela, 3)
        self.titulo_estroncas = QLabel("Estroncas nas lajes que travam a cortina — sugestão de pré-dimensionamento "
                                       "(França 9505)")
        self.titulo_estroncas.setObjectName("tituloEstroncasCortina")
        col.addWidget(self.titulo_estroncas)
        self.tabela_estroncas = QTableWidget(0, len(CABECALHO_ESTRONCAS))      # FR.9a
        self.tabela_estroncas.setObjectName("tabelaEstroncasCortina")
        self.tabela_estroncas.setHorizontalHeaderLabels(CABECALHO_ESTRONCAS)
        self.tabela_estroncas.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabela_estroncas.verticalHeader().setVisible(False)
        cab_e = self.tabela_estroncas.horizontalHeader()
        cab_e.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        cab_e.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        col.addWidget(self.tabela_estroncas, 1)
        baixo = QHBoxLayout()
        esq, dir_ = QVBoxLayout(), QVBoxLayout()
        esq.addWidget(QLabel("Hipóteses"))
        self.hipoteses = QListWidget()
        self.hipoteses.setWordWrap(True)
        esq.addWidget(self.hipoteses)
        dir_.addWidget(QLabel("Avisos"))
        self.avisos = QListWidget()
        self.avisos.setObjectName("avisosCalculoCortina")
        self.avisos.setWordWrap(True)
        dir_.addWidget(self.avisos)
        baixo.addLayout(esq, 1)
        baixo.addLayout(dir_, 1)
        col.addLayout(baixo, 2)
        nota = QLabel("Os dados do cálculo são os da cortina (painel de propriedades) e os critérios «Cortinas de "
                      "estacas» da Central (método da ficha, segurança, deslocamento). Mude-os lá e clique em "
                      "Recalcular. O detalhe sai em Detalhar elementos (corte, estacas e viga de coroamento).")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        col.addWidget(nota)
        linha = QHBoxLayout()
        linha.addStretch(1)
        self.analise_bt = QPushButton("Análise…")              # P.6h9: diagramas por fase, como no pórtico
        self.analise_bt.setObjectName("analiseCortina")
        self.analise_bt.setToolTip("Diagramas de empuxo, esforços e deslocamento de cada fase, com os apoios.")
        self.analise_bt.clicked.connect(lambda *_: self.abrir_analise())
        linha.addWidget(self.analise_bt)
        self.recalcular_bt = QPushButton("Recalcular")
        self.recalcular_bt.setObjectName("recalcularCortina")
        self.recalcular_bt.clicked.connect(lambda *_: self.calcular())
        linha.addWidget(self.recalcular_bt)
        col.addLayout(linha)
        self.calcular()

    def abrir_analise(self):
        """P.6h9: a janela de análise com o resultado desta janela (sem recalcular)."""
        from estructo_ui.janelas.analise_cortina import JanelaAnaliseCortina
        pav = next(p for p in self.edificio.pavimentos if p.id == self.pavimento_id)
        self.janela_analise = JanelaAnaliseCortina(self.projeto, self.edificio, self.cortina, float(pav.cota),
                                                   self.resultado)
        self.janela_analise.show()
        return self.janela_analise

    def calcular(self) -> dc.ResultadoCortina:
        r = dc.dimensionar_cortina(self.edificio, self.cortina, self.projeto)
        self.resultado = r
        self._mostrar(r)
        self.calculado.emit(r)
        return r

    def _mostrar(self, r: dc.ResultadoCortina) -> None:
        from estructo_ui.janelas import veredito_cortina as jvr
        c = self.cortina
        self.faixa_veredito.mostrar(jvr.guardar(c, r))
        self.resumo.setText(
            f"{c.nome}: {c.tipologia.lower()}, ø{_n(100 * c.diametro, 0)} cm c/ {_n(100 * c.espacamento, 1)} cm, "
            f"H = {_n(c.altura_escavacao)} m, estaca {c.tipo_estaca.lower()}. "
            f"Situação: {r.estado}" + (f" ({r.erro})" if r.erro else "") + ".")
        linhas = [x for t in r.trechos for x in linhas_do_trecho(t)]
        self.tabela.setRowCount(len(linhas))
        from estructo_ui import tema
        ruim = QColor(tema.tokens()["vermelho"])
        for i, (trecho, item, valor, situacao, dica) in enumerate(linhas):
            for j, texto in enumerate((trecho, item, valor, situacao)):
                cel = QTableWidgetItem(str(texto))
                cel.setToolTip(dica)
                if j == 3 and situacao == dc.NAO_ATENDE:
                    cel.setForeground(ruim)
                self.tabela.setItem(i, j, cel)
        from estructo.fundacoes.cortinas import estroncas as es
        self.sugestoes_estroncas = es.sugestoes(self.edificio, c, r, self.projeto)      # FR.9a
        linhas_e = linhas_das_estroncas(self.sugestoes_estroncas)
        self.tabela_estroncas.setRowCount(len(linhas_e))
        for i, (*textos, situacao, dica) in enumerate(linhas_e):
            for j, texto in enumerate(textos):
                cel = QTableWidgetItem(str(texto))
                cel.setToolTip(dica)
                if situacao == FORA_DA_TABELA and j == 4:
                    cel.setForeground(ruim)
                self.tabela_estroncas.setItem(i, j, cel)
        self.tabela_estroncas.setVisible(bool(linhas_e))
        if linhas_e:                                   # a altura das linhas, sem sobra embaixo (até 6 linhas)
            t = self.tabela_estroncas
            t.resizeRowsToContents()
            alt = t.horizontalHeader().sizeHint().height() + 2 * t.frameWidth()
            alt += sum(t.rowHeight(i) for i in range(min(t.rowCount(), 6)))
            t.setFixedHeight(alt)
        self.titulo_estroncas.setVisible(bool(linhas_e))
        self.hipoteses.clear()
        for h in r.hipoteses:
            self.hipoteses.addItem(h)
        self.avisos.clear()
        for a in [*r.avisos, *(f"{t.nome}: {a}" for t in r.trechos for a in t.avisos)]:
            self.avisos.addItem(nas_unidades_da_tela(a))
        if self.avisos.count() == 0:
            self.avisos.addItem(f"Sem avisos para {c.nome}.")
