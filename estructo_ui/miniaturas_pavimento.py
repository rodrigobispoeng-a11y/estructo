"""PV.1 (pedido do Eng. Rodrigo, 15/12/2026): miniaturas dos produtos do pavimento na árvore, desenhadas do próprio
resultado, como as do gerenciador do TQS.

- Grelha ELU e ELS (Eng. Rodrigo, 15/12/2026 09h53 UTC: «o mesmo visual do TQS definido para o modelo espacial»): a
  cena do visualizador de esforços (`visualizador_esforcos.cena`) na envoltória da finalidade, em perspectiva
  isométrica, com os diagramas em pé, o fundo grafite, a paleta e a malha das lajes do TQS V26. Usa só a grelha do
  último processamento global (`resultado_do_global`): sem ela não se resolve a grelha só para a miniatura.
- Prancha da emissão: o papel no formato da folha, o carimbo e as linhas dos desenhos de cada vista, na posição e na
  escala da folha (sem textos, que não se leem nesse tamanho), com as cores da prévia (fundo preto).

Sem Qt no cálculo: `envoltoria_da_finalidade` e `cena_da_grelha` são puros."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen, QPixmap

FUNDO = "#000000"
COR_PAPEL = "#5A6470"
COR_TEXTO = "#E8EDF3"
_CACHE: dict = {}
MAX_MINIATURAS = 120
DIVISOES_MINIATURA = 4           # estações por barra, as do visualizador (o diagrama sai com a mesma forma)
# os do visualizador de esforços (`janelas.visualizador_esforcos`: COR_FUNDO_TQS, OPACIDADE_DIAGRAMA), repetidos aqui
# para a miniatura não carregar o VTK; o teste confere que são iguais
COR_FUNDO_TQS = (32 / 255, 33 / 255, 35 / 255)
OPACIDADE_DIAGRAMA = 0.85
COR_APOIO_TQS = (222, 178, 128)  # cubos dos apoios do visualizador do TQS V26 (bege, captura 01 de 28/11/2026)


def _guardar(chave, imagem):
    _CACHE[chave] = imagem
    while len(_CACHE) > MAX_MINIATURAS:
        del _CACHE[next(iter(_CACHE))]
    return imagem


def envoltoria_da_finalidade(combinacoes, finalidade: str):
    """A envoltória (máximos) que o visualizador de esforços abre para a Grelha ELU ou ELS (`escolher_finalidade`):
    ELU = as combinações últimas; ELS = as quase permanentes (as da flecha) ou, sem elas, a primeira de serviço."""
    from estructo.analitico import visualizador_grelha as vg
    from estructo.fundacoes.blocos import cargas as cb
    envs = [e for e in vg.envoltorias(combinacoes) if e.modo == vg.MAXIMOS and e.combinacoes]
    fins = [e.combinacoes[0].finalidade for e in envs]
    if finalidade == cb.ELU:
        alvo = cb.ELU if cb.ELU in fins else None
    else:
        alvo = cb.QUASE_PERMANENTE if cb.QUASE_PERMANENTE in fins else next((f for f in fins if f != cb.ELU), None)
    return next((e for e, f in zip(envs, fins) if f == alvo), None)


def cena_da_grelha(proc, finalidade: str, divisoes: int = DIVISOES_MINIATURA):
    """A cena 3D (`visualizador_esforcos.cena`) que o visualizador de esforços desenha ao abrir a Grelha ELU (momento
    fletor My) ou ELS (deslocamentos), na envoltória da finalidade. None sem combinações dessa finalidade."""
    from estructo.analitico import visualizador_esforcos as ve
    env = envoltoria_da_finalidade(proc.combinacoes, finalidade)
    if env is None:
        return None
    grandeza = "My" if finalidade == "ELU" else "D"
    return ve.cena(proc.snapshot, proc.resultados, env, grandeza, divisoes)


def _projetar_iso(p):
    """Vista isométrica do visualizador (câmera em (1, −1, 1), Z para cima): (x da tela, y da tela para baixo)."""
    x, y, z = p
    return (x + y) / 1.4142135623730951, -(-x + y + 2.0 * z) / 2.449489742783178


def miniatura_da_grelha(proc, finalidade: str, largura: int, altura: int) -> QPixmap | None:
    """A grelha do pavimento como o visualizador de esforços a abre (o visual do TQS V26): perspectiva isométrica,
    fundo grafite, diagramas EM PÉ (My da envoltória ELU; na ELS, a deformada quase permanente) pintados na paleta
    do TQS, malha das lajes em azul-ardósia e os apoios em bege. None sem barras ou sem combinações."""
    from estructo.analitico import visualizador_esforcos as ve
    chave = ("grelha", id(proc), len(proc.resultados), finalidade, largura, altura)
    g = _CACHE.get(chave)
    if g is not None and g[0] is proc:
        return g[1]
    snap = proc.snapshot
    cena = cena_da_grelha(proc, finalidade)
    if cena is None or not cena.diagramas:
        return None
    deformada = cena.grandeza == "D"
    xs = [(n.x, n.y, n.z) for n in snap.nos]
    diag = max(1.0, sum((max(p[k] for p in xs) - min(p[k] for p in xs)) ** 2 for k in range(3)) ** 0.5)
    # a mesma escala dos diagramas que o visualizador usa na grelha com o zoom em 100 % (`VisualizadorEsforcos.escala`)
    escala = cena.escala_automatica(diag, 0.10 if deformada else 0.08)
    legenda = ve.legenda_tqs(cena.minimo, cena.maximo)

    def cor(v, laje=False, alfa=255):
        r, g_, b = ve.cor_tqs(v, cena.minimo, cena.maximo, legenda, laje=laje)
        return QColor(round(r * 255), round(g_ * 255), round(b * 255), alfa)
    desenhos = {bid: (d, d.desenho(escala)) for bid, d in cena.diagramas.items()}
    pontos = [_projetar_iso(q) for d, des in desenhos.values() for q in (*des, *(p.base for p in d.pontos))]
    x0, x1 = min(p[0] for p in pontos), max(p[0] for p in pontos)
    y0, y1 = min(p[1] for p in pontos), max(p[1] for p in pontos)
    imagem = QPixmap(largura * 2, altura * 2)
    imagem.setDevicePixelRatio(2)
    imagem.fill(QColor(*(round(c * 255) for c in COR_FUNDO_TQS)))
    p = QPainter(imagem)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    margem = max(4.0, min(largura, altura) * 0.06)
    k = min((largura - 2 * margem) / max(x1 - x0, 1e-9), (altura - 2 * margem) / max(y1 - y0, 1e-9))
    ox = (largura - (x1 - x0) * k) / 2
    oy = (altura - (y1 - y0) * k) / 2

    def q(xyz):
        a, b = _projetar_iso(xyz)
        return QPointF(ox + (a - x0) * k, oy + (b - y0) * k)
    fino = max(0.5, min(largura, altura) / 400)
    grosso = max(0.8, min(largura, altura) / 200)
    # de trás para a frente (o mais distante da câmera primeiro), lajes antes das vigas, como a ordem do VTK aparenta
    ordem = sorted(desenhos.values(), key=lambda dd: (dd[0].tipo != "laje",
                                                      sum(_projetar_iso(pt.base)[1] for pt in dd[0].pontos)))
    for d, des in ordem:
        laje = d.tipo == "laje"
        vals = [pt.valor for pt in d.pontos]
        if deformada:
            for i in range(len(des) - 1):
                p.setPen(QPen(cor((vals[i] + vals[i + 1]) / 2, laje), fino if laje else grosso))
                p.drawLine(q(des[i]), q(des[i + 1]))
            continue
        for i in range(len(des) - 1):              # as faixas entre o eixo e a linha do diagrama, em pé
            v = (vals[i] + vals[i + 1]) / 2
            caminho = QPainterPath(q(d.pontos[i].base))
            for pt in (d.pontos[i + 1].base, des[i + 1], des[i]):
                caminho.lineTo(q(pt))
            caminho.closeSubpath()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(cor(v, laje, round(255 * OPACIDADE_DIAGRAMA)))
            p.drawPath(caminho)
        for i in range(len(des) - 1):              # o eixo pintado pelo valor (a malha da laje sem esforço: ardósia)
            p.setPen(QPen(cor((vals[i] + vals[i + 1]) / 2, laje), fino if laje else grosso))
            p.drawLine(q(d.pontos[i].base), q(d.pontos[i + 1].base))
    lado = max(2.0, min(largura, altura) / 45)
    p.setPen(QPen(QColor(120, 84, 50), 0.5))
    p.setBrush(QColor(*COR_APOIO_TQS))
    nos = {n.id: n for n in snap.nos}
    for v in snap.vinculos:                        # os apoios (vínculos) do modelo, como os cubos do TQS
        n = nos.get(v.no)
        if n is not None:
            c = q((n.x, n.y, n.z))
            p.drawRect(QRectF(c.x() - lado / 2, c.y() - lado / 2, lado, lado))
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
