"""Janela «Estabilidade global» (S.11c2; botão da aba Análise, grupo Estabilidade).

Mostra o relatório de `estructo.analitico.estabilidade.do_edificio`, nas colunas do PORALF do TQS:
- casos simples de vento: CTot, CHor, M1, M2, γz do caso (15.5.3 com γf/γf3, 15.3.1) e α (15.5.2) com o α1;
- combinações de ELU com vento (uma linha por caso de vento, ψ e verticais, com a combinação governante): FAVt
  (indicador, D-370), o γz da combinação de cálculo e o fator que o processamento aplica nos horizontais (15.7.2).
Gráfico polar do γz dos casos (ou do FAVt das combinações) por ângulo de vento, como o do TQS (pedido do Eng. Rodrigo,
28/11/2026, com a imagem do TQS): centro em 1,0, faixa verde até o limite de nós fixos, amarela até 1,3 (15.7.2) e
rosa além; o pior valor de cada ângulo (`estabilidade.pontos_polares`).
Clicar numa linha abre a árvore de explicação dela (PLANEJAMENTO 6.5 e 8): combinação → ações → critérios → fórmula com
o item da norma → valores intermediários → resultado. Forças e momentos em tf e tf·m na tela (kN interno), com a troca
para kN. No pré-moldado com etapas de montagem (PRE.10b2), o quadro de cima compara a estrutura acabada com cada etapa, e
a linha escolhida diz de quem são as tabelas, o gráfico e a explicação. O cálculo roda fora da linha da interface (`em_segundo_plano`, regra de 22/11/2026, #567). Não é modal.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSplitter,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from estructo.analitico import estabilidade as es
from estructo.analitico.estabilidade_limites import NBR_6118
from estructo.unidades import KN_POR_TF
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

UNIDADES = (("tf e tf·m", 1.0 / KN_POR_TF, "tf", "tf·m"), ("kN e kN·m", 1.0, "kN", "kN·m"))
COLUNAS_CASOS = ("Caso", "Âng.", "CTot", "CHor", "M1", "M2", "γz", "α", "α1", "Situação")
COLUNAS_DESL = ("Caso", "Topo (cm)", "H/d", "H/1700 (cm)", "Entre pisos (cm)", "hi/850 (cm)", "Piso (m)", "Situação")
COLUNAS_COMB = ("Combinação", "Vento", "ψ", "CTot", "CHor", "M1", "M2", "FAVt", "γz cálculo", "Fator hor.", "RM2M1",
                "α", "Situação")

COLUNAS_SITUACOES = ("Edifício", "Maior γz de cálculo", "Combinação", "Pior deslocamento no topo", "Limite", "Situação")
ACABADA = "Estrutura acabada"


def _num(v, casas=3) -> str:
    return "—" if v is None else f"{v:.{casas}f}".replace(".", ",")


def situacao_do_caso(ln: es.LinhaEstabilidade, limite: float) -> str:
    if ln.gama_z is None:
        return "γz não aplicável"
    partes = ["nós fixos (γz)" if ln.gama_z <= limite else "nós móveis (γz)"]
    if ln.alfa is not None:
        partes.append("nós fixos (α)" if ln.alfa.nos_fixos else "nós móveis (α)")
    return "; ".join(partes)


def situacao_da_combinacao(ln: es.LinhaCombinacao) -> str:
    if any(a.startswith("S11-PDELTA-INSTAVEL") for a in ln.avisos):
        return "instável na 2ª ordem (P-Δ)"
    if ln.fator is None:
        motivo = "γz não aplicável" if ln.gama_z is None else "γz acima de 1,3"
        if ln.rm2m1 is not None:
            return f"{motivo}: P-Δ (RM2M1 = {_num(ln.rm2m1)})"
        return f"{motivo}: exige P-Δ"
    return "nós fixos: horizontais × 1" if ln.fator == 1.0 else f"horizontais × {_num(ln.fator, 3)}"


def situacao_dos_deslocamentos(d: es.DeslocamentosEls) -> str:
    v = d.verificacao
    falhas = [n for n, ok in (("topo", v.ok_topo), ("entre pisos", all(p.ok for p in v.pisos))) if not ok]
    return f"atende H/{v.limites.topo:.0f} e hi/{v.limites.piso:.0f}" if not falhas else "excede: " + " e ".join(falhas)


def situacao_do_edificio(r: es.RelatorioEstabilidade) -> tuple[str, str | None]:
    """(texto, cor do tema ou None) de uma linha do quadro que compara a estrutura acabada com as etapas."""
    if r.maior_gama_z is None:
        return "sem combinação com vento ou desaprumo", None
    gz, falhas = r.maior_gama_z[1], [d for d in r.deslocamentos if not d.verificacao.ok]
    texto, cor = ("γz não aplicável ou instável", CORES.vermelho) if gz is None else (f"γz acima de {_num(1.3, 1)}", CORES.vermelho) if gz > 1.3 else (
        "nós fixos", None) if gz <= r.limite_nos_fixos else ("nós móveis", CORES.ambar)
    return (f"{texto}; deslocamento excedido", CORES.vermelho) if falhas else (texto, cor)


def suave(cor: str, fracao: float) -> QColor:
    """A cor do tema misturada ao fundo da vista: `fracao` da cor, o resto do fundo (cores suaves do gráfico polar,
    pedido do Eng. Rodrigo de 28/11/2026 01h30 Cuiabá)."""
    a, b = QColor(cor), QColor(CORES.fundo_vista)
    return QColor(round(a.red() * fracao + b.red() * (1 - fracao)), round(a.green() * fracao + b.green() * (1 - fracao)),
                  round(a.blue() * fracao + b.blue() * (1 - fracao)))


class GraficoPolar(QWidget):
    """γz (ou FAVt) por ângulo de vento em coordenadas polares: 0° à direita (+X), 90° em cima (+Y)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("graficoPolarEstabilidade")
        self.setMinimumSize(260, 260)
        self.pontos: list[tuple[float, float | None, str]] = []
        self.limite = 1.1
        self.titulo = "γz"

    def definir(self, pontos, limite: float, titulo: str) -> None:
        self.pontos, self.limite, self.titulo = list(pontos), float(limite), titulo
        self.update()

    def maximo(self) -> float:
        vals = [v for _a, v, _n in self.pontos if v is not None]
        topo = max([1.3] + vals)
        return math.ceil((topo + 0.05) * 20.0) / 20.0          # múltiplo de 0,05 acima do maior valor e de 1,3

    def raio(self, valor: float, r_max: float) -> float:
        return max(0.0, (valor - 1.0) / (self.maximo() - 1.0)) * r_max

    def paintEvent(self, _evento) -> None:  # noqa: N802 (Qt)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_vista))
        c = QPointF(self.width() / 2.0, self.height() / 2.0 + 6)
        r_max = min(self.width(), self.height()) / 2.0 - 30
        if r_max <= 10:
            return
        p.setPen(Qt.PenStyle.NoPen)
        for valor, cor, fracao in ((self.maximo(), CORES.vermelho, 0.05), (1.3, CORES.ambar, 0.08),
                                   (self.limite, CORES.verde_ok, 0.12)):
            p.setBrush(suave(cor, fracao))
            r = self.raio(valor, r_max)
            p.drawEllipse(c, r, r)
        grade = suave(CORES.borda_forte, 0.55)
        p.setBrush(Qt.BrushStyle.NoBrush)
        fonte = QFont(self.font())
        fonte.setPointSizeF(max(6.5, fonte.pointSizeF() - 2))
        p.setFont(fonte)
        v = 1.05
        while v <= self.maximo() + 1e-9:
            r = self.raio(v, r_max)
            forte = abs(v - 1.3) < 1e-9 or abs(v - self.limite) < 1e-9
            # linhas finas e pontilhadas (pedido de 28/11/2026 01h30 Cuiabá); as dos limites um pouco mais visíveis
            p.setPen(QPen(suave(CORES.ambar, 0.55) if abs(v - 1.3) < 1e-9 else
                          suave(CORES.verde_ok, 0.55) if forte else grade, 0.8 if forte else 0.5,
                          Qt.PenStyle.DotLine))
            p.drawEllipse(c, r, r)
            if v < self.maximo() - 1e-9:                 # o último fica sob o rótulo do 90°
                p.setPen(QColor(CORES.texto_secundario))
                p.drawText(QPointF(c.x() + 3, c.y() - r - 2), f"{v:.2f}".replace(".", ","))
            v = round(v + 0.05, 6)
        p.setPen(QPen(grade, 0.5, Qt.PenStyle.DotLine))
        for a in range(30, 360, 30):
            if a % 90:
                t = math.radians(a)
                p.drawLine(c, QPointF(c.x() + r_max * math.cos(t), c.y() - r_max * math.sin(t)))
        # eixos ortogonais (0°, 90°, 180°, 270°) cheios e mais escuros, em destaque (pedido de 28/11/2026 01h31)
        p.setPen(QPen(QColor(CORES.texto_secundario), 1.0))
        p.drawLine(QPointF(c.x() - r_max - 4, c.y()), QPointF(c.x() + r_max + 4, c.y()))
        p.drawLine(QPointF(c.x(), c.y() - r_max - 4), QPointF(c.x(), c.y() + r_max + 4))
        p.setPen(QColor(CORES.texto_secundario))
        for a, rot in ((0, "0/360"), (90, "90"), (180, "180"), (270, "270")):
            t = math.radians(a)
            x, y = c.x() + (r_max + 16) * math.cos(t), c.y() - (r_max + 14) * math.sin(t)
            p.drawText(QRectF(x - 24, y - 8, 48, 16), Qt.AlignmentFlag.AlignCenter, rot)
        p.setPen(QColor(CORES.petroleo))
        p.drawText(QRectF(0, 2, self.width(), 16), Qt.AlignmentFlag.AlignCenter, self.titulo)
        pts = []
        for a, valor, _n in self.pontos:
            r = self.raio(valor if valor is not None else self.maximo(), r_max)
            t = math.radians(a)
            pts.append((QPointF(c.x() + r * math.cos(t), c.y() - r * math.sin(t)), valor, t))
        if len(pts) > 1:
            p.setPen(QPen(suave(CORES.texto_secundario, 0.6), 0.8, Qt.PenStyle.DotLine))
            for (q1, *_r1), (q2, *_r2) in zip(pts, pts[1:] + pts[:1]):
                p.drawLine(q1, q2)
        fonte.setPointSizeF(fonte.pointSizeF() + 1)
        p.setFont(fonte)
        for q, valor, t in pts:
            cor = suave(CORES.vermelho if valor is None or valor > 1.3 else
                        CORES.ambar if valor > self.limite else CORES.verde_ok, 0.8)
            p.setPen(QPen(cor, 1.0))
            p.setBrush(QColor(CORES.fundo_vista))
            p.drawEllipse(q, 3.0, 3.0)
            # o rótulo vai para fora, na direção do vento, a 26 px do centro no mínimo (valores perto de 1 não se
            # sobrepõem no meio do gráfico)
            d = max(26.0, math.hypot(q.x() - c.x(), q.y() - c.y()) + 14.0) + 18.0 * abs(math.cos(t))
            x, y = c.x() + d * math.cos(t), c.y() - d * math.sin(t)
            texto = "n.a." if valor is None else f"{valor:.3f}".replace(".", ",")
            caixa = p.fontMetrics().boundingRect(texto)
            fundo = QRectF(x - caixa.width() / 2 - 2, y - caixa.height() / 2, caixa.width() + 4, caixa.height())
            p.fillRect(fundo, QColor(CORES.fundo_vista))          # o rótulo não fica riscado pelos eixos
            p.drawText(QRectF(x - 30, y - 9, 60, 18), Qt.AlignmentFlag.AlignCenter, texto)
        p.end()


class JanelaEstabilidadeGlobal(QDialog):
    def __init__(self, relatorio: es.RelatorioEstabilidade, edificio_nome: str = "", pai: QWidget | None = None,
                 etapas=()) -> None:
        super().__init__(pai)
        self.setObjectName("janelaEstabilidadeGlobal")
        self.setWindowTitle(f"Estabilidade global — {edificio_nome}" if edificio_nome else "Estabilidade global")
        self.setModal(False)
        self.resize(1380, 760)
        self.relatorio, self.motivo = relatorio, ""
        self._edificios = [(ACABADA, relatorio, ""), *((x.nome, x.relatorio, x.motivo) for x in etapas)]
        coluna = QVBoxLayout(self)
        self.quadro_situacoes = QWidget()                  # PRE.10b2
        col_s = QVBoxLayout(self.quadro_situacoes)
        col_s.setContentsMargins(0, 0, 0, 0)
        col_s.addWidget(self._titulo("Estrutura acabada e etapas de montagem (escolha uma linha para ver o relatório dela)"))
        self.situacoes = self._tabela("tabelaSituacoesEstabilidade", COLUNAS_SITUACOES)
        col_s.addWidget(self.situacoes)
        coluna.addWidget(self.quadro_situacoes)
        self.quadro_situacoes.setVisible(bool(etapas))

        self.resumo = QLabel(self._texto_resumo())
        self.resumo.setObjectName("resumoEstabilidade")
        self.resumo.setWordWrap(True)
        self.resumo.setTextFormat(Qt.TextFormat.RichText)
        coluna.addWidget(self.resumo)

        linha = QHBoxLayout()
        linha.addWidget(QLabel("Unidades"))
        self.unidades = QComboBox()
        self.unidades.setObjectName("unidadesEstabilidade")
        for rotulo, *_r in UNIDADES:
            self.unidades.addItem(rotulo)
        self.unidades.currentIndexChanged.connect(self._preencher)
        linha.addWidget(self.unidades)
        linha.addStretch(1)
        coluna.addLayout(linha)

        divisor = QSplitter(Qt.Orientation.Horizontal)
        tabelas = QWidget()
        col_t = QVBoxLayout(tabelas)
        col_t.setContentsMargins(0, 0, 0, 0)
        col_t.addWidget(self._titulo("Casos simples de vento (γz do caso e α)"))
        self.casos = self._tabela("tabelaCasosVento", COLUNAS_CASOS)
        col_t.addWidget(self.casos, 2)
        col_t.addWidget(self._titulo("Combinações de ELU com vento (FAVt e γz de cálculo; a combinação governante de "
                                     "cada grupo)"))
        self.combinacoes = self._tabela("tabelaCombinacoesVento", COLUNAS_COMB)
        col_t.addWidget(self.combinacoes, 3)
        col_t.addWidget(self._titulo("Deslocamentos de serviço pelo vento (ELS, " + self._norma_dos_deslocamentos()
                                     + ": 30 % do vento, inércia bruta; o pior piso de cada caso)"))
        self.deslocamentos = self._tabela("tabelaDeslocamentosEls", self._colunas_dos_deslocamentos())
        col_t.addWidget(self.deslocamentos, 2)
        divisor.addWidget(tabelas)

        direita = QSplitter(Qt.Orientation.Vertical)
        polar = QWidget()
        col_p = QVBoxLayout(polar)
        col_p.setContentsMargins(0, 0, 0, 0)
        cab = QHBoxLayout()
        cab.addWidget(self._titulo("Gráfico polar por ângulo de vento"))
        cab.addStretch(1)
        self.grandeza_polar = QComboBox()
        self.grandeza_polar.setObjectName("grandezaPolar")
        self.grandeza_polar.addItems(("γz dos casos de vento", "FAVt das combinações", "γz de cálculo das combinações"))
        self.grandeza_polar.currentIndexChanged.connect(self._atualizar_polar)
        cab.addWidget(self.grandeza_polar)
        col_p.addLayout(cab)
        self.polar = GraficoPolar()
        col_p.addWidget(self.polar, 1)
        direita.addWidget(polar)
        expl = QWidget()
        col_e = QVBoxLayout(expl)
        col_e.setContentsMargins(0, 0, 0, 0)
        col_e.addWidget(self._titulo("Explicação"))
        self.explicacao = QTreeWidget()
        self.explicacao.setObjectName("arvoreExplicacaoEstabilidade")
        self.explicacao.setHeaderHidden(True)
        self.explicacao.setWordWrap(True)
        col_e.addWidget(self.explicacao, 1)
        direita.addWidget(expl)
        direita.setSizes([380, 420])
        divisor.addWidget(direita)
        divisor.setStretchFactor(0, 3)
        divisor.setStretchFactor(1, 2)
        divisor.setSizes([860, 500])
        coluna.addWidget(divisor, 1)

        self.avisos = QLabel()
        self.avisos.setObjectName("avisosEstabilidade")
        self.avisos.setWordWrap(True)
        pintar(self.avisos, lambda: f"color:{CORES.texto_secundario};")
        coluna.addWidget(self.avisos)

        rodape = QHBoxLayout()
        rodape.addStretch(1)
        self.botao_fechar = QPushButton("Fechar")
        self.botao_fechar.clicked.connect(self.accept)
        rodape.addWidget(self.botao_fechar)
        coluna.addLayout(rodape)

        self.casos.currentItemChanged.connect(lambda item, _a: self._explicar(item))
        self.combinacoes.currentItemChanged.connect(lambda item, _a: self._explicar(item))
        self.deslocamentos.currentItemChanged.connect(lambda item, _a: self._explicar(item))
        self._preencher_situacoes()
        self._mostrar_relatorio()
        self.situacoes.currentItemChanged.connect(lambda item, _a: self._trocar_situacao(item))

    # --- estrutura acabada e etapas (PRE.10b2) --------------------------------------------------------------------
    def _preencher_situacoes(self) -> None:
        for nome, r, motivo in self._edificios:
            if r is None:
                textos, cor = (nome, "—", "—", "—", "—", motivo), None if motivo.startswith("sem ") else CORES.vermelho
            else:
                comb, gz = r.maior_gama_z or ("—", None)
                pior = max(r.deslocamentos, key=lambda d: abs(d.verificacao.topo) / d.verificacao.limite_topo, default=None)
                v = None if pior is None else pior.verificacao
                topo = "—" if v is None else f"{_num(100 * abs(v.topo), 2)} cm" + (f" (H/{v.htot / abs(v.topo):.0f})" if abs(v.topo) > 1e-12 else "")
                texto, cor = situacao_do_edificio(r)
                textos = (nome, _num(gz), comb, topo, "—" if v is None else f"{_num(100 * v.limite_topo, 2)} cm (H/{v.limites.topo:.0f})", texto)
            item = QTreeWidgetItem(textos)
            self._alinhar(item, len(COLUNAS_SITUACOES) - 1)
            item.setTextAlignment(2, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            if cor is not None:
                item.setForeground(len(COLUNAS_SITUACOES) - 1, QBrush(QColor(cor)))
            self.situacoes.addTopLevelItem(item)
        self.situacoes.setCurrentItem(self.situacoes.topLevelItem(0))
        linhas = min(len(self._edificios), 6)
        altura = self.situacoes.sizeHintForRow(0) * linhas + self.situacoes.header().sizeHint().height() + 2 * self.situacoes.frameWidth() + 4
        self.situacoes.setFixedHeight(altura)

    def _trocar_situacao(self, item: QTreeWidgetItem | None) -> None:
        if item is None:
            return
        _nome, r, self.motivo = self._edificios[self.situacoes.indexOfTopLevelItem(item)]
        acabada = self._edificios[0][1]
        self.relatorio = r or es.RelatorioEstabilidade((), (), acabada.no_dimensionamento, acabada.limite_nos_fixos, None, ())
        self._mostrar_relatorio()

    def _mostrar_relatorio(self) -> None:
        self.resumo.setText(self._texto_resumo())
        for t in (self.casos, self.combinacoes, self.deslocamentos):
            t.setCurrentItem(None)
        self.explicacao.clear()
        self._preencher()
        self._atualizar_polar()
        primeira = self.combinacoes.topLevelItem(0) or self.casos.topLevelItem(0)
        if primeira is not None:
            primeira.treeWidget().setCurrentItem(primeira)

    # --- montagem -------------------------------------------------------------------------------------------------
    @staticmethod
    def _titulo(texto: str) -> QLabel:
        r = QLabel(texto)
        r.setStyleSheet("font-weight:600;")
        return r

    @staticmethod
    def _tabela(nome: str, colunas) -> QTreeWidget:
        t = QTreeWidget()
        t.setObjectName(nome)
        t.setHeaderLabels(colunas)
        t.setRootIsDecorated(False)
        t.setAlternatingRowColors(True)
        t.setUniformRowHeights(True)
        t.header().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        t.header().setStretchLastSection(True)
        return t

    def _limites(self):
        d = self.relatorio.deslocamentos
        return d[0].verificacao.limites if d else NBR_6118

    def _norma_dos_deslocamentos(self) -> str:
        limites = self._limites()
        return "13.3" if limites == NBR_6118 else limites.norma

    def _colunas_dos_deslocamentos(self) -> tuple[str, ...]:
        limites = self._limites()                    # PRE.7: os do pré-moldado são outros
        return tuple({"H/1700 (cm)": f"H/{limites.topo:.0f} (cm)", "hi/850 (cm)": f"hi/{limites.piso:.0f} (cm)"}.get(c, c)
                     for c in COLUNAS_DESL)

    def _texto_resumo(self) -> str:
        r = self.relatorio
        if self.motivo:
            return self.motivo[:1].upper() + self.motivo[1:] + "."
        if r.no_dimensionamento:
            fora = any(a.startswith("DESAPRUMO-FORA") for a in r.avisos)      # D-2242: o desaprumo só informa o momento
            dim = ("o vento <b>entra</b> no dimensionamento (critério «Ações horizontais» ligado); o desaprumo fica fora do pórtico"
                   if fora else "vento e desaprumo <b>entram</b> no dimensionamento (critério «Ações horizontais» ligado)")
        else:
            dim = (f"<span style='color:{CORES.ambar}'>vento e desaprumo <b>não entram</b> no dimensionamento "
                   "(critério «Ações horizontais» desligado, D-368); o relatório é só indicador</span>")
        maior = ""
        if r.maior_gama_z is not None:
            nome, gz = r.maior_gama_z
            fora = "" if any(c.combinacao == nome for c in r.combinacoes) else ", sem vento ou de outro grupo, fora das tabelas"
            maior = f" Maior γz de cálculo entre as combinações de ELU: <b>{_num(gz)}</b> ({nome}{fora})."
        inteiro = " (γz inteiro acima de 1,20, NBR 9062, 5.1.2.12)" if any(c.multiplicador == "γz" for c in r.combinacoes) else ""
        return (f"Limite de nós fixos: γz ≤ {_num(r.limite_nos_fixos, 2)} (15.5.3). Majoração dos horizontais por "
                f"0,95·γz até 1,3 (15.7.2){inteiro}.{maior}<br>{dim}.")

    def _preencher(self, *_a) -> None:
        _rot, k, uf, um = UNIDADES[self.unidades.currentIndex()]
        r = self.relatorio
        for t, nomes in ((self.casos, COLUNAS_CASOS), (self.combinacoes, COLUNAS_COMB)):
            rotulos = [f"{n} ({uf})" if n in ("CTot", "CHor") else f"{n} ({um})" if n in ("M1", "M2") else n
                       for n in nomes]
            t.setHeaderLabels(rotulos)
        atual_caso = self.casos.currentIndex().row()
        atual_comb = self.combinacoes.currentIndex().row()
        atual_desl = self.deslocamentos.currentIndex().row()
        self.casos.clear()
        for i, ln in enumerate(r.casos):
            a = ln.alfa
            sit = situacao_do_caso(ln, r.limite_nos_fixos)
            item = QTreeWidgetItem((ln.caso, f"{ln.angulo:.0f}°", _num(ln.ctot * k, 1), _num(ln.chor * k, 2),
                                    _num(ln.m1 * k, 1), _num(ln.m2 * k, 2), _num(ln.gama_z),
                                    _num(a.valor if a else None), _num(a.alfa1 if a else None, 2), sit))
            item.setData(0, Qt.ItemDataRole.UserRole, ("caso", i))
            self._alinhar(item, len(COLUNAS_CASOS) - 1)
            if "móveis" in sit or ln.gama_z is None:
                item.setForeground(len(COLUNAS_CASOS) - 1, QBrush(QColor(CORES.ambar)))
            self.casos.addTopLevelItem(item)
        self.combinacoes.clear()
        for i, ln in enumerate(r.combinacoes):
            item = QTreeWidgetItem((ln.combinacao, ln.caso_vento, _num(ln.psi_vento, 2), _num(ln.ctot * k, 1),
                                    _num(ln.chor * k, 2), _num(ln.m1 * k, 1), _num(ln.m2 * k, 2), _num(ln.favt),
                                    _num(ln.gama_z), _num(ln.fator), "—" if ln.rm2m1 is None else _num(ln.rm2m1),
                                    _num(ln.alfa.valor if ln.alfa else None),
                                    situacao_da_combinacao(ln)))
            item.setData(0, Qt.ItemDataRole.UserRole, ("comb", i))
            item.setToolTip(0, ln.regra)
            self._alinhar(item, len(COLUNAS_COMB) - 1)
            if ln.fator is None:
                item.setForeground(len(COLUNAS_COMB) - 1, QBrush(QColor(CORES.vermelho)))
            elif ln.fator != 1.0:
                item.setForeground(len(COLUNAS_COMB) - 1, QBrush(QColor(CORES.ambar)))
            self.combinacoes.addTopLevelItem(item)
        self.deslocamentos.clear()
        for i, d in enumerate(r.deslocamentos):
            v = d.verificacao
            pior = max(v.pisos, key=lambda p: abs(p.relativo) / p.limite)
            razao = f"H/{v.htot / abs(v.topo):.0f}" if abs(v.topo) > 1e-12 else "—"
            item = QTreeWidgetItem((d.caso, _num(100 * v.topo), razao, _num(100 * v.limite_topo),
                                    _num(100 * pior.relativo), _num(100 * pior.limite), _num(pior.cota, 2),
                                    situacao_dos_deslocamentos(d)))
            item.setData(0, Qt.ItemDataRole.UserRole, ("desl", i))
            self._alinhar(item, len(COLUNAS_DESL) - 1)
            if not v.ok:
                item.setForeground(len(COLUNAS_DESL) - 1, QBrush(QColor(CORES.vermelho)))
            self.deslocamentos.addTopLevelItem(item)
        for t, linha in ((self.casos, atual_caso), (self.combinacoes, atual_comb), (self.deslocamentos, atual_desl)):
            if 0 <= linha < t.topLevelItemCount():
                t.setCurrentItem(t.topLevelItem(linha))
        atual = self.combinacoes.currentItem() or self.casos.currentItem() or self.deslocamentos.currentItem()
        if atual is not None:
            self._explicar(atual)
        textos = [a for a in r.avisos if not a.startswith("DESAPRUMO")]
        self.avisos.setText(("Avisos: " + " • ".join(textos)) if textos else "")

    def _atualizar_polar(self, *_a) -> None:
        r = self.relatorio
        i = self.grandeza_polar.currentIndex()
        if i == 0:
            itens = [(ln.angulo, ln.gama_z, ln.caso) for ln in r.casos if ln.chor > 0.0]
            titulo = "γz do caso"
        elif i == 1:
            itens = [(ln.angulo, ln.favt, ln.combinacao) for ln in r.combinacoes]
            titulo = "FAVt"
        else:
            itens = [(ln.angulo, ln.gama_z, ln.combinacao) for ln in r.combinacoes]
            titulo = "γz de cálculo"
        self.polar.definir(es.pontos_polares(itens), r.limite_nos_fixos, titulo)

    @staticmethod
    def _alinhar(item: QTreeWidgetItem, ultima: int) -> None:
        for c in range(1, ultima):
            item.setTextAlignment(c, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

    def _explicar(self, item: QTreeWidgetItem | None) -> None:
        if item is None:
            return
        for outra in (self.casos, self.combinacoes, self.deslocamentos):
            if outra is item.treeWidget():
                continue
            outra.blockSignals(True)
            outra.setCurrentItem(None)
            outra.clearSelection()
            outra.blockSignals(False)
        tipo, i = item.data(0, Qt.ItemDataRole.UserRole)
        _rot, k, uf, _um = UNIDADES[self.unidades.currentIndex()]
        if tipo == "caso":
            raiz = es.explicar_caso(self.relatorio.casos[i], (k, uf))
        elif tipo == "comb":
            raiz = es.explicar_combinacao(self.relatorio.combinacoes[i], (k, uf))
        else:
            raiz = es.explicar_deslocamentos(self.relatorio.deslocamentos[i])
        self.explicacao.clear()
        self.explicacao.addTopLevelItem(self._no(raiz))
        self.explicacao.expandAll()

    def _no(self, no: es.NoExplicacao) -> QTreeWidgetItem:
        item = QTreeWidgetItem((no.texto,))
        item.setToolTip(0, no.texto)
        if no.texto.startswith(("S11-", "S6-", "G06-")):
            item.setForeground(0, QBrush(QColor(CORES.ambar)))
        for f in no.filhos:
            item.addChild(self._no(f))
        return item

    def texto_explicacao(self) -> list[str]:
        saida = []

        def visitar(item, nivel):
            saida.append("  " * nivel + item.text(0))
            for k in range(item.childCount()):
                visitar(item.child(k), nivel + 1)
        for k in range(self.explicacao.topLevelItemCount()):
            visitar(self.explicacao.topLevelItem(k), 0)
        return saida


def abrir(projeto, edificio, pai: QWidget | None = None, calcular=None) -> JanelaEstabilidadeGlobal:
    """Calcula o relatório fora da linha da interface e abre a janela. `calcular`: troca o cálculo (testes)."""
    from estructo_ui.janelas import em_segundo_plano
    if calcular is None:
        from estructo.analitico import estabilidade_guardada as eg

        def calcular():            # IU.F13: as grelhas do pórtico guardado; R.8: o mesmo relatório do Resumo estrutural
            return eg.calcular(projeto, edificio), eg.das_etapas(projeto, edificio)
    resultado = em_segundo_plano.executar(calcular, "Calculando a estabilidade global (vento, γz e α)…", pai)
    relatorio, etapas = resultado if isinstance(resultado, tuple) else (resultado, ())
    janela = JanelaEstabilidadeGlobal(relatorio, edificio.nome, pai, etapas)
    janela.show()
    return janela
