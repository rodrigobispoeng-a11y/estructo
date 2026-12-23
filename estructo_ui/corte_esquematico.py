"""Corte esquemático do edifício nos Dados do edifício (pedidos do Eng. Rodrigo, 07/11/2026).

Segue o modelo de corte esquemático em DXF que o Eng. Rodrigo enviou (fora do repositório),
adaptado ao número de pavimentos do edifício:

- como no corte do TQS (26/11/2026): cada nível é uma linha, de baixo para cima a fundação, o térreo e os demais, com
  o nome logo acima dela; entre dois níveis, uma faixa com três vãos separados por pilares e a laje do de cima (a
  altura da faixa é o pé-direito do de cima, até o pavimento de baixo);
- a faixa da fundação é a base, no alinhamento dos pavimentos acima (27/11/2026 00h47: sem o avanço de antes), com
  sapatas ou blocos sobre estacas centrados nos pilares e o solo contornando a parte enterrada;
- térreo, garagem, subsolo e sobressolo na largura do tipo; ático, barrilete, casa de máquinas e reservatório
  reduzidos ao vão central;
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
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF, QTransform
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QSizePolicy, QToolButton, QVBoxLayout, QWidget

from estructo.desenho.fonte_romans import largura_do_texto, tracos_do_texto
from estructo.modelo import TIPOS_REDUZIDOS, Edificio, nome_automatico, siglas_das_ocorrencias
from estructo.unidades import formatar_numero
from estructo_ui.tema import CORES

MARGEM = 8.0
ALTURA_TITULO = 22.0
ALTURA_BOTOES = 30.0   # rodapé com «Enquadrar» e «Exportar DXF…» (IU.6, 28/11/2026)
LARGURA_COM_NOMES = 380.0     # a partir desta largura aparece a coluna com o nome das plantas
ALTURA_LAJE = 0.40            # m, espessura desenhada da laje (a do modelo DXF)
ALTURA_FUNDACAO_PADRAO = 1.0  # m, base desenhada quando o edifício não tem pavimento Fundação
BASE_MINIMA = 16.0            # px, altura mínima da base (cabe o nome)
# EO.1 folha 002 (08/12/2026, corte da entrega do TQS no DXF da 002): os andares em 1:200 (25 unidades por metro) e a
# faixa da fundação de 1 m com 51,5 unidades, ~2 m dos de cima; na folha, a base tem no mínimo essa altura
BASE_MINIMA_FOLHA_M = 2.0
# corte da folha como o da entrega (002 da OBRA-3, 08/12/2026, medido no PDF em 1:200): sapata em retângulo simples de
# 1,2 m de altura sob a base e o solo descendo 4,4 m abaixo da base
PROFUNDIDADE_SOLO_FOLHA_M = 4.4
# 08/12/2026 21h42 Cuiabá (Eng. Rodrigo): sapata do corte da folha trapezoidal, na proporção de uma sapata real:
# base de 2,0 m, altura 0,60 m e rodapé 0,25 m (inclinação (2,0 − 0,30 − 0,10)/2 = 0,80 na horizontal para 0,35 na
# vertical, ≈ 24°, abaixo dos 30° que dispensam fôrma na face)
SAPATA_FOLHA_LARGURA_M = 2.0
SAPATA_FOLHA_ALTURA_M = 0.60
SAPATA_FOLHA_RODAPE_M = 0.25
# e a base (a faixa da fundação) um vão lateral mais larga de cada lado, com uma sapata a mais em cada ponta (6 na 002)
AVANCO_BASE_FOLHA = 450.0     # cm de desenho: o vão lateral (900 − 450)
ALTURA_TEXTO = 0.40           # m, altura das maiúsculas no desenho (proporção do corte do TQS: ~1/7 do pé-direito)
# 27/11/2026 00h08: a casa de máquinas também fica estreita (vão central), como o barrilete e o reservatório
TIPOS_REDUZIDOS_CORTE = (*TIPOS_REDUZIDOS, "Casa de Máquinas")

# Posições horizontais nas unidades do modelo DXF (cm de desenho). Edifício de 450 a 2250, com
# pilares de 50 e três vãos; topo reduzido ao vão central. 27/11/2026 00h47: sem avanço abaixo do sobressolo; térreo,
# subsolos e a base da fundação no mesmo alinhamento dos pavimentos acima.
PILAR = 50.0
COLUNAS = {
    "normal": (450.0, 900.0, 1750.0, 2200.0),
    "reduzido": (900.0, 1750.0),
    "fundacao": (450.0, 900.0, 1750.0, 2200.0),
}
LIMITES = {"normal": (450.0, 2250.0), "reduzido": (900.0, 1800.0), "fundacao": (450.0, 2250.0)}
B_ESQ, B_DIR = LIMITES["fundacao"]
VAO_CENTRAL = (950.0, 1750.0)
PILARES_DA_FUNDACAO = (475.0, 925.0, 1775.0, 2225.0)   # eixos dos pilares do edifício sobre a base
# 27/11/2026 13h08 (pedido do Eng. Rodrigo: «diminua os espaços horizontais do corte esquemático»): os nomes, o prédio
# e a coluna dos níveis mais juntos; antes, 7,1 m dos nomes ao prédio e 4,9 m do prédio à linha dos níveis
X_NIVEIS = (2400.0, 2860.0)     # a linha vai pelo menos até aqui; passa do símbolo quando o valor é mais largo
X_COTA = 2560.0
X_MAX = 2960.0
X_MIN_COM_NOMES, X_MIN_SEM_NOMES = -440.0, 130.0
X_NOMES = 200.0           # nome da planta alinhado à direita aqui
X_TERRENO = {True: 230.0, False: 150.0}     # com nomes, à direita da coluna deles (26/11/2026)


@dataclass(frozen=True)
class Andar:
    nome: str
    numero: int              # 0 = o mais baixo, como no corte do TQS
    pavimento_id: str
    cota: float
    altura: float            # pé-direito desenhado (até o piso de baixo, como no TQS; 0 na fundação)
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
    retangulo: QRectF        # caixa envolvente
    contorno: tuple[QPointF, ...] = ()   # a forma em elevação (sapata em tronco de pirâmide); vazio = o retângulo

    def poligono(self) -> list[QPointF]:
        r = self.retangulo
        return list(self.contorno) or [r.topLeft(), r.topRight(), r.bottomRight(), r.bottomLeft()]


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
    escala_y: float = 0.0    # px por metro na vertical (a altura dos textos segue o desenho)
    # 27/11/2026 00h19: o solo contorna a parte enterrada (subsolos, base e fundação) dos dois lados e por baixo
    solo: tuple[QPointF, ...] = ()
    x_solo_direita: tuple[float, float] = (0.0, 0.0)    # linha do terreno à direita (de, até)
    # EO.1 folha 002 (08/12/2026): na folha, o nome do pavimento dentro do andar e sem a coluna da esquerda, como o
    # corte esquemático das pranchas do escritório
    nomes_no_andar: bool = False
    como_entrega: bool = False       # corte da folha: sapatas em retângulo, solo fundo, pé-direito curto cotado


def _formas(instancias, tipos: dict[str, str]) -> list[str]:
    """Forma de cada ocorrência, de baixo para cima (pedido de 09/11/2026): a fundação é a base; o ático, o barrilete,
    a casa de máquinas e o reservatório ficam reduzidos ao vão central; os outros, na largura do tipo (27/11/2026). Pedido de 21/11/2026: a cobertura do topo deixou de ser só a laje final (o nome
    acima dela era hachurado quando a cobertura estava em edição); é um andar como os outros, com o seu pé-direito."""
    formas = []
    for k, i in enumerate(instancias):
        t = tipos.get(i.pavimento_id, "Tipo")
        if k == 0 and t == "Fundação":
            formas.append("fundacao")
        elif t in TIPOS_REDUZIDOS_CORTE:
            formas.append("reduzido")
        else:
            formas.append("normal")
    return formas


FATOR_LARGURA_MINIMO = 0.5     # 07/12/2026: o corte mais fino da folha (metade da largura do prédio)


def comprimir_x(u: float, fator: float) -> float:
    """07/12/2026 (pedido do Eng. Rodrigo: «reduzir a largura do corte esquemático, mantendo a proporção das áreas e
    dos textos»): o prédio (de `B_ESQ` a `B_DIR`) fica `fator` vezes mais estreito; a coluna dos nomes, à esquerda,
    não muda, e a dos níveis, à direita, chega junto. Unidades do modelo DXF (cm de desenho)."""
    if fator >= 1.0 or u <= B_ESQ:
        return u
    if u <= B_DIR:
        return B_ESQ + (u - B_ESQ) * fator
    return u - (B_DIR - B_ESQ) * (1.0 - fator)


def geometria(edificio: Edificio, largura: float, altura: float, pavimento_em_edicao: str | None,
              fator_largura: float = 1.0, nomes_no_andar: bool = False, base_minima_m: float = 0.0,
              avanco_base: float = 0.0, como_entrega: bool = False, coluna_nomes: bool = True) -> Geometria:
    """Posições (em pixels) de cada andar, nível e peça de fundação numa área largura × altura.

    O desenho se ajusta sozinho à área e sem distorção (pedido de 08/11/2026): um metro na vertical
    vale o mesmo que um metro na horizontal, tomando as unidades do modelo DXF como centímetros.
    A escala é a maior que cabe nas duas direções, e o desenho fica centrado na sobra."""
    com_nomes = largura >= LARGURA_COM_NOMES and not nomes_no_andar and coluna_nomes
    x_min = X_MIN_COM_NOMES if com_nomes else X_MIN_SEM_NOMES
    fator = min(max(float(fator_largura), FATOR_LARGURA_MINIMO), 1.0)
    E = max(float(avanco_base), 0.0)
    x_min -= E                                       # o avanço da base abre espaço dos dois lados do prédio
    x_max = comprimir_x(X_MAX, fator) + E
    escala_x_max = (largura - 2 * MARGEM) / (x_max - x_min)        # px por cm de desenho
    topo_px = MARGEM + ALTURA_TITULO + 16           # espaço para o nome da cobertura
    faixa_fundacao = max(altura * 0.06, 16.0)       # abaixo da base: blocos e estacas ou sapatas
    if edificio.fundacao == "Blocos sobre estacas":  # as estacas pedem mais altura (27/11/2026 00h20)
        faixa_fundacao = max(altura * 0.10, 24.0)
    fundo_px = altura - MARGEM - ALTURA_BOTOES - faixa_fundacao

    # de baixo para cima; uma linha ainda sem cota ou altura válida não entra no desenho
    instancias = sorted((i for i in edificio.instancias() if math.isfinite(i.cota)),
                        key=lambda i: i.cota)
    tipos = {p.id: p.tipo for p in edificio.pavimentos}
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    if not instancias:
        escala_x, x0 = escala_x_max, MARGEM

        def x(u: float) -> float:
            return x0 + (comprimir_x(u, fator) - x_min) * escala_x
        y = fundo_px - 30
        terreno = QRectF(x(X_TERRENO[com_nomes]), y, x(0) - x(X_TERRENO[com_nomes]), 10)
        return Geometria([], [], terreno, y, [], None, x, com_nomes)

    formas = _formas(instancias, tipos)
    # como no corte esquemático do TQS (pedido do Eng. Rodrigo, 26/11/2026 22h35, com o corte do TQS ao lado): cada
    # nível é uma linha, de baixo para cima a fundação, o térreo e os demais; o nome de cada planta fica logo ACIMA da
    # linha dela, e a faixa entre dois níveis é desenhada com a laje do de cima. A faixa entre a fundação e o térreo é
    # a base mais larga; nada fica abaixo da linha da fundação além das sapatas, blocos e estacas. Sem pavimento
    # Fundação, uma base de 1 m fica abaixo do mais baixo (no lugar da fundação).
    cotas = [i.cota for i in instancias]
    topo = cotas[-1]
    fundacao_sintetica = formas[0] != "fundacao"
    if fundacao_sintetica:
        baixo, c_base = cotas[0] - ALTURA_FUNDACAO_PADRAO, cotas[0]
    else:
        baixo, c_base = cotas[0], (cotas[1] if len(cotas) > 1 else cotas[0] + ALTURA_FUNDACAO_PADRAO)
    # a base tem altura mínima para o nome caber; acima dela, a escala é a mesma para todos os andares
    disponivel = max(fundo_px - topo_px, BASE_MINIMA + 1.0)   # área mínima: nunca escala negativa
    escala_y = min(disponivel / max(max(topo, c_base) - baixo, 1e-9), escala_x_max * 100)   # px por metro
    base_px = max((c_base - baixo) * escala_y, BASE_MINIMA)
    if base_px > (c_base - baixo) * escala_y and topo > c_base:
        escala_y = min(escala_y, (disponivel - base_px) / (topo - c_base))
    if base_minima_m > c_base - baixo and topo > c_base:
        # a base com a altura de `base_minima_m` dos andares de cima (o corte da folha, como o do TQS)
        escala_y = min(escala_y, disponivel / (topo - c_base + base_minima_m))
        base_px = max(base_px, base_minima_m * escala_y)
    escala_x = escala_y / 100                       # sem distorção: 100 cm de desenho = 1 m
    # centrado na sobra: na horizontal, a largura toda; na vertical, o corte com a faixa da fundação
    x0 = MARGEM + ((largura - 2 * MARGEM) - (x_max - x_min) * escala_x) / 2
    usado = base_px + max(topo - c_base, 0.0) * escala_y
    deslocamento = max(disponivel - usado, 0.0) / 2
    fundo_px -= deslocamento
    y_fundo = fundo_px + faixa_fundacao

    def x_lin(u: float) -> float:
        return x0 + (comprimir_x(u, fator) - x_min) * escala_x

    def x(u: float) -> float:
        # fora do prédio (nomes, terreno, níveis) o desenho se afasta `E` para caber o avanço da base
        return x_lin(u - E if u < B_ESQ else u + E if u > B_DIR else u)

    def y(cota: float) -> float:
        if cota >= c_base:
            return fundo_px - base_px - (cota - c_base) * escala_y
        return fundo_px - base_px * (cota - baixo) / max(c_base - baixo, 1e-9)

    laje_px = ALTURA_LAJE * escala_y
    siglas = siglas_das_ocorrencias([tipos.get(i.pavimento_id, "Tipo") for i in instancias])
    # o pavimento em edição: hachurada a faixa do pé-direito dele (abaixo da laje dele); a fundação, a faixa de cima
    destaques = {k for k, i in enumerate(instancias) if i.pavimento_id == pavimento_em_edicao}
    faixas_destacadas = {k - 1 if k > 0 else k for k in destaques}
    andares: list[Andar] = []
    vistos: set[str] = set()
    n = len(instancias)
    for k, inst in enumerate(instancias):
        planta = "" if inst.pavimento_id in vistos else nomes.get(inst.pavimento_id, inst.nome)
        if nome_automatico(nomes.get(inst.pavimento_id, "")) and tipos.get(inst.pavimento_id) in ("Tipo", "Outro"):
            inst = dataclasses.replace(inst, nome=f"Pavimento {k}")   # nome segue o número do andar (09/11/2026)
        vistos.add(inst.pavimento_id)
        pe = 0.0 if k == 0 and not fundacao_sintetica else inst.pe_direito
        if k + 1 < n:                                # faixa acima do nível, com a laje do de cima
            de_cima = tipos.get(instancias[k + 1].pavimento_id, "Tipo")
            # a faixa é do pavimento de cima (o pé-direito dele, 26/11/2026 22h46): reduzida ao vão central na
            # cobertura, no barrilete, na casa de máquinas, no reservatório e no ático; nos outros, a largura do tipo
            # (27/11/2026 00h47: térreo, subsolos e sobressolo sem o avanço de antes)
            if formas[k] == "fundacao":
                forma = "fundacao"
            elif de_cima in TIPOS_REDUZIDOS_CORTE or de_cima == "Cobertura":
                forma = "reduzido"
            else:
                forma = "normal"
            y_piso, y_teto = y(inst.cota), y(cotas[k + 1])
        else:                                        # o mais alto: só a linha do nível, com o nome acima
            forma = "cobertura"
            y_piso = y_teto = y(inst.cota)
        alt_px = y_piso - y_teto
        largura_de = forma if forma != "cobertura" else (andares[-1].forma if andares else "normal")
        esq, dir_ = LIMITES[largura_de]           # o nível mais alto com a largura da faixa de baixo
        xe, xd = x(esq), x(dir_)
        if forma == "fundacao" and E:
            xe, xd = x_lin(esq - E), x_lin(dir_ + E)
        contorno = QRectF(xe, y_teto, xd - xe, alt_px)
        # 08/12/2026 21h43 (Eng. Rodrigo): no corte da folha a laje do térreo, sobre a faixa da fundação, com a mesma
        # espessura das lajes dos outros pavimentos
        espessura = ((min(max(laje_px, 1.5), alt_px * 0.3) if forma != "fundacao" or como_entrega else alt_px * 0.4)
                     if alt_px > 0 else 0.0)
        laje = QRectF(contorno.left(), y_teto, contorno.width(), espessura) if alt_px > 0 else None
        colunas = COLUNAS.get(forma, ())
        if forma == "fundacao" and E:
            colunas = (B_ESQ - E, *colunas, B_DIR + E - PILAR)
        pilares = tuple(QRectF(x_lin(c), y_teto + espessura, x_lin(c + PILAR) - x_lin(c), alt_px - espessura)
                        for c in colunas) if alt_px > 0 else ()
        andares.append(Andar(inst.nome, k, inst.pavimento_id, inst.cota, pe, contorno,
                             k in faixas_destacadas, forma, laje, pilares, planta, siglas[k]))

    # base mais larga: a faixa entre a fundação e o de cima ou, sem fundação, uma base de 1 m sob o mais baixo
    b_esq, b_dir = x_lin(B_ESQ - E), x_lin(B_DIR + E)
    base = QRectF(b_esq, y(c_base), b_dir - b_esq, y(baixo) - y(c_base))
    # terreno à esquerda, no nível do térreo; sem térreo, no nível do subsolo mais alto ou no topo da base. Pedido de
    # 21/11/2026: o subsolo fica abaixo do terreno, então a hachura de solo desce ao lado dos subsolos até a base
    terreos = [a for a in andares if tipos.get(a.pavimento_id) == "Térreo"]
    subsolos = [a for a in andares if tipos.get(a.pavimento_id) == "Subsolo"]
    if terreos:
        y_terreno = y(terreos[0].cota)
    elif subsolos:
        y_terreno = subsolos[-1].retangulo.top()      # o nível de cima do subsolo mais alto (a laje sobre ele)
    else:
        y_terreno = base.top()
    x_terreno = x(X_TERRENO[com_nomes])
    faixa = max(min(0.8 * escala_y, 24.0), 6.0)
    x_face = b_esq                                                 # encostado na face dos subsolos e da base
    terreno = QRectF(x_terreno, y_terreno, x_face - x_terreno, max(faixa, base.top() - y_terreno))
    niveis = [Nivel(y(c), c) for c in cotas]
    # o solo vai até o fundo da faixa da fundação; as peças ficam acima dele, envolvidas pelo solo (27/11/2026 00h19)
    folga_solo = max(min(0.25 * (y_fundo - base.bottom()), 0.8 * escala_y), 3.0)
    # uma peça sob cada pilar da base, inclusive os das pontas (27/11/2026 00h25 e 00h44)
    colunas_base = COLUNAS["fundacao"] if not E else (B_ESQ - E, *COLUNAS["fundacao"], B_DIR + E - PILAR)
    eixos = tuple(c + PILAR / 2 for c in colunas_base)
    pecas = _fundacao(edificio.fundacao, x_lin, escala_x, base.bottom(), y_fundo - folga_solo, eixos,
                      altura_sapata=SAPATA_FOLHA_ALTURA_M * escala_y if como_entrega else 0.0)
    # solo contornando a parte enterrada: à esquerda (a faixa de sempre), por baixo da base e das peças e à direita,
    # com a mesma largura da esquerda sem passar da linha de cotas (pedido de 27/11/2026 00h19)
    x_face_dir = b_dir
    x_solo_dir = min(x_face_dir + (x_face - x_terreno), x(X_COTA - 150))   # livre do pé-direito cotado
    y_solo = max(y_fundo, base.bottom() + faixa)
    if como_entrega:
        y_solo = max(y_solo, base.bottom() + PROFUNDIDADE_SOLO_FOLHA_M * escala_y)
    solo = (QPointF(x_terreno, y_terreno), QPointF(x_face, y_terreno), QPointF(x_face, base.bottom()),
            QPointF(x_face_dir, base.bottom()), QPointF(x_face_dir, y_terreno),
            QPointF(x_solo_dir, y_terreno), QPointF(x_solo_dir, y_solo), QPointF(x_terreno, y_solo))
    return Geometria(andares, pecas, terreno, y_terreno, niveis, base, x, com_nomes, escala_y, solo,
                     (x_face_dir, x_solo_dir), nomes_no_andar, como_entrega)


def _fundacao(tipo: str, x, escala_x: float, y_base: float, y_fundo: float,
              eixos: tuple[float, ...] = PILARES_DA_FUNDACAO, altura_sapata: float = 0.0) -> list[PecaFundacao]:
    """Sob a base: bloco com duas estacas ou sapata em cada pilar, ou o radier contínuo; "Não definido"
    não desenha nada (pedido de 09/11/2026). Esquema, sem dimensão real; a forma em elevação lembra a peça (27/11/2026
    00h20): sapata com rodapé reto e faces inclinadas até o colarinho do pilar; bloco retangular com as estacas de
    largura própria descendo dele."""
    folga = max(y_fundo - y_base, 6.0)
    if tipo == "Radier":                  # laje contínua sob toda a base
        return [PecaFundacao("radier", QRectF(x(B_ESQ), y_base, x(B_DIR) - x(B_ESQ), max(folga * 0.35, 4.0)))]
    if tipo not in ("Sapatas", "Blocos sobre estacas"):
        return []
    pecas = []
    # meia largura das peças: sem encostar na vizinha (pilares das faces dos subsolos a 225 do seguinte)
    for k, eixo in enumerate(eixos):
        cx = x(eixo)
        vizinhos = [abs(eixo - eixos[j]) for j in (k - 1, k + 1) if 0 <= j < len(eixos)]
        passo = min(vizinhos, default=900.0)
        # peça centrada no pilar, também nas pontas (27/11/2026 00h47)
        meia_u = min(160.0 if tipo == "Sapatas" else 110.0, 0.45 * passo)
        esq, dir_ = x(eixo - meia_u), x(eixo + meia_u)
        if tipo == "Sapatas" and altura_sapata > 0:
            # corte da folha: trapézio na proporção de uma sapata real (largura, altura e rodapé em metros)
            meia = SAPATA_FOLHA_LARGURA_M * 50.0 * escala_x            # 1 m = 100 cm de desenho
            colar = (PILAR / 2 + 5) * escala_x
            rodape = SAPATA_FOLHA_RODAPE_M / SAPATA_FOLHA_ALTURA_M * altura_sapata
            fundo = y_base + altura_sapata
            contorno = (QPointF(cx - colar, y_base), QPointF(cx + colar, y_base), QPointF(cx + meia, fundo - rodape),
                        QPointF(cx + meia, fundo), QPointF(cx - meia, fundo), QPointF(cx - meia, fundo - rodape))
            pecas.append(PecaFundacao("sapata", QRectF(cx - meia, y_base, 2 * meia, altura_sapata), contorno))
        elif tipo == "Sapatas":           # sapata: rodapé reto e faces inclinadas até o colarinho (5 cm além do pilar)
            colar = (PILAR / 2 + 5) * escala_x
            c_esq, c_dir = cx - colar, cx + colar
            altura = max(folga * 0.6, 5.0)
            rodape = altura * 0.35
            fundo = y_base + altura
            contorno = (QPointF(c_esq, y_base), QPointF(c_dir, y_base), QPointF(dir_, fundo - rodape),
                        QPointF(dir_, fundo), QPointF(esq, fundo), QPointF(esq, fundo - rodape))
            pecas.append(PecaFundacao("sapata", QRectF(esq, y_base, dir_ - esq, altura), contorno))
        else:                             # bloco sobre duas estacas
            bloco = QRectF(esq, y_base, dir_ - esq, max(folga * 0.25, 3.0))
            pecas.append(PecaFundacao("bloco", bloco))
            raio = max(20 * escala_x, 1.0)       # estaca de 40 cm de diâmetro
            meio, meia = bloco.center().x(), bloco.width() / 2
            for dx in (-0.55 * meia, 0.55 * meia):
                pecas.append(PecaFundacao("estaca", QRectF(meio + dx - raio, bloco.bottom(), 2 * raio,
                                                           max(y_fundo - bloco.bottom(), 1.0))))
    return pecas


class CorteEsquematico(QWidget):
    def __init__(self, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("corteEsquematico")
        self.setMinimumSize(200, 220)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.edificio: Edificio | None = None
        self.pavimento_em_edicao: str | None = None
        # zoom e enquadrar (pedido de 26/11/2026 22h49, para edifícios com muitos pavimentos): roda do mouse aproxima
        # no ponto do cursor; o botão do meio (ou o esquerdo, onde o clique não escolhe nada) arrasta; duplo clique do
        # meio ou o botão «Enquadrar» volta ao desenho inteiro
        self.zoom, self.deslocamento = 1.0, QPointF(0.0, 0.0)
        self._arrasto: QPointF | None = None
        self.arrastar_com_esquerdo = True
        self.coluna_nomes = True          # EMP.3 (13/12/2026): a janela do empuxo tira a coluna com o nome das plantas
        self.botao_enquadrar = QToolButton(self)
        self.botao_enquadrar.setObjectName("enquadrarCorte")
        self.botao_enquadrar.setText("Enquadrar")
        self.botao_enquadrar.setToolTip("Mostra o corte inteiro (duplo clique com o botão do meio)")
        self.botao_enquadrar.clicked.connect(self.enquadrar)
        # 22h49: exportar o corte em DXF
        self.botao_dxf = QToolButton(self)
        self.botao_dxf.setObjectName("exportarCorteDxf")
        self.botao_dxf.setText("Exportar DXF…")
        self.botao_dxf.clicked.connect(self.pedir_exportar_dxf)
        caixa = QVBoxLayout(self)
        caixa.setContentsMargins(4, 4, 4, 4)
        # IU.6 (28/11/2026): os botões ficam no rodapé; em cima ficavam por cima do título «CORTE ESQUEMÁTICO»
        rodape = QHBoxLayout()
        rodape.addStretch(1)
        rodape.addWidget(self.botao_enquadrar)
        rodape.addWidget(self.botao_dxf)
        caixa.addStretch(1)
        caixa.addLayout(rodape)

    # --- zoom e enquadrar ------------------------------------------------------------------------------------------
    def transformacao(self) -> QTransform:
        return QTransform(self.zoom, 0, 0, self.zoom, self.deslocamento.x(), self.deslocamento.y())

    def no_desenho(self, ponto: QPointF) -> QPointF:
        """Ponto da tela nas coordenadas do desenho sem zoom."""
        return QPointF((ponto.x() - self.deslocamento.x()) / self.zoom, (ponto.y() - self.deslocamento.y()) / self.zoom)

    def enquadrar(self) -> None:
        self.zoom, self.deslocamento = 1.0, QPointF(0.0, 0.0)
        self.update()

    def aproximar(self, fator: float, centro: QPointF) -> None:
        novo = min(max(self.zoom * fator, 1.0), 40.0)
        q = self.no_desenho(centro)
        self.zoom = novo
        self.deslocamento = QPointF(centro.x() - novo * q.x(), centro.y() - novo * q.y())
        if novo == 1.0:
            self.deslocamento = QPointF(0.0, 0.0)
        self.update()

    def wheelEvent(self, evento) -> None:  # noqa: N802
        passos = evento.angleDelta().y() / 120.0
        if passos:
            self.aproximar(1.2 ** passos, evento.position())
        evento.accept()

    def mousePressEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.MouseButton.MiddleButton or (
                self.arrastar_com_esquerdo and evento.button() == Qt.MouseButton.LeftButton):
            self._arrasto = evento.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        evento.accept()

    def mouseMoveEvent(self, evento) -> None:  # noqa: N802
        if self._arrasto is not None and self.zoom > 1.0:
            d = evento.position() - self._arrasto
            self._arrasto = evento.position()
            self.deslocamento += d
            self.update()
        evento.accept()

    def mouseReleaseEvent(self, evento) -> None:  # noqa: N802
        if self._arrasto is not None:
            self._arrasto = None
            self.unsetCursor()
        evento.accept()

    def mouseDoubleClickEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.MouseButton.MiddleButton:
            self.enquadrar()
        evento.accept()

    # --- DXF -------------------------------------------------------------------------------------------------------
    def pedir_exportar_dxf(self) -> None:
        if self.edificio is None:
            return
        caminho, _ = QFileDialog.getSaveFileName(self, "Exportar corte esquemático",
                                                 f"Corte esquemático - {self.edificio.nome}.dxf", "DXF (*.dxf)")
        if caminho:
            exportar_dxf(self.edificio, caminho, self.font())

    def mostrar(self, edificio: Edificio, pavimento_em_edicao: str | None) -> None:
        self.edificio, self.pavimento_em_edicao = edificio, pavimento_em_edicao
        self.update()

    def geometria(self) -> Geometria | None:
        if self.edificio is None:
            return None
        return geometria(self.edificio, self.width(), self.height(), self.pavimento_em_edicao,
                         coluna_nomes=self.coluna_nomes)

    def paintEvent(self, _evento) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_vista))
        p.setTransform(self.transformacao())
        desenhar(p, self.geometria(), self.font(), self.width())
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


def fonte_do_desenho(fonte_base: QFont, escala_y: float, altura: float | None = None) -> QFont:
    """Fonte com a altura das maiúsculas de `altura` metros do desenho (ALTURA_TEXTO sem ela; `escala_y` px por
    metro)."""
    altura = ALTURA_TEXTO if altura is None else altura
    fonte = QFont(fonte_base)
    fonte.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    maiusculas = QFontMetricsF(fonte).capHeight()
    if escala_y > 0 and maiusculas > 0:
        fonte.setPointSizeF(max(fonte.pointSizeF() * altura * escala_y / maiusculas, 0.05))
    return fonte


class _MedidasRomans:
    """Largura e corte de texto na fonte Romans (traço único de `estructo.desenho.fonte_romans`) com maiúsculas `cap`."""

    def __init__(self, cap: float) -> None:
        self.cap = cap

    def horizontalAdvance(self, texto: str) -> float:  # noqa: N802
        return largura_do_texto(texto, self.cap)

    def elidedText(self, texto: str, _modo, largura: float) -> str:  # noqa: N802
        if self.horizontalAdvance(texto) <= largura:
            return texto
        while texto and self.horizontalAdvance(texto + "..") > largura:
            texto = texto[:-1]
        return texto + ".." if texto else ""


def _texto(p, cap: float, caixa: QRectF, alinhamento, texto: str) -> None:
    """Texto em Romans na caixa, como `drawText`. Na tela, com os traços da fonte e a caneta atual; no DXF, uma
    entidade TEXT no estilo Romans (`_PintorDxf.drawText`)."""
    if isinstance(p, _PintorDxf):
        p.drawText(caixa, alinhamento, texto)
        return
    if not texto:
        return
    al = Qt.AlignmentFlag(alinhamento)
    polis, larg = tracos_do_texto(texto, cap)
    if al & Qt.AlignmentFlag.AlignRight:
        x0 = caixa.right() - larg
    elif al & Qt.AlignmentFlag.AlignHCenter:
        x0 = caixa.center().x() - larg / 2
    else:
        x0 = caixa.left()
    if al & Qt.AlignmentFlag.AlignBottom:
        base = caixa.bottom() - cap * 0.25
    elif al & Qt.AlignmentFlag.AlignTop:
        base = caixa.top() + cap * 1.25
    else:
        base = caixa.center().y() + cap / 2
    caneta = QPen(p.pen())
    caneta.setCapStyle(Qt.PenCapStyle.RoundCap)
    caneta.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.save()
    p.setPen(caneta)
    p.setBrush(Qt.BrushStyle.NoBrush)
    for pl in polis:
        if len(pl) > 1:
            p.drawPolyline([QPointF(x0 + x, base - y) for x, y in pl])
    p.restore()


ESCALA_SOLO = 100.0          # o padrão «Solo» (EARTH a 45°) desenhado como numa vista 1:100


def _solo(p, contorno, escala_y: float, caneta: QPen, buracos=()) -> None:
    """Hachura de solo no polígono (QRectF ou lista de QPointF): o padrão «Solo» do CAD (EARTH a 45°,
    `estructo.desenho.padroes_hachura`), com o tamanho em metros de uma vista 1:100 (cresce com o desenho). No DXF, o
    HATCH EARTH com a mesma escala, com as peças da fundação (`buracos`) fora dele."""
    if isinstance(contorno, QRectF):
        contorno = [contorno.topLeft(), contorno.topRight(), contorno.bottomRight(), contorno.bottomLeft()]
    if len(contorno) < 3 or escala_y <= 0:
        return
    if isinstance(p, _PintorDxf):
        p.hachura_solo(list(contorno), [list(b) for b in buracos], ESCALA_SOLO)
        return
    from estructo.desenho import padroes_hachura as ph
    k = escala_y
    poligono = [(q.x() / k, -q.y() / k) for q in contorno]
    p.save()
    p.setPen(caneta)
    for (x0, y0), (x1, y1) in ph.segmentos(poligono, "Solo", ESCALA_SOLO):
        p.drawLine(QPointF(x0 * k, -y0 * k), QPointF(x1 * k, -y1 * k))
    p.restore()


def texto_do_nivel(cota: float) -> str:
    """«+3,00 m», «0,00 m», «−3,00 m»: a positiva com o sinal e todas com a unidade (26/11/2026 23h19)."""
    texto = formatar_numero(cota, 2)
    return ("+" if round(cota, 2) > 0 else "") + texto + " m"


def desenhar(p, g: Geometria | None, fonte_base: QFont, largura: float, altura_texto: float | None = None) -> None:
    """O corte inteiro com o pintor `p` (a tela ou o `_PintorDxf`). O texto é do desenho, como no CAD e no corte do
    TQS (26/11/2026 23h05): a altura das letras é ALTURA_TEXTO metros, cerca de 1/7 do pé-direito do tipo, e cresce
    com o zoom junto com o corte. Com `altura_texto` (m, o corte da folha numa escala escolhida, pedido de 04/12/2026
    18h56 Cuiabá), as letras têm essa altura e o título, o dobro."""
    if True:
        tamanho = max(fonte_base.pointSizeF() - 1.5, 6.5)
        titulo = QFont(fonte_base)
        titulo.setPointSizeF(tamanho + 3)
        titulo_fixo = altura_texto is not None and g is not None and bool(g.niveis)
        linha = QPen(QColor(CORES.texto), 1.0)
        linha.setCosmetic(True)               # o traço não engrossa com o zoom
        fina = QPen(QColor(CORES.texto_secundario), 0.8)
        fina.setCosmetic(True)
        tracejada = QPen(fina)               # pontilhada, como a linha de estilo «ponto» do TQS (26/11/2026 23h18)
        tracejada.setDashPattern([1.0, 3.0])
        p.setFont(titulo)
        p.setPen(linha)
        if not titulo_fixo:
            p.drawText(QRectF(0, MARGEM - 2, largura, ALTURA_TITULO), Qt.AlignmentFlag.AlignHCenter,
                       "CORTE ESQUEMÁTICO")
        if g is None:
            return
        x = g.x
        u = 1.0                              # 1 px do desenho sem zoom
        fonte = fonte_do_desenho(fonte_base, g.escala_y, altura_texto)
        p.setFont(fonte)
        metricas = QFontMetricsF(fonte)      # em fração de px: fonte pequena num prédio alto
        alt_txt = metricas.height()
        cap = metricas.capHeight()
        romans = _MedidasRomans(cap)         # textos em Romans, como nos desenhos (26/11/2026 23h14)
        if titulo_fixo:
            # texto fixo na folha (04/12/2026): o título com o dobro da altura, logo acima do nome do nível mais alto
            # (a faixa fixa do alto da tela não acompanha letras maiores que o desenho)
            titulo = fonte_do_desenho(fonte_base, g.escala_y, 2 * altura_texto)
            p.setFont(titulo)
            alto = QFontMetricsF(titulo).height()
            topo = min(nv.y for nv in g.niveis) - 1.6 * alt_txt - 0.4 * alto
            p.drawText(QRectF(0, topo - alto, largura, alto),
                       Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom, "CORTE ESQUEMÁTICO")
            p.setFont(fonte)
        # terreno: linha no nível do térreo e hachura de solo (EARTH a 45°, 26/11/2026 23h18) contornando a parte
        # enterrada dos dois lados e por baixo da fundação (27/11/2026 00h19)
        _solo(p, g.solo or g.terreno, g.escala_y, fina, [peca.poligono() for peca in g.pecas])
        p.drawLine(QPointF(g.terreno.left(), g.y_terreno), QPointF(g.terreno.right(), g.y_terreno))
        if g.solo:
            p.drawLine(QPointF(g.x_solo_direita[0], g.y_terreno), QPointF(g.x_solo_direita[1], g.y_terreno))
        # fundação sob a base: peças de concreto (cinza da estrutura) com contorno, sobre o solo
        for peca in g.pecas:
            caminho = QPainterPath()
            caminho.addPolygon(QPolygonF(peca.poligono()))
            caminho.closeSubpath()
            p.fillPath(caminho, QColor(CORES.no_corte))
            p.setPen(linha)
            p.drawPath(caminho)
        p.setPen(linha)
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
        CorteEsquematico._estrutura(p, faixas, linha)
        # textos: o pavimento em edição primeiro, sem sobrepor
        ocupados: list[float] = []
        esq_txt, dir_txt = x(VAO_CENTRAL[0]) + 3 * u, x(VAO_CENTRAL[1]) - 3 * u
        for a in sorted(g.andares, key=lambda a: (not a.destacado, a.numero)):
            # logo acima da linha do nível, como no corte do TQS (26/11/2026 22h35)
            y = a.retangulo.bottom() - u
            if any(abs(y - o) < alt_txt - u for o in ocupados):
                continue
            ocupados.append(y)
            caixa = QRectF(esq_txt, y - alt_txt, dir_txt - esq_txt, alt_txt)
            p.setPen(linha)
            numero = str(a.numero)
            livre = caixa.width() - romans.horizontalAdvance(numero) - 4 * u
            _texto(p, cap, caixa, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                       romans.elidedText(a.nome.upper() if g.nomes_no_andar else (a.sigla or a.nome.upper()),
                                         Qt.TextElideMode.ElideRight, max(livre, 0.0)))
            _texto(p, cap, caixa, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, numero)
            if g.com_nomes and a.planta:
                coluna = QRectF(MARGEM, y - alt_txt, x(X_NOMES) - MARGEM, alt_txt)
                _texto(p, cap, coluna, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                           romans.elidedText(a.planta.upper(), Qt.TextElideMode.ElideRight, coluna.width()))
        # linha de cotas: níveis à direita e pé-direito de cada andar
        p.setPen(fina)
        if g.niveis:
            p.drawLine(QPointF(x(X_COTA), g.niveis[0].y), QPointF(x(X_COTA), g.niveis[-1].y))
        livres: list[float] = []
        # 26/11/2026 23h19: o símbolo logo depois do valor mais largo, todos alinhados, perto da linha de cotas
        t = alt_txt * 0.6
        textos_niveis = {id(nv): texto_do_nivel(nv.cota) for nv in g.niveis}
        mais_largo = max((romans.horizontalAdvance(tx) for tx in textos_niveis.values()), default=0.0)
        cx = x(X_COTA) + 6 * u + mais_largo + t * 0.6
        fim_linha = max(x(X_NIVEIS[1]), cx + t * 0.6 + 4 * u)
        for nv in sorted(g.niveis, key=lambda n: n.y):
            # linha de referência do nível pontilhada, como no corte do TQS (26/11/2026 23h14 e 23h18)
            p.setPen(tracejada)
            p.drawLine(QPointF(x(X_NIVEIS[0]), nv.y), QPointF(fim_linha, nv.y))
            p.setPen(fina)
            p.drawLine(QPointF(x(X_COTA) - 3 * u, nv.y + 3 * u), QPointF(x(X_COTA) + 3 * u, nv.y - 3 * u))   # tique
            if any(abs(nv.y - o) < alt_txt - u for o in livres):
                continue
            # o valor fica em cima do símbolo; sem lugar (o nível de cima perto), ao lado dele, na altura da linha
            ao_lado = any(abs(nv.y - o) < alt_txt + t for o in livres)
            livres.append(nv.y)
            # símbolo de nível em elevação (26/11/2026 22h48, como no corte do TQS): triângulo com o vértice na linha
            # do nível, metade cheia, e o valor em cima dele
            tri = QPainterPath(QPointF(cx, nv.y))
            tri.lineTo(QPointF(cx - t * 0.6, nv.y - t))
            tri.lineTo(QPointF(cx + t * 0.6, nv.y - t))
            tri.closeSubpath()
            metade = QPainterPath(QPointF(cx, nv.y))
            metade.lineTo(QPointF(cx, nv.y - t))
            metade.lineTo(QPointF(cx + t * 0.6, nv.y - t))
            metade.closeSubpath()
            p.fillPath(metade, QColor(CORES.texto_secundario))
            p.drawPath(tri)
            texto_nivel = textos_niveis[id(nv)]
            # a caixa termina no símbolo e tem pelo menos a largura do valor (num corte estreito ele não se corta)
            direita = cx - t * 0.6 - 3 * u if ao_lado else cx + t * 0.6
            largura_caixa = max(direita - x(X_COTA) - 2 * u, romans.horizontalAdvance(texto_nivel) + 2 * u)
            caixa = QRectF(direita - largura_caixa, nv.y - alt_txt if ao_lado else nv.y - t - alt_txt, largura_caixa,
                           alt_txt)
            _texto(p, cap, caixa, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom, texto_nivel)
            if not ao_lado:          # 22h50: o valor sobre uma linha horizontal, no topo do triângulo (como no TQS)
                largura_txt = romans.horizontalAdvance(texto_nivel)
                p.drawLine(QPointF(caixa.right() - largura_txt - 2 * u, nv.y - t), QPointF(cx + t * 0.6, nv.y - t))
        for a, de_cima in zip(g.andares, g.andares[1:]):     # a faixa entre dois níveis: o pé-direito do de cima
            if de_cima.cota - a.cota <= 0:
                continue
            texto = formatar_numero(de_cima.cota - a.cota, 2)
            recuo = 0.0
            if romans.horizontalAdvance(texto) + 2 * u > a.retangulo.height():
                if not g.como_entrega:
                    continue
                recuo = alt_txt + u        # pé-direito curto (hall): cotado ao lado, como na entrega
            p.save()
            p.translate(x(X_COTA) - 2 * u - recuo, a.retangulo.center().y())
            p.rotate(-90)
            _texto(p, cap, QRectF(-a.retangulo.height() / 2, -alt_txt, a.retangulo.height(), alt_txt),
                       Qt.AlignmentFlag.AlignCenter, texto)
            p.restore()




# --- exportação em DXF (pedido do Eng. Rodrigo, 26/11/2026 22h49) ----------------------------------------------------
# O corte é desenhado pela mesma função `desenhar` da tela, com um pintor que grava as entidades no DXF em vez de pintar:
# o arquivo sai igual à tela. Unidades do DXF: metros, com o y de cada linha de nível na cota dele.
TIPO_LINHA_NIVEL = "NIVEL"          # traço 0,8 e vão 0,8 da altura do texto (ltscale = altura do texto)
LARGURA_DXF = 1000.0               # px da tela virtual usada no DXF (o x e o y em metros saem da cota dos níveis)
CAMADAS_DXF = {"CORTE-ESTRUTURA": 7, "CORTE-COTAS": 8, "CORTE-TEXTOS": 2, "CORTE-HACHURA": 8, "CORTE-TERRENO": 8}


class _PintorDxf:
    """Imita as chamadas de QPainter que `desenhar` faz e grava linhas, polilinhas, textos (Romans) e hachuras."""

    def __init__(self, msp, para_metros, k: float) -> None:
        self.msp, self.para_metros, self.k = msp, para_metros, k
        self.transformacao = QTransform()
        self.pilha: list[QTransform] = []
        self.fonte = QFont()
        self.camada = "CORTE-ESTRUTURA"
        self.alturas_nominais: tuple[float, ...] = ()   # m: com escala, a altura exata das letras e do título

    # estado
    def setFont(self, fonte) -> None:  # noqa: N802
        self.fonte = QFont(fonte)

    def fontMetrics(self) -> QFontMetricsF:  # noqa: N802
        return QFontMetricsF(self.fonte)

    def setPen(self, caneta) -> None:  # noqa: N802
        self.camada = "CORTE-COTAS" if isinstance(caneta, QPen) and caneta.widthF() < 1.0 else "CORTE-ESTRUTURA"
        self.tracejada = isinstance(caneta, QPen) and caneta.style() == Qt.PenStyle.CustomDashLine

    def setBrush(self, _pincel) -> None:  # noqa: N802
        pass

    def save(self) -> None:
        self.pilha.append(QTransform(self.transformacao))

    def restore(self) -> None:
        self.transformacao = self.pilha.pop()

    def translate(self, dx: float, dy: float) -> None:
        self.transformacao = QTransform().translate(dx, dy) * self.transformacao

    def rotate(self, graus: float) -> None:
        self.transformacao = QTransform().rotate(graus) * self.transformacao

    # geometria
    def _m(self, ponto: QPointF) -> tuple[float, float]:
        return self.para_metros(self.transformacao.map(ponto))

    def drawLine(self, a: QPointF, b: QPointF) -> None:  # noqa: N802
        atributos = {"layer": self.camada}
        if getattr(self, "tracejada", False):
            # 04/12/2026 (Eng. Rodrigo: «deixe as linhas tracejadas, como na referência»): linha de nível tracejada,
            # traço e vão proporcionais à altura dos textos do corte (o desenho todo vai à folha na mesma escala:
            # com o texto de 2 mm impressos, traço e vão de 1,6 mm). Antes: DOT a 0,02, quase cheio no papel
            atributos.update(linetype=TIPO_LINHA_NIVEL, ltscale=self.fontMetrics().capHeight() / self.k)
        self.msp.add_line(self._m(a), self._m(b), dxfattribs=atributos)

    def drawRect(self, r: QRectF) -> None:  # noqa: N802
        pts = [self._m(q) for q in (r.topLeft(), r.topRight(), r.bottomRight(), r.bottomLeft())]
        self.msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": self.camada})

    def drawPath(self, caminho: QPainterPath) -> None:  # noqa: N802
        for poligono in caminho.toSubpathPolygons():
            pts = [self._m(q) for q in poligono]
            fechado = len(pts) > 2 and math.dist(pts[0], pts[-1]) < 1e-9
            self.msp.add_lwpolyline(pts[:-1] if fechado else pts, close=fechado, dxfattribs={"layer": self.camada})

    def _hachura(self, poligonos, pincel) -> None:
        estilo = pincel.style() if isinstance(pincel, QBrush) else Qt.BrushStyle.SolidPattern
        cor = pincel.color() if isinstance(pincel, QBrush) else QColor(pincel)
        if estilo == Qt.BrushStyle.SolidPattern:
            # os fundos (vista, cinza da estrutura, cinza do pavimento em edição) não vão para o DXF: só o cheio do
            # símbolo de nível
            if cor.name() != QColor(CORES.texto_secundario).name():
                return
            h = self.msp.add_hatch(color=7, dxfattribs={"layer": "CORTE-COTAS"})
        else:                                    # hachura diagonal: ANSI31
            camada = "CORTE-TERRENO" if cor.name() == QColor(CORES.borda_forte).name() else "CORTE-HACHURA"
            h = self.msp.add_hatch(color=256, dxfattribs={"layer": camada})
            h.set_pattern_fill("ANSI31", scale=0.08)
        for poligono in poligonos:
            h.paths.add_polyline_path(poligono, is_closed=True)

    def hachura_solo(self, contorno: list[QPointF], buracos: list[list[QPointF]], escala_vista: float) -> None:
        from estructo.desenho import padroes_hachura as ph
        padrao, angulo, _f = ph.PADROES_CAD["Solo"]
        h = self.msp.add_hatch(color=256, dxfattribs={"layer": "CORTE-TERRENO"})
        h.set_pattern_fill(padrao, scale=ph.escala_dxf("Solo", escala_vista, 1.0), angle=angulo)
        h.paths.add_polyline_path([self._m(q) for q in contorno], is_closed=True)
        for b in buracos:                          # as peças da fundação ficam fora da hachura (ilhas)
            h.paths.add_polyline_path([self._m(q) for q in b], is_closed=True)

    def fillRect(self, r: QRectF, pincel) -> None:  # noqa: N802
        p = QPainterPath()
        p.addRect(r)
        self.fillPath(p, pincel)

    def fillPath(self, caminho: QPainterPath, pincel) -> None:  # noqa: N802
        self._hachura([[self._m(q) for q in pol] for pol in caminho.toSubpathPolygons()], pincel)

    def drawText(self, r: QRectF, alinhamento, texto: str) -> None:  # noqa: N802
        if not texto:
            return
        al = Qt.AlignmentFlag(alinhamento) if not isinstance(alinhamento, Qt.AlignmentFlag) else alinhamento
        if al & Qt.AlignmentFlag.AlignLeft:
            hx, px = "LEFT", r.left()
        elif al & Qt.AlignmentFlag.AlignRight:
            hx, px = "RIGHT", r.right()
        else:
            hx, px = "CENTER", r.center().x()
        if al & Qt.AlignmentFlag.AlignBottom:
            vy, py = "BOTTOM", r.bottom() - 1
        elif al & Qt.AlignmentFlag.AlignTop:
            vy, py = "TOP", r.top() + 1
        else:
            vy, py = "MIDDLE", r.center().y()
        import ezdxf
        alt = self.fontMetrics().capHeight() / self.k
        # a fonte do Qt anda em passos de tamanho: com escala, a altura exata pedida (texto_mm impressos)
        alt = next((h for h in self.alturas_nominais if abs(alt / h - 1.0) < 0.15), alt)
        giro = -math.degrees(math.atan2(self.transformacao.m12(), self.transformacao.m11()))
        e = self.msp.add_text(texto, dxfattribs={"layer": "CORTE-TEXTOS", "height": alt, "style": "Romans",
                                                 "rotation": giro})
        e.set_placement(self._m(QPointF(px, py)), align=getattr(ezdxf.enums.TextEntityAlignment, f"{vy}_{hx}"))


ENTRELINHA_NOTA = 1.7           # da base de uma linha à da seguinte, em alturas de texto (entrega: 17 com texto 10)
FOLGA_NOTA = 0.8                # do texto à borda do quadro, em alturas de texto
AFASTAMENTO_NOTA = 3.0          # do quadro ao desenho do corte, em alturas de texto


def _quadro_de_nota(doc, linhas: tuple[str, ...], h: float,
                    ancora: tuple[float, float] | None = None) -> None:
    """EO.1/OBRA-3 R02 (08/12/2026): o quadro de nota à esquerda do corte (entrega 002), com o topo na altura do
    topo do desenho menos um terço da altura dele (a entrega o põe à altura dos pavimentos de cima)."""
    from estructo.desenho.caixa_ezdxf import bbox

    from estructo.desenho.fonte_romans import largura_do_texto
    msp = doc.modelspace()
    caixa = bbox.extents(msp, fast=True)
    if not caixa.has_data:
        return
    (x0, y0, _z), (_x1, y1, _z1) = caixa.extmin, caixa.extmax
    largura = max(largura_do_texto(t, h) for t in linhas if t) + 2 * FOLGA_NOTA * h
    altura = (len(linhas) - 1) * ENTRELINHA_NOTA * h + h + 2 * FOLGA_NOTA * h
    direita = x0 - AFASTAMENTO_NOTA * h
    topo = y1 - (y1 - y0) / 3.0
    esquerda, base = direita - largura, topo - altura
    if ancora is not None:
        # 08/12/2026 21h43 (Eng. Rodrigo): o quadro perto do corte, no vazio acima do terreno e à esquerda do prédio
        direita = ancora[0] - AFASTAMENTO_NOTA * h
        base = ancora[1] + AFASTAMENTO_NOTA * h
        esquerda, topo = direita - largura, base + altura
    msp.add_lwpolyline([(esquerda, base), (direita, base), (direita, topo), (esquerda, topo)], close=True,
                       dxfattribs={"layer": "CORTE-TEXTOS"})
    for i, t in enumerate(linhas):
        if t:
            msp.add_text(t, dxfattribs={"layer": "CORTE-TEXTOS", "height": h, "style": "Romans",
                                        "insert": (esquerda + FOLGA_NOTA * h,
                                                   topo - FOLGA_NOTA * h - h - i * ENTRELINHA_NOTA * h)})


def exportar_dxf(edificio: Edificio, caminho: str | None, fonte: QFont | None = None,
                 pavimento_em_edicao: str | None = None, escala: int | None = None, texto_mm: float = 2.0,
                 fator_largura: float = 1.0, nota: tuple[str, ...] = (), nomes_no_andar: bool = False,
                 base_minima_m: float = 0.0, avanco_base: float = 0.0, como_entrega: bool = False):
    """Grava o corte esquemático em DXF (metros; cada linha de nível na cota dele) e devolve o caminho. Sem caminho,
    devolve o documento do ezdxf (27/11/2026: o corte da folha de fôrmas, com o pavimento da folha destacado).
    Com `escala` (1:N), os textos saem com `texto_mm` impressos nessa escala e o título com o dobro: o desenho muda
    de tamanho e as letras não (pedido do Eng. Rodrigo, 04/12/2026 18h56 Cuiabá). `fator_largura` (07/12/2026): o
    prédio mais estreito (`comprimir_x`), com as alturas e os textos iguais."""
    import ezdxf

    from estructo.desenho.dxf_documento import FONTE_ROMANS

    fonte = QFont(fonte) if fonte is not None else QFont()
    altura = max(400.0, 26.0 * len(edificio.instancias()) + 120.0)
    g = geometria(edificio, LARGURA_DXF, altura, pavimento_em_edicao, fator_largura, nomes_no_andar, base_minima_m,
                  avanco_base, como_entrega)
    niveis = sorted(g.niveis, key=lambda n: n.cota) if g is not None else []
    if base_minima_m > 0 and len(niveis) >= 3 and niveis[-1].cota > niveis[1].cota:
        # a escala pelos andares acima da base (a base mais alta que o real, como no TQS): 1:N exato neles
        k = (niveis[1].y - niveis[-1].y) / (niveis[-1].cota - niveis[1].cota)
        y0, c0 = niveis[1].y, niveis[1].cota
    elif len(niveis) >= 2 and niveis[-1].cota > niveis[0].cota:
        k = (niveis[0].y - niveis[-1].y) / (niveis[-1].cota - niveis[0].cota)   # px por metro
        y0, c0 = niveis[0].y, niveis[0].cota
    else:
        k, y0, c0 = 20.0, altura / 2, 0.0
    x0 = g.x(0.0) if g is not None else 0.0

    def para_metros(q: QPointF) -> tuple[float, float]:
        return ((q.x() - x0) / k, c0 + (y0 - q.y()) / k)

    doc = ezdxf.new("R2018", setup=True)
    doc.header["$INSUNITS"] = 6
    if "Romans" not in doc.styles:
        doc.styles.new("Romans", dxfattribs={"font": FONTE_ROMANS})
    for nome, cor in CAMADAS_DXF.items():
        doc.layers.add(nome, color=cor)
    if TIPO_LINHA_NIVEL not in doc.linetypes:
        doc.linetypes.add(TIPO_LINHA_NIVEL, pattern=[1.6, 0.8, -0.8], description="Nivel __ __ __")
    altura_texto = texto_mm * escala / 1000.0 if escala else None      # m do modelo
    pintor = _PintorDxf(doc.modelspace(), para_metros, k)
    if altura_texto:
        pintor.alturas_nominais = (altura_texto, 2 * altura_texto)
    desenhar(pintor, g, fonte, LARGURA_DXF, altura_texto)
    if nota:
        ancora = None
        if g is not None and como_entrega:
            paredes = [a.retangulo.left() for a in g.andares if a.forma not in ("fundacao", "cobertura")]
            if paredes:
                ancora = (para_metros(QPointF(min(paredes), g.y_terreno))[0], para_metros(QPointF(0, g.y_terreno))[1])
        _quadro_de_nota(doc, nota, altura_texto or 0.40, ancora)
    if caminho is None:
        return doc
    doc.saveas(caminho)
    return caminho
