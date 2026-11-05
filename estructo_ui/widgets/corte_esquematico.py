"""Corte esquemático do edifício (C.9.2): componente isolado.

Recebe uma lista de `NivelCorte` (título, cota, altura, tipo, selecionado) e desenha com um *estilo
de desenho* trocável (`CorteEsquematico.definir_estilo`).

- `EstiloCorteModelo` (PADRÃO desde o C.9.7): reproduz o desenho-modelo do corte esquemático enviado
  pelo Eng. Rodrigo em 05/11/2026 (DUVIDAS D-07). A imagem enviada não está no repositório. Regras
  adotadas (documentadas em D-07): ver a docstring da classe.
- `EstiloCorteProvisorio`: o desenho provisório do C.9.2 (níveis, títulos e cotas), mantido como
  alternativa; só ele mostra a nota "representação provisória".

Escala vertical real (m → px); largura sem escala. Cores só dos tokens do tema.

C.9.4: a cota de cada nível é a cota ABSOLUTA (Z global do edifício, DUVIDAS D-08). Clicar sobre a
cota de um nível (coluna das cotas: à direita no estilo modelo, à esquerda no provisório) ou, com o
modo "Definir cota" ativo, em qualquer ponto de um nível emite `cotaClicada(chave, repeticao)`; quem
usa o componente (a janela) pede o valor e chama o domínio. Um nível de altura zero (Fundação, C.9.3)
fica na mesma cota do pavimento de cima (no modelo, rótulo "0" logo abaixo da linha; no provisório,
título junto: "Fundação / Térreo").
"""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field
from typing import Callable, Protocol, Sequence

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QComboBox, QFrame, QGroupBox, QHBoxLayout, QLabel, QPushButton, QScrollArea, QToolButton, QVBoxLayout,
    QWidget,
)

from estructo import unidades as u
from estructo.modelo import TIPO_FUNDACAO
from estructo_ui.preferencias import FUNDACAO_CORTE_PADRAO, FUNDACOES_CORTE
from estructo_ui.tema import CORES, TIPOGRAFIA
from estructo_ui.tema.qt import icone

AVISO_PROVISORIO = "representação provisória (aguarda o desenho-modelo do Eng. Rodrigo)"
# Texto pedido pelo Eng. Rodrigo (05/11/2026, C.9.4); decisão em DUVIDAS D-08.
TEXTO_COTA_ABSOLUTA = ("Cota absoluta do nível osso da estrutura (N.O) = coordenada Z global do edifício "
                       "(será a elevação na exportação IFC)")
DICA_DEFINIR_COTA = ("Definir cota: clique num nível do corte (ou direto sobre a cota do nível) e informe "
                     "a cota absoluta; as demais cotas acompanham, alturas mantidas.")
TITULO_CORTE = "CORTE ESQUEMÁTICO"
# Tipos de pavimento usados pelas regras do desenho-modelo (estructo.modelo.TIPOS_PAVIMENTO)
TIPO_TIPO, TIPO_TERREO = "Tipo", "Térreo"


@dataclass(frozen=True)
class NivelCorte:
    """Um nível desenhado: uma ocorrência de pavimento (repetições já expandidas)."""
    chave: str            # devolvida no clique (ex.: id do pavimento)
    titulo: str
    cota: float           # m (unidade interna, ADR-0001)
    altura: float         # m, até o nível de cima (0 só na Fundação, C.9.3)
    selecionado: bool = False
    repeticao: int = 1    # ocorrência k (1..n) do pavimento repetido; devolvida em `cotaClicada`
    tipo: str = ""        # tipo do pavimento (estructo.modelo.TIPOS_PAVIMENTO); "" = não informado


def formatar_cota(valor: float) -> str:
    """Cota na unidade de apresentação (conversão de borda)."""
    un = u.unidade_de_apresentacao("comprimento")
    return f"{u.formatar_numero(u.de_interna(valor, 'comprimento', un), 3 if un == 'm' else 1)} {un}"


@dataclass(frozen=True)
class Geometria:
    """Mapeamento cota → y que o componente passa ao estilo (o estilo não calcula escala), mais a
    cota do terreno (None = regra do estilo) e a representação da fundação (`FUNDACOES_CORTE`)."""
    area: QRectF
    y_da_cota: Callable[[float], float]
    terreno: float | None = None
    fundacao: str = FUNDACAO_CORTE_PADRAO


# --- regras do desenho-modelo (funções puras, sem Qt de desenho; testadas à parte) ---------------
def eh_fundacao(n: NivelCorte) -> bool:
    """Nível de fundação: tipo Fundação ou, sem tipo informado, altura zero (C.9.3)."""
    return n.tipo == TIPO_FUNDACAO or (not n.tipo and n.altura == 0)


def ordenar(niveis: Sequence[NivelCorte]) -> list[NivelCorte]:
    """De baixo para cima; na mesma cota, o nível de altura zero (Fundação) vem antes."""
    return sorted(niveis, key=lambda n: (n.cota, n.altura > 0))


def numerar_niveis(niveis: Sequence[NivelCorte]) -> list[int]:
    """Número do pavimento no corte, como no desenho-modelo: fundação = 0; os demais 1, 2, … contando
    as ocorrências de baixo para cima (repetições expandidas). `niveis` já ordenados."""
    numeros, k = [], 0
    for n in niveis:
        if eh_fundacao(n):
            numeros.append(0)
        else:
            k += 1
            numeros.append(k)
    return numeros


def acima_do_ultimo_tipo(niveis: Sequence[NivelCorte]) -> list[bool]:
    """Regra do estreitamento (HIPÓTESE lida do desenho-modelo, DUVIDAS D-07): o andar (faixa da cota
    do nível até a do nível de cima) de cada nível acima da última ocorrência de tipo "Tipo" é
    desenhado só com o núcleo central. A laje do primeiro deles (ex.: Rooftop) é a cobertura do corpo
    largo e tem a largura total. Sem nenhum "Tipo", nada estreita. `niveis` já ordenados."""
    ultimos = [i for i, n in enumerate(niveis) if n.tipo == TIPO_TIPO]
    if not ultimos:
        return [False] * len(niveis)
    return [i > ultimos[-1] for i in range(len(niveis))]


def agrupar_por_cota(niveis: Sequence[NivelCorte]) -> list[list[NivelCorte]]:
    """Níveis na mesma cota (Fundação de altura zero + pavimento de cima) formam uma linha só."""
    grupos: list[list[NivelCorte]] = []
    for n in niveis:
        if grupos and abs(grupos[-1][0].cota - n.cota) < 1e-9:
            grupos[-1].append(n)
        else:
            grupos.append([n])
    return grupos


def cadeia_de_pes_direitos(niveis: Sequence[NivelCorte]) -> list[tuple[float, float, float]]:
    """Cadeia de cotas à direita: (cota de baixo, cota de cima, pé-direito = diferença) entre linhas
    de nível consecutivas, em m. É só a diferença das cotas N.O (nenhum cálculo de engenharia)."""
    cotas = [g[0].cota for g in agrupar_por_cota(niveis)]
    return [(a, b, b - a) for a, b in zip(cotas, cotas[1:])]


def formatar_marcador(cota: float) -> str:
    """Marcador de nível como no desenho-modelo: sinal sempre explícito, 2 casas, sufixo "m" colado.
    Número no formato da apresentação (vírgula decimal, `unidades.formatar_numero`); a unidade fica
    sempre em metros, convenção de cota de nível em desenho (registrado em DUVIDAS D-07)."""
    valor = round(cota, 2)
    sinal = "-" if valor < 0 else "+"
    return f"{sinal}{u.formatar_numero(abs(valor), 2)}m"


def formatar_pe_direito(valor: float) -> str:
    """Pé-direito na cadeia de cotas: m, 2 casas, sem unidade (como no desenho-modelo)."""
    return u.formatar_numero(valor, 2)


def cota_do_terreno(niveis: Sequence[NivelCorte], terreno: float | None) -> float | None:
    """Linha do solo do corte: a cota do terreno informada (vento, `Vento.cota_terreno`) se houver;
    senão a cota do primeiro pavimento de tipo Térreo; senão a do nível mais baixo que não é
    fundação; senão a do nível mais baixo. None sem níveis. Só desenho."""
    if terreno is not None and math.isfinite(terreno):
        return terreno
    for n in niveis:
        if n.tipo == TIPO_TERREO:
            return n.cota
    for n in niveis:
        if not eh_fundacao(n):
            return n.cota
    return niveis[0].cota if niveis else None


class EstiloCorte(Protocol):
    nome: str

    def desenhar(self, pintor: QPainter, geometria: Geometria, niveis: Sequence[NivelCorte],
                 formatar: Callable[[float], str]) -> None: ...


class EstiloCorteProvisorio:
    """PROVISÓRIO até o desenho-modelo do Eng. Rodrigo: linha de nível, cota à esquerda, título
    à direita; seleção com faixa de cor, contorno e título em negrito com "▶" (não só cor)."""

    nome = "provisório"
    provisorio = True
    desenha_fundacao = False
    MARGEM_COTA = 86.0

    def desenhar(self, pintor: QPainter, geometria: Geometria, niveis: Sequence[NivelCorte],
                 formatar: Callable[[float], str]) -> None:
        area, y_da_cota = geometria.area, geometria.y_da_cota
        fonte = QFont(pintor.font())
        negrito = QFont(fonte)
        negrito.setBold(True)
        fm = QFontMetrics(fonte)
        x0 = area.left() + self.MARGEM_COTA
        x1 = x0 + max(min(area.width() * 0.32, 170.0), 60.0)

        selecionados = [n for n in niveis if n.selecionado]
        if selecionados:
            ya = y_da_cota(max(n.cota + n.altura for n in selecionados))
            yb = y_da_cota(min(n.cota for n in selecionados))
            faixa = QRectF(x0, ya, x1 - x0, yb - ya)
            pintor.fillRect(faixa, QColor(CORES.selecao_lista))
            pintor.setPen(QPen(QColor(CORES.petroleo), 2))
            pintor.drawRect(faixa)

        pintor.setPen(QPen(QColor(CORES.texto), 2))
        for n in niveis:
            y = y_da_cota(n.cota)
            pintor.drawLine(x0, y, x1, y)

        # níveis na mesma cota (Fundação de altura zero + pavimento de cima) saem num rótulo só
        grupos: list[list[NivelCorte]] = []
        for n in niveis:
            if grupos and abs(grupos[-1][0].cota - n.cota) < 1e-9:
                grupos[-1].append(n)
            else:
                grupos.append([n])

        # títulos sem sobreposição: selecionado e extremos primeiro
        altura_txt = fm.height()
        def prioridade(par):
            k, grupo = par
            extremo = k in (0, len(grupos) - 1)
            return (0 if any(n.selecionado for n in grupo) else 1) + (0 if extremo else 2)
        ocupados: list[tuple[float, float]] = []
        for _k, grupo in sorted(enumerate(grupos), key=prioridade):
            y = y_da_cota(grupo[0].cota)
            faixa = (y - altura_txt / 2, y + altura_txt / 2)
            if not all(faixa[1] <= a or faixa[0] >= b for a, b in ocupados):
                continue
            ocupados.append(faixa)
            selecionado = any(n.selecionado for n in grupo)
            pintor.setFont(fonte)
            pintor.setPen(QColor(CORES.texto_secundario))
            pintor.drawText(QRectF(area.left(), y - altura_txt / 2, x0 - area.left() - 8, altura_txt),
                            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, formatar(grupo[0].cota))
            pintor.setFont(negrito if selecionado else fonte)
            pintor.setPen(QColor(CORES.petroleo_escuro if selecionado else CORES.texto))
            pintor.drawText(QRectF(x1 + 8, y - altura_txt / 2, area.right() - x1 - 8, altura_txt),
                            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                            " / ".join(("▶ " if n.selecionado else "") + n.titulo for n in grupo))
        pintor.setFont(fonte)


@dataclass
class RegistroDesenho:
    """O que o último `desenhar` do estilo modelo pôs na tela (para teste e conferência)."""
    rotulos: list[tuple[str, int, bool]] = field(default_factory=list)    # (título, número, negrito)
    estreitos: list[str] = field(default_factory=list)                    # títulos com andar só no núcleo
    pes_direitos: list[str] = field(default_factory=list)                 # textos da cadeia escritos
    marcadores: list[str] = field(default_factory=list)                   # textos dos marcadores escritos
    destacados: list[str] = field(default_factory=list)                   # títulos com célula realçada
    terreno: float | None = None
    fundacao: str = ""
    apoios: int = 0          # pilares com bloco ou sapata
    estacas: int = 0
    sapatas: int = 0


class EstiloCorteModelo:
    """Desenho-modelo do corte esquemático do Eng. Rodrigo (05/11/2026; DUVIDAS D-07). Regras:

    - título "CORTE ESQUEMÁTICO" no topo, fonte técnica do tema (`TIPOGRAFIA.familia_tecnica`);
    - prédio em contorno, largura sem escala: núcleo central (célula por andar com NOME à esquerda e
      NÚMERO à direita, `numerar_niveis`: fundação 0, depois 1, 2, …) e duas colunas laterais de
      células; lajes como linhas horizontais contínuas; rótulo de cada nível logo acima da sua laje;
      o nível mais alto (cobertura) só tem a laje e o rótulo acima dela;
    - andares acima do último "Tipo" só com o núcleo (`acima_do_ultimo_tipo`, hipótese D-07);
    - solo hachurado abaixo da linha do terreno (`cota_do_terreno`); sob o nível mais baixo, a
      fundação esquemática sob os pilares: blocos sobre estacas ou sapatas (`Geometria.fundacao`,
      só representação gráfica); uma Fundação de altura zero tem rótulo e número logo abaixo da linha;
    - à direita: cadeia de cotas com o pé-direito entre níveis consecutivos (texto a 90°, token
      `cota_desenho`), linha tracejada em cada nível e marcador "+00,00m" sublinhado com triângulo;
    - seleção: célula do núcleo realçada (fundo, contorno grosso) e rótulo em negrito (não só cor).
    """

    nome = "modelo"
    provisorio = False
    desenha_fundacao = True
    inclui_altura_do_topo = False      # o topo do desenho é a laje do nível mais alto
    MARGEM_TOPO, MARGEM_BASE = 62, 52
    COLUNA_DIREITA = 104.0             # px: cadeia de cotas + marcadores (região de clique "sobre a cota")
    FRACAO_LATERAL = 0.26              # largura de cada coluna lateral / largura do corpo

    def __init__(self) -> None:
        self.registro = RegistroDesenho()

    def faixa_x_cotas(self, area: QRectF) -> tuple[float, float]:
        return area.right() - self.COLUNA_DIREITA, area.right()

    # --- auxiliares ------------------------------------------------------------------------------
    @staticmethod
    def _fonte(px: int, negrito: bool = False) -> QFont:
        f = QFont(TIPOGRAFIA.familia_tecnica)
        f.setStyleHint(QFont.StyleHint.TypeWriter)
        f.setPixelSize(px)
        f.setBold(negrito)
        return f

    def desenhar(self, pintor: QPainter, geometria: Geometria, niveis: Sequence[NivelCorte],
                 formatar: Callable[[float], str]) -> None:
        area, y_da_cota = geometria.area, geometria.y_da_cota
        reg = self.registro = RegistroDesenho(fundacao=geometria.fundacao)
        niveis = ordenar(niveis)
        if not niveis:
            return
        numeros = dict(zip(map(id, niveis), numerar_niveis(niveis)))
        estreito = dict(zip(map(id, niveis), acima_do_ultimo_tipo(niveis)))
        grupos = agrupar_por_cota(niveis)
        ys = [y_da_cota(g[0].cota) for g in grupos]
        faixas = [abs(a - b) for a, b in zip(ys, ys[1:])]
        px = int(min(max(round((statistics.median(faixas) if faixas else 24) * 0.42), 8), 11))
        fonte, negrito = self._fonte(px), self._fonte(px, True)
        fm = QFontMetrics(fonte)
        alt_txt = fm.height()

        x_cotas0, direita = self.faixa_x_cotas(area)
        x_cadeia = x_cotas0 + alt_txt + 6               # linha da cadeia; texto girado à esquerda dela
        x_b0, x_b1 = area.left() + 16, x_cotas0 - 18    # corpo largo (folga para a sapata nas bordas)
        lateral = (x_b1 - x_b0) * self.FRACAO_LATERAL
        x_n0, x_n1 = x_b0 + lateral, x_b1 - lateral     # núcleo
        caneta = QPen(QColor(CORES.texto), 1.2)
        fundo = QColor(CORES.fundo_vista)

        # título
        titulo = self._fonte(int(px * 1.6))
        titulo.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 2)
        pintor.setFont(titulo)
        pintor.setPen(QColor(CORES.texto))
        pintor.drawText(QRectF(area.left(), 8, x_b1 - area.left() + 40, QFontMetrics(titulo).height()),
                        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, TITULO_CORTE)

        # solo hachurado
        terreno = reg.terreno = cota_do_terreno(niveis, geometria.terreno)
        x_solo1 = x_cotas0 - 4
        if terreno is not None:
            y_t = y_da_cota(terreno)
            solo = QRectF(area.left(), y_t, x_solo1 - area.left(), area.bottom() - y_t)
            pintor.fillRect(solo, QBrush(QColor(CORES.borda_forte), Qt.BrushStyle.DiagCrossPattern))
            pintor.setPen(QPen(QColor(CORES.texto), 1.6))
            pintor.drawLine(QPointF(area.left(), y_t), QPointF(x_solo1, y_t))

        # andares (faixa de cada linha até a de cima), lajes e células
        ins = 3.0
        for k, grupo in enumerate(grupos[:-1]):
            y_bot, y_top = ys[k], ys[k + 1]
            h = y_bot - y_top
            largos = [n for n in grupo if n.altura > 0] or grupo
            so_nucleo = all(estreito[id(n)] for n in largos)
            if so_nucleo:
                reg.estreitos.extend(n.titulo for n in largos)
            xa, xb = (x_n0, x_n1) if so_nucleo else (x_b0, x_b1)
            pintor.setPen(caneta)
            pintor.setBrush(fundo)
            pintor.drawRect(QRectF(xa, y_top, xb - xa, h))
            sel = any(n.selecionado for n in largos)
            if h >= 3 * ins:
                if not so_nucleo:
                    alt_lat = max(h * 0.72 - ins, ins)
                    for xl0, xl1 in ((x_b0, x_n0), (x_n1, x_b1)):
                        pintor.drawRect(QRectF(xl0 + ins, y_top + ins, xl1 - xl0 - 2 * ins, alt_lat))
                celula = QRectF(x_n0 + ins, y_top + ins, x_n1 - x_n0 - 2 * ins, h - 2 * ins)
                if sel:
                    pintor.setBrush(QColor(CORES.selecao_lista))
                    pintor.setPen(QPen(QColor(CORES.petroleo), 2.4))
                    reg.destacados.extend(n.titulo for n in largos)
                pintor.drawRect(celula)
                pintor.setBrush(fundo)
            elif sel:
                reg.destacados.extend(n.titulo for n in largos)
            # rótulo do nível logo acima da sua laje, dentro da célula do núcleo
            ytxt = y_bot - ins - alt_txt if h >= alt_txt + 2 * ins else y_bot - alt_txt
            self._rotulo(pintor, [n for n in grupo if n.altura > 0], numeros, x_n0, x_n1, ytxt, alt_txt,
                         fonte, negrito, reg)

        # nível mais alto: só a laje (largura do andar de baixo) e o rótulo acima dela
        topo = grupos[-1]
        if len(grupos) > 1:
            abaixo = [n for n in grupos[-2] if n.altura > 0] or grupos[-2]
            xa, xb = (x_n0, x_n1) if all(estreito[id(n)] for n in abaixo) else (x_b0, x_b1)
        else:
            xa, xb = x_b0, x_b1
        pintor.setPen(QPen(QColor(CORES.texto), 1.6))
        pintor.drawLine(QPointF(xa, ys[-1]), QPointF(xb, ys[-1]))
        sup = [n for n in topo if n.altura > 0]
        self._rotulo(pintor, sup, numeros, x_n0, x_n1, ys[-1] - alt_txt - 1, alt_txt, fonte, negrito, reg)
        if any(n.selecionado for n in sup):
            reg.destacados.extend(n.titulo for n in sup)
            pintor.setPen(QPen(QColor(CORES.petroleo), 2.4))
            pintor.setBrush(Qt.BrushStyle.NoBrush)
            pintor.drawRect(QRectF(x_n0 + ins, ys[-1] - alt_txt - 2, x_n1 - x_n0 - 2 * ins, alt_txt + 1))

        # fundação esquemática sob os pilares do nível mais baixo
        base = grupos[0]
        y_base = ys[0]
        largos_base = [n for n in base if n.altura > 0] or base
        pilares = (x_n0, x_n1) if all(estreito[id(n)] for n in largos_base) else (x_b0, x_n0, x_n1, x_b1)
        self._fundacao(pintor, geometria.fundacao, pilares, y_base, reg)
        # níveis de altura zero (Fundação): rótulo e número logo abaixo da linha, entre os pilares do núcleo
        for k, grupo in enumerate(grupos):
            zeros = [n for n in grupo if n.altura == 0]
            if zeros:
                pintor.fillRect(QRectF(x_n0 + 11, ys[k] + 1, x_n1 - x_n0 - 22, alt_txt), QColor(CORES.fundo_vista))
                self._rotulo(pintor, zeros, numeros, x_n0 + 11, x_n1 - 11, ys[k] + 1, alt_txt, fonte, negrito,
                             reg, folga=2)
                if any(n.selecionado for n in zeros):
                    reg.destacados.extend(n.titulo for n in zeros)
                    pintor.setPen(QPen(QColor(CORES.petroleo), 2.4))
                    pintor.setBrush(Qt.BrushStyle.NoBrush)
                    pintor.drawRect(QRectF(x_n0 + 11, ys[k] + 1, x_n1 - x_n0 - 22, alt_txt))

        # cadeia de cotas, linhas tracejadas e marcadores de nível
        self._cotas(pintor, grupos, ys, niveis, x_b1, x_cadeia, x_cotas0, direita, fonte, negrito, reg)
        pintor.setFont(fonte)

    def _rotulo(self, pintor, niveis_rotulo, numeros, x0, x1, y, alt_txt, fonte, negrito, reg,
                folga: float = 6) -> None:
        if not niveis_rotulo:
            return
        sel = any(n.selecionado for n in niveis_rotulo)
        nome = " / ".join(n.titulo.upper() for n in niveis_rotulo)
        numero = "/".join(str(numeros[id(n)]) for n in niveis_rotulo)
        for n in niveis_rotulo:
            reg.rotulos.append((n.titulo, numeros[id(n)], n.selecionado))
        f = negrito if sel else fonte
        pintor.setFont(f)
        fm = QFontMetrics(f)
        pintor.setPen(QColor(CORES.selecao_lista_texto if sel else CORES.texto))
        larg_num = fm.horizontalAdvance(numero)
        texto = fm.elidedText(nome, Qt.TextElideMode.ElideRight, int(max(x1 - x0 - larg_num - 2 * folga - 6, 10)))
        pintor.drawText(QRectF(x0 + folga, y, x1 - x0 - 2 * folga, alt_txt),
                        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, texto)
        pintor.drawText(QRectF(x0 + folga, y, x1 - x0 - 2 * folga, alt_txt),
                        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, numero)

    def _fundacao(self, pintor, tipo, pilares, y_base, reg) -> None:
        pintor.setPen(QPen(QColor(CORES.texto), 1.2))
        pintor.setBrush(QColor(CORES.fundo_vista))
        reg.apoios = len(pilares)
        for x in pilares:
            pintor.drawRect(QRectF(x - 2.5, y_base, 5, 6))                       # arranque do pilar
            y0 = y_base + 6
            if tipo == "sapatas":
                # sapata: pescoço trapezoidal sobre base retangular, apoiada no solo (sem estacas)
                pintor.drawPolygon(QPolygonF([QPointF(x - 5, y0), QPointF(x + 5, y0), QPointF(x + 14, y0 + 8),
                                              QPointF(x + 14, y0 + 14), QPointF(x - 14, y0 + 14),
                                              QPointF(x - 14, y0 + 8)]))
                reg.sapatas += 1
            else:
                pintor.drawRect(QRectF(x - 10, y0, 20, 11))                      # bloco
                for dx in (-5.5, 5.5):
                    pintor.drawRect(QRectF(x + dx - 2.5, y0 + 11, 5, 22))         # estaca
                    reg.estacas += 1

    def _cotas(self, pintor, grupos, ys, niveis, x_b1, x_cadeia, x_cotas0, direita, fonte, negrito, reg) -> None:
        cor_cota = QColor(CORES.cota_desenho)
        fm = QFontMetrics(fonte)
        alt_txt = fm.height()
        # linhas tracejadas de nível
        tracejado = QPen(QColor(CORES.texto_secundario), 1, Qt.PenStyle.DashLine)
        pintor.setPen(tracejado)
        for y in ys:
            pintor.drawLine(QPointF(x_b1 + 8, y), QPointF(direita, y))
        # cadeia: linha, marcas oblíquas e pés-direitos girados 90°
        pintor.setPen(QPen(cor_cota, 1.2))
        pintor.drawLine(QPointF(x_cadeia, ys[-1]), QPointF(x_cadeia, ys[0]))
        for y in ys:
            pintor.drawLine(QPointF(x_cadeia - 3.5, y + 3.5), QPointF(x_cadeia + 3.5, y - 3.5))
        for (a, b, dif), y_a, y_b in zip(cadeia_de_pes_direitos(niveis), ys, ys[1:]):
            texto = formatar_pe_direito(dif)
            # a maior fonte (até a dos rótulos, mínimo 7 px) em que o texto cabe no intervalo, com folga
            # de 5 px em cada ponta para não encostar no texto vizinho
            px = next((t for t in range(fonte.pixelSize(), 6, -1)
                       if QFontMetrics(self._fonte(t)).horizontalAdvance(texto) + 10 <= y_a - y_b), None)
            if px is None:
                continue                                     # não cabe: aparece com o zoom
            pintor.setFont(self._fonte(px))
            pintor.save()
            pintor.translate(x_cadeia - 2, (y_a + y_b) / 2)
            pintor.rotate(-90)
            pintor.drawText(QRectF(-(y_a - y_b) / 2, -alt_txt, y_a - y_b, alt_txt),
                            Qt.AlignmentFlag.AlignCenter, texto)
            pintor.restore()
            reg.pes_direitos.append(texto)
        # marcadores: texto sublinhado e triângulo cheio com o vértice na linha do nível
        lado = max(alt_txt * 0.55, 6.0)
        x_tri = direita - lado / 2 - 2

        def prioridade(k):
            extremo = k in (0, len(grupos) - 1)
            return (0 if any(n.selecionado for n in grupos[k]) else 1) + (0 if extremo else 2)
        ocupados: list[tuple[float, float]] = []
        escritos: dict[int, str] = {}
        for k in sorted(range(len(grupos)), key=prioridade):
            y = ys[k]
            faixa = (y - lado - alt_txt + 3, y)          # sobreposição de 3 px tolerada (folga do texto)
            if not all(faixa[1] <= a or faixa[0] >= b for a, b in ocupados):
                continue
            ocupados.append(faixa)
            sel = any(n.selecionado for n in grupos[k])
            texto = formatar_marcador(grupos[k][0].cota)
            f = negrito if sel else fonte
            f.setUnderline(True)
            pintor.setFont(f)
            pintor.setPen(QColor(CORES.texto))
            pintor.drawText(QRectF(x_cotas0 + alt_txt + 10, y - lado - alt_txt - 1, direita - x_cotas0 - alt_txt - 10,
                                   alt_txt), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom, texto)
            f.setUnderline(False)
            pintor.setBrush(QColor(CORES.texto))
            pintor.setPen(Qt.PenStyle.NoPen)
            pintor.drawPolygon(QPolygonF([QPointF(x_tri - lado / 2, y - lado), QPointF(x_tri + lado / 2, y - lado),
                                          QPointF(x_tri, y)]))
            escritos[k] = texto
        reg.marcadores = [escritos[k] for k in sorted(escritos)]
        pintor.setBrush(Qt.BrushStyle.NoBrush)


class CorteEsquematico(QWidget):
    """Componente do corte: guarda os níveis, calcula a escala vertical e delega o desenho ao estilo.
    Clique numa faixa de nível emite `nivelClicado(chave)`; clique sobre a cota de um nível (coluna
    das cotas: à direita no estilo modelo, à esquerda no provisório) ou, com `modo_definir_cota`, em
    qualquer ponto do nível emite `cotaClicada(chave, repeticao)`."""

    nivelClicado = Signal(str)
    cotaClicada = Signal(str, int)
    estiloAlterado = Signal()
    LARGURA_COLUNA_COTAS = 8 + EstiloCorteProvisorio.MARGEM_COTA   # estilo provisório: cotas à esquerda
    MARGEM_TOPO, MARGEM_BASE = 18, 26
    ALTURA_MINIMA = 320

    def __init__(self, estilo: EstiloCorte | None = None, pai: QWidget | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("corteEsquematico")
        self.setMinimumSize(300, self.ALTURA_MINIMA)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.estilo: EstiloCorte = estilo or EstiloCorteModelo()
        self._niveis: list[NivelCorte] = []
        self._terreno: float | None = None
        self._fundacao = FUNDACAO_CORTE_PADRAO
        self._ignorados = 0
        self.modo_definir_cota = False
        self.setToolTip("Clique num nível para selecionar o pavimento; clique sobre a cota para defini-la.")

    # --- API -----------------------------------------------------------------------------
    def definir_niveis(self, niveis: Sequence[NivelCorte]) -> None:
        # altura zero vale (Fundação, C.9.3): desenhada só como linha, antes do nível da mesma cota
        validos = [n for n in niveis if math.isfinite(n.cota) and math.isfinite(n.altura) and n.altura >= 0]
        self._ignorados = len(niveis) - len(validos)
        self._niveis = sorted(validos, key=lambda n: (n.cota, n.altura > 0))
        self.update()

    def definir_estilo(self, estilo: EstiloCorte) -> None:
        self.estilo = estilo
        self.estiloAlterado.emit()
        self.update()

    def definir_terreno(self, cota: float | None) -> None:
        """Cota absoluta do terreno (m) para a linha do solo; None = regra do estilo
        (`cota_do_terreno`: pavimento Térreo)."""
        self._terreno = cota if cota is not None and math.isfinite(cota) else None
        self.update()

    def terreno(self) -> float | None:
        return self._terreno

    def definir_fundacao(self, tipo: str) -> None:
        """Representação gráfica da fundação: "estacas" (blocos sobre estacas) ou "sapatas". Só
        desenho; o modelo ainda não tem tipo de fundação (DUVIDAS D-07)."""
        if tipo not in FUNDACOES_CORTE:
            raise ValueError(f"representação de fundação desconhecida: {tipo!r}")
        self._fundacao = tipo
        self.update()

    def fundacao(self) -> str:
        return self._fundacao

    def niveis(self) -> list[NivelCorte]:
        return list(self._niveis)

    def selecionados(self) -> list[NivelCorte]:
        return [n for n in self._niveis if n.selecionado]

    def ignorados(self) -> int:
        return self._ignorados

    def definir_modo_cota(self, ativo: bool) -> None:
        self.modo_definir_cota = ativo
        self.setCursor(Qt.CursorShape.CrossCursor if ativo else Qt.CursorShape.PointingHandCursor)

    # --- escala --------------------------------------------------------------------------
    def _margens(self) -> tuple[float, float]:
        return (getattr(self.estilo, "MARGEM_TOPO", self.MARGEM_TOPO),
                getattr(self.estilo, "MARGEM_BASE", self.MARGEM_BASE))

    def _faixa(self) -> tuple[float, float]:
        base = self._niveis[0].cota
        if getattr(self.estilo, "inclui_altura_do_topo", True):
            topo = max(n.cota + n.altura for n in self._niveis)
        else:                       # estilo modelo: o topo é a laje do nível mais alto
            topo = max(n.cota for n in self._niveis)
            if topo - base < 1e-6:
                topo = base + max(max(n.altura for n in self._niveis), 1.0)
        return base, max(topo, base + 1e-6)

    def y_da_cota(self, cota: float) -> float:
        base, topo = self._faixa()
        m_topo, m_base = self._margens()
        util = max(self.height() - m_topo - m_base, 10)
        return self.height() - m_base - (cota - base) / (topo - base) * util

    def area_de_desenho(self) -> QRectF:
        return QRectF(8, 0, self.width() - 16, self.height())

    def na_coluna_de_cotas(self, x: float) -> bool:
        """x está sobre a coluna das cotas do estilo atual (à direita no modelo, à esquerda no provisório)."""
        faixa = getattr(self.estilo, "faixa_x_cotas", None)
        if faixa is None:
            return x <= self.LARGURA_COLUNA_COTAS
        x0, x1 = faixa(self.area_de_desenho())
        return x0 <= x <= x1

    def x_coluna_cotas(self) -> float:
        """Um x dentro da coluna das cotas (ponto de clique "sobre a cota")."""
        faixa = getattr(self.estilo, "faixa_x_cotas", None)
        if faixa is None:
            return self.LARGURA_COLUNA_COTAS / 2
        x0, x1 = faixa(self.area_de_desenho())
        return (x0 + x1) / 2

    def nivel_em(self, y: float) -> NivelCorte | None:
        """Nível cuja faixa (da sua cota até a do nível de cima) contém y."""
        for n in self._niveis:
            if n.altura > 0 and self.y_da_cota(n.cota + n.altura) <= y <= self.y_da_cota(n.cota):
                return n
        return None

    def chave_em(self, y: float) -> str | None:
        n = self.nivel_em(y)
        return n.chave if n is not None else None

    def nivel_da_cota_em(self, y: float, tolerancia: float | None = None) -> NivelCorte | None:
        """Nível cuja linha de cota está a até `tolerancia` px de y (padrão: meia linha de texto).
        Na mesma cota, prefere o nível de altura não nula (o pavimento de cima da Fundação)."""
        tol = tolerancia if tolerancia is not None else max(QFontMetrics(self.font()).height() / 2, 6)
        candidatos = [n for n in self._niveis if abs(self.y_da_cota(n.cota) - y) <= tol]
        if not candidatos:
            return None
        return min(candidatos, key=lambda n: (abs(self.y_da_cota(n.cota) - y), n.altura == 0))

    # --- eventos -------------------------------------------------------------------------
    def mousePressEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        if self._niveis:
            x, y = evento.position().x(), evento.position().y()
            na_coluna_de_cotas = self.na_coluna_de_cotas(x)
            alvo = self.nivel_da_cota_em(y) if (na_coluna_de_cotas or self.modo_definir_cota) else None
            if alvo is None and self.modo_definir_cota:
                alvo = self.nivel_em(y)          # no modo, a faixa do nível também vale (cota da base)
            if alvo is not None:
                self.cotaClicada.emit(alvo.chave, alvo.repeticao)
            else:
                chave = self.chave_em(y)
                if chave is not None:
                    self.nivelClicado.emit(chave)
        super().mousePressEvent(evento)

    def paintEvent(self, _evento) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(CORES.fundo_vista))
        p.setFont(self.font())
        if not self._niveis:
            p.setPen(QColor(CORES.texto_secundario))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Sem pavimentos válidos para desenhar")
        else:
            self.estilo.desenhar(p, Geometria(self.area_de_desenho(), self.y_da_cota, self._terreno,
                                              self._fundacao), self._niveis, formatar_cota)
            if self._ignorados:
                fm = QFontMetrics(self.font())
                p.setPen(QColor(CORES.texto_secundario))
                p.drawText(QRectF(8, self.height() - fm.height() - 4, self.width() - 16, fm.height()),
                           Qt.AlignmentFlag.AlignLeft,
                           f"{self._ignorados} pavimento(s) com dado inválido não desenhado(s)")
        p.end()


class PainelCorte(QGroupBox):
    """Painel com o corte, zoom (ajustar, aproximar, afastar), seletor da representação da fundação
    (C.9.7, lembrada nas preferências do usuário) e a nota de escala (com a marca de representação
    provisória só no estilo provisório). Aproximar aumenta a altura do desenho dentro de uma área com
    rolagem."""

    ZOOM_MAXIMO, PASSO_ZOOM = 8.0, 1.25

    def __init__(self, estilo: EstiloCorte | None = None, pai: QWidget | None = None) -> None:
        super().__init__("Corte esquemático", pai)
        self.setObjectName("painelCorte")
        caixa = QVBoxLayout(self)
        barra = QHBoxLayout()
        # C.9.4: modo "Definir cota" (texto e ícone; estado ativo pelo botão pressionado e pelo texto)
        self.botao_definir_cota = QPushButton(icone("selecionar"), "Definir cota")
        self.botao_definir_cota.setObjectName("botaoDefinirCota")
        self.botao_definir_cota.setCheckable(True)
        self.botao_definir_cota.setToolTip(DICA_DEFINIR_COTA)
        barra.addWidget(self.botao_definir_cota)
        self.botoes_zoom: dict[str, QToolButton] = {}
        for chave, nome_icone, dica in (("ajustar", "enquadrar", "Ajustar à janela"),
                                        ("aproximar", "zoom_mais", "Aproximar"),
                                        ("afastar", "zoom_menos", "Afastar")):
            botao = QToolButton()
            botao.setObjectName(f"zoom_{chave}")
            botao.setIcon(icone(nome_icone))
            botao.setToolTip(dica)
            botao.setAutoRaise(True)
            self.botoes_zoom[chave] = botao
            barra.addWidget(botao)
        self.rotulo_zoom = QLabel()
        self.rotulo_zoom.setStyleSheet(f"color:{CORES.texto_secundario};")
        barra.addWidget(self.rotulo_zoom)
        barra.addStretch(1)
        caixa.addLayout(barra)
        # C.9.7: representação da fundação no desenho (só gráfica; o modelo ainda não tem o tipo)
        linha_f = QHBoxLayout()
        self.rotulo_fundacao = QLabel("Fundação:")
        self.seletor_fundacao = QComboBox()
        self.seletor_fundacao.setObjectName("seletorFundacaoCorte")
        for chave, texto in FUNDACOES_CORTE.items():
            self.seletor_fundacao.addItem(texto, chave)
        self.seletor_fundacao.setToolTip("Só a representação no corte esquemático; o tipo de fundação ainda "
                                         "não é dado do modelo.")
        self.rotulo_fundacao.setBuddy(self.seletor_fundacao)
        linha_f.addWidget(self.rotulo_fundacao)
        linha_f.addWidget(self.seletor_fundacao)
        linha_f.addStretch(1)
        caixa.addLayout(linha_f)
        self.texto_cota_absoluta = QLabel(TEXTO_COTA_ABSOLUTA + ".")
        self.texto_cota_absoluta.setObjectName("textoCotaAbsoluta")
        self.texto_cota_absoluta.setWordWrap(True)
        caixa.addWidget(self.texto_cota_absoluta)
        self.instrucao_cota = QLabel("Modo Definir cota ativo: clique no nível cuja cota deseja definir.")
        self.instrucao_cota.setObjectName("instrucaoDefinirCota")
        self.instrucao_cota.setWordWrap(True)
        self.instrucao_cota.setStyleSheet(f"color:{CORES.petroleo_escuro}; font-weight:bold;")
        self.instrucao_cota.hide()
        caixa.addWidget(self.instrucao_cota)
        self.corte = CorteEsquematico(estilo)
        self.rolagem = QScrollArea()
        self.rolagem.setObjectName("rolagemCorte")
        self.rolagem.setWidgetResizable(True)
        self.rolagem.setFrameShape(QFrame.Shape.NoFrame)
        self.rolagem.setWidget(self.corte)
        caixa.addWidget(self.rolagem, 1)
        self.nota = QLabel()
        self.nota.setObjectName("notaCorteProvisorio")
        self.nota.setWordWrap(True)
        self.nota.setStyleSheet(f"color:{CORES.texto_secundario};")
        caixa.addWidget(self.nota)
        # resultado da última definição de cota (ícone + texto, nunca só cor)
        self.mensagem = QWidget()
        self.mensagem.setObjectName("mensagemCorte")
        linha_m = QHBoxLayout(self.mensagem)
        linha_m.setContentsMargins(0, 0, 0, 0)
        self.mensagem_icone = QLabel()
        self.mensagem_texto = QLabel()
        self.mensagem_texto.setWordWrap(True)
        linha_m.addWidget(self.mensagem_icone, 0, Qt.AlignmentFlag.AlignTop)
        linha_m.addWidget(self.mensagem_texto, 1)
        self.mensagem.hide()
        caixa.addWidget(self.mensagem)
        self.botao_definir_cota.toggled.connect(self._ao_alternar_modo)
        self.zoom = 1.0
        self.botoes_zoom["ajustar"].clicked.connect(lambda: self.definir_zoom(1.0))
        self.botoes_zoom["aproximar"].clicked.connect(lambda: self.definir_zoom(self.zoom * self.PASSO_ZOOM))
        self.botoes_zoom["afastar"].clicked.connect(lambda: self.definir_zoom(self.zoom / self.PASSO_ZOOM))
        self.definir_zoom(1.0)
        self.corte.estiloAlterado.connect(self._atualizar_estilo)
        self._atualizar_estilo()
        self._preferencias = self._ler_preferencias()
        inicial = self._preferencias.ler_fundacao_corte() if self._preferencias else FUNDACAO_CORTE_PADRAO
        self.seletor_fundacao.setCurrentIndex(self.seletor_fundacao.findData(inicial))
        self.corte.definir_fundacao(inicial)
        self.seletor_fundacao.currentIndexChanged.connect(self._ao_mudar_fundacao)

    @staticmethod
    def _ler_preferencias():
        """Preferências do usuário pelo mesmo `QSettings` da janela principal (import tardio: a janela
        principal importa este módulo). Sem acesso, a escolha vale só na sessão."""
        try:
            from estructo_ui import janela_principal
            from estructo_ui.preferencias import Preferencias
            return Preferencias(janela_principal.configuracoes_do_usuario())
        except Exception:  # noqa: BLE001 (preferência é conveniência; nunca impede o painel)
            return None

    def definir_estilo(self, estilo: EstiloCorte) -> None:
        self.corte.definir_estilo(estilo)

    def _atualizar_estilo(self) -> None:
        provisorio = getattr(self.corte.estilo, "provisorio", False)
        texto = "Escala vertical (cotas N.O); largura sem escala."
        if provisorio:
            texto += f" {AVISO_PROVISORIO[0].upper()}{AVISO_PROVISORIO[1:]}."
        self.nota.setText(texto)
        desenha = getattr(self.corte.estilo, "desenha_fundacao", False)
        self.seletor_fundacao.setEnabled(desenha)
        self.rotulo_fundacao.setEnabled(desenha)

    def _ao_mudar_fundacao(self, _indice: int) -> None:
        tipo = self.seletor_fundacao.currentData()
        self.corte.definir_fundacao(tipo)
        if self._preferencias is not None:
            try:
                self._preferencias.gravar_fundacao_corte(tipo)
            except Exception:  # noqa: BLE001
                pass

    def definir_zoom(self, fator: float) -> None:
        self.zoom = min(max(fator, 1.0), self.ZOOM_MAXIMO)
        base = max(self.rolagem.viewport().height(), CorteEsquematico.ALTURA_MINIMA)
        self.corte.setMinimumHeight(CorteEsquematico.ALTURA_MINIMA if self.zoom == 1.0 else int(base * self.zoom))
        self.rotulo_zoom.setText(f"zoom {u.formatar_numero(self.zoom * 100, 0)} %")
        self.botoes_zoom["afastar"].setEnabled(self.zoom > 1.0)
        self.botoes_zoom["aproximar"].setEnabled(self.zoom < self.ZOOM_MAXIMO)

    def _ao_alternar_modo(self, ativo: bool) -> None:
        self.corte.definir_modo_cota(ativo)
        self.instrucao_cota.setVisible(ativo)
        self.botao_definir_cota.setText("Definir cota (ativo)" if ativo else "Definir cota")

    def sair_do_modo_cota(self) -> None:
        self.botao_definir_cota.setChecked(False)

    def mostrar_mensagem(self, texto: str, tipo: str = "ok") -> None:
        """tipo "ok" (ícone ok, verde) ou "erro" (ícone erro, vermelho)."""
        self.mensagem_icone.setPixmap(icone("ok" if tipo == "ok" else "erro").pixmap(14, 14))
        self.mensagem_texto.setStyleSheet(f"color:{CORES.verde_ok if tipo == 'ok' else CORES.vermelho};")
        self.mensagem_texto.setText(texto)
        self.mensagem.show()

    def limpar_mensagem(self) -> None:
        self.mensagem_texto.clear()
        self.mensagem.hide()
