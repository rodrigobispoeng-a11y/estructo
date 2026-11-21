"""Corte esquemático do edifício nos Dados do edifício (pedidos do Eng. Rodrigo, 07/11/2026).

Segue o modelo de corte esquemático em DXF que o Eng. Rodrigo enviou (fora do repositório),
adaptado ao número de pavimentos do edifício:

- cada andar é uma faixa com três vãos separados por pilares e a laje no topo;
- a fundação é uma base mais larga que o edifício (um vão a mais de cada lado), com o terreno
  hachurado à esquerda no nível do térreo;
- térreo, garagem e subsolo são mais largos que o tipo; só ático, barrilete e reservatório ficam
  reduzidos ao vão central (pedido de 09/11/2026); a cobertura do topo é só a laje final, com o nome
  acima;
- à esquerda, o nome de cada planta na primeira ocorrência; no vão central, a sigla de três letras do
  padrão de nomenclatura (TER, 01P, ATC...; 09/11/2026) e o número do andar (0 = o mais baixo); à direita, a linha de cotas com o pé-direito de cada andar e o
  nível de cada piso.

Além do modelo, mantém os pedidos anteriores: o pavimento em edição hachurado em cinza claro e a
fundação desenhada conforme o tipo do edifício (blocos sobre estacas ou sapatas), sob a base.
É um esquema de dados, não um desenho do modelo: não mostra resultado de engenharia.
"""
from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from estructo.modelo import TIPOS_FUNDACAO, TIPOS_LARGOS, TIPOS_REDUZIDOS, Edificio, nome_automatico, siglas_das_ocorrencias
from estructo.unidades import formatar_numero
from estructo_ui.tema import CORES

MARGEM = 8.0
ALTURA_TITULO = 22.0
LARGURA_COM_NOMES = 380.0     # a partir desta largura aparece a coluna com o nome das plantas
ALTURA_LAJE = 0.40            # m, espessura desenhada da laje (a do modelo DXF)
ALTURA_FUNDACAO_PADRAO = 1.0  # m, base desenhada quando o edifício não tem pavimento Fundação
BASE_MINIMA = 16.0            # px, altura mínima da base (cabe o nome)

# Posições horizontais nas unidades do modelo DXF (cm de desenho). Edifício de 450 a 2250, com
# pilares de 50 e três vãos; topo reduzido ao vão central; base de 0 a 2700.
PILAR = 50.0
COLUNAS = {
    "normal": (450.0, 900.0, 1750.0, 2200.0),
    "largo": (225.0, 450.0, 900.0, 1750.0, 2200.0, 2425.0),
    "reduzido": (900.0, 1750.0),
    "fundacao": (0.0, 450.0, 900.0, 1750.0, 2200.0, 2650.0),
}
LIMITES = {"normal": (450.0, 2250.0), "largo": (225.0, 2475.0), "reduzido": (900.0, 1800.0), "fundacao": (0.0, 2700.0)}
VAO_CENTRAL = (950.0, 1750.0)
PILARES_DA_FUNDACAO = (475.0, 925.0, 1775.0, 2225.0)   # eixos dos pilares do edifício sobre a base
X_NIVEIS = (2740.0, 3300.0)
X_COTA = 2900.0
X_MAX = 3360.0
X_MIN_COM_NOMES, X_MIN_SEM_NOMES = -900.0, -320.0
X_NOMES = -260.0          # nome da planta alinhado à direita aqui
X_TERRENO = {True: -640.0, False: -300.0}


@dataclass(frozen=True)
class Andar:
    nome: str
    numero: int              # 0 = o mais baixo, como no corte do TQS
    pavimento_id: str
    cota: float
    altura: float            # pé-direito desenhado (até o piso de cima)
    retangulo: QRectF        # contorno da faixa do andar (na cobertura do topo, a faixa do nome)
    destacado: bool
    forma: str = "normal"    # "fundacao", "normal", "reduzido" ou "cobertura"
    laje: QRectF | None = None
    pilares: tuple[QRectF, ...] = ()
    planta: str = ""         # nome da planta na primeira ocorrência (coluna da esquerda)
    sigla: str = ""          # três letras no vão central (padrão de nomenclatura, 09/11/2026)


@dataclass(frozen=True)
class PecaFundacao:
    tipo: str                # "bloco", "estaca", "sapata" ou "radier"
    retangulo: QRectF


@dataclass(frozen=True)
class Nivel:
    y: float
    cota: float


@dataclass(frozen=True)
class Geometria:
    andares: list[Andar]
    pecas: list[PecaFundacao]
    terreno: QRectF          # faixa hachurada do solo, à esquerda da base
    y_terreno: float
    niveis: list[Nivel]
    base: QRectF | None      # base mais larga (fundação), mesmo quando desenhada sem pavimento
    x: object                # função unidade do modelo DXF → pixel
    com_nomes: bool


def _formas(instancias, tipos: dict[str, str]) -> list[str]:
    """Forma de cada ocorrência, de baixo para cima (pedido de 09/11/2026): a fundação é a base; o
    térreo, a garagem e o subsolo são mais largos que o tipo; só o ático, o barrilete e o reservatório
    ficam reduzidos ao vão central. Pedido de 21/11/2026: a cobertura do topo deixou de ser só a laje final (o nome
    acima dela era hachurado quando a cobertura estava em edição); é um andar como os outros, com o seu pé-direito."""
    n = len(instancias)
    formas = []
    for k, i in enumerate(instancias):
        t = tipos.get(i.pavimento_id, "Tipo")
        if k == 0 and t == "Fundação":
            formas.append("fundacao")
        elif t in TIPOS_REDUZIDOS:
            formas.append("reduzido")
        elif t in TIPOS_LARGOS:
            formas.append("largo")
        else:
            formas.append("normal")
    return formas


def geometria(edificio: Edificio, largura: float, altura: float, pavimento_em_edicao: str | None) -> Geometria:
    """Posições (em pixels) de cada andar, nível e peça de fundação numa área largura × altura.

    O desenho se ajusta sozinho à área e sem distorção (pedido de 08/11/2026): um metro na vertical
    vale o mesmo que um metro na horizontal, tomando as unidades do modelo DXF como centímetros.
    A escala é a maior que cabe nas duas direções, e o desenho fica centrado na sobra."""
    com_nomes = largura >= LARGURA_COM_NOMES
    x_min = X_MIN_COM_NOMES if com_nomes else X_MIN_SEM_NOMES
    escala_x_max = (largura - 2 * MARGEM) / (X_MAX - x_min)        # px por cm de desenho
    topo_px = MARGEM + ALTURA_TITULO + 16           # espaço para o nome da cobertura
    faixa_fundacao = max(altura * 0.06, 16.0)       # abaixo da base: blocos e estacas ou sapatas
    fundo_px = altura - MARGEM - faixa_fundacao

    # de baixo para cima; uma linha ainda sem cota ou altura válida não entra no desenho
    instancias = sorted((i for i in edificio.instancias() if math.isfinite(i.cota) and math.isfinite(i.altura)),
                        key=lambda i: i.cota)
    tipos = {p.id: p.tipo for p in edificio.pavimentos}
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    if not instancias:
        escala_x, x0 = escala_x_max, MARGEM

        def x(u: float) -> float:
            return x0 + (u - x_min) * escala_x
        y = fundo_px - 30
        terreno = QRectF(x(X_TERRENO[com_nomes]), y, x(0) - x(X_TERRENO[com_nomes]), 10)
        return Geometria([], [], terreno, y, [], None, x, com_nomes)

    formas = _formas(instancias, tipos)
    # níveis de cada ocorrência e o do topo: o mais alto dos fins de andar (a cobertura fecha no seu nível)
    cotas = [i.cota for i in instancias]
    fins = [i.cota + i.altura for i, f in zip(instancias, formas) if f != "cobertura"]
    topo = max([cotas[-1]] + fins) if formas[-1] == "cobertura" else max(fins)
    fundacao_sintetica = formas[0] != "fundacao"
    baixo = cotas[0] - (ALTURA_FUNDACAO_PADRAO if fundacao_sintetica else 0.0)
    # a base tem altura mínima para o nome caber; acima dela, a escala é a mesma para todos os andares
    c_base = cotas[0] if fundacao_sintetica else (cotas[1] if len(cotas) > 1 else topo)
    disponivel = max(fundo_px - topo_px, BASE_MINIMA + 1.0)   # área mínima: nunca escala negativa
    escala_y = min(disponivel / max(topo - baixo, 1e-9), escala_x_max * 100)   # px por metro
    base_px = max((c_base - baixo) * escala_y, BASE_MINIMA)
    if base_px > (c_base - baixo) * escala_y and topo > c_base:
        escala_y = min(escala_y, (disponivel - base_px) / (topo - c_base))
    escala_x = escala_y / 100                       # sem distorção: 100 cm de desenho = 1 m
    # centrado na sobra: na horizontal, a largura toda; na vertical, o corte com a faixa da fundação
    x0 = MARGEM + ((largura - 2 * MARGEM) - (X_MAX - x_min) * escala_x) / 2
    usado = base_px + max(topo - c_base, 0.0) * escala_y
    deslocamento = max(disponivel - usado, 0.0) / 2
    fundo_px -= deslocamento
    y_fundo = fundo_px + faixa_fundacao

    def x(u: float) -> float:
        return x0 + (u - x_min) * escala_x

    def y(cota: float) -> float:
        if cota >= c_base:
            return fundo_px - base_px - (cota - c_base) * escala_y
        return fundo_px - base_px * (cota - baixo) / max(c_base - baixo, 1e-9)

    laje_px = ALTURA_LAJE * escala_y
    siglas = siglas_das_ocorrencias([tipos.get(i.pavimento_id, "Tipo") for i in instancias])
    andares: list[Andar] = []
    vistos: set[str] = set()
    for k, (inst, forma) in enumerate(zip(instancias, formas)):
        cota_cima = cotas[k + 1] if k + 1 < len(cotas) else topo
        planta = "" if inst.pavimento_id in vistos else nomes.get(inst.pavimento_id, inst.nome)
        if nome_automatico(nomes.get(inst.pavimento_id, "")) and tipos.get(inst.pavimento_id) in ("Tipo", "Outro"):
            inst = dataclasses.replace(inst, nome=f"Pavimento {k}")   # nome segue o número do andar (09/11/2026)
        vistos.add(inst.pavimento_id)
        destacado = inst.pavimento_id == pavimento_em_edicao
        if forma == "cobertura":
            # só a laje final (a do andar de baixo) e o nome acima dela, no vão central
            abaixo = formas[k - 1] if k > 0 and formas[k - 1] in ("normal", "largo", "reduzido") else "normal"
            esq, dir_ = LIMITES[abaixo]              # a laje final tem a largura do andar de baixo
            faixa = QRectF(x(esq), y(inst.cota) - 16, x(dir_) - x(esq), 16)
            andares.append(Andar(inst.nome, k, inst.pavimento_id, inst.cota, 0.0, faixa, destacado,
                                 forma, None, (), planta, siglas[k]))
            continue
        y_piso, y_teto = y(inst.cota), y(cota_cima)
        alt_px = y_piso - y_teto
        esq, dir_ = LIMITES[forma]
        contorno = QRectF(x(esq), y_teto, x(dir_) - x(esq), alt_px)
        espessura = min(max(laje_px, 1.5), alt_px * 0.3)
        laje = QRectF(contorno.left(), y_teto, contorno.width(), espessura)
        pilares = tuple(QRectF(x(c), y_teto + espessura, x(c + PILAR) - x(c), alt_px - espessura)
                        for c in COLUNAS[forma])
        andares.append(Andar(inst.nome, k, inst.pavimento_id, inst.cota, cota_cima - inst.cota, contorno,
                             destacado, forma, laje, pilares, planta, siglas[k]))

    # base mais larga: o andar Fundação ou, sem ele, uma base de 1 m sob o piso mais baixo
    if fundacao_sintetica:
        base = QRectF(x(0), y(cotas[0]), x(2700) - x(0), y(baixo) - y(cotas[0]))
    else:
        base = andares[0].retangulo
    # terreno à esquerda, no nível do térreo; sem térreo, no topo do subsolo mais alto (o piso do primeiro pavimento
    # acima dele) ou no topo da base. Pedido de 21/11/2026: o subsolo fica abaixo do terreno, então a hachura de solo
    # desce ao lado dos subsolos até a base
    terreos = [a for a in andares if tipos.get(a.pavimento_id) == "Térreo"]
    subsolos = [a for a in andares if tipos.get(a.pavimento_id) == "Subsolo"]
    if terreos:
        y_terreno = y(terreos[0].cota)
    elif subsolos:
        y_terreno = y(subsolos[-1].cota + subsolos[-1].altura)
    else:
        y_terreno = base.top()
    x_terreno = x(X_TERRENO[com_nomes])
    faixa = max(min(0.8 * escala_y, 24.0), 6.0)
    x_face = x(LIMITES["largo"][0]) if subsolos else x(0)          # encostado na face do subsolo
    terreno = QRectF(x_terreno, y_terreno, x_face - x_terreno, max(faixa, base.top() - y_terreno))
    niveis = [Nivel(y(c), c) for c in cotas]
    if formas[-1] != "cobertura":
        niveis.append(Nivel(y(topo), topo))
    if fundacao_sintetica:
        niveis.insert(0, Nivel(y(baixo), baixo))
    pecas = _fundacao(edificio.fundacao, x, escala_x, base.bottom(), y_fundo)
    return Geometria(andares, pecas, terreno, y_terreno, niveis, base, x, com_nomes)


def _fundacao(tipo: str, x, escala_x: float, y_base: float, y_fundo: float) -> list[PecaFundacao]:
    """Sob a base: bloco com duas estacas ou sapata em cada pilar, ou o radier contínuo; "Não definido"
    não desenha nada (pedido de 09/11/2026). Esquema, sem dimensão real."""
    folga = max(y_fundo - y_base, 6.0)
    if tipo == "Radier":                  # laje contínua sob toda a base
        return [PecaFundacao("radier", QRectF(x(0.0), y_base, x(2700.0) - x(0.0), max(folga * 0.35, 4.0)))]
    if tipo not in ("Sapatas", "Blocos sobre estacas"):
        return []
    pecas = []
    for eixo in PILARES_DA_FUNDACAO:
        cx = x(eixo)
        if tipo == "Sapatas":             # sapatas: base larga e baixa
            meia = 160 * escala_x
            pecas.append(PecaFundacao("sapata", QRectF(cx - meia, y_base, 2 * meia, max(folga * 0.45, 4.0))))
        else:                             # blocos sobre estacas
            meia = 110 * escala_x
            bloco = QRectF(cx - meia, y_base, 2 * meia, max(folga * 0.3, 3.0))
            pecas.append(PecaFundacao("bloco", bloco))
            for dx in (-0.55 * meia, 0.55 * meia):
                pecas.append(PecaFundacao("estaca", QRectF(cx + dx - 1.0, bloco.bottom(), 2.0,
                                                           y_fundo - bloco.bottom())))
    return pecas


class CorteEsquematico(QWidget):
    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("corteEsquematico")
        self.setMinimumSize(200, 220)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.edificio: Edificio | None = None
        self.pavimento_em_edicao: str | None = None

    def mostrar(self, edificio: Edificio, pavimento_em_edicao: str | None) -> None:
        self.edificio, self.pavimento_em_edicao = edificio, pavimento_em_edicao
        self.update()

    def geometria(self) -> Geometria | None:
        if self.edificio is None:
            return None
        return geometria(self.edificio, self.width(), self.height(), self.pavimento_em_edicao)

    def paintEvent(self, _evento) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_vista))
        fonte = QFont(self.font())
        fonte.setPointSizeF(max(fonte.pointSizeF() - 1.5, 6.5))
        titulo = QFont(self.font())
        titulo.setPointSizeF(fonte.pointSizeF() + 3)
        linha = QPen(QColor(CORES.texto), 1.0)
        fina = QPen(QColor(CORES.texto_secundario), 0.8)
        p.setFont(titulo)
        p.setPen(linha)
        p.drawText(QRectF(0, MARGEM - 2, self.width(), ALTURA_TITULO), Qt.AlignmentFlag.AlignHCenter,
                   "CORTE ESQUEMÁTICO")
        p.setFont(fonte)
        g = self.geometria()
        if g is None:
            p.end()
            return
        x = g.x
        metricas = p.fontMetrics()
        alt_txt = metricas.height()
        # terreno: linha no nível do térreo e hachura de solo à esquerda da base
        p.fillRect(g.terreno, QBrush(QColor(CORES.borda_forte), Qt.BrushStyle.BDiagPattern))
        p.drawLine(QPointF(g.terreno.left(), g.y_terreno), QPointF(g.terreno.right(), g.y_terreno))
        # fundação sob a base
        for peca in g.pecas:
            if peca.tipo == "estaca":
                p.drawLine(QPointF(peca.retangulo.center().x(), peca.retangulo.top()),
                           QPointF(peca.retangulo.center().x(), peca.retangulo.bottom()))
            else:
                p.fillRect(peca.retangulo, QColor(CORES.fundo_vista))
                p.drawRect(peca.retangulo)
        # estrutura: lajes, vigas e pilares numa só peça cinza clara, sem linhas de encontro;
        # só o contorno externo e os vãos (aberturas entre pilares, sob a laje) têm linha
        faixas: list[tuple[QRectF, QRectF | None, tuple[QRectF, ...], bool]] = []   # de baixo para cima
        if g.base is not None and (not g.andares or g.andares[0].forma != "fundacao"):
            esp = g.base.height() * 0.4
            laje = QRectF(g.base.left(), g.base.top(), g.base.width(), esp)
            pilares = tuple(QRectF(x(c), g.base.top() + esp, x(c + PILAR) - x(c), g.base.height() - esp)
                            for c in COLUNAS["fundacao"])
            faixas.append((g.base, laje, pilares, False))
        hachura = QColor(CORES.hachura_corte)
        for a in g.andares:
            if a.forma == "cobertura":
                if a.destacado:
                    p.fillRect(a.retangulo, QColor(CORES.hachura_corte_fundo))
                    p.fillRect(a.retangulo, QBrush(hachura, Qt.BrushStyle.BDiagPattern))
                continue
            faixas.append((a.retangulo, a.laje, a.pilares, a.destacado))
        self._estrutura(p, faixas, linha)
        # textos: o pavimento em edição primeiro, sem sobrepor
        ocupados: list[float] = []
        esq_txt, dir_txt = x(VAO_CENTRAL[0]) + 3, x(VAO_CENTRAL[1]) - 3
        for a in sorted(g.andares, key=lambda a: (not a.destacado, a.numero)):
            y = a.retangulo.bottom()
            if any(abs(y - o) < alt_txt - 1 for o in ocupados):
                continue
            ocupados.append(y)
            caixa = QRectF(esq_txt, y - alt_txt, dir_txt - esq_txt, alt_txt)
            p.setPen(linha)
            numero = str(a.numero)
            livre = int(caixa.width() - metricas.horizontalAdvance(numero) - 4)
            p.drawText(caixa, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                       metricas.elidedText(a.sigla or a.nome.upper(), Qt.TextElideMode.ElideRight, max(livre, 0)))
            p.drawText(caixa, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, numero)
            if g.com_nomes and a.planta:
                coluna = QRectF(MARGEM, y - alt_txt, x(X_NOMES) - MARGEM, alt_txt)
                p.drawText(coluna, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                           metricas.elidedText(a.planta.upper(), Qt.TextElideMode.ElideRight, int(coluna.width())))
        # linha de cotas: níveis à direita e pé-direito de cada andar
        p.setPen(fina)
        if g.niveis:
            p.drawLine(QPointF(x(X_COTA), g.niveis[0].y), QPointF(x(X_COTA), g.niveis[-1].y))
        livres: list[float] = []
        for nv in sorted(g.niveis, key=lambda n: n.y):
            p.drawLine(QPointF(x(X_NIVEIS[0]), nv.y), QPointF(x(X_NIVEIS[1]), nv.y))
            p.drawLine(QPointF(x(X_COTA) - 3, nv.y + 3), QPointF(x(X_COTA) + 3, nv.y - 3))   # tique
            if any(abs(nv.y - o) < alt_txt - 1 for o in livres):
                continue
            livres.append(nv.y)
            p.drawText(QRectF(x(X_COTA) + 2, nv.y - alt_txt, x(X_MAX) - x(X_COTA) - 2, alt_txt),
                       Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom, formatar_numero(nv.cota, 2))
        for a in g.andares:
            if a.forma == "cobertura" or a.altura <= 0:
                continue
            texto = formatar_numero(a.altura, 2)
            if p.fontMetrics().horizontalAdvance(texto) + 2 > a.retangulo.height():
                continue
            p.save()
            p.translate(x(X_COTA) - 2, a.retangulo.center().y())
            p.rotate(-90)
            p.drawText(QRectF(-a.retangulo.height() / 2, -alt_txt, a.retangulo.height(), alt_txt),
                       Qt.AlignmentFlag.AlignCenter, texto)
            p.restore()
        p.end()

    @staticmethod
    def vaos(contorno: QRectF, laje: QRectF | None, pilares) -> list[QRectF]:
        """Aberturas de um andar: entre os pilares (e as bordas do contorno), sob a laje."""
        topo = laje.bottom() if laje is not None else contorno.top()
        cortes = sorted((pl.left(), pl.right()) for pl in pilares)
        vaos, x0 = [], contorno.left()
        for esq, dir_ in cortes + [(contorno.right(), contorno.right())]:
            if esq - x0 > 0.5:
                vaos.append(QRectF(x0, topo, esq - x0, contorno.bottom() - topo))
            x0 = max(x0, dir_)
        return vaos

    @classmethod
    def _estrutura(cls, p: QPainter, faixas, linha: QPen) -> None:
        contorno = QPainterPath()
        for retangulo, *_ in faixas:
            contorno.addRect(retangulo)
        contorno = contorno.simplified()            # união dos andares: some a linha entre eles
        p.fillPath(contorno, QColor(CORES.no_corte))
        p.setPen(linha)
        for retangulo, laje, pilares, destacado in faixas:
            for vao in cls.vaos(retangulo, laje, pilares):
                p.fillRect(vao, QColor(CORES.fundo_vista))
                if destacado:
                    p.fillRect(vao, QColor(CORES.hachura_corte_fundo))
                    p.fillRect(vao, QBrush(QColor(CORES.hachura_corte), Qt.BrushStyle.BDiagPattern))
                p.drawRect(vao)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(contorno)
