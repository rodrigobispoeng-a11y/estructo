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


def desenhar_rho_tqs(spec: str) -> QImage:
    """PL.1: a barra da taxa ρ do relatório de pilares no layout do TQS: `<fração>/<RRGGBB>`, caixa branca com borda
    fina e a parte cheia na cor da faixa (como a captura do TQS)."""
    fr, _, cor = spec.partition("/")
    try:
        f = max(0.0, min(1.0, float(fr)))
    except ValueError:
        f = 0.0
    larg, alt = 30, 10
    img = QImage(larg, alt, QImage.Format.Format_ARGB32)
    img.fill(QColor("#FFFFFF"))
    p = QPainter(img)
    cheio = round((larg - 2) * f)
    if cheio > 0:
        p.fillRect(1, 1, cheio, alt - 2, QColor("#" + (cor or "9DD500")))
    p.setPen(QPen(QColor("#404040"), 1))
    p.drawRect(0, 0, larg - 1, alt - 1)
    p.end()
    return img


LARGURA_SECAO_TQS, ALTURA_SECAO_TQS = 521, 531


def desenhar_secao_tqs(contornos, barras, n_barras: int, bitola: float) -> QImage:
    """PL.8: a seção do lance como na página do TQS V26: quadro branco com a moldura do tema, o concreto rosa com contorno
    vermelho (a maior medida com 350 px), as barras em escala e «10 ø 10» em verde embaixo."""
    img = QImage(LARGURA_SECAO_TQS, ALTURA_SECAO_TQS, QImage.Format.Format_ARGB32)
    img.fill(QColor("#FFFFFF"))
    xs, ys = [q[0] for c in contornos for q in c], [q[1] for c in contornos for q in c]
    esc = 350.0 / max(max(xs) - min(xs), max(ys) - min(ys), 1e-6)
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2

    def tela(x, y):
        return QPointF(275 + (x - cx) * esc, 227 - (y - cy) * esc)

    p = QPainter(img)
    p.setPen(QPen(QColor(rr.COR["borda"]), 1))
    p.drawRect(0, 0, LARGURA_SECAO_TQS - 1, ALTURA_SECAO_TQS - 1)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor("#FF3030"), 1))
    for k, c in enumerate(contornos):                       # o primeiro é o de fora; os outros, os vazados
        p.setBrush(QBrush(QColor("#FFC8C8" if k == 0 else "#FFFFFF")))
        p.drawPolygon(QPolygonF([tela(x, y) for x, y in c]))
    p.setBrush(QBrush(QColor("#FF8484")))
    for x, y, phi in barras:
        r = max(2.5, phi / 2000.0 * esc)
        p.drawEllipse(tela(x, y), r, r)
    fonte = p.font()
    fonte.setPixelSize(15)
    p.setFont(fonte)
    p.setPen(QColor("#00C800"))
    for x, texto in ((92, str(n_barras)), (139, "ø"), (179, f"{bitola:g}")):
        p.drawText(QPointF(x, 466), texto)
    p.end()
    return img


def desenhar_lambda_tqs(spec: str) -> QImage:
    """PL.1/PL.8: o ícone da esbeltez do relatório do TQS V26: três barras de altura crescente com contorno preto, as
    `<nível>` primeiras cheias (verde, e vermelho no nível 3) e as outras brancas."""
    nivel = int(spec) if spec.isdigit() else 1
    img = QImage(19, 12, QImage.Format.Format_ARGB32)
    img.fill(QColor(0, 0, 0, 0))
    p = QPainter(img)
    cor = QColor({1: "#9DC85A", 2: "#AAC81E"}.get(nivel, "#FC3000"))
    p.setPen(QPen(QColor("#000000"), 1))
    for k in range(3):
        h = 4 + 4 * k
        p.setBrush(QBrush(cor if k < nivel else QColor("#FFFFFF")))
        p.drawRect(7 * k, 12 - h, 4, h - 1)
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


def desenhar_regua(spec: str) -> QImage:
    """Régua da faixa típica do escritório: `<largura>/<mín>/<média>/<máx>/<valor>/<fim>`; faixa cinza do mínimo ao
    máximo, traço escuro na média, losango do edifício (âmbar acima, verde abaixo, azul dentro)."""
    try:
        larg, mn, md, mx, v, fim = spec.split("/")
        largura, mn, md, mx, v, fim = int(larg), float(mn), float(md), float(mx), float(v), float(fim)
    except ValueError:
        largura, mn, md, mx, v, fim = 260, 0.0, 0.0, 0.0, 0.0, 1.0
    img = QImage(largura, 16, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    x = lambda t: 6 + (largura - 12) * max(0.0, min(1.0, t / fim if fim > 0 else 0.0))   # noqa: E731
    p.fillRect(QRectF(6, 7, largura - 12, 2), QColor("#E6E9EE"))
    p.fillRect(QRectF(x(mn), 4, max(2.0, x(mx) - x(mn)), 8), QColor("#C9D0D9"))
    p.fillRect(QRectF(x(md) - 1, 2, 2, 12), QColor(rr.COR["cabecalho"]))
    cor = rr.COR["aviso"] if v > mx else rr.COR["ok"] if v < mn else rr.COR["destaque"]
    p.setPen(QPen(QColor("white"), 1))
    p.setBrush(QBrush(QColor(cor)))
    xv = x(v)
    p.drawPolygon(QPolygonF([QPointF(xv, 1), QPointF(xv + 6, 8), QPointF(xv, 15), QPointF(xv - 6, 8)]))
    p.end()
    return img


def _eixos(p: QPainter, area: QRectF, xmin, xmax, ymin, ymax, rotulo_x: str, rotulo_y: str, fmt_x, fmt_y,
           ticks_x=None) -> None:
    """Moldura, grade de 4 divisões e rótulos dos eixos dos gráficos de dispersão e de linhas."""
    p.setPen(QPen(QColor("#E6E9EE"), 1))
    fonte = p.font()
    fonte.setPointSizeF(7.5)
    p.setFont(fonte)
    for k in range(5):
        y = area.bottom() - area.height() * k / 4
        p.setPen(QPen(QColor("#E6E9EE"), 1))
        p.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
        p.setPen(QColor("#5B6574"))
        p.drawText(QRectF(0, y - 8, area.left() - 6, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                   fmt_y(ymin + (ymax - ymin) * k / 4))
    marcas = ticks_x if ticks_x is not None else [(xmin + (xmax - xmin) * k / 4, fmt_x(xmin + (xmax - xmin) * k / 4))
                                                  for k in range(5)]
    for xv, texto in marcas:
        x = area.left() + area.width() * ((xv - xmin) / (xmax - xmin) if xmax > xmin else 0.5)
        p.setPen(QPen(QColor("#E6E9EE"), 1))
        p.drawLine(QPointF(x, area.top()), QPointF(x, area.bottom()))
        p.setPen(QColor("#5B6574"))
        p.drawText(QRectF(x - 40, area.bottom() + 2, 80, 14), Qt.AlignmentFlag.AlignHCenter, texto)
    p.setPen(QPen(QColor(rr.COR["cabecalho"]), 1))
    p.drawLine(QPointF(area.left(), area.bottom()), QPointF(area.right(), area.bottom()))
    p.drawLine(QPointF(area.left(), area.top()), QPointF(area.left(), area.bottom()))
    p.drawText(QRectF(area.left(), area.bottom() + 16, area.width(), 14), Qt.AlignmentFlag.AlignHCenter, rotulo_x)
    p.drawText(QRectF(area.left() + 4, area.top() - 16, 200, 14), Qt.AlignmentFlag.AlignLeft, rotulo_y)


def _dados_b64(spec: str):
    import base64
    import json
    tam, _, b64 = spec.partition("/")
    w, _, h = tam.partition("x")
    try:
        return int(w), int(h), json.loads(base64.urlsafe_b64decode(b64.encode()).decode())
    except Exception:                                   # noqa: BLE001
        return 520, 300, None


def _fmt(v: float) -> str:
    return f"{v:.1f}".replace(".", ",") if abs(v) < 100 else f"{v:.0f}"


def desenhar_dispersao(spec: str) -> QImage:
    """Dispersão da comparação: `<L>x<A>/<json em base64>` com os pontos (x, y, cor, número) e os do fundo (base do
    escritório, cinza). Escalas com 10 % de folga em volta dos pontos."""
    w, h, dados = _dados_b64(spec)
    img = QImage(w, h, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    if not dados or not dados.get("pontos"):
        return img
    todos = dados["pontos"] + dados.get("fundo", [])
    xs, ys = [q["x"] for q in todos], [q["y"] for q in todos]
    folga = lambda a, b: ((b - a) * 0.15 or abs(a) * 0.1 or 1.0)   # noqa: E731
    xmin, xmax = min(xs) - folga(min(xs), max(xs)), max(xs) + folga(min(xs), max(xs))
    ymin, ymax = max(0.0, min(ys) - folga(min(ys), max(ys))), max(ys) + folga(min(ys), max(ys))
    area = QRectF(48, 22, w - 64, h - 58)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    _eixos(p, area, xmin, xmax, ymin, ymax, dados.get("x", ""), dados.get("y", ""), _fmt, _fmt)

    def tela(q):
        return QPointF(area.left() + area.width() * (q["x"] - xmin) / (xmax - xmin),
                       area.bottom() - area.height() * (q["y"] - ymin) / (ymax - ymin))

    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor("#C9D0D9")))
    for q in dados.get("fundo", []):
        p.drawEllipse(tela(q), 4, 4)
    fonte = p.font()
    fonte.setPointSizeF(8)
    fonte.setBold(True)
    p.setFont(fonte)
    for q in dados["pontos"]:
        c = tela(q)
        p.setPen(QPen(QColor("white"), 1.5))
        p.setBrush(QBrush(QColor(q.get("cor", "#3B6EA8"))))
        p.drawEllipse(c, 7, 7)
        p.setPen(QColor(q.get("cor", "#3B6EA8")))
        p.drawText(QRectF(c.x() + 8, c.y() - 16, 30, 14), Qt.AlignmentFlag.AlignLeft, q.get("rot", ""))
    p.end()
    return img


def desenhar_linhas(spec: str) -> QImage:
    """Linhas da evolução: `<L>x<A>/<json em base64>` com os rótulos do eixo x e as séries (cor, valores em % do
    primeiro); linha de 100 % tracejada."""
    w, h, dados = _dados_b64(spec)
    img = QImage(w, h, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    if not dados or not dados.get("series"):
        return img
    n = len(dados["x"])
    vals = [v for s in dados["series"] for v in s["v"] if v is not None] + [100.0]
    ymin, ymax = min(vals), max(vals)
    margem = (ymax - ymin) * 0.15 or 10.0
    ymin, ymax = ymin - margem, ymax + margem
    area = QRectF(48, 22, w - 72, h - 58)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    _eixos(p, area, 0, max(n - 1, 1), ymin, ymax, "Edifício (ordem escolhida)", "% do primeiro", _fmt,
           lambda v: f"{v:.0f} %", ticks_x=[(k, r) for k, r in enumerate(dados["x"])])
    y100 = area.bottom() - area.height() * (100 - ymin) / (ymax - ymin)
    caneta = QPen(QColor(rr.COR["cabecalho"]), 1, Qt.PenStyle.DashLine)
    p.setPen(caneta)
    p.drawLine(QPointF(area.left(), y100), QPointF(area.right(), y100))
    for s in dados["series"]:
        cor = QColor(s.get("cor", "#3B6EA8"))
        pts = [QPointF(area.left() + area.width() * k / max(n - 1, 1),
                       area.bottom() - area.height() * (v - ymin) / (ymax - ymin))
               for k, v in enumerate(s["v"]) if v is not None]
        p.setPen(QPen(cor, 2.2))
        for a, b in zip(pts, pts[1:]):
            p.drawLine(a, b)
        p.setBrush(QBrush(cor))
        for q in pts:
            p.drawEllipse(q, 3.5, 3.5)
    p.end()
    return img


def imagem_do_recurso(texto: str, ctx) -> QImage | None:
    """Os gráficos das páginas (`barra:`, `pilha:`, `rosca:`, `croqui:<pilar>/<lance>`…), desenhados aqui a partir do
    texto do recurso; None para o que não é gráfico dos relatórios. Serve à janela e ao PDF (R.7)."""
    if texto.startswith("croqui:"):
        # croqui:<pilar>/<lance> ou croqui:<pilar>/<lance>/<lado em px> (o da página do lance é maior)
        pilar_id, _, resto = texto[len("croqui:"):].partition("/")
        n, _, lado = resto.partition("/")
        la = next((x for x in ctx.lances(pilar_id) if str(x.numero) == n), None) if ctx is not None else None
        if la is not None:
            return desenhar_croqui(la.contornos, la.barras, la.phi_t, int(lado) if lado.isdigit() else LADO_CROQUI)
        return None
    if texto.startswith("secaotqs:"):                       # PL.8: secaotqs:<pilar>/<lance>
        pilar_id, _, n = texto[len("secaotqs:"):].partition("/")
        la = next((x for x in ctx.lances(pilar_id) if str(x.numero) == n), None) if ctx is not None else None
        return desenhar_secao_tqs(la.contornos, la.barras, la.n_barras, la.bitola) if la and la.contornos else None
    for prefixo, funcao in (("pilha:", desenhar_pilha), ("regua:", desenhar_regua), ("dispersao:", desenhar_dispersao),
                            ("linhas:", desenhar_linhas), ("rosca:", desenhar_rosca), ("radar:", desenhar_radar),
                            ("desvio:", desenhar_desvio), ("barra:", desenhar_barra),
                            ("rhotqs:", desenhar_rho_tqs), ("lambdatqs:", desenhar_lambda_tqs)):
        if texto.startswith(prefixo):
            return funcao(texto[len(prefixo):])
    return None


FOLGA_HORIZONTAL = 8           # px


class NavegadorRelatorios(QTextBrowser):
    """As páginas dos relatórios com o croqui dos lances como recurso `croqui:<pilar>/<lance>`."""

    def __init__(self, janela: "JanelaRelatorioGlobal") -> None:
        super().__init__(janela)
        self.janela = janela
        self.setOpenLinks(False)
        self.setObjectName("navegadorRelatorios")
        # Eng. Rodrigo (22/12/2026): a página fica clara também no tema escuro (as cores dela são as do PDF); a folha
        # própria vale sobre a do tema e não muda na troca. As barras de rolagem seguem o tema.
        self.setStyleSheet(f"QTextBrowser {{ background: #FFFFFF; color: {rr.COR['texto']}; }}")
        # R.10: o arredondamento das tabelas de 100 % passa 1 ou 2 px da largura e punha uma barra horizontal em toda página
        self.horizontalScrollBar().rangeChanged.connect(self._barra_horizontal)

    def _barra_horizontal(self, _minimo: int, maximo: int) -> None:
        politica = (Qt.ScrollBarPolicy.ScrollBarAlwaysOff if maximo <= FOLGA_HORIZONTAL
                    else Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        if self.horizontalScrollBarPolicy() != politica:
            self.setHorizontalScrollBarPolicy(politica)

    def loadResource(self, tipo, url: QUrl):  # noqa: N802 (nome do Qt)
        if tipo == QTextDocument.ResourceType.ImageResource:
            img = imagem_do_recurso(url.toString(), self.janela.contexto)
            if img is not None:
                return img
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
        self.botao_pdf = QPushButton("Relatório completo em PDF…")      # R.7
        self.botao_pdf.setObjectName("relatorioCompletoPdf")
        self.botao_pdf.setToolTip("Capa, sumário, os grupos com as páginas dos elementos e as ocorrências num PDF A4")
        self.botao_pdf.setEnabled(contexto is not None and getattr(contexto, "edificio", None) is not None)
        self.botao_pdf.clicked.connect(self.pedir_relatorio_completo)
        rodape.addWidget(self.botao_pdf)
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
            # PL.3: a LISPIL dimensiona cada lance com cada bitola (segundos na obra grande): cursor de espera
            from PySide6.QtWidgets import QApplication
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                self.navegador.setHtml(rr.pagina(endereco, self.contexto))
            finally:
                QApplication.restoreOverrideCursor()
            trilha = rr.trilha(endereco, self.contexto)
        self._partes_trilha = trilha
        self.aplicar_tema_widget()
        self.botao_voltar.setEnabled(bool(self.historico))

    def aplicar_tema_widget(self) -> None:
        """A trilha fica na barra da janela, que segue o tema (chamado também na troca de tema)."""
        from estructo_ui.tema import CORES, tema_atual
        ligacao = CORES.petroleo_aba if tema_atual() == "escuro" else rr.COR["destaque"]
        partes = []
        for rotulo, alvo in self._partes_trilha:
            if alvo is None:
                partes.append(f"<span style='font-size:13pt; color:{CORES.texto}'>{rotulo}</span>")
            else:
                partes.append(f"<a href='{alvo}' style='font-size:13pt; color:{ligacao}; "
                              f"text-decoration:none'>{rotulo}</a>")
        self.trilha.setText(" <span style='font-size:13pt; color:#9AA3AF'>/</span> ".join(partes))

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
            elif acao == "guardar_base":
                self.guardar_na_base()
            elif acao == "pdf":
                self.pedir_pdf()
            elif acao == "calcular_resumo":             # R.8
                self.calcular_resumo()
            elif acao == "pdf_completo":                # R.7
                self.pedir_relatorio_completo()
            elif acao == "gravar_lst":                  # PL.2: a listagem de pilares no layout do TQS em .LST
                self.gravar_listagem(alvo)
            elif acao == "planilha_pecas":              # PRE.17
                self.gravar_planilha_das_pecas()
            elif self.ao_acao is not None:
                self.ao_acao(acao, alvo)

    def calcular_resumo(self) -> None:
        """R.8: calcula a estabilidade global e as flechas que faltam no Resumo estrutural, fora da linha da interface
        (minutos na obra grande), e mostra a página de novo no mesmo ponto."""
        from estructo import resumo_estrutural as re_
        from estructo_ui.janelas import em_segundo_plano
        ctx = self.contexto
        if ctx is None:
            return
        em_segundo_plano.executar(lambda aviso: re_.calcular_o_que_falta(ctx, aviso),
                                  "Calculando a estabilidade global e as flechas…", self, "Resumo estrutural",
                                  com_aviso=True)
        self.ir(self.endereco, guardar=False)

    def texto_da_listagem(self) -> str:
        """PL.2: o texto da listagem da página atual (`tqs/selec|carpil[/pav]`), como sai no .LST."""
        from estructo import relatorios_pilares_tqs as rpt
        return rpt.texto_da_listagem(self.endereco.split("/")[1:], self.contexto)

    def gravar_planilha_das_pecas(self, caminho: str | None = None) -> str:
        """PRE.17: grava a planilha das peças pré-moldadas em `caminho` (pergunta onde, sem ele). Devolve o arquivo gravado, ou vazio."""
        from PySide6.QtWidgets import QFileDialog, QMessageBox

        from estructo.aplicacoes import planilha_pecas as pp
        if self.contexto is None:
            return ""
        nome = "".join("_" if c in '<>:"/\\|?*' else c for c in f"{pp.TITULO} - {self.contexto.edificio.nome}")
        if caminho is None:
            caminho, _f = QFileDialog.getSaveFileName(self, "Gravar a lista de peças", nome + ".xlsx", "Planilha do Excel (*.xlsx)")
        if not caminho:
            return ""
        obra = getattr(getattr(self.contexto.projeto, "obra", None), "nome", "")
        try:
            return str(pp.gravar(self.contexto, caminho, obra) or "")
        except OSError as erro:
            QMessageBox.warning(self, "Gravar planilha", f"Não foi possível gravar «{caminho}»: {erro.strerror or erro}. "
                                "Se ela está aberta no Excel, feche e tente de novo.")
            return ""

    def gravar_listagem(self, arquivo: str, caminho: str | None = None) -> str:
        """PL.2: grava a listagem da página em `caminho` (pergunta onde, sem ele), em Latin-1 como as do TQS."""
        texto = self.texto_da_listagem()
        if not texto:
            return ""
        if caminho is None:
            from PySide6.QtWidgets import QFileDialog
            caminho, _f = QFileDialog.getSaveFileName(self, "Gravar listagem", arquivo, "Listagem (*.LST)")
            if not caminho:
                return ""
        with open(caminho, "w", encoding="latin-1", errors="replace", newline="") as f:
            f.write(texto)
        return caminho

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

    def guardar_na_base(self) -> int:
        """Guarda os edifícios da comparação na base do escritório (faixa típica) e redesenha; devolve quantos."""
        from datetime import date

        from estructo import base_indices as bi
        ctx = self.contexto
        caminho = getattr(ctx, "caminho_base", "") if ctx is not None else ""
        lista = list(getattr(ctx, "comparacao", []) or []) if ctx is not None else []
        if not caminho or not lista:
            return 0
        bi.guardar(caminho, [bi.registro(i, date.today().strftime("%d/%m/%Y")) for i in lista])
        self.ir(self.endereco, guardar=False)
        return len(lista)

    def exportar_pdf(self, caminho: str) -> int:
        """A página aberta (resumo, comparação…) em PDF A4, como na tela, com cabeçalho e rodapé (R.7: paginada sem
        cortar linha de tabela). Devolve o número de folhas."""
        from estructo_ui import relatorio_pdf as rp
        ctx = self.contexto
        trilha = rr.trilha(self.endereco, ctx) if ctx is not None else [("Relatórios", None)]
        # R.8: no relatório geral de vigas a última parte da trilha é só o pavimento; o papel leva o relatório também
        titulo = " — ".join(t for t, _a in trilha[-2:]) if self.endereco.startswith("geral/vigas/") else trilha[-1][0]
        nome = getattr(getattr(ctx, "edificio", None), "nome", "") or "Edifício"
        r = rp.exportar(caminho, ctx, [("1", self.navegador.toHtml() if ctx is None else rr.pagina(self.endereco, ctx))],
                        titulo=titulo, edificio=nome, rodape=self._rodape_pdf(), recurso=imagem_do_recurso)
        return r.folhas

    @staticmethod
    def _rodape_pdf() -> str:
        from datetime import date

        from estructo import versao
        try:
            v = versao.atual().numero
        except Exception:                           # noqa: BLE001 (sem git nem versão empacotada: só a data)
            v = ""
        return f"Estructo {v} · {date.today().strftime('%d/%m/%Y')}".replace("  ", " ")

    def pedir_pdf(self) -> None:
        from PySide6.QtWidgets import QFileDialog
        nome = {"comparar": "comparacao-edificios", "resumo": "resumo-estrutural", "geral": "relatorio-geral-de-vigas",
                "materiais": "resumo-de-plantas-e-materiais", "pecas": "pecas-pre-moldadas"}.get(self.endereco.split("/")[0], "relatorio")
        caminho, _f = QFileDialog.getSaveFileName(self, "Exportar PDF", nome + ".pdf", "PDF (*.pdf)")
        if caminho:
            self.exportar_pdf(caminho)

    def exportar_relatorio_completo(self, caminho: str, opcoes=None) -> int:
        """R.7: capa, sumário, um capítulo por grupo (com as páginas dos elementos conforme o nível) e o anexo das
        ocorrências, num PDF. Devolve o número de folhas."""
        from datetime import date

        from estructo_ui import relatorio_pdf as rp
        from PySide6.QtWidgets import QApplication
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            r = rp.exportar_relatorio_completo(caminho, self.contexto, opcoes, data=date.today().strftime("%d/%m/%Y"),
                                               versao=self._rodape_pdf().split(" · ")[0].replace("Estructo", "").strip(),
                                               recurso=imagem_do_recurso)
        finally:
            QApplication.restoreOverrideCursor()
        return r.folhas

    def pedir_relatorio_completo(self) -> None:
        from datetime import date

        from PySide6.QtWidgets import QFileDialog

        from estructo import relatorio_completo as rc
        if self.contexto is None:
            return
        dialogo = DialogoRelatorioCompleto(self, self.contexto)
        if dialogo.exec() != QDialog.DialogCode.Accepted:
            return
        nome = rc.nome_do_arquivo(self.contexto.edificio, date.today().isoformat())
        caminho, _f = QFileDialog.getSaveFileName(self, "Relatório completo em PDF", nome, "PDF (*.pdf)")
        if caminho:
            self.exportar_relatorio_completo(caminho, dialogo.opcoes())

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


class DialogoRelatorioCompleto(QDialog):
    """R.7: o que entra no relatório completo em PDF (nível de detalhe, grupos, resumos e o anexo)."""

    def __init__(self, pai, contexto) -> None:
        from PySide6.QtWidgets import QCheckBox, QDialogButtonBox, QFormLayout
        from estructo import relatorio_completo as rc
        super().__init__(pai)
        self.setObjectName("dialogoRelatorioCompleto")
        self.setWindowTitle("Relatório completo em PDF")
        self.contexto = contexto
        col = QVBoxLayout(self)
        form = QFormLayout()
        self.nivel = QComboBox()
        self.nivel.setObjectName("nivelRelatorio")
        dicas = {rc.BASICO: "as páginas dos grupos, sem uma página por elemento",
                 rc.INTERMEDIARIO: "uma página por pilar, viga, laje, muro e cortina",
                 rc.COMPLETO: "também cada lance dos pilares, com o arranjo e o passo a passo"}
        for n in rc.NIVEIS:
            self.nivel.addItem(n, n)
            self.nivel.setItemData(self.nivel.count() - 1, dicas[n], Qt.ItemDataRole.ToolTipRole)
        self.nivel.setCurrentIndex(rc.NIVEIS.index(rc.INTERMEDIARIO))
        self.dica = QLabel(dicas[rc.INTERMEDIARIO])
        self.dica.setStyleSheet(f"color: {rr.COR['secundario']}")
        self.nivel.currentIndexChanged.connect(lambda _i: self.dica.setText(dicas[self.nivel.currentData()]))
        form.addRow("Nível de detalhe", self.nivel)
        form.addRow("", self.dica)
        col.addLayout(form)
        col.addWidget(QLabel("Grupos"))
        self.grupos = QListWidget()
        self.grupos.setObjectName("gruposRelatorio")
        for g in contexto.grupos:
            item = QListWidgetItem(f"{g.titulo}  ({len(g.elementos)})")
            item.setData(Qt.ItemDataRole.UserRole, g.chave)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            self.grupos.addItem(item)
        self.grupos.setMaximumHeight(max(60, 22 * max(1, len(contexto.grupos)) + 8))
        col.addWidget(self.grupos)
        tem = contexto.resultado is not None
        self.resumo = QCheckBox("Resumo estrutural")
        self.resumo.setChecked(tem)
        self.resumo.setEnabled(tem)
        self.materiais = QCheckBox("Resumo de plantas e materiais")
        self.materiais.setChecked(True)
        self.ocorrencias = QCheckBox("Anexo: ocorrências do processamento")
        self.ocorrencias.setChecked(tem)
        self.ocorrencias.setEnabled(tem)
        for c in (self.resumo, self.materiais, self.ocorrencias):
            col.addWidget(c)
        botoes = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botoes.button(QDialogButtonBox.StandardButton.Ok).setText("Gerar PDF…")
        botoes.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        col.addWidget(botoes)

    def opcoes(self):
        from estructo import relatorio_completo as rc
        marcados = {self.grupos.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.grupos.count())
                    if self.grupos.item(i).checkState() == Qt.CheckState.Checked}
        return rc.Opcoes(nivel=self.nivel.currentData(), grupos=marcados, resumo=self.resumo.isChecked(),
                         materiais=self.materiais.isChecked(), ocorrencias=self.ocorrencias.isChecked())


class _SemResultado:
    """Contexto vazio (janela aberta sem processamento nesta sessão)."""
    resultado = None
    grupos: list = []
