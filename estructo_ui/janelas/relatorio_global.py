"""Janela única de «Relatórios» do edifício, com as «Ocorrências» do processamento global.

- Ocorrências (Eng. Rodrigo, 22/11/2026, 20h23 Cuiabá): abre sozinha ao fim do processamento global com a lista de
  `estructo.relatorio_global.ocorrencias`: erros, elementos sem dimensionamento e avisos, por etapa, local e elemento.
  O filtro começa em «Erros e sem dimensionamento». Não é modal: fica ao lado da planta enquanto o engenheiro corrige.
- Relatórios (R.1, 28/11/2026, 11h29 a 11h39 Cuiabá): «depois do processamento global, cada grupo de elementos precisa
  ser validado»; um relatório por grupo com indicação visual do aproveitamento e das taxas, numa janela única com o
  resumo estrutural e o de materiais; objetivo, com clique para descer ao detalhe (grupo → elemento → lance →
  combinações) e seta de voltar. As páginas são HTML do domínio (`estructo.relatorios_resultados`); aqui só a
  navegação, o croqui do arranjo de cada lance e o aceite por grupo (que grava no registro do processamento).
"""
from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QPointF, QRectF, Qt, QUrl
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPen, QPolygonF, QTextDocument
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QTabWidget,
    QTextBrowser,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from estructo import relatorio_global as rg
from estructo import relatorios_resultados as rr

FILTROS = (("Erros e sem dimensionamento", (rg.ERRO, rg.SEM_DIMENSIONAMENTO)), ("Só erros", (rg.ERRO,)),
           ("Sem dimensionamento", (rg.SEM_DIMENSIONAMENTO,)), ("Avisos", (rg.AVISO,)),
           ("Todas", rg.ORDEM_GRAVIDADE))
SIMBOLO = {rg.ERRO: "✗", rg.SEM_DIMENSIONAMENTO: "!", rg.AVISO: "·"}
LADO_CROQUI = 132          # px, o croqui do arranjo de cada lance


def desenhar_croqui(contornos, barras, phi_t: float | None = None, lado: int = LADO_CROQUI) -> QImage:
    """Croqui da seção do lance: contorno, estribo (envoltória das barras) e as barras do arranjo, em escala."""
    img = QImage(lado, lado, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    pts = [p for c in contornos for p in c]
    if not pts:
        return img
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    margem = 8
    esc = (lado - 2 * margem) / max(w, h, 1e-6)
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2

    def tela(x, y):
        return QPointF(lado / 2 + (x - cx) * esc, lado / 2 - (y - cy) * esc)

    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor(rr.COR["cabecalho"]), 1.4))
    p.setBrush(QBrush(QColor("#EEF1F5")))
    for c in contornos:
        p.drawPolygon(QPolygonF([tela(x, y) for x, y in c]))
    if barras:
        bx, by = [b[0] for b in barras], [b[1] for b in barras]
        r_max = max(b[2] for b in barras) / 2000.0
        folga = r_max + (phi_t or 5.0) / 2000.0
        if len(contornos) == 1 and len(contornos[0]) == 4:      # estribo só no retângulo (envoltória das barras)
            a, b = tela(min(bx) - folga, max(by) + folga), tela(max(bx) + folga, min(by) - folga)
            p.setPen(QPen(QColor(rr.COR["destaque"]), 1.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(a, b), 3, 3)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(rr.COR["texto"])))
        for x, y, phi in barras:
            r = max(2.2, phi / 2000.0 * esc)
            p.drawEllipse(tela(x, y), r, r)
    p.end()
    return img


LARGURA_BARRA, ALTURA_BARRA = 56, 8


def desenhar_barra(spec: str) -> QImage:
    """A barra de aproveitamento das páginas: `<fração>/<cor RRGGBB>`, fundo cinza claro, a parte cheia limitada a
    100 %. Imagem de tamanho fixo para as barras de uma coluna ficarem alinhadas."""
    fr, _, cor = spec.partition("/")
    try:
        f = max(0.0, min(1.0, float(fr)))
    except ValueError:
        f = 0.0
    img = QImage(LARGURA_BARRA, ALTURA_BARRA, QImage.Format.Format_ARGB32)
    img.fill(QColor("#E6E9EE"))          # COR["barra_fundo"] das páginas
    p = QPainter(img)
    cheio = max(1, round(LARGURA_BARRA * f))
    p.fillRect(0, 0, cheio, ALTURA_BARRA, QColor("#" + cor if cor else "#2E7D32"))
    p.end()
    return img


def desenhar_pilha(spec: str) -> QImage:
    """Barra empilhada dos gráficos de consumo: `<largura>/<fração>-<RRGGBB>_…`, as partes uma após a outra sobre o
    fundo cinza claro; largura fixa para as barras de uma coluna alinharem."""
    larg, _, partes = spec.partition("/")
    largura = int(larg) if larg.isdigit() else 300
    img = QImage(largura, 12, QImage.Format.Format_ARGB32)
    img.fill(QColor("#E6E9EE"))
    p = QPainter(img)
    x = 0.0
    for parte in filter(None, partes.split("_")):
        fr, _, cor = parte.partition("-")
        try:
            w = max(0.0, float(fr)) * largura
        except ValueError:
            continue
        p.fillRect(round(x), 0, max(1, round(x + w) - round(x)), 12, QColor("#" + cor))
        x += w
    p.end()
    return img


def desenhar_desvio(spec: str) -> QImage:
    """Barra de diferença da comparação de edifícios: `<largura>/<d>/<limite>`; eixo no centro (a referência), barra
    à direita (âmbar) acima e à esquerda (verde) abaixo, proporcional a d/limite; passou do limite, traço na borda."""
    partes = spec.split("/")
    try:
        largura, d, limite = int(partes[0]), float(partes[1]), float(partes[2])
    except (IndexError, ValueError):
        largura, d, limite = 220, 0.0, 1.0
    img = QImage(largura, 12, QImage.Format.Format_ARGB32)
    img.fill(QColor("#E6E9EE"))
    p = QPainter(img)
    meio = largura / 2
    f = max(-1.0, min(1.0, d / limite)) if limite > 0 else 0.0
    w = abs(f) * meio
    cor = QColor(rr.COR["aviso"] if d > 0 else rr.COR["ok"])
    if w >= 0.5:
        x0 = meio if d > 0 else meio - w
        p.fillRect(QRectF(x0, 1, w, 10), cor)
    if abs(d) > limite:
        x = largura - 2 if d > 0 else 0
        p.fillRect(QRectF(x, 0, 2, 12), QColor(rr.COR["cabecalho"]))
    p.fillRect(QRectF(meio - 0.75, 0, 1.5, 12), QColor(rr.COR["cabecalho"]))
    p.end()
    return img


def desenhar_rosca(spec: str) -> QImage:
    """Rosca do custo estimado: `<lado>/<fração>-<RRGGBB>_…`, a partir do topo no sentido horário, furo de 55 %."""
    lado_txt, _, partes = spec.partition("/")
    lado = int(lado_txt) if lado_txt.isdigit() else 132
    img = QImage(lado, lado, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    caixa = QRectF(2, 2, lado - 4, lado - 4)
    inicio = 90 * 16                                    # Qt: 1/16 de grau, anti-horário a partir das 3 h
    p.setPen(QPen(QColor("white"), 1.5))
    for parte in filter(None, partes.split("_")):
        fr, _, cor = parte.partition("-")
        try:
            vao = -round(float(fr) * 360 * 16)
        except ValueError:
            continue
        p.setBrush(QBrush(QColor("#" + cor)))
        p.drawPie(caixa, inicio, vao)
        inicio += vao
    p.setBrush(QBrush(QColor("white")))
    furo = lado * 0.55
    p.drawEllipse(QRectF((lado - furo) / 2, (lado - furo) / 2, furo, furo))
    p.end()
    return img


MARGEM_RADAR = 80             # px de cada lado do radar, para os rótulos


def desenhar_radar(spec: str) -> QImage:
    """Radar da comparação de edifícios: `<lado>/<json em base64>` com os rótulos dos eixos e, por edifício, a cor
    e os valores de 0 a 1 (None vai ao centro). Anéis em 25 %, 50 %, 75 % e 100 %."""
    import base64
    import json
    import math
    lado_txt, _, b64 = spec.partition("/")
    lado = int(lado_txt) if lado_txt.isdigit() else 360
    largura = lado + 2 * MARGEM_RADAR             # espaço dos rótulos dos eixos dos lados
    img = QImage(largura, lado, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    try:
        dados = json.loads(base64.urlsafe_b64decode(b64.encode()).decode())
    except Exception:                                   # noqa: BLE001 (spec malformada: imagem em branco)
        return img
    eixos = dados.get("eixos", [])
    n = len(eixos)
    if n < 3:
        return img
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    cx, cy = largura / 2, lado / 2
    raio = lado / 2 - 34

    def ponto(j, r):
        a = -math.pi / 2 + 2 * math.pi * j / n
        return QPointF(cx + r * raio * math.cos(a), cy + r * raio * math.sin(a))

    p.setPen(QPen(QColor("#D5DAE1"), 1))
    for anel in (0.25, 0.5, 0.75, 1.0):
        p.drawPolygon(QPolygonF([ponto(j, anel) for j in range(n)]))
    for j in range(n):
        p.drawLine(QPointF(cx, cy), ponto(j, 1.0))
    for serie in dados.get("series", []):
        cor = QColor(serie.get("cor", "#5B6574"))
        pts = [ponto(j, v if v is not None else 0.0) for j, v in enumerate(serie.get("v", []))]
        preenchimento = QColor(cor)
        preenchimento.setAlpha(40)
        p.setBrush(QBrush(preenchimento))
        p.setPen(QPen(cor, 2))
        p.drawPolygon(QPolygonF(pts))
        p.setBrush(QBrush(cor))
        for q in pts:
            p.drawEllipse(q, 2.5, 2.5)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QColor(rr.COR["cabecalho"]))
    fonte = p.font()
    fonte.setPointSizeF(8)
    p.setFont(fonte)
    for j, rotulo in enumerate(eixos):
        q = ponto(j, 1.0)
        dx, dy = q.x() - cx, q.y() - cy
        caixa = QRectF(q.x() - 60 + (54 if dx > 5 else -54 if dx < -5 else 0) * 1.0,
                       q.y() - 8 + (10 if dy > 5 else -10 if dy < -5 else 0), 120, 16)
        alinhar = (Qt.AlignmentFlag.AlignLeft if dx > 5 else Qt.AlignmentFlag.AlignRight if dx < -5
                   else Qt.AlignmentFlag.AlignHCenter) | Qt.AlignmentFlag.AlignVCenter
        if dx > 5:
            caixa.moveLeft(q.x() + 4)
        elif dx < -5:
            caixa.moveRight(q.x() - 4)
        p.drawText(caixa, alinhar, rotulo)
    p.end()
    return img


class NavegadorRelatorios(QTextBrowser):
    """As páginas dos relatórios com o croqui dos lances como recurso `croqui:<pilar>/<lance>`."""

    def __init__(self, janela: "JanelaRelatorioGlobal") -> None:
        super().__init__(janela)
        self.janela = janela
        self.setOpenLinks(False)
        self.setObjectName("navegadorRelatorios")

    def loadResource(self, tipo, url: QUrl):  # noqa: N802 (nome do Qt)
        texto = url.toString()
        if tipo == QTextDocument.ResourceType.ImageResource and texto.startswith("croqui:"):
            # croqui:<pilar>/<lance> ou croqui:<pilar>/<lance>/<lado em px> (o da página do lance é maior)
            pilar_id, _, resto = texto[len("croqui:"):].partition("/")
            n, _, lado = resto.partition("/")
            ctx = self.janela.contexto
            la = next((x for x in ctx.lances(pilar_id) if str(x.numero) == n), None) if ctx else None
            if la is not None:
                return desenhar_croqui(la.contornos, la.barras, la.phi_t, int(lado) if lado.isdigit() else LADO_CROQUI)
        if tipo == QTextDocument.ResourceType.ImageResource and texto.startswith("pilha:"):
            return desenhar_pilha(texto[len("pilha:"):])
        if tipo == QTextDocument.ResourceType.ImageResource and texto.startswith("rosca:"):
            return desenhar_rosca(texto[len("rosca:"):])
        if tipo == QTextDocument.ResourceType.ImageResource and texto.startswith("radar:"):
            return desenhar_radar(texto[len("radar:"):])
        if tipo == QTextDocument.ResourceType.ImageResource and texto.startswith("desvio:"):
            return desenhar_desvio(texto[len("desvio:"):])
        if tipo == QTextDocument.ResourceType.ImageResource and texto.startswith("barra:"):
            return desenhar_barra(texto[len("barra:"):])
        return super().loadResource(tipo, url)


class JanelaRelatorioGlobal(QDialog):
    def __init__(self, ocorrencias: list, pai: QWidget | None = None, titulo: str = "Processamento global",
                 duracao: float | None = None, contexto: rr.Contexto | None = None,
                 ao_conferir: Callable[[str, bool], None] | None = None, inicio: str = "inicio",
                 ao_acao: Callable[[str, str], None] | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaRelatorioGlobal")
        self.setWindowTitle(f"Relatórios e ocorrências — {titulo}")
        self.setModal(False)
        self.resize(1180, 720)
        self.ocorrencias = list(ocorrencias)
        self.contexto = contexto
        self.ao_conferir = ao_conferir
        self.ao_acao = ao_acao               # 3D, curvas de interação, diagramas: a janela principal abre
        self.historico: list[str] = []
        self.edificios_de_fora: list[tuple[object, str]] = []   # edifícios de outros projetos (comparação)
        self.endereco = ""
        coluna = QVBoxLayout(self)
        self.abas = QTabWidget()
        self.abas.setObjectName("abasRelatorios")
        coluna.addWidget(self.abas, 1)
        self.abas.addTab(self._montar_relatorios(), "Relatórios")
        self.abas.addTab(self._montar_ocorrencias(titulo, duracao), "Ocorrências")
        rodape = QHBoxLayout()
        rodape.addStretch(1)
        self.botao_fechar = QPushButton("Fechar")
        self.botao_fechar.clicked.connect(self.accept)
        rodape.addWidget(self.botao_fechar)
        coluna.addLayout(rodape)
        n = rg.contagem(self.ocorrencias)
        if contexto is None and (n[rg.ERRO] or n[rg.SEM_DIMENSIONAMENTO]):
            self.abas.setCurrentIndex(1)
        self.ir(inicio)

    # --- relatórios -----------------------------------------------------------------------------
    def _montar_relatorios(self) -> QWidget:
        w = QWidget()
        col = QVBoxLayout(w)
        col.setContentsMargins(0, 6, 0, 0)
        topo = QHBoxLayout()
        self.botao_voltar = QPushButton("←")
        self.botao_voltar.setObjectName("voltarRelatorios")
        self.botao_voltar.setToolTip("Voltar à página anterior")
        self.botao_voltar.setFixedWidth(40)
        self.botao_voltar.clicked.connect(self.voltar)
        topo.addWidget(self.botao_voltar)
        self.trilha = QLabel()
        self.trilha.setObjectName("trilhaRelatorios")
        self.trilha.setTextFormat(Qt.TextFormat.RichText)
        self.trilha.linkActivated.connect(lambda e: self.ir(e))
        topo.addWidget(self.trilha, 1)
        col.addLayout(topo)
        self.navegador = NavegadorRelatorios(self)
        self.navegador.anchorClicked.connect(self._clicou)
        col.addWidget(self.navegador, 1)
        return w

    def ir(self, endereco: str, guardar: bool = True) -> None:
        if endereco.startswith("elemento/"):            # da folha de emissão: a página do elemento com erro
            endereco = (rr.endereco_do_elemento(self.contexto, endereco.split("/", 1)[1])
                        if self.contexto is not None else "inicio")
        if guardar and self.endereco and endereco != self.endereco:
            self.historico.append(self.endereco)
        self.endereco = endereco
        if self.contexto is None:
            self.navegador.setHtml(rr.pagina(endereco, _SemResultado()))
            trilha = [("Relatórios", None)]
        else:
            self.navegador.setHtml(rr.pagina(endereco, self.contexto))
            trilha = rr.trilha(endereco, self.contexto)
        partes = []
        for rotulo, alvo in trilha:
            if alvo is None:
                partes.append(f"<span style='font-size:13pt; color:{rr.COR['cabecalho']}'>{rotulo}</span>")
            else:
                partes.append(f"<a href='{alvo}' style='font-size:13pt; color:{rr.COR['destaque']}; "
                              f"text-decoration:none'>{rotulo}</a>")
        self.trilha.setText(" <span style='font-size:13pt; color:#9AA3AF'>/</span> ".join(partes))
        self.botao_voltar.setEnabled(bool(self.historico))

    def voltar(self) -> None:
        if self.historico:
            self.ir(self.historico.pop(), guardar=False)

    def _clicou(self, url: QUrl) -> None:
        texto = url.toString()
        if texto.startswith("#"):                       # âncora na mesma página (passo a passo do lance)
            self.navegador.scrollToAnchor(texto[1:])
        elif texto.startswith("estructo:"):
            self.ir(texto[len("estructo:"):])
        elif texto.startswith("acao:"):
            acao, _, alvo = texto[len("acao:"):].partition("/")
            if acao in ("conferir", "desmarcar"):
                if self.ao_conferir is not None:
                    self.ao_conferir(alvo, acao == "conferir")
                self.ir(self.endereco, guardar=False)
            elif acao == "comparar":
                self.escolher_comparacao()
            elif self.ao_acao is not None:
                self.ao_acao(acao, alvo)

    # --- comparar edifícios ------------------------------------------------------------------------
    def candidatos_da_comparacao(self) -> list[tuple[object, str]]:
        """(edifício, origem): o edifício dos relatórios primeiro (a referência), os outros deste projeto e os dos
        projetos acrescentados nesta janela."""
        ctx = self.contexto
        saida: list[tuple[object, str]] = []
        if ctx is not None and getattr(ctx, "edificio", None) is not None:
            saida.append((ctx.edificio, "este projeto"))
            for e in getattr(getattr(ctx, "projeto", None), "edificios", ()) or ():
                if e is not ctx.edificio:
                    saida.append((e, "este projeto"))
        return saida + self.edificios_de_fora

    def escolher_comparacao(self) -> None:
        dialogo = DialogoComparar(self, self.candidatos_da_comparacao(),
                                  {i.chave for i in getattr(self.contexto, "comparacao", [])})
        if dialogo.exec() == QDialog.DialogCode.Accepted:
            self.edificios_de_fora = dialogo.de_fora
            self.comparar(dialogo.escolhidos())

    def comparar(self, escolhidos: list[tuple[object, str]]) -> None:
        """Calcula os índices dos edifícios escolhidos e abre a página «Comparar edifícios»."""
        from estructo.comparacao_edificios import indices_do_edificio
        lista = []
        for e, origem in escolhidos:
            try:
                lista.append(indices_do_edificio(e, origem))
            except Exception:                       # noqa: BLE001 (um edifício sem geometria não derruba a página)
                continue
        if self.contexto is None:
            return
        self.contexto.comparacao = lista
        self.ir("comparar", guardar=self.endereco != "comparar")

    def texto_da_pagina(self) -> str:
        return self.navegador.toPlainText()

    # --- ocorrências -----------------------------------------------------------------------------
    def _montar_ocorrencias(self, titulo: str, duracao: float | None) -> QWidget:
        w = QWidget()
        coluna = QVBoxLayout(w)
        n = rg.contagem(self.ocorrencias)
        tempo = "" if duracao is None else f" em {int(duracao // 60)} min {int(duracao % 60):02d} s"
        if n[rg.ERRO] or n[rg.SEM_DIMENSIONAMENTO]:
            texto = (f"Processamento concluído{tempo} com {n[rg.ERRO]} erro(s), {n[rg.SEM_DIMENSIONAMENTO]} "
                     f"elemento(s) sem dimensionamento e {n[rg.AVISO]} aviso(s).")
        else:
            texto = f"Processamento concluído{tempo} sem erros e sem elementos por dimensionar ({n[rg.AVISO]} aviso(s))."
        self.resumo = QLabel(texto)
        self.resumo.setObjectName("resumoRelatorio")
        self.resumo.setWordWrap(True)
        coluna.addWidget(self.resumo)
        linha = QHBoxLayout()
        linha.addWidget(QLabel("Mostrar"))
        self.filtro = QComboBox()
        self.filtro.setObjectName("filtroRelatorio")
        for rotulo, _g in FILTROS:
            self.filtro.addItem(rotulo)
        self.filtro.currentIndexChanged.connect(self._preencher)
        linha.addWidget(self.filtro)
        linha.addStretch(1)
        coluna.addLayout(linha)
        self.lista = QTreeWidget()
        self.lista.setObjectName("listaRelatorio")
        self.lista.setHeaderLabels(("", "Gravidade", "Etapa", "Local", "Elemento", "Ocorrência"))
        self.lista.setRootIsDecorated(False)
        self.lista.setAlternatingRowColors(True)
        coluna.addWidget(self.lista, 1)
        if not (n[rg.ERRO] or n[rg.SEM_DIMENSIONAMENTO]):
            self.filtro.setCurrentIndex(len(FILTROS) - 1)
        self._preencher()
        return w

    def _preencher(self, *_a) -> None:
        mostrar = FILTROS[self.filtro.currentIndex()][1]
        self.lista.clear()
        for o in self.ocorrencias:
            if o.gravidade not in mostrar:
                continue
            item = QTreeWidgetItem((SIMBOLO[o.gravidade], o.gravidade, o.etapa, o.local, o.elemento, o.mensagem))
            item.setToolTip(5, o.mensagem)
            self.lista.addTopLevelItem(item)
        for k in range(5):
            self.lista.resizeColumnToContents(k)

    def linhas(self) -> list[tuple[str, ...]]:
        return [tuple(self.lista.topLevelItem(k).text(c) for c in range(1, 6))
                for k in range(self.lista.topLevelItemCount())]


class DialogoComparar(QDialog):
    """Escolha dos edifícios a comparar (pedido do Eng. Rodrigo, 28/11/2026: «comparar consumos entre vários
    edifícios escolhidos»): os deste projeto e os de outros projetos .estr, marcados na lista; o primeiro marcado é a
    referência das diferenças em %."""

    def __init__(self, pai, candidatos: list[tuple[object, str]], marcados: set[str]) -> None:
        super().__init__(pai)
        self.setObjectName("dialogoComparar")
        self.setWindowTitle("Comparar edifícios")
        self.resize(520, 380)
        self.de_fora = [c for c in candidatos if c[1] != "este projeto"]
        col = QVBoxLayout(self)
        col.addWidget(QLabel("Marque os edifícios a comparar. O primeiro marcado é a referência das diferenças."))
        self.lista = QListWidget()
        self.lista.setObjectName("listaComparar")
        col.addWidget(self.lista, 1)
        for k, (e, origem) in enumerate(candidatos):
            chave = f"{origem}::{e.nome}"
            self._item(e, origem, k == 0 or chave in marcados)
        linha = QHBoxLayout()
        self.botao_adicionar = QPushButton("Adicionar de outro projeto…")
        self.botao_adicionar.clicked.connect(self._adicionar)
        linha.addWidget(self.botao_adicionar)
        linha.addStretch(1)
        ok, cancelar = QPushButton("Comparar"), QPushButton("Cancelar")
        ok.setDefault(True)
        ok.clicked.connect(self.accept)
        cancelar.clicked.connect(self.reject)
        linha.addWidget(ok)
        linha.addWidget(cancelar)
        col.addLayout(linha)

    def _item(self, edificio, origem: str, marcado: bool) -> None:
        it = QListWidgetItem(f"{edificio.nome}  —  {origem}")
        it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        it.setCheckState(Qt.CheckState.Checked if marcado else Qt.CheckState.Unchecked)
        it.setData(Qt.ItemDataRole.UserRole, (edificio, origem))
        self.lista.addItem(it)

    def adicionar_projeto(self, caminho: str) -> int:
        """Acrescenta (marcados) os edifícios de um projeto .estr; devolve quantos."""
        from pathlib import Path

        from estructo.modelo import arquivo
        projeto = arquivo.abrir(caminho)
        origem = Path(caminho).name
        for e in projeto.edificios:
            self.de_fora.append((e, origem))
            self._item(e, origem, True)
        return len(projeto.edificios)

    def _adicionar(self) -> None:
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        caminhos, _f = QFileDialog.getOpenFileNames(self, "Projetos para comparar", "", "Projeto Estructo (*.estr)")
        for c in caminhos:
            try:
                self.adicionar_projeto(c)
            except Exception as erro:               # noqa: BLE001 (arquivo inválido: avisa e segue com os outros)
                QMessageBox.warning(self, "Não foi possível abrir", f"{c}\n\n{erro}")

    def escolhidos(self) -> list[tuple[object, str]]:
        return [self.lista.item(k).data(Qt.ItemDataRole.UserRole) for k in range(self.lista.count())
                if self.lista.item(k).checkState() == Qt.CheckState.Checked]


class _SemResultado:
    """Contexto vazio (janela aberta sem processamento nesta sessão)."""
    resultado = None
    grupos: list = []
