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
    QComboBox, QDialog, QFrame, QGroupBox, QHBoxLayout, QLabel, QPushButton, QScrollArea, QToolButton, QVBoxLayout,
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
    destaque: tuple[str, int] | None = None     # (chave, repetição) da ocorrência selecionada em destaque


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
    """Marcador de nível como no desenho-modelo: sinal sempre explícito, 2 casas, sufixo "m" colado,
    sem preenchimento com zero à esquerda (ex.: "+0,00m", "+6,43m", "+61,35m"; hipótese D-07).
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
    destacados: list[str] = field(default_factory=list)                   # a ocorrência selecionada (realce)
    marcados: list[str] = field(default_factory=list)                     # outras ocorrências (traço na margem)
    terreno: float | None = None
    fundacao: str = ""
    apoios: int = 0          # pilares com bloco ou sapata
    estacas: int = 0
    sapatas: int = 0


def _meio_px(v: float) -> float:
    """Coordenada no meio do pixel: linha cosmética de 1 px nítida mesmo com antialias."""
    return math.floor(v) + 0.5


class EstiloCorteModelo:
    """Desenho-modelo do corte esquemático do Eng. Rodrigo (05/11/2026; DUVIDAS D-07), com cara de
    desenho técnico: traço fino uniforme (caneta cosmética de 1 px), fonte técnica leve. Regras:

    - título "CORTE ESQUEMÁTICO" no topo, fonte técnica do tema, espaçada;
    - prédio em contorno fino, largura sem escala: núcleo central e duas colunas laterais; cada
      célula é um retângulo recuado dentro do contorno (paredes em contorno duplo), e as lajes são a
      faixa entre as células; na célula do núcleo, NOME à esquerda e NÚMERO à direita, embaixo
      (`numerar_niveis`: fundação 0, depois 1, 2, …); o nível mais alto só tem a laje e o rótulo acima;
    - andares acima do último "Tipo" só com o núcleo (`acima_do_ultimo_tipo`, hipótese D-07);
    - solo com hachura leve abaixo da linha do terreno (`cota_do_terreno`); sob o nível mais baixo,
      a fundação esquemática sob os pilares: blocos sobre estacas ou sapatas (`Geometria.fundacao`,
      só representação gráfica); a Fundação de altura zero tem rótulo e número logo abaixo da linha;
    - à direita: linhas de nível tracejadas, cadeia de cotas com tiques oblíquos e o pé-direito entre
      níveis consecutivos (texto a 90°, token `cota_desenho`), e marcador de nível "+0,00m" (sinal
      sempre, sem zero à esquerda, `formatar_marcador`) sublinhado até o triângulo cheio;
    - seleção discreta: só a ocorrência destacada (`Geometria.destaque`) tem a célula do núcleo com
      contorno mais grosso na cor de seleção, fundo leve e rótulo/marcador em negrito; as outras
      ocorrências do mesmo pavimento ganham só um traço na margem esquerda (não só cor: forma).
    """

    nome = "modelo"
    provisorio = False
    desenha_fundacao = True
    inclui_altura_do_topo = False      # o topo do desenho é a laje do nível mais alto
    MARGEM_TOPO, MARGEM_BASE = 66, 62
    COLUNA_DIREITA = 112.0             # px: cadeia de cotas + marcadores (região de clique "sobre a cota")
    FRACAO_LATERAL = 0.25              # largura de cada coluna lateral / largura do corpo
    PX_MINIMO_COTA = 8                 # ≈ 6 pt a 96 dpi: abaixo disso o pé-direito não é escrito

    def __init__(self) -> None:
        self.registro = RegistroDesenho()

    def faixa_x_cotas(self, area: QRectF) -> tuple[float, float]:
        return area.right() - self.COLUNA_DIREITA, area.right()

    # --- auxiliares ------------------------------------------------------------------------------
    @staticmethod
    def _fonte(px: float, negrito: bool = False, espaco: float = 0.4) -> QFont:
        f = QFont()
        f.setFamilies([TIPOGRAFIA.familia_tecnica, *TIPOGRAFIA.familias_tecnicas_alternativas])
        f.setStyleHint(QFont.StyleHint.TypeWriter)
        f.setPixelSize(max(int(round(px)), 1))
        f.setWeight(QFont.Weight.DemiBold if negrito else QFont.Weight.Light)
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, espaco)
        return f

    @staticmethod
    def _caneta(cor: str, largura: float = 0.0, estilo=Qt.PenStyle.SolidLine) -> QPen:
        caneta = QPen(QColor(cor), largura, estilo)
        caneta.setCosmetic(largura == 0.0)
        return caneta

    def desenhar(self, pintor: QPainter, geometria: Geometria, niveis: Sequence[NivelCorte],
                 formatar: Callable[[float], str]) -> None:
        area, y_da_cota = geometria.area, geometria.y_da_cota
        reg = self.registro = RegistroDesenho(fundacao=geometria.fundacao)
        niveis = ordenar(niveis)
        if not niveis:
            return
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        numeros = dict(zip(map(id, niveis), numerar_niveis(niveis)))
        estreito = dict(zip(map(id, niveis), acima_do_ultimo_tipo(niveis)))
        destaque = geometria.destaque
        principal = lambda n: destaque is not None and (n.chave, n.repeticao) == destaque  # noqa: E731
        grupos = agrupar_por_cota(niveis)
        ys = [y_da_cota(g[0].cota) for g in grupos]
        faixas = [a - b for a, b in zip(ys, ys[1:])]
        px = min(max(round((statistics.median(faixas) if faixas else 26) * 0.44), 10), 15)
        fonte, negrito = self._fonte(px), self._fonte(px, True)
        alt_txt = QFontMetrics(fonte).height()

        x_cotas0, direita = self.faixa_x_cotas(area)
        x_cadeia = _meio_px(x_cotas0 + 16)                       # texto girado à esquerda da linha
        x_b0, x_b1 = _meio_px(area.left() + 22), _meio_px(x_cotas0 - 30)
        lateral = (x_b1 - x_b0) * self.FRACAO_LATERAL
        x_n0, x_n1 = _meio_px(x_b0 + lateral), _meio_px(x_b1 - lateral)
        fino = self._caneta(CORES.texto)
        fundo = QColor(CORES.fundo_vista)
        # recuo horizontal das células igual em todos os andares (paredes alinhadas)
        ins_x = min(max((statistics.median(faixas) if faixas else 26) * 0.12, 2.5), 10.0)
        meio = ins_x * 0.6

        # título fino e espaçado
        titulo = self._fonte(px * 1.55, espaco=px * 0.35)
        pintor.setFont(titulo)
        pintor.setPen(QColor(CORES.texto))
        pintor.drawText(QRectF(x_b0, 10, direita - x_b0, QFontMetrics(titulo).height()),
                        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, TITULO_CORTE)

        # solo: hachura leve só abaixo do terreno
        terreno = reg.terreno = cota_do_terreno(niveis, geometria.terreno)
        x_solo1 = x_cotas0 - 4
        if terreno is not None:
            y_t = _meio_px(y_da_cota(terreno))
            self._hachura(pintor, QRectF(area.left(), y_t, x_solo1 - area.left(), area.bottom() - y_t))
            pintor.setPen(fino)
            pintor.drawLine(QPointF(area.left(), y_t), QPointF(x_solo1, y_t))

        # contorno do prédio: corpo largo até a laje que fecha o último andar largo; acima, só o núcleo
        bandas = []                     # (k, largos, só núcleo)
        for k, grupo in enumerate(grupos[:-1]):
            largos = [n for n in grupo if n.altura > 0] or grupo
            so_nucleo = all(estreito[id(n)] for n in largos)
            if so_nucleo:
                reg.estreitos.extend(n.titulo for n in largos)
            bandas.append((k, largos, so_nucleo))
        topo_largo = max((k + 1 for k, _l, s in bandas if not s), default=None)
        y_base = _meio_px(ys[0])
        pintor.setPen(fino)
        pintor.setBrush(fundo)
        if topo_largo is not None:
            pintor.drawRect(QRectF(x_b0, _meio_px(ys[topo_largo]), x_b1 - x_b0, y_base - _meio_px(ys[topo_largo])))
        if any(s for _k, _l, s in bandas):
            y_ini = _meio_px(ys[topo_largo]) if topo_largo is not None else y_base
            pintor.drawRect(QRectF(x_n0, _meio_px(ys[-1]), x_n1 - x_n0, y_ini - _meio_px(ys[-1])))
        if len(grupos) == 1:
            pintor.drawLine(QPointF(x_b0, y_base), QPointF(x_b1, y_base))

        # células recuadas (paredes em contorno duplo; laje = faixa entre células) e rótulos
        for k, largos, so_nucleo in bandas:
            y_bot, y_top = ys[k], ys[k + 1]
            h = y_bot - y_top
            ins = min(max(h * 0.12, 2.5), 10.0)
            sel = any(principal(n) for n in largos)
            outros = not sel and any(n.selecionado for n in largos)
            pintor.setPen(fino)
            pintor.setBrush(fundo)
            if h >= 3 * ins:
                if not so_nucleo:
                    for xl0, xl1 in ((x_b0 + ins_x, x_n0 - meio), (x_n1 + meio, x_b1 - ins_x)):
                        pintor.drawRect(QRectF(_meio_px(xl0), _meio_px(y_top + ins), round(xl1 - xl0),
                                               round(h - 2 * ins)))
                celula = QRectF(_meio_px(x_n0 + meio), _meio_px(y_top + ins), round(x_n1 - x_n0 - 2 * meio),
                                round(h - 2 * ins))
                if sel:
                    pintor.setBrush(QColor(CORES.selecao_leve))
                    pintor.setPen(QPen(QColor(CORES.petroleo), 1.6))
                pintor.drawRect(celula)
                pintor.setBrush(fundo)
            if sel:
                reg.destacados.extend(n.titulo for n in largos if principal(n))
            if outros:
                reg.marcados.extend(n.titulo for n in largos if n.selecionado)
                pintor.setPen(self._caneta(CORES.petroleo))
                xm = _meio_px((x_b0 if not so_nucleo else x_n0) - 7)
                pintor.drawLine(QPointF(xm, y_top + ins + 1), QPointF(xm, y_bot - ins - 1))
            # rótulo na parte de baixo da célula do núcleo (fonte menor se a célula for baixa)
            f_b, n_b, alt_b = fonte, negrito, alt_txt
            if h - 2 * ins - 2 < alt_txt:
                px_b = max(int((h - 2 * ins - 2) / 1.25), 7)
                f_b, n_b = self._fonte(px_b), self._fonte(px_b, True)
                alt_b = QFontMetrics(f_b).height()
            ytxt = y_bot - ins - alt_b - 1
            self._rotulo(pintor, [n for n in grupos[k] if n.altura > 0], numeros, principal,
                         x_n0 + meio, x_n1 - meio, ytxt, alt_b, f_b, n_b, reg, encolher=True)

        # nível mais alto: rótulo acima da laje
        sup = [n for n in grupos[-1] if n.altura > 0]
        self._rotulo(pintor, sup, numeros, principal, x_n0, x_n1, ys[-1] - alt_txt - 2, alt_txt, fonte, negrito,
                     reg, encolher=True)
        if any(principal(n) for n in sup):
            reg.destacados.extend(n.titulo for n in sup if principal(n))
            pintor.setPen(QPen(QColor(CORES.petroleo), 1.6))
            pintor.setBrush(Qt.BrushStyle.NoBrush)
            pintor.drawRect(QRectF(x_n0, ys[-1] - alt_txt - 3, x_n1 - x_n0, alt_txt + 1))

        # fundação esquemática sob os pilares do nível mais baixo
        so_nucleo_base = bandas[0][2] if bandas else False
        pilares = (x_n0, x_n1) if so_nucleo_base else (x_b0, x_n0, x_n1, x_b1)
        larg_bloco = min(max(lateral * 0.30, 14.0), 40.0)
        self._fundacao(pintor, geometria.fundacao, pilares, y_base, larg_bloco, reg)
        # níveis de altura zero (Fundação): rótulo logo abaixo da linha, entre os pilares do núcleo
        for k, grupo in enumerate(grupos):
            zeros = [n for n in grupo if n.altura == 0]
            if not zeros:
                continue
            meia = larg_bloco * (0.65 if geometria.fundacao == "sapatas" else 0.5)   # metade do bloco/sapata
            x0, x1 = x_n0 + meia + 4, x_n1 - meia - 4
            y0 = ys[k] + 3
            pintor.fillRect(QRectF(x0, y0, x1 - x0, alt_txt), fundo)
            self._rotulo(pintor, zeros, numeros, principal, x0, x1, y0, alt_txt, fonte, negrito, reg, folga=3,
                         encolher=True)
            if any(principal(n) for n in zeros):
                reg.destacados.extend(n.titulo for n in zeros if principal(n))
                pintor.setPen(QPen(QColor(CORES.petroleo), 1.6))
                pintor.setBrush(Qt.BrushStyle.NoBrush)
                pintor.drawRect(QRectF(x0, y0, x1 - x0, alt_txt))

        # cadeia de cotas, linhas tracejadas e marcadores de nível
        self._cotas(pintor, grupos, ys, niveis, principal, x_b1, x_cadeia, direita, px, reg)
        pintor.setFont(fonte)
        pintor.setBrush(Qt.BrushStyle.NoBrush)

    def _hachura(self, pintor: QPainter, regiao: QRectF) -> None:
        """Hachura leve do solo: diagonais cruzadas finas, espaçadas (token `borda_forte`)."""
        if regiao.height() <= 0 or regiao.width() <= 0:
            return
        pintor.save()
        pintor.setClipRect(regiao)
        pintor.setPen(self._caneta(CORES.borda_forte))
        passo = 9.0
        x0, x1, y0, y1 = regiao.left(), regiao.right(), regiao.top(), regiao.bottom()
        alt = y1 - y0
        x = x0 - alt
        while x <= x1:
            pintor.drawLine(QPointF(x, y0), QPointF(x + alt, y1))
            pintor.drawLine(QPointF(x + alt, y0), QPointF(x, y1))
            x += passo
        pintor.restore()

    def _rotulo(self, pintor, niveis_rotulo, numeros, principal, x0, x1, y, alt_txt, fonte, negrito, reg,
                folga: float = 5, encolher: bool = False) -> None:
        if not niveis_rotulo:
            return
        sel = any(principal(n) for n in niveis_rotulo)
        nome = " / ".join(n.titulo.upper() for n in niveis_rotulo)
        numero = "/".join(str(numeros[id(n)]) for n in niveis_rotulo)
        for n in niveis_rotulo:
            reg.rotulos.append((n.titulo, numeros[id(n)], principal(n)))
        f = negrito if sel else fonte
        if encolher:                     # fonte menor (até 7 px) antes de cortar o nome com "…"
            disponivel = x1 - x0 - 2 * folga - 8
            t = f.pixelSize()
            while t > 7 and QFontMetrics(f).horizontalAdvance(nome + numero) > disponivel:
                t -= 1
                f = self._fonte(t, sel)
        pintor.setFont(f)
        fm = QFontMetrics(f)
        pintor.setPen(QColor(CORES.texto))
        larg_num = fm.horizontalAdvance(numero)
        texto = fm.elidedText(nome, Qt.TextElideMode.ElideRight, int(max(x1 - x0 - larg_num - 2 * folga - 8, 10)))
        caixa = QRectF(x0 + folga, y, x1 - x0 - 2 * folga, alt_txt)
        pintor.drawText(caixa, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom, texto)
        pintor.drawText(caixa, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom, numero)

    def _fundacao(self, pintor, tipo, pilares, y_base, larg, reg) -> None:
        """Bloco sobre estaca (uma por bloco, como no desenho-modelo) ou sapata, sob cada pilar."""
        fino = self._caneta(CORES.texto)
        pintor.setPen(fino)
        pintor.setBrush(QColor(CORES.fundo_vista))
        reg.apoios = len(pilares)
        alt_bloco = larg * 0.45
        arranque = max(larg * 0.16, 3.0)
        for x in pilares:
            pintor.drawRect(QRectF(x - arranque / 2, y_base, arranque, 4))           # arranque do pilar
            y0 = y_base + 4
            if tipo == "sapatas":
                # sapata: tronco de pirâmide sobre base retangular, apoiada no solo (sem estacas)
                meia_base, meia_topo = larg * 0.65, arranque * 0.9
                h_ped, h_base = alt_bloco * 0.55, alt_bloco * 0.45
                pintor.drawPolygon(QPolygonF([
                    QPointF(x - meia_topo, y0), QPointF(x + meia_topo, y0), QPointF(x + meia_base, y0 + h_ped),
                    QPointF(x + meia_base, y0 + h_ped + h_base), QPointF(x - meia_base, y0 + h_ped + h_base),
                    QPointF(x - meia_base, y0 + h_ped)]))
                reg.sapatas += 1
            else:
                pintor.drawRect(QRectF(x - larg / 2, y0, larg, alt_bloco))              # bloco
                larg_est, comp_est = larg * 0.42, alt_bloco * 1.7
                estaca = QRectF(x - larg_est / 2, y0 + alt_bloco, larg_est, comp_est)
                pintor.drawRect(estaca)                                                 # estaca
                for f in (0.33, 0.67):                                                  # linhas da estaca
                    xe = estaca.left() + estaca.width() * f
                    pintor.drawLine(QPointF(xe, estaca.top() + 1), QPointF(xe, estaca.bottom() - 1))
                reg.estacas += 1

    def _cotas(self, pintor, grupos, ys, niveis, principal, x_b1, x_cadeia, direita, px, reg) -> None:
        # linhas de nível tracejadas finas, do prédio até a coluna dos marcadores
        tracejado = self._caneta(CORES.texto_secundario, estilo=Qt.PenStyle.CustomDashLine)
        tracejado.setDashPattern([5, 4])
        pintor.setPen(tracejado)
        for y in ys:
            pintor.drawLine(QPointF(x_b1 + 10, _meio_px(y)), QPointF(direita, _meio_px(y)))
        # cadeia: linha fina, tiques oblíquos curtos
        cota = self._caneta(CORES.cota_desenho)
        pintor.setPen(cota)
        pintor.drawLine(QPointF(x_cadeia, ys[-1]), QPointF(x_cadeia, ys[0]))
        for y in ys:
            pintor.drawLine(QPointF(x_cadeia - 3, y + 3), QPointF(x_cadeia + 3, y - 3))
        # pés-direitos: a maior fonte (até a dos rótulos) que cabe; mínimo ≈ 6 pt
        for (_a, _b, dif), y_a, y_b in zip(cadeia_de_pes_direitos(niveis), ys, ys[1:]):
            texto = formatar_pe_direito(dif)
            larg = lambda t: QFontMetrics(self._fonte(t, espaco=0)).horizontalAdvance(texto)  # noqa: E731
            tamanho = next((t for t in range(int(px), self.PX_MINIMO_COTA - 1, -1)
                            if larg(t) <= (y_a - y_b) - max(5.0, (y_a - y_b) * 0.2)),   # folga entre vizinhos
                           None)
            if tamanho is None and larg(self.PX_MINIMO_COTA) + 1 <= y_a - y_b:
                tamanho = self.PX_MINIMO_COTA                # cabe só sem folga: ainda assim escreve
            if tamanho is None:
                continue                                     # não cabe nem com 6 pt: aparece com o zoom
            f = self._fonte(tamanho, espaco=0)
            pintor.setFont(f)
            alt = QFontMetrics(f).height()
            pintor.save()
            pintor.translate(x_cadeia - 1, (y_a + y_b) / 2)
            pintor.rotate(-90)
            pintor.drawText(QRectF(-(y_a - y_b) / 2, -alt, y_a - y_b, alt), Qt.AlignmentFlag.AlignCenter, texto)
            pintor.restore()
            reg.pes_direitos.append(texto)
        # marcadores: texto normal, sublinhado fino até o triângulo cheio (vértice na linha do nível)
        fonte_m = self._fonte(max(px - 1, 9))
        fm = QFontMetrics(fonte_m)
        alt_txt = fm.height()
        lado = min(max(alt_txt * 0.45, 5.0), 8.0)
        x_tri = direita - lado * 0.6 - 1

        def prioridade(k):
            extremo = k in (0, len(grupos) - 1)
            return (0 if any(principal(n) for n in grupos[k]) else 1) + (0 if extremo else 2)
        ocupados: list[tuple[float, float]] = []
        escritos: dict[int, str] = {}
        for k in sorted(range(len(grupos)), key=prioridade):
            y = ys[k]
            faixa = (y - lado - alt_txt + 2, y)
            if not all(faixa[1] <= a or faixa[0] >= b for a, b in ocupados):
                continue
            ocupados.append(faixa)
            texto = formatar_marcador(grupos[k][0].cota)
            f = self._fonte(max(px - 1, 9), True) if any(principal(n) for n in grupos[k]) else fonte_m
            pintor.setFont(f)
            larg = QFontMetrics(f).horizontalAdvance(texto)
            y_sub = _meio_px(y - lado - 1)
            x_txt = direita - lado * 1.3 - larg - 2
            pintor.setPen(QColor(CORES.texto))
            pintor.drawText(QRectF(x_txt, y_sub - alt_txt, larg + 2, alt_txt),
                            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom, texto)
            pintor.setPen(self._caneta(CORES.texto))
            pintor.drawLine(QPointF(x_txt - 2, y_sub), QPointF(direita - 1, y_sub))
            pintor.setBrush(QColor(CORES.texto))
            pintor.setPen(Qt.PenStyle.NoPen)
            pintor.drawPolygon(QPolygonF([QPointF(x_tri - lado * 0.55, y_sub), QPointF(x_tri + lado * 0.55, y_sub),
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
        self._ocorrencia: tuple[str, int] | None = None   # última ocorrência clicada no corte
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

    def ocorrencia_destacada(self) -> tuple[str, int] | None:
        """(chave, repetição) da ocorrência selecionada em destaque: a clicada no corte, se ainda
        estiver selecionada; senão a mais baixa das selecionadas. As demais só ganham uma marca sutil."""
        selecionados = self.selecionados()
        if not selecionados:
            return None
        if self._ocorrencia in {(n.chave, n.repeticao) for n in selecionados}:
            return self._ocorrencia
        n = selecionados[0]
        return n.chave, n.repeticao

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
                self._ocorrencia = (alvo.chave, alvo.repeticao)
                self.cotaClicada.emit(alvo.chave, alvo.repeticao)
            else:
                nivel = self.nivel_em(y)
                if nivel is not None:
                    self._ocorrencia = (nivel.chave, nivel.repeticao)
                    self.nivelClicado.emit(nivel.chave)
                    self.update()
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
                                              self._fundacao, self.ocorrencia_destacada()),
                                 self._niveis, formatar_cota)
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
        # C.9.7: abre o mesmo corte (mesmo widget e estado) numa janela própria grande
        self.botao_ampliar = QPushButton(icone("janela"), "Ampliar")
        self.botao_ampliar.setObjectName("botaoAmpliarCorte")
        self.botao_ampliar.setToolTip("Abrir o corte numa janela própria grande (o clique na cota funciona lá "
                                      "também); fechar a janela devolve o corte ao painel.")
        linha_f.addWidget(self.botao_ampliar)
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
        # aviso no lugar do desenho enquanto ele está na janela ampliada (texto + ícone + botão)
        self.aviso_ampliado = QWidget()
        self.aviso_ampliado.setObjectName("avisoCorteAmpliado")
        linha_a = QHBoxLayout(self.aviso_ampliado)
        icone_a = QLabel()
        icone_a.setPixmap(icone("janela").pixmap(16, 16))
        linha_a.addWidget(icone_a, 0, Qt.AlignmentFlag.AlignTop)
        texto_a = QLabel("O corte está aberto na janela ampliada.")
        texto_a.setWordWrap(True)
        linha_a.addWidget(texto_a, 1)
        self.botao_recolher = QPushButton("Recolher ao painel")
        self.botao_recolher.setObjectName("botaoRecolherCorte")
        linha_a.addWidget(self.botao_recolher, 0, Qt.AlignmentFlag.AlignTop)
        self.aviso_ampliado.hide()
        caixa.addWidget(self.aviso_ampliado, 1)
        self._caixa = caixa
        self.janela_ampliada: JanelaCorteAmpliado | None = None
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
        self.botao_ampliar.clicked.connect(self.ampliar)
        self.botao_recolher.clicked.connect(self.recolher)

    # --- janela ampliada ---------------------------------------------------------------------
    def ampliar(self) -> "JanelaCorteAmpliado":
        """Move a área do corte (o mesmo `CorteEsquematico`, com níveis, seleção, zoom e sinais) para
        uma janela própria grande. Fechar a janela devolve o corte ao painel."""
        if self.janela_ampliada is None:
            self.janela_ampliada = JanelaCorteAmpliado(self)
            self.aviso_ampliado.show()
            self.botao_ampliar.setEnabled(False)
        self.janela_ampliada.show()
        self.janela_ampliada.raise_()
        return self.janela_ampliada

    def recolher(self) -> None:
        """Devolve o corte ao painel e fecha a janela ampliada, visível ou não (escondida por Esc,
        pela barra da janela ou pelo fim da janela do edifício)."""
        janela = self.janela_ampliada
        if janela is not None:
            janela.devolver()
            janela.hide()
            janela.deleteLater()

    def hideEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        """A janela que contém o painel terminou ou foi escondida (OK, Cancelar, Esc, fechar): a
        ampliada não sobrevive a ela. Minimizar não recolhe."""
        if self.janela_ampliada is not None and not self.window().isMinimized():
            self.recolher()
        super().hideEvent(evento)

    def _ao_fechar_ampliada(self) -> None:
        """Chamado uma vez pela janela ampliada ao devolver o corte (idempotente)."""
        if self.janela_ampliada is None:
            return
        indice = self._caixa.indexOf(self.aviso_ampliado)
        self._caixa.insertWidget(indice, self.rolagem, 1)
        self.rolagem.show()               # reparentado a partir de uma janela escondida: volta visível
        self.aviso_ampliado.hide()
        self.botao_ampliar.setEnabled(True)
        self.janela_ampliada = None
        self.definir_zoom(self.zoom)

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


class JanelaCorteAmpliado(QDialog):
    """Janela própria grande com o corte do painel (C.9.7). Não cria outro corte: recebe a área com
    rolagem do painel (mesmo widget, mesmo estado e sinais) e a devolve ao fechar. Zoom e "Definir
    cota" acionam os mesmos comandos do painel."""

    def __init__(self, painel: PainelCorte) -> None:
        super().__init__(painel.window())
        self.setObjectName("janelaCorteAmpliado")
        self.setWindowTitle("Corte esquemático (ampliado)")
        self.setModal(False)
        self.painel = painel
        self._devolvido = False
        caixa = QVBoxLayout(self)
        barra = QHBoxLayout()
        self.botao_definir_cota = QPushButton(icone("selecionar"), "Definir cota")
        self.botao_definir_cota.setCheckable(True)
        self.botao_definir_cota.setChecked(painel.botao_definir_cota.isChecked())
        self.botao_definir_cota.setToolTip(DICA_DEFINIR_COTA)
        self.botao_definir_cota.toggled.connect(painel.botao_definir_cota.setChecked)
        painel.botao_definir_cota.toggled.connect(self._sincronizar_modo)
        barra.addWidget(self.botao_definir_cota)
        for chave, nome_icone, dica in (("ajustar", "enquadrar", "Ajustar à janela"),
                                        ("aproximar", "zoom_mais", "Aproximar"),
                                        ("afastar", "zoom_menos", "Afastar")):
            botao = QToolButton()
            botao.setIcon(icone(nome_icone))
            botao.setToolTip(dica)
            botao.setAutoRaise(True)
            botao.clicked.connect(painel.botoes_zoom[chave].click)
            barra.addWidget(botao)
        barra.addStretch(1)
        self.botao_definir_cota.setAutoDefault(False)
        fechar = QPushButton("Recolher ao painel")
        fechar.setObjectName("botaoRecolherAmpliado")
        fechar.setAutoDefault(False)          # Enter não fecha a janela por engano
        fechar.clicked.connect(self.close)
        barra.addWidget(fechar)
        caixa.addLayout(barra)
        caixa.addWidget(painel.rolagem, 1)
        tela = painel.screen().availableGeometry() if painel.screen() else None
        if tela is not None:
            self.resize(max(int(tela.width() * 0.55), 640), max(int(tela.height() * 0.9), 600))
        else:
            self.resize(900, 1000)

    def _sincronizar_modo(self, ativo: bool) -> None:
        self.botao_definir_cota.blockSignals(True)
        self.botao_definir_cota.setChecked(ativo)
        self.botao_definir_cota.setText("Definir cota (ativo)" if ativo else "Definir cota")
        self.botao_definir_cota.blockSignals(False)

    def devolver(self) -> None:
        """Devolve o corte ao painel (uma vez só). Chamado por toda forma de fechar: botão, barra da
        janela (closeEvent), Esc/accept/reject (done), esconder (hideEvent) e `PainelCorte.recolher`."""
        if self._devolvido:
            return
        self._devolvido = True
        try:
            self.painel.botao_definir_cota.toggled.disconnect(self._sincronizar_modo)
        except (RuntimeError, TypeError):
            pass
        self.painel._ao_fechar_ampliada()
        self.deleteLater()   # não deixa diálogos escondidos acumulando a cada "Ampliar"

    def done(self, resultado: int) -> None:
        # Esc chama reject() → done(): o QDialog só esconde, sem closeEvent
        self.devolver()
        super().done(resultado)

    def closeEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        self.devolver()
        super().closeEvent(evento)

    def hideEvent(self, evento) -> None:  # noqa: N802 (nome do Qt)
        if not self.isMinimized():                    # minimizar não devolve
            self.devolver()
        super().hideEvent(evento)
