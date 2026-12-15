"""PV.1 (pedido do Eng. Rodrigo, 15/12/2026): miniaturas dos produtos do pavimento na árvore, desenhadas do próprio
resultado, como as do gerenciador do TQS.

- Grelha ELU e ELS: as barras da grelha do pavimento em planta, coloridas pelo maior |M| das combinações últimas
  (ELU) ou pelo maior |deslocamento vertical| das combinações quase permanentes (ELS; sem elas, as de serviço que
  houver). Usa só a grelha do último processamento global (`resultado_do_global`): sem ela não se resolve a grelha
  só para a miniatura (fica o esquema fixo).
- Prancha da emissão: o papel no formato da folha, o carimbo e as linhas dos desenhos de cada vista, na posição e na
  escala da folha (sem textos, que não se leem nesse tamanho), com as cores da prévia (fundo preto).

Sem Qt no cálculo: `valores_da_grelha` é puro (pode ser testado contra a conta à mão)."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap

FUNDO = "#000000"
COR_PAPEL = "#5A6470"
COR_TEXTO = "#E8EDF3"
# rampa da grelha, do menor ao maior valor (azul, ciano, amarelo, vermelho), como a do visualizador de grelha
RAMPA = ((0.0, (60, 110, 230)), (0.35, (70, 200, 220)), (0.7, (242, 217, 90)), (1.0, (232, 80, 70)))
_CACHE: dict = {}
MAX_MINIATURAS = 120


def _guardar(chave, imagem):
    _CACHE[chave] = imagem
    while len(_CACHE) > MAX_MINIATURAS:
        del _CACHE[next(iter(_CACHE))]
    return imagem


def _cor(f: float) -> QColor:
    f = min(1.0, max(0.0, f))
    for (a, ca), (b, cb_) in zip(RAMPA, RAMPA[1:]):
        if f <= b:
            t = (f - a) / (b - a) if b > a else 0.0
            return QColor(*(round(x + (y - x) * t) for x, y in zip(ca, cb_)))
    return QColor(*RAMPA[-1][1])


def combinacoes_da_finalidade(combinacoes, finalidade: str) -> list:
    """ELU: as combinações últimas. ELS: as quase permanentes (as da flecha); sem elas, as de serviço que houver."""
    from estructo.fundacoes.blocos import cargas as cb
    if finalidade == cb.ELU:
        return [c for c in combinacoes if c.finalidade == cb.ELU]
    servico = [c for c in combinacoes if c.finalidade != cb.ELU]
    qp = [c for c in servico if c.finalidade == cb.QUASE_PERMANENTE]
    return qp or servico


def valores_da_grelha(proc, finalidade: str) -> dict[str, float]:
    """{barra: valor} da miniatura: ELU = max |M| nas duas pontas (esforços locais 4 e 10, o fletor da grelha) entre
    as combinações últimas; ELS = max |UZ| dos dois nós entre as combinações de serviço. Combinação que a superposição
    recusa (`ValueError`) fica de fora."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    saida: dict[str, float] = {}
    barras = [b for b in proc.snapshot.barras if b.tipo != "elo_rigido"]
    for c in combinacoes_da_finalidade(proc.combinacoes, finalidade):
        try:
            r = cm.combinar(proc.resultados, c)
        except ValueError:
            continue
        if finalidade == cb.ELU:
            for b in barras:
                f = r.esforcos.get(b.id)
                if f is not None:
                    saida[b.id] = max(saida.get(b.id, 0.0), abs(f[4]), abs(f[10]))
        else:
            d = r.deslocamentos
            for b in barras:
                w = max(abs(d.get(b.no_i, (0.0,) * 3)[2]), abs(d.get(b.no_j, (0.0,) * 3)[2]))
                saida[b.id] = max(saida.get(b.id, 0.0), w)
    return saida


def miniatura_da_grelha(proc, finalidade: str, largura: int, altura: int) -> QPixmap | None:
    """As barras da grelha em planta, coloridas pelo valor (`valores_da_grelha`); vigas mais grossas. None sem barras."""
    chave = ("grelha", id(proc), len(proc.resultados), finalidade, largura, altura)
    g = _CACHE.get(chave)
    if g is not None and g[0] is proc:
        return g[1]
    snap = proc.snapshot
    barras = [b for b in snap.barras if b.tipo != "elo_rigido"]
    if not barras:
        return None
    valores = valores_da_grelha(proc, finalidade)
    # a escala de cores é de cada tipo de barra: as vigas têm momentos bem maiores que as faixas de laje, e numa
    # escala só a laje ficaria inteira no azul
    maior = {t: max((valores.get(b.id, 0.0) for b in barras if (b.tipo == "grelha_laje") == t), default=0.0) or 1.0
             for t in (True, False)}
    pontos = {}
    for b in barras:
        for n in (b.no_i, b.no_j):
            if n not in pontos:
                no = snap.no(n)
                pontos[n] = (no.x, no.y)
    xs, ys = [p[0] for p in pontos.values()], [p[1] for p in pontos.values()]
    x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
    imagem = QPixmap(largura * 2, altura * 2)
    imagem.setDevicePixelRatio(2)
    imagem.fill(QColor(FUNDO))
    p = QPainter(imagem)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    margem = max(4.0, min(largura, altura) * 0.08)
    k = min((largura - 2 * margem) / max(x1 - x0, 1e-9), (altura - 2 * margem) / max(y1 - y0, 1e-9))
    ox = margem + ((largura - 2 * margem) - (x1 - x0) * k) / 2
    oy = margem + ((altura - 2 * margem) - (y1 - y0) * k) / 2

    def q(xy):
        return QPointF(ox + (xy[0] - x0) * k, altura - oy - (xy[1] - y0) * k)
    grossa = max(1.0, min(largura, altura) / 40)
    # lajes primeiro, vigas por cima (como no visualizador)
    for b in sorted(barras, key=lambda b: b.tipo != "grelha_laje"):
        laje = b.tipo == "grelha_laje"
        caneta = QPen(_cor(valores.get(b.id, 0.0) / maior[laje]), 0.6 if laje else grossa)
        caneta.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(caneta)
        p.drawLine(q(pontos[b.no_i]), q(pontos[b.no_j]))
    _etiqueta(p, finalidade, largura)
    p.end()
    _guardar(chave, (proc, imagem))
    return imagem


def _etiqueta(p: QPainter, texto: str, largura: int) -> None:
    fonte = QFont()
    fonte.setPixelSize(min(14, max(8, largura // 9)))
    fonte.setBold(True)
    p.setFont(fonte)
    caixa = QRectF(2, 2, fonte.pixelSize() * 2.6, fonte.pixelSize() + 4)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 170))
    p.drawRoundedRect(caixa, 2, 2)
    p.setPen(QColor(COR_TEXTO))
    p.drawText(caixa, Qt.AlignmentFlag.AlignCenter, texto)


COR_PLANTA = "#C8CDD3"          # a planta e o corte na folha (desenhos da tela), em cinza como na prévia da folha
_LINHAS_DXF: dict = {}


def _linhas_do_dxf(doc) -> list:
    """Polilinhas (m do documento) do DXF guardado de um desenho da tela (planta de fôrmas, corte, tabelas:
    `planta_folha`), sem textos, hachuras nem arcos; blocos abertos um nível. Guardadas pelo texto do DXF."""
    from estructo.desenho import planta_folha as pf
    texto = (doc.aplicacao or {}).get("dxf") or ""
    chave = (doc.id, len(texto), texto[-48:])
    if chave in _LINHAS_DXF:
        return _LINHAS_DXF[chave]
    saida = []
    try:
        dxf = pf.dxf_do_documento(doc)
    except Exception:              # noqa: BLE001 (DXF que não lê: a miniatura fica sem a planta, a folha não cai)
        dxf = None

    def juntar(e):
        tipo = e.dxftype()
        if tipo == "LINE":
            saida.append(([(e.dxf.start.x / 1000.0, e.dxf.start.y / 1000.0),
                           (e.dxf.end.x / 1000.0, e.dxf.end.y / 1000.0)], False))
        elif tipo == "LWPOLYLINE":
            pts = [(x / 1000.0, y / 1000.0) for x, y in e.get_points("xy")]
            if len(pts) >= 2:
                saida.append((pts, bool(e.closed)))
    for e in (dxf.modelspace() if dxf is not None else ()):
        if e.dxftype() == "INSERT":
            try:
                for v in e.virtual_entities():
                    juntar(v)
            except Exception:      # noqa: BLE001 (bloco que não abre: fica de fora da miniatura)
                continue
        else:
            juntar(e)
    _LINHAS_DXF[chave] = saida
    while len(_LINHAS_DXF) > 40:
        del _LINHAS_DXF[next(iter(_LINHAS_DXF))]
    return saida


def _chave_da_folha(edificio, folha, vistas, docs, largura, altura):
    partes = []
    for v in vistas:
        d = docs.get(v.documento_id)
        partes.append((v.id, v.documento_id, v.escala, tuple(v.posicao), tuple(v.origem), tuple(v.recorte or ()),
                       getattr(d, "revisao", None), len(getattr(d, "objetos", ()) or ()) if d is not None else 0,
                       len(((getattr(d, "aplicacao", None) or {}) if d is not None else {}).get("dxf") or "")))
    return ("folha", edificio.id, folha.id, folha.formato, tuple(partes), largura, altura)


def miniatura_da_folha(edificio, folha, criterios, largura: int, altura: int) -> QPixmap | None:
    """O papel da folha com o carimbo e as linhas dos desenhos das vistas (posição e escala da folha)."""
    from estructo.desenho import folha as fl
    from estructo_ui.folha.miniatura_documento import _geometria_com_cor
    try:
        papel = fl.papel_da_folha(folha, criterios)
    except fl.FolhaInvalida:
        return None
    vistas = fl.vistas_da_folha(edificio, folha.id)
    docs = fl.documentos_por_id(edificio)
    chave = _chave_da_folha(edificio, folha, vistas, docs, largura, altura)
    if chave in _CACHE:
        return _CACHE[chave]
    imagem = QPixmap(largura * 2, altura * 2)
    imagem.setDevicePixelRatio(2)
    imagem.fill(QColor(FUNDO))
    p = QPainter(imagem)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    margem = 3.0
    k = min((largura - 2 * margem) / papel.largura, (altura - 2 * margem) / papel.altura)
    ox = (largura - papel.largura * k) / 2
    oy = (altura - papel.altura * k) / 2

    def q(x, y):                                      # mm do papel (y para cima) → pixel
        return QPointF(ox + x * k, altura - oy - y * k)

    def retangulo(r):
        a, b = q(r[0], r[1]), q(r[2], r[3])
        return QRectF(a, b).normalized()
    p.setPen(QPen(QColor(COR_PAPEL), 0.8))
    p.drawRect(retangulo((0.0, 0.0, papel.largura, papel.altura)))
    p.drawRect(retangulo(papel.moldura))
    p.drawRect(retangulo(papel.carimbo))
    from estructo.desenho import planta_folha as pf
    for v in vistas:
        doc = docs.get(v.documento_id)
        if doc is None:
            continue
        corte = tuple(v.recorte) if v.recorte else None
        if pf.e_desenho_da_tela(doc):               # planta, corte, tabelas: o traçado está no DXF guardado
            p.setPen(QPen(QColor(COR_PLANTA), 0.35))
            for pts, fechada in _linhas_do_dxf(doc):
                if corte and not any(corte[0] <= x <= corte[2] and corte[1] <= y <= corte[3] for x, y in pts):
                    continue
                caminho = QPainterPath(q(*fl.para_papel(v, pts[0])))
                for pt in pts[1:]:
                    caminho.lineTo(q(*fl.para_papel(v, pt)))
                if fechada:
                    caminho.closeSubpath()
                p.drawPath(caminho)
            continue
        for g, cor, e_ferro in _geometria_com_cor(doc):
            if g.tipo in ("Círculo", "Arco") or len(g.pontos) < 2:
                continue                              # não aparecem nesse tamanho
            if corte and not any(corte[0] <= x <= corte[2] and corte[1] <= y <= corte[3] for x, y in g.pontos):
                continue
            p.setPen(QPen(QColor(cor), 0.5 if e_ferro else 0.4))
            caminho = QPainterPath(q(*fl.para_papel(v, g.pontos[0])))
            for pt in g.pontos[1:]:
                caminho.lineTo(q(*fl.para_papel(v, pt)))
            if g.fechada:
                caminho.closeSubpath()
            p.drawPath(caminho)
    p.end()
    return _guardar(chave, imagem)
