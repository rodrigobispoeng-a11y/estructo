"""Detalhamento da armadura de punção em planta e quantitativo de aço (NBR 6118:2026, 19.5.3 e
20.4; PLANEJAMENTO.md seção 5, decisões D21 a D23, D26 e D27), e o modelo do desenho que
alimenta o SVG da tela, o DXF e a figura do memorial. Sem Streamlit.

Três estilos, conforme o tipo de armadura do pilar e o critério detalhe_estribo:
- "pente" (D21 e D22): estribos dobrados em pente, um por alinhamento radial (alinhamentos
  perpendiculares às faces e leques nos cantos), como o DET-ARMADURA;
- "fechado" (D26 a D28): estribos fechados em faixas em cruz nas faces do pilar e numa faixa a
  45° em cada canto voltado para a laje, cada um com uma perna em cada porta-estribo, como o
  DET-ARMADURA-ESTRIBO (P201); padrão para estribos;
- "studs": um trilho de conectores por alinhamento radial do pente.

Coordenadas em cm no sistema do pilar de geometria.py: origem no centro do pilar, x na direção
de b, y na de h, y para cima. As bordas livres passam pelas faces do pilar. Todas as medidas das
peças são externas, arredondadas para cima em cm inteiros.
"""

from __future__ import annotations

from estructo.desenho.titulos import TITULO_DETALHE_MM
import math
import unicodedata
from dataclasses import dataclass, field, replace
from itertools import takewhile

from . import calculo as calc
from . import geometria as geo
from . import parametros as pm

PENTE, FECHADO, STUDS = pm.PENTE, pm.FECHADO, "studs"
NOME_ESTILO = {PENTE: "estribos dobrados em pente", FECHADO: "estribos fechados com "
               "porta-estribos", STUDS: "conectores tipo stud em trilhos"}
FACE, CANTO = "face", "canto"                       # origem de um alinhamento
# formas das peças: pente dobrado, trilho de studs, estribo fechado e porta-estribo (barra reta)
F_PENTE, F_TRILHO, F_FECHADO, F_RETA = "pente", "trilho", "fechado", "reta"

TOL = 1e-9
TOL_EIXO = 0.1              # cm: eixos de faces opostas na mesma posição (porta-estribo contínuo)

_NORMAL = {pm.ESQUERDA: (-1.0, 0.0), pm.DIREITA: (1.0, 0.0), pm.INFERIOR: (0.0, -1.0),
           pm.SUPERIOR: (0.0, 1.0)}
_OPOSTA = {pm.ESQUERDA: pm.DIREITA, pm.DIREITA: pm.ESQUERDA, pm.INFERIOR: pm.SUPERIOR,
           pm.SUPERIOR: pm.INFERIOR}
NOME_FACE = {pm.ESQUERDA: "esquerda", pm.DIREITA: "direita", pm.INFERIOR: "inferior",
             pm.SUPERIOR: "superior"}


# ---------------------------------------------------------------- formatação


def _br(v: float, casas: int = 2) -> str:
    """Número com vírgula decimal e sem zeros à direita: 12,5; 7; 8,33."""
    texto = f"{round(v, casas):.{casas}f}"
    if "." in texto:
        texto = texto.rstrip("0").rstrip(".")
    if texto in ("-0", ""):
        texto = "0"
    return texto.replace(".", ",")


def bitola(phi: float) -> str:
    """Bitola em mm como nos rótulos: "8", "6,3", "12,5"."""
    return _br(phi, 1)


def _uma_casa(v: float) -> str:
    """Uma casa decimal sempre: 41,0."""
    return f"{v:.1f}".replace(".", ",")


def _fmt2(v: float) -> str:
    """Duas casas, vírgula decimal e ponto nos milhares: 1.234,56."""
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _arred(x: float) -> float:
    """Medida de peça: para cima, em cm inteiros (com tolerância). Uma medida não finita
    (critério absurdo) é recusada com ValueError."""
    if not math.isfinite(x):
        raise ValueError(f"medida de peça não finita: {x}")
    return float(math.ceil(x - 1e-6))


def _par(x: int) -> int:
    """x arredondado para cima até um número par ≥ 2."""
    return max(2, x + (x % 2))


def _nome(nome) -> str:
    """Nome do pilar numa linha só, sem caracteres de controle."""
    nome = "" if nome is None else str(nome)
    nome = "".join(" " if unicodedata.category(c) in ("Cc", "Cs", "Cn") else c for c in nome)
    return " ".join(nome.split()) or "Pilar"


NOME_MAX = 30              # caracteres do nome do pilar escritos no desenho (como desenho.py)


def _nome_desenho(nome) -> str:
    """Nome do pilar escrito no desenho: encurtado com «…» quando longo (o nome inteiro fica em
    Desenho.pilar, para o aria-label e os nomes de arquivo)."""
    nome = _nome(nome)
    return nome if len(nome) <= NOME_MAX else nome[:NOME_MAX - 1].rstrip() + "…"


# ---------------------------------------------------------------- modelo do detalhamento


@dataclass
class Perna:
    """Perna de estribo ou conector, em planta (cm, origem no centro do pilar)."""
    x: float
    y: float
    linha: int                            # 1..n_linhas


@dataclass
class Alinhamento:
    """Pente e studs: alinhamento radial; fechado: eixo de um porta-estribo."""
    x0: float                             # partida, na face ou no canto do pilar
    y0: float
    ux: float                             # direção unitária, para fora do pilar
    uy: float
    origem: str                           # "face" ou "canto"
    face: str | None                      # pm.ESQUERDA...; None nos leques e no circular
    pernas: list[Perna] = field(default_factory=list)   # mantidas, em ordem de linha
    retiradas: int = 0                    # pernas retiradas pelas aberturas (D23)


@dataclass
class Peca:
    """Peça física, em planta."""
    forma: str                            # "pente", "trilho", "fechado" ou "reta" (porta-estribo)
    posicao: str                          # "N1"... / "T1"...
    pernas: list[Perna]                   # pente/trilho: as do trecho; fechado: as 2 do estribo;
    #                                       reta: nenhuma
    pontos: list[tuple[float, float]]     # pente/trilho: 1ª e última perna; fechado: as 2
    #                                       pernas; reta: as 2 extremidades
    camadas: int = 1                      # porta-estribo: 2 (em cima e embaixo)
    face: str | None = None               # fechado e reta: face do pilar da faixa ou do eixo
    canto: int | None = None              # fechado e reta das faixas a 45° nos cantos (D28):
    #                                       índice da faixa em Detalhamento (face None)


@dataclass
class Posicao:
    """Peças iguais (N1, N2...; T1, T2... para trilhos), com a chamada pronta."""
    nome: str
    forma: str
    phi: float                            # mm
    quantidade: int                       # peças (pente, estribo, barra) ou trilhos (studs)
    n_pernas: int                         # pente: pernas por peça; trilho: conectores; fechado:
    #                                       2; reta: 0
    segmentos: list[float]                # cm; pente: [ponta, perna, horiz, perna, ..., ponta];
    #                                       fechado: [largura, altura, gancho]; trilho: [altura];
    #                                       reta: [comprimento]
    rotulo: str                           # "24 N1 Ø8 C=102", "4x3 N1 Ø8 C/11 C=76",
    #                                       "4x2 N3 Ø8 C=98 (porta-estribo)",
    #                                       "24 T1 · 4 conectores Ø10 h=13"

    @property
    def comprimento(self) -> float:
        """cm de uma peça: soma (pente), 2·(largura + altura) + 2·gancho (fechado), a barra
        (reta) ou a altura de um conector (trilho)."""
        if self.forma == F_PENTE:
            return float(sum(self.segmentos))
        if self.forma == F_FECHADO:
            largura, altura, gancho = self.segmentos
            return 2.0 * (largura + altura) + 2.0 * gancho
        return float(self.segmentos[0])

    @property
    def conectores(self) -> int:
        return self.quantidade * self.n_pernas if self.forma == F_TRILHO else 0

    @property
    def comprimento_total(self) -> float:
        """m de aço; nos studs, só os fustes dos conectores."""
        if self.forma == F_TRILHO:
            return self.conectores * self.segmentos[0] / 100.0
        return self.quantidade * self.comprimento / 100.0

    @property
    def massa(self) -> float:
        """kg, massa nominal (7850 kg/m³), sem perdas."""
        return self.comprimento_total * pm.massa_linear(self.phi)


@dataclass
class Detalhamento:
    pilar: str
    estilo: str                           # "pente", "fechado" ou "studs"
    tipo: str                             # pm.ESTRIBO ou pm.STUD
    phi: float                            # mm
    so: float
    sr: float
    se: float
    n_linhas: int
    d: float
    h: float                              # espessura da laje
    cobrimento: float
    n_calculo: int                        # barras por contorno do cálculo (τRd3)
    n_detalhado: int                      # pernas por linha antes das aberturas
    espacamento_faces: float | None       # maior espaçamento entre alinhamentos de uma face
    espacamento_ultima: float             # maior espaçamento tangencial entre pernas vizinhas
    #                                       na última linha (no fechado, inclui os cantos: entre
    #                                       as faixas das faces e a faixa a 45°, D28)
    alinhamentos: list[Alinhamento]
    pecas: list[Peca]
    posicoes: list[Posicao]
    avisos: list[str]
    altura: float = 0.0                   # cm: perna, conector ou estribo, h − 2c + adicional
    ponta: float | None = None            # pente
    horizontal: float | None = None       # pente
    gancho: float | None = None           # fechado
    phi_porta: float | None = None        # fechado: Ø do porta-estribo (mm)
    delta: float = 0.0                    # recuo junto às bordas livres e aberturas (cm, D23):
    #                                       c + Ø/2 (pente, studs); c + Øp/2 + Ø (fechado)
    partes_canto: int = 0                 # pente e studs: partes de cada leque nos cantos
    espacamento_c1: float | None = None   # pente e studs: espaçamento s nas faces, medido em C′
    prolongamento: float | None = None    # fechado: porta-estribo além do último estribo (cm)
    faixas_canto: list[_FaixaCanto] = field(default_factory=list)   # fechado: faixas a 45°
    #                                       nos cantos (D28), na ordem de Peca.canto
    aco: str = "50A"                      # categoria do aço na tabela (categoria_aco do fyk)

    @property
    def distancias(self) -> list[float]:
        """Distância de cada linha à face do pilar (cm)."""
        return [self.so + k * self.sr for k in range(self.n_linhas)]

    @property
    def pernas_por_linha(self) -> list[int]:
        """Pernas mantidas em cada linha (depois das aberturas)."""
        conta = [0] * self.n_linhas
        for al in self.alinhamentos:
            for p in al.pernas:
                conta[p.linha - 1] += 1
        return conta

    @property
    def retiradas(self) -> int:
        return sum(al.retiradas for al in self.alinhamentos)

    @property
    def quantidade_pecas(self) -> int:
        """Peças de armadura de punção: pentes, estribos ou trilhos (sem os porta-estribos)."""
        return sum(p.quantidade for p in self.posicoes if p.forma != F_RETA)

    @property
    def comprimento_total(self) -> float:
        """m."""
        return sum(p.comprimento_total for p in self.posicoes)

    @property
    def massa(self) -> float:
        """kg."""
        return sum(p.massa for p in self.posicoes)

    @property
    def por_bitola(self) -> dict[float, tuple[float, float]]:
        """{Ø (mm): (m, kg)}, em ordem de bitola."""
        saida: dict[float, tuple[float, float]] = {}
        for p in sorted(self.posicoes, key=lambda p: p.phi):
            m, kg = saida.get(p.phi, (0.0, 0.0))
            saida[p.phi] = (m + p.comprimento_total, kg + p.massa)
        return saida


@dataclass
class DadosDetalhe:
    """O que o detalhamento usa, sem o Resultado (testes e cálculo em lote). `dados_do_resultado`
    monta a partir de um calculo.Resultado."""
    pilar: str
    b: float                              # cm, pilar em x
    h: float                              # cm, pilar em y
    livres: frozenset[str]
    tipo: str                             # pm.ESTRIBO ou pm.STUD
    phi: float                            # mm
    n: int                                # barras por contorno do cálculo
    n_linhas: int
    so: float
    sr: float
    se: float                             # 2d
    d: float
    h_laje: float
    cobrimento: float
    diametro: float | None = None         # pilar circular
    bordos: tuple = ()                    # VI.11e6b: contorno da laje e vazios (cm), só no pilar circular
    furos: list[geo.Furo] = field(default_factory=list)
    crit: pm.Criterios = field(default_factory=pm.Criterios)
    vertices: list[tuple[float, float]] | None = None   # pilar em L (D38): a seção real, em
    #                                       sentido anti-horário, origem no CG (None: retângulo,
    #                                       inclusive o L degenerado)
    sem_armadura: frozenset[str] = frozenset()   # D55: faces (não livres) de onde não sai linha

    @property
    def fora(self) -> frozenset[str]:
        """Faces sem alinhamentos: as bordas livres e, com a viga numa direção só (D55), as
        faces da outra direção. Só as bordas livres recuam as pontas das faces vizinhas."""
        return self.livres | self.sem_armadura

    @property
    def distancias(self) -> list[float]:
        return [self.so + k * self.sr for k in range(self.n_linhas)]

    @property
    def delta(self) -> float:
        """c + Ø/2 (cm; Ø/20 com Ø em mm): cobrimento da perna junto a uma borda livre ou
        abertura (D23)."""
        return self.cobrimento + self.phi / 20.0

    @property
    def recuo_fechado(self) -> float:
        """c + Øp/2 + Ø (cm): eixo do porta-estribo junto a uma borda livre ou abertura no estribo
        fechado (D23). O estribo envolve o porta-estribo, e a sua face externa fica Øp/2 + Ø além
        do eixo: com esse recuo ela fica a c da borda."""
        return self.cobrimento + self.crit.phi_porta_estribo / 20.0 + self.phi / 10.0

    @property
    def altura(self) -> float:
        """Perna, conector ou estribo fechado: h − 2c + comprimento adicional (cm)."""
        return _arred(self.h_laje - 2.0 * self.cobrimento + self.crit.comprimento_adicional)


def dados_do_resultado(res: calc.Resultado) -> DadosDetalhe:
    """Dados do detalhamento de um pilar calculado com armadura (res.armadura não None) e com o
    cobrimento informado."""
    e, a = res.entrada, res.armadura
    p, laje = e.pilar, e.laje
    em_l = p.com_reentrancia and not p.secao_l.degenerada      # L, U e T (P.6d8)
    sem = frozenset()
    if e.direcao_armadura in calc.FACES_DA_DIRECAO and not p.circular and not p.com_reentrancia:
        todas = frozenset({pm.ESQUERDA, pm.DIREITA, pm.INFERIOR, pm.SUPERIOR})
        sem = todas - calc.FACES_DA_DIRECAO[e.direcao_armadura] - p.livres
    return DadosDetalhe(
        pilar=_nome(p.nome), b=p.dimensao("x"), h=p.dimensao("y"),
        livres=frozenset() if p.circular else p.livres, tipo=a.tipo, phi=a.phi, n=a.n,
        n_linhas=a.n_linhas, so=a.so, sr=a.sr, se=a.se, d=res.d, h_laje=laje.h,
        cobrimento=float(laje.cobrimento), diametro=float(p.diametro) if p.circular else None,
        bordos=(tuple(e.contorno_laje), *e.vazios_laje) if p.circular and e.contorno_laje is not None else (),
        furos=list(e.furos), crit=e.criterios,
        vertices=list(p.secao_l.vertices) if em_l else None, sem_armadura=sem)


def estilo(tipo: str, crit: pm.Criterios, circular: bool = False) -> str:
    """Estilo do detalhamento: studs, ou estribos em pente ou fechados (critério D26). O pilar
    circular não recebe estribos fechados: vai para o pente."""
    if tipo == pm.STUD:
        return STUDS
    if crit.detalhe_estribo == pm.FECHADO and not circular:
        return FECHADO
    return PENTE


# ---------------------------------------------------------------- geometria do pilar


@dataclass(frozen=True)
class _Face:
    """Face do pilar: pontos centro + t·(tx, ty), com t de t0 a t1 (trecho útil, já recuado δ
    nas extremidades sobre borda livre). Sentido anti-horário em volta do pilar."""
    nome: str
    cx: float
    cy: float
    tx: float
    ty: float
    t0: float
    t1: float
    inicio_livre: bool
    fim_livre: bool

    @property
    def ux(self) -> float:
        return _NORMAL[self.nome][0]

    @property
    def uy(self) -> float:
        return _NORMAL[self.nome][1]

    @property
    def comprimento(self) -> float:
        return self.t1 - self.t0

    def ponto(self, t: float) -> tuple[float, float]:
        return self.cx + t * self.tx, self.cy + t * self.ty

    def coordenada(self, x: float, y: float) -> float:
        """Coordenada ao longo da face (x nas faces inferior e superior, y nas laterais)."""
        return x if self.ty == 0.0 else y


def _faces(b: float, h: float, livres: frozenset[str], delta: float) -> list[_Face]:
    """As quatro faces, em sentido anti-horário a partir da inferior (inclusive as livres)."""
    E, D, I, S = pm.ESQUERDA, pm.DIREITA, pm.INFERIOR, pm.SUPERIOR
    dados = ((I, 0.0, -h / 2, 1.0, 0.0, b / 2, E, D), (D, b / 2, 0.0, 0.0, 1.0, h / 2, I, S),
             (S, 0.0, h / 2, -1.0, 0.0, b / 2, D, E), (E, -b / 2, 0.0, 0.0, -1.0, h / 2, S, I))
    faces = []
    for nome, cx, cy, tx, ty, meio, viz0, viz1 in dados:
        l0, l1 = viz0 in livres, viz1 in livres
        faces.append(_Face(nome, cx, cy, tx, ty, -meio + (delta if l0 else 0.0),
                           meio - (delta if l1 else 0.0), l0, l1))
    return faces


@dataclass(frozen=True)
class _Canto:
    x: float
    y: float
    face0: str                            # face anterior (sentido anti-horário)
    face1: str
    a0: float                             # graus: normal da face anterior


def _cantos(b: float, h: float) -> list[_Canto]:
    """Cantos depois de cada face, em sentido anti-horário."""
    E, D, I, S = pm.ESQUERDA, pm.DIREITA, pm.INFERIOR, pm.SUPERIOR
    return [_Canto(b / 2, -h / 2, I, D, -90.0), _Canto(b / 2, h / 2, D, S, 0.0),
            _Canto(-b / 2, h / 2, S, E, 90.0), _Canto(-b / 2, -h / 2, E, I, 180.0)]


def _cantos_internos(dados: DadosDetalhe) -> list[_Canto]:
    """Cantos voltados para a laje: as duas faces vizinhas não são borda livre."""
    return [c for c in _cantos(dados.b, dados.h)
            if c.face0 not in dados.fora and c.face1 not in dados.fora]


def _pernas(x0: float, y0: float, ux: float, uy: float, distancias: list[float]) -> list[Perna]:
    return [Perna(x0 + r * ux, y0 + r * uy, k) for k, r in enumerate(distancias, start=1)]


# ---------------------------------------------------------------- aberturas (D23)

_Caixa = tuple[float, float, float, float]


def _furos_expandidos(furos: list[geo.Furo], delta: float) -> list[_Caixa]:
    """Aberturas acrescidas de c + Ø/2 em volta (D23)."""
    return [(f.xc - f.largura / 2 - delta, f.yc - f.altura / 2 - delta,
             f.xc + f.largura / 2 + delta, f.yc + f.altura / 2 + delta) for f in furos]


def _no_furo(x: float, y: float, caixas: list[_Caixa]) -> bool:
    """O ponto está dentro de alguma abertura expandida (a borda não conta)?"""
    return any(x0 + 1e-7 < x < x1 - 1e-7 and y0 + 1e-7 < y < y1 - 1e-7
               for x0, y0, x1, y1 in caixas)


def _corte(p: tuple[float, float], q: tuple[float, float],
           caixa: _Caixa) -> tuple[float, float] | None:
    """Trecho (t0, t1) do segmento p→q dentro da caixa aberta (Liang-Barsky), ou None."""
    x0, y0, x1, y1 = caixa[0] + 1e-7, caixa[1] + 1e-7, caixa[2] - 1e-7, caixa[3] - 1e-7
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for pk, qk in ((-dx, p[0] - x0), (dx, x1 - p[0]), (-dy, p[1] - y0), (dy, y1 - p[1])):
        if abs(pk) < TOL:
            if qk <= 0.0:
                return None
            continue
        r = qk / pk
        if pk < 0.0:
            t0 = max(t0, r)
        else:
            t1 = min(t1, r)
        if t0 >= t1:
            return None
    return (t0, t1) if t1 - t0 > TOL else None


def _cruza_furo(p: tuple[float, float], q: tuple[float, float], caixas: list[_Caixa]) -> bool:
    return any(_corte(p, q, c) is not None for c in caixas)


def _cortar(p: tuple[float, float], q: tuple[float, float],
            caixas: list[_Caixa]) -> list[tuple[float, float]]:
    """Trechos (t0, t1) do segmento p→q fora das aberturas expandidas."""
    trechos = [(0.0, 1.0)]
    for c in caixas:
        corte = _corte(p, q, c)
        if corte is None:
            continue
        a, b = corte
        novos = []
        for t0, t1 in trechos:
            if b <= t0 or a >= t1:
                novos.append((t0, t1))
                continue
            if a > t0:
                novos.append((t0, a))
            if b < t1:
                novos.append((b, t1))
        trechos = novos
    return [(t0, t1) for t0, t1 in trechos if t1 - t0 > TOL]


def _avisos_linhas(det_pernas: list[int], n: int, retiradas: int) -> list[str]:
    """Aviso de cada linha que ficou com menos pernas que o cálculo por causa das aberturas
    (D23); sem pernas retiradas, a falta já tem o aviso «Só N ...»."""
    if not retiradas:
        return []
    return [f"Linha {k}: {conta} pernas, menos que as {n} do cálculo (τRd3), por causa das "
            "aberturas." for k, conta in enumerate(det_pernas, start=1) if conta < n]


# ---------------------------------------------------------------- alinhamentos radiais (D21)


def _segmentos_face(comprimento: float, s: float) -> int:
    """Vãos entre alinhamentos de uma face (0: face sem trecho útil, um alinhamento só)."""
    if comprimento <= TOL:
        return 0
    return max(1, math.ceil(comprimento / s - 1e-9))


def _distancia_ao_bordo_na_direcao(bordos: tuple, ux: float, uy: float) -> float:
    """cm do centro do pilar ao primeiro bordo na direção (ux, uy); inf sem bordo nela."""
    menor = math.inf
    for anel in bordos:
        for (xa, ya), (xb, yb) in zip(anel, [*anel[1:], anel[0]]):
            va, vb = ya * ux - xa * uy, yb * ux - xb * uy
            if (va > 0.0) != (vb > 0.0):
                t = va / (va - vb)
                ao_longo = (xa + t * (xb - xa)) * ux + (ya + t * (yb - ya)) * uy
                if ao_longo > TOL:
                    menor = min(menor, ao_longo)
    return menor


def _afastado_do_bordo(bordos: tuple, x: float, y: float, folga: float) -> bool:
    """O ponto está a pelo menos `folga` (cm) de todo bordo da laje."""
    for anel in bordos:
        for (xa, ya), (xb, yb) in zip(anel, [*anel[1:], anel[0]]):
            dx, dy = xb - xa, yb - ya
            c2 = dx * dx + dy * dy
            t = min(1.0, max(0.0, ((x - xa) * dx + (y - ya) * dy) / c2)) if c2 > 0.0 else 0.0
            if math.hypot(x - xa - t * dx, y - ya - t * dy) < folga - TOL:
                return False
    return True


def alinhamentos_radiais(dados: DadosDetalhe) -> tuple[list[Alinhamento], int, float | None]:
    """D21 (revisada, reproduz os detalhamentos de referência): alinhamentos radiais do pente e dos studs, com todas as
    pernas (antes das aberturas). Devolve (alinhamentos, partes de cada leque, espaçamento s nas
    faces). Em sentido anti-horário, a partir da extremidade esquerda da face inferior.

    - Leque em cada canto voltado para a laje: n_c partes do quarto de círculo, com o arco de
      cada parte na última linha ≤ se (n_c − 1 alinhamentos internos).
    - Faces que não são borda livre: s = mín(se; (π/2)·2d/n_c), o espaçamento do leque medido
      no contorno C′; alinhamentos nas extremidades e igualmente espaçados, com vãos ≤ s.
    - Enquanto o total for menor que as barras do cálculo, n_c aumenta de 1 em todos os cantos.
    - Pilar circular: N = máx(n; ⌈2π·(D/2 + r)/se⌉) alinhamentos igualmente espaçados. Quando o bordo tira ou corta algum
      alinhamento (VI.11e6b, D-2738), N é múltiplo de 4, saem os que têm o bordo a menos de 2d da face, como as faces voltadas para o bordo do retangular, e N cresce até sobrarem n inteiros; as pernas dos
      outros param no cobrimento."""
    dist = dados.distancias
    r_ult, n, se = dist[-1], dados.n, dados.se
    if dados.diametro:
        raio = dados.diametro / 2.0
        total = max(n, math.ceil(2.0 * math.pi * (raio + r_ult) / se - 1e-9))
        while True:
            als = []
            for i in range(total):
                a = 2.0 * math.pi * i / total
                ux, uy = math.cos(a), math.sin(a)
                x0, y0 = raio * ux, raio * uy
                livre = _distancia_ao_bordo_na_direcao(dados.bordos, ux, uy) - raio
                if livre >= 2.0 * dados.d - TOL:
                    # até a primeira que não cabe: as linhas são contadas a partir da face
                    cabem = list(takewhile(lambda r: r < livre and _afastado_do_bordo(
                        dados.bordos, x0 + r * ux, y0 + r * uy, dados.delta), dist))
                    if cabem:
                        als.append(Alinhamento(x0, y0, ux, uy, FACE, None, _pernas(x0, y0, ux, uy, cabem)))
            if len(als) == total and all(len(a.pernas) == len(dist) for a in als):
                return als, 0, None                  # o bordo não tira nem corta nenhum: como o interno
            if total % 4:
                total = 4 * math.ceil(total / 4)
                continue
            if sum(len(a.pernas) == len(dist) for a in als) >= n or not als or total > 40 * n:
                return als, 0, None
            total += 4

    faces = [f for f in _faces(dados.b, dados.h, dados.livres, dados.delta)
             if f.nome not in dados.fora]
    cantos = _cantos_internos(dados)

    def contar(s: float, partes: int) -> tuple[dict[str, int], int]:
        vaos = {f.nome: _segmentos_face(f.comprimento, s) for f in faces}
        return vaos, sum(v + 1 for v in vaos.values()) + len(cantos) * (partes - 1)

    partes = max(1, math.ceil((math.pi / 2.0) * r_ult / se - 1e-9))
    while True:
        s = min(se, (math.pi / 2.0) * 2.0 * dados.d / partes)
        vaos, total = contar(s, partes)
        if total >= n or not cantos:
            break
        partes += 1
    if total < n:
        # sem canto voltado para a laje (não ocorre em pilar retangular): maior s ≤ se que dá
        # ao menos n alinhamentos
        candidatos = sorted({f.comprimento / k for f in faces if f.comprimento > TOL
                             for k in range(1, n + 2) if f.comprimento / k < se - TOL},
                            reverse=True)
        for s in candidatos:
            vaos, total = contar(s, partes)
            if total >= n:
                break

    als: list[Alinhamento] = []
    for face, canto in zip(_faces(dados.b, dados.h, dados.livres, dados.delta),
                           _cantos(dados.b, dados.h)):
        if face.nome not in dados.fora:
            v = vaos[face.nome]
            if v == 0:
                ts = [face.t1 if face.inicio_livre else face.t0]
            else:
                ts = [face.t0 + i * face.comprimento / v for i in range(v + 1)]
            for t in ts:
                x0, y0 = face.ponto(t)
                als.append(Alinhamento(x0, y0, face.ux, face.uy, FACE, face.nome,
                                       _pernas(x0, y0, face.ux, face.uy, dist)))
        if canto in cantos:
            for j in range(1, partes):
                a = math.radians(canto.a0 + 90.0 * j / partes)
                ux, uy = math.cos(a), math.sin(a)
                als.append(Alinhamento(canto.x, canto.y, ux, uy, CANTO, None,
                                       _pernas(canto.x, canto.y, ux, uy, dist)))
    return als, partes, s


def _espacamentos_radiais(dados: DadosDetalhe, partes: int,
                          s: float | None) -> tuple[float | None, float]:
    """(maior espaçamento entre alinhamentos de uma face, maior espaçamento tangencial na última
    linha: faces e arcos dos leques; no circular, o arco entre alinhamentos)."""
    r_ult = dados.distancias[-1]
    if dados.diametro:
        als, _, _ = alinhamentos_radiais(dados)
        angulos = sorted(math.atan2(a.uy, a.ux) for a in als)
        passo = min((b - a for a, b in zip(angulos, angulos[1:])), default=2.0 * math.pi)
        return None, passo * (dados.diametro / 2.0 + r_ult)
    faces = [f for f in _faces(dados.b, dados.h, dados.livres, dados.delta)
             if f.nome not in dados.fora and f.comprimento > TOL]
    esp = [f.comprimento / _segmentos_face(f.comprimento, s) for f in faces]
    faces_max = max(esp) if esp else None
    ultima = faces_max or 0.0
    if _cantos_internos(dados):
        ultima = max(ultima, r_ult * (math.pi / 2.0) / partes)
    return faces_max, ultima


def _trechos(al: Alinhamento, caixas: list[_Caixa]) -> list[list[Perna]]:
    """Pernas do alinhamento fora das aberturas, em trechos contínuos: a peça é dividida onde
    falta uma perna ou onde a dobra entre duas pernas atravessa uma abertura (D23)."""
    trechos: list[list[Perna]] = []
    atual: list[Perna] = []
    mantidas = []
    for p in al.pernas:
        if _no_furo(p.x, p.y, caixas):
            al.retiradas += 1
            if atual:
                trechos.append(atual)
                atual = []
            continue
        if atual and (p.linha != atual[-1].linha + 1
                      or _cruza_furo((atual[-1].x, atual[-1].y), (p.x, p.y), caixas)):
            trechos.append(atual)
            atual = []
        atual.append(p)
        mantidas.append(p)
    if atual:
        trechos.append(atual)
    al.pernas = mantidas
    return trechos


def _segmentos_pente(j: int, ponta: float, altura: float, horizontal: float) -> list[float]:
    """[ponta, perna, horizontal, perna, ..., perna, ponta] de um pente de j pernas (D22)."""
    meio = [altura]
    for _ in range(j - 1):
        meio += [horizontal, altura]
    return [ponta, *meio, ponta]


def _detalhar_radial(dados: DadosDetalhe, studs: bool) -> Detalhamento:
    crit, phi = dados.crit, dados.phi
    als, partes, s = alinhamentos_radiais(dados)
    n_det = len(als)
    caixas = _furos_expandidos(dados.furos, dados.delta)
    forma = F_TRILHO if studs else F_PENTE
    pecas: list[Peca] = []
    divididos = 0                         # alinhamentos com a peça dividida pelas aberturas
    for al in als:
        trechos = _trechos(al, caixas)
        divididos += len(trechos) > 1
        for trecho in trechos:
            pecas.append(Peca(forma, "", trecho, [(trecho[0].x, trecho[0].y),
                                                  (trecho[-1].x, trecho[-1].y)]))
    altura = dados.altura
    horizontal = _arred(dados.sr + phi / 10.0)
    ponta = _arred(max(crit.ponta_fator_phi * phi / 10.0, crit.ponta_minima))
    grupos: dict[int, list[Peca]] = {}
    for p in pecas:
        grupos.setdefault(len(p.pernas), []).append(p)

    def segmentos(j: int) -> list[float]:
        return [altura] if studs else _segmentos_pente(j, ponta, altura, horizontal)

    ordem = sorted(grupos, key=lambda j: (-len(grupos[j]), -sum(segmentos(j)), -j))
    posicoes = []
    for i, j in enumerate(ordem, start=1):
        nome = f"{'T' if studs else 'N'}{i}"
        q = len(grupos[j])
        for p in grupos[j]:
            p.posicao = nome
        seg = segmentos(j)
        if studs:
            rotulo = (f"{q} {nome} · {j} conector{'es' if j != 1 else ''} Ø{bitola(phi)} "
                      f"h={_br(altura)}")
        else:
            rotulo = f"{q} {nome} Ø{bitola(phi)} C={_br(sum(seg))}"
        posicoes.append(Posicao(nome, forma, phi, q, j, seg, rotulo))
    pecas.sort(key=lambda p: int(p.posicao[1:]))

    faces_max, ultima = _espacamentos_radiais(dados, partes, s)
    det = Detalhamento(
        pilar=dados.pilar, estilo=STUDS if studs else PENTE, tipo=dados.tipo, phi=phi,
        so=dados.so, sr=dados.sr, se=dados.se, n_linhas=dados.n_linhas, d=dados.d,
        h=dados.h_laje, cobrimento=dados.cobrimento, n_calculo=dados.n, n_detalhado=n_det,
        espacamento_faces=faces_max, espacamento_ultima=ultima, alinhamentos=als, pecas=pecas,
        posicoes=posicoes, avisos=[], altura=altura,
        ponta=None if studs else ponta, horizontal=None if studs else horizontal,
        delta=dados.delta, partes_canto=partes, espacamento_c1=s)
    if n_det < dados.n:
        det.avisos.append(f"Só {n_det} alinhamentos cabem no pilar, menos que as {dados.n} "
                          "barras por contorno do cálculo (τRd3).")
    if det.retiradas or divididos:
        itens = []
        k = det.retiradas
        if k:
            pl = "s" if k > 1 else ""
            oque = (f"conector{'es' if k > 1 else ''} retirado{pl}" if studs
                    else f"perna{pl} retirada{pl}")
            itens.append(f"{k} {oque} (dentro da abertura acrescida de c + Ø/2 = "
                         f"{_br(dados.delta)} cm em volta)")
        if divididos:
            pl = "s" if divididos > 1 else ""
            itens.append(f"{divididos} {'trilho' if studs else 'pente'}{pl} dividido{pl} em "
                         "trechos")
        det.avisos.append(f"Aberturas: {' e '.join(itens)}.")
    det.avisos += _avisos_linhas(det.pernas_por_linha, dados.n, det.retiradas)
    det.avisos += _aviso_leques(dados, partes, studs)
    return det


def _aviso_leques(dados: DadosDetalhe, partes: int, studs: bool) -> list[str]:
    """Nos leques dos cantos, as pernas da linha 1 de alinhamentos vizinhos ficam a
    2·so·sen(45°/n_c) entre centros. Aviso quando a folga entre elas (ou entre as cabeças dos
    studs, de diâmetro 3Ø) fica abaixo de 2 cm, a passagem do concreto."""
    if dados.diametro or not _cantos_internos(dados):
        return []
    centros = 2.0 * dados.so * math.sin(math.pi / (4.0 * partes))
    peca = 3.0 * dados.phi / 10.0 if studs else dados.phi / 10.0
    minimo = peca + 2.0
    if centros >= minimo - 1e-9:
        return []
    oque = "os conectores" if studs else "as pernas"
    medida = "cabeça de 3Ø" if studs else "Ø"
    return [f"Nos leques dos cantos ({partes} partes), {oque} da linha 1 de alinhamentos "
            f"vizinhos ficam a {_uma_casa(centros)} cm entre centros, menos que "
            f"{_uma_casa(minimo)} cm ({medida} + 2 cm de folga para o concreto): confira a "
            "montagem nos cantos."]


def detalhar_pente(dados: DadosDetalhe) -> Detalhamento:
    """Estribos dobrados em pente (D21 e D22): uma peça por alinhamento radial com todas as
    linhas, ponta, perna, horizontal, perna, ..., ponta."""
    return _detalhar_radial(dados, studs=False)


def detalhar_studs(dados: DadosDetalhe) -> Detalhamento:
    """Conectores tipo stud: um trilho por alinhamento radial do pente (D21), um conector de
    altura h − 2c (+ adicional) por linha; a massa conta só os fustes."""
    return _detalhar_radial(dados, studs=True)


# ---------------------------------------------------------------- estribos fechados (D26, D27)


def _faixas(t0: float, t1: float, k: int, e: float, se: float
            ) -> tuple[float, list[float]] | None:
    """D26: largura externa W do estribo (cm inteiros) e centros das k/2 faixas de uma face, no
    trecho [t0, t1] das faces externas dos estribos (do canto do pilar, ou a c da borda livre).
    As faixas das pontas ficam rentes às pontas do trecho (no canto, a face externa do estribo
    alinhada com a face vizinha do pilar) e as demais igualmente espaçadas entre elas. W parte
    de k eixos igualmente espaçados: W = vão + Øp + 2Ø (e = Øp/2 + Ø, do eixo à face externa),
    para cima; para baixo quando, para cima, as faixas não cabem no trecho ou algum vão entre
    pernas vizinhas passaria de 2d. None quando nenhuma das duas serve (mais eixos)."""
    comp, nb = t1 - t0, k // 2
    bruto = (comp - 2.0 * e) / (k - 1) + 2.0 * e

    def serve(w: float) -> bool:
        if w - 2.0 * e <= TOL or nb * w > comp + 1e-6 or w - 2.0 * e > se + 1e-6:
            return False
        return nb == 1 or (comp - nb * w) / (nb - 1) + 2.0 * e <= se + 1e-6

    w = next((w for w in (float(math.ceil(bruto - 1e-6)), float(math.floor(bruto + 1e-6)))
              if serve(w)), None)
    if w is None:
        return None
    if nb == 1:
        return w, [(t0 + t1) / 2.0]
    passo = (comp - w) / (nb - 1)
    return w, [t0 + w / 2.0 + i * passo for i in range(nb)]


def eixos_fechados(dados: DadosDetalhe) -> list[tuple[_Face, list[Alinhamento]]]:
    """D26: eixos dos porta-estribos de cada face que não é borda livre, perpendiculares à face,
    aos pares (faixas), em número par k_f = máx(par(⌈L_f/se⌉ + 1); par(⌈n·L_f/L⌉)), com L a
    soma dos L_f (as pernas de cada linha se distribuem pelas faces na proporção dos
    comprimentos, com vãos ≤ 2d); se a largura inteira do estribo (_faixas) não deixa os vãos
    ≤ 2d, mais dois eixos. Os eixos de cada faixa ficam a W − Øp − 2Ø um do outro, com W a
    largura externa do estribo em cm inteiros: a largura da planta é a do croqui. As faixas das
    pontas ficam com a face externa do estribo rente à face vizinha do pilar (sem sobressair)
    ou, junto a uma borda livre, a c dela (o eixo a c + Øp/2 + Ø, recuo_fechado, D23). Faces
    sem trecho útil (junto à borda livre) ficam de fora. Cada eixo traz as pernas de todas as
    linhas."""
    dist = dados.distancias
    e = dados.recuo_fechado - dados.cobrimento
    faces = [f for f in _faces(dados.b, dados.h, dados.livres, dados.recuo_fechado)
             if f.nome not in dados.fora and f.comprimento > TOL]
    total = sum(f.comprimento for f in faces)
    saida = []
    for f in faces:
        k = max(_par(math.ceil(f.comprimento / dados.se - 1e-9) + 1),
                _par(math.ceil(dados.n * f.comprimento / total - 1e-9)))
        # trecho das faces externas dos estribos: do canto do pilar, ou a c da borda livre
        t0 = f.t0 - (e if f.inicio_livre else 0.0)
        t1 = f.t1 + (e if f.fim_livre else 0.0)
        faixas = next((r for kk in range(k, k + 21, 2)
                       if (r := _faixas(t0, t1, kk, e, dados.se)) is not None), None)
        if faixas is None:                 # face minúscula: eixos nas pontas do trecho
            faixas = (_arred(t1 - t0), [(t0 + t1) / 2.0])
        w, centros = faixas
        eixos = []
        for tc in centros:
            for t in (tc - (w / 2.0 - e), tc + (w / 2.0 - e)):
                x0, y0 = f.ponto(t)
                eixos.append(Alinhamento(x0, y0, f.ux, f.uy, FACE, f.nome,
                                         _pernas(x0, y0, f.ux, f.uy, dist)))
        saida.append((f, eixos))
    return saida


FOLGA_CANTO = 2.0          # cm: espaço livre entre a faixa do canto e as faixas das faces (D28)


@dataclass
class _FaixaCanto:
    """Faixa de estribos fechados a 45° num canto do pilar voltado para a laje (D28)."""
    x: float                              # canto do pilar
    y: float
    ux: float                             # diagonal, para fora do pilar
    uy: float
    largura: float                        # cm, externa (0 quando não cabe)
    eixos: list[Alinhamento]              # os dois porta-estribos (nenhum quando não cabe)
    trecho: tuple[float, float]           # porta-estribo: de s0 a s1 ao longo da diagonal
    vao: float                            # maior distância entre pernas vizinhas na última
    #                                       linha, junto ao canto (entre as faixas das faces e
    #                                       a do canto, ou dentro dela)
    reentrante: bool = False              # pilar em L (D38): a faixa na bissetriz da quina
    #                                       reentrante (estribos com as pernas sobre as linhas)


def _faixas_canto(dados: DadosDetalhe, eixos: list[tuple[_Face, list[Alinhamento]]],
                  e: float) -> list[_FaixaCanto]:
    """D28 (ENG-2): em cada canto do pilar voltado para a laje (as duas faces vizinhas não são
    borda livre), uma faixa de estribos fechados na diagonal a 45°, com dois porta-estribos
    paralelos à diagonal, a a/2 dela, e um estribo por linha, perpendicular à diagonal, com o
    centro a so + (k − 1)·sr do canto do pilar ao longo dela. A faixa fica fora das faixas das
    faces: a face externa dos estribos e os porta-estribos ficam a FOLGA_CANTO (2 cm livres)
    além dos planos das duas faces do pilar, de modo que só entram as linhas com
    r ≥ a/2 + e + √2·FOLGA_CANTO (e = Øp/2 + Ø, do eixo à face do estribo). Largura externa W
    em cm inteiros, a das faixas das faces vizinhas (a maior) e, se a perna da faixa do canto
    ainda ficar a mais de 2d da perna mais próxima das faixas das faces na última linha
    (NBR 6118 19.5.3.3, Figs. 19.8 e 19.9), a menor largura que fica a ≤ 2d, até o vão entre
    eixos a = W − 2e ≤ 2d e a última linha caber. Porta-estribos retos, duas barras por eixo
    (em cima e embaixo): do primeiro estribo menos o prolongamento (sem chegar a menos de
    FOLGA_CANTO dos planos das faces) ao último estribo mais o prolongamento; não passam pelo
    pilar. Sem faixa quando as pernas das faces vizinhas já ficam a ≤ 2d no canto, na última
    linha (nada a compensar)."""
    dist = dados.distancias
    r_l, se = dist[-1], dados.se
    ext = dados.crit.prolongamento_porta_estribo
    raio_p = dados.crit.phi_porta_estribo / 20.0
    r2 = math.sqrt(2.0)
    por_face = {f.nome: axs for f, axs in eixos}
    larguras = {nome: _arred(math.hypot(axs[1].x0 - axs[0].x0, axs[1].y0 - axs[0].y0) + 2.0 * e)
                for nome, axs in por_face.items() if len(axs) >= 2}
    saida = []
    for c in _cantos_internos(dados):
        axs0, axs1 = por_face.get(c.face0), por_face.get(c.face1)
        if not axs0 or not axs1:
            continue
        ux, uy = math.copysign(1.0, c.x) / r2, math.copysign(1.0, c.y) / r2
        vx, vy = -uy, ux

        def ultima(axs: list[Alinhamento]) -> tuple[float, float]:
            al = min(axs, key=lambda a: math.hypot(a.x0 - c.x, a.y0 - c.y))
            return al.x0 + r_l * al.ux, al.y0 + r_l * al.uy

        vizinhas = [ultima(axs0), ultima(axs1)]

        def vao(w: float) -> float:
            meio = w / 2.0 - e
            pernas = [(c.x + r_l * ux + s * meio * vx, c.y + r_l * uy + s * meio * vy)
                      for s in (1.0, -1.0)]
            return max([2.0 * meio] + [min(math.hypot(px - fx, py - fy) for px, py in pernas)
                                       for fx, fy in vizinhas])

        sem = math.hypot(vizinhas[0][0] - vizinhas[1][0], vizinhas[0][1] - vizinhas[1][1])
        w_min = _arred(2.0 * e + 4.0)
        w_max = float(math.floor(min(2.0 * (r_l - e - r2 * FOLGA_CANTO), se) + 2.0 * e + 1e-6))
        if sem <= se + 1e-6 or w_max < w_min:
            # as pernas das faces já ficam a ≤ 2d no canto (nada a compensar), ou a última
            # linha fica perto demais do pilar para a faixa
            saida.append(_FaixaCanto(c.x, c.y, ux, uy, 0.0, [], (0.0, 0.0), sem))
            continue
        ref = max(larguras.get(c.face0, w_min), larguras.get(c.face1, w_min))
        ref = min(max(ref, w_min), w_max)
        opcoes = [ref + i for i in range(int(w_max - ref) + 1)]
        w = next((w for w in opcoes if vao(w) <= se + 1e-6), min(opcoes, key=vao))
        meio = w / 2.0 - e
        linhas = [(k, r) for k, r in enumerate(dist, start=1)
                  if r >= meio + e + r2 * FOLGA_CANTO - 1e-6]
        als = []
        for s in (1.0, -1.0):
            x0, y0 = c.x + s * meio * vx, c.y + s * meio * vy
            als.append(Alinhamento(x0, y0, ux, uy, CANTO, None,
                                   [Perna(x0 + r * ux, y0 + r * uy, k) for k, r in linhas]))
        s0 = max(meio + raio_p + r2 * FOLGA_CANTO, linhas[0][1] - ext)
        saida.append(_FaixaCanto(c.x, c.y, ux, uy, w, als, (s0, r_l + ext), vao(w)))
    return saida


def _ponta_interna(dados: DadosDetalhe, face: str, x: float, y: float) -> tuple[float, float]:
    """Fim do porta-estribo sem eixo na face oposta: na face oposta do pilar (ou na borda livre,
    que passa por ela) menos o cobrimento."""
    c = dados.cobrimento
    if face == pm.INFERIOR:
        return x, dados.h / 2 - c
    if face == pm.SUPERIOR:
        return x, -dados.h / 2 + c
    if face == pm.DIREITA:
        return -dados.b / 2 + c, y
    return dados.b / 2 - c, y


def detalhar_fechado(dados: DadosDetalhe) -> Detalhamento:
    """Estribos fechados com porta-estribos (D26 e D27), disposição em cruz: em cada faixa (par
    de eixos vizinhos de uma face), um estribo por linha, paralelo à face, com uma perna em cada
    porta-estribo; nos cantos voltados para a laje, uma faixa a 45° (D28, _faixas_canto).
    Estribo: largura externa W em cm inteiros (os eixos saem dela: distância entre eixos =
    W − Ø do porta-estribo − 2Ø, eixos_fechados), altura = h − 2c (+ adicional), ganchos a 135°
    de máx(5Ø; 5 cm), C = 2·(W + altura) + 2·gancho. Porta-estribos: duas barras por eixo (em
    cima e embaixo), contínuas pelo pilar quando a face oposta tem eixo na mesma posição,
    passando do último estribo o prolongamento; sem eixo do outro lado, terminam na face oposta
    do pilar menos o cobrimento; nos cantos, retos, fora do pilar. Pilar circular: pente, com
    aviso."""
    if dados.diametro:
        det = detalhar_pente(dados)
        det.avisos.insert(0, "Pilar circular: estribos fechados com porta-estribos não se "
                             "aplicam; o detalhamento usa o pente, em alinhamentos radiais.")
        return det
    crit, phi = dados.crit, dados.phi
    phi_p = crit.phi_porta_estribo
    dist = dados.distancias
    r_ult = dist[-1]
    ext = crit.prolongamento_porta_estribo
    altura = dados.altura
    gancho = _arred(max(crit.gancho_fechado_fator_phi * phi / 10.0, crit.gancho_fechado_minimo))
    recuo = dados.recuo_fechado
    caixas = _furos_expandidos(dados.furos, recuo)
    eixos = eixos_fechados(dados)
    if not any(axs for _, axs in eixos):
        det = detalhar_pente(dados)
        det.avisos.insert(0, "As faces do pilar junto às bordas livres não deixam trecho para "
                             "as faixas de estribos fechados; o detalhamento usa o pente, "
                             "em alinhamentos radiais.")
        return det

    # estribos: (peça, chave das medidas, faixa)
    estribos: list[tuple[Peca, tuple[float, float, float], tuple[str, int]]] = []
    removidos = 0
    sobra = phi_p / 20.0 + phi / 10.0          # do eixo do porta-estribo à face do estribo
    cantos = _faixas_canto(dados, eixos, sobra)
    # faixas das faces, depois as dos cantos (D28): (face, eixos aos pares, índice do canto)
    grupos = ([(f.nome, axs, None) for f, axs in eixos]
              + [(CANTO, fc.eixos, i) for i, fc in enumerate(cantos)])
    for nome_f, axs, i_canto in grupos:
        mantidas = {id(al): [] for al in axs}
        for faixa in range(len(axs) // 2):
            a, b = axs[2 * faixa], axs[2 * faixa + 1]
            # largura externa inteira: os eixos já saem dela (eixos_fechados, _faixas_canto)
            largura = _arred(math.hypot(b.x0 - a.x0, b.y0 - a.y0) + 2.0 * sobra)
            for pa, pb in zip(a.pernas, b.pernas):
                if (_no_furo(pa.x, pa.y, caixas) or _no_furo(pb.x, pb.y, caixas)
                        or _cruza_furo((pa.x, pa.y), (pb.x, pb.y), caixas)):
                    removidos += 1
                    a.retiradas += 1
                    b.retiradas += 1
                    continue
                mantidas[id(a)].append(pa)
                mantidas[id(b)].append(pb)
                estribos.append((Peca(F_FECHADO, "", [pa, pb], [(pa.x, pa.y), (pb.x, pb.y)],
                                      face=None if i_canto is not None else nome_f,
                                      canto=i_canto),
                                 (largura, altura, gancho),
                                 (nome_f, faixa if i_canto is None else i_canto)))
        for al in axs:
            al.pernas = mantidas[id(al)]

    # porta-estribos: (ponto inicial, final, pernas que sustenta, face)
    barras: list[tuple[tuple[float, float], tuple[float, float], list[Perna], str]] = []
    por_face = {f.nome: axs for f, axs in eixos}
    feitos: set[int] = set()
    alcance = r_ult + ext
    for f, axs in eixos:
        oposta = por_face.get(_OPOSTA[f.nome], [])
        for al in axs:
            if id(al) in feitos:
                continue
            c = f.coordenada(al.x0, al.y0)
            par = next((o for o in oposta
                        if abs(f.coordenada(o.x0, o.y0) - c) <= TOL_EIXO), None)
            if par is not None:
                feitos.add(id(par))
                if f.ty == 0.0:            # faces inferior e superior: barra vertical
                    p, q = (c, -(dados.h / 2 + alcance)), (c, dados.h / 2 + alcance)
                else:
                    p, q = (-(dados.b / 2 + alcance), c), (dados.b / 2 + alcance, c)
                pernas = al.pernas + par.pernas
            else:
                p = (al.x0 + alcance * al.ux, al.y0 + alcance * al.uy)
                q = _ponta_interna(dados, f.nome, al.x0, al.y0)
                pernas = list(al.pernas)
            barras.append((p, q, pernas, f.nome))
    # cantos (D28): barras retas na faixa, fora do pilar, do início ao fim de _FaixaCanto.trecho
    for i, fc in enumerate(cantos):
        s0, s1 = fc.trecho
        for al in fc.eixos:
            barras.append(((al.x0 + s0 * al.ux, al.y0 + s0 * al.uy),
                           (al.x0 + s1 * al.ux, al.y0 + s1 * al.uy), list(al.pernas), i))

    retas: list[Peca] = []
    cortadas = 0
    for p, q, pernas, face in barras:
        if isinstance(face, int):          # barra de uma faixa de canto: face None, canto i
            face, i_canto = None, face
            if not pernas:
                continue                   # faixa sem estribos (todos nas aberturas)
        else:
            i_canto = None
        comp = math.hypot(q[0] - p[0], q[1] - p[1])
        trechos = _cortar(p, q, caixas)
        if trechos != [(0.0, 1.0)]:
            cortadas += 1
        for t0, t1 in trechos:
            a = (p[0] + t0 * (q[0] - p[0]), p[1] + t0 * (q[1] - p[1]))
            b = (p[0] + t1 * (q[0] - p[0]), p[1] + t1 * (q[1] - p[1]))
            if caixas and not any(_sobre(perna, p, q, comp, t0, t1) for perna in pernas):
                continue                   # trecho cortado que não sustenta estribo
            retas.append(Peca(F_RETA, "", [], [a, b], camadas=2, face=face, canto=i_canto))

    # posições: estribos (mais peças primeiro), depois porta-estribos (mais barras primeiro)
    grupos_e: dict[tuple[float, float, float], list] = {}
    for peca, chave, faixa in estribos:
        grupos_e.setdefault(chave, []).append((peca, faixa))
    # porta-estribos por comprimento, os dos cantos (D28) à parte das faces
    grupos_r: dict[tuple[float, bool], list[Peca]] = {}
    for peca in retas:
        a, b = peca.pontos
        grupos_r.setdefault((_arred(math.hypot(b[0] - a[0], b[1] - a[1])),
                             peca.canto is not None), []).append(peca)

    def c_estribo(chave: tuple[float, float, float]) -> float:
        largura, alt, g = chave
        return 2.0 * (largura + alt) + 2.0 * g

    ordem_e = sorted(grupos_e, key=lambda k: (-len(grupos_e[k]), -c_estribo(k), -k[0]))
    ordem_r = sorted(grupos_r, key=lambda k: (k[1], -len(grupos_r[k]), -k[0]))
    posicoes: list[Posicao] = []
    m = dados.n_linhas
    for chave in ordem_e:
        nome = f"N{len(posicoes) + 1}"
        itens = grupos_e[chave]
        for peca, _ in itens:
            peca.posicao = nome
        q, faixas = len(itens), len({faixa for _, faixa in itens})
        conta = f"{faixas}x{m}" if q == faixas * m and faixas > 1 else str(q)
        rotulo = (f"{conta} {nome} Ø{bitola(phi)} C/{_br(dados.sr)} "
                  f"C={_br(c_estribo(chave))}")
        posicoes.append(Posicao(nome, F_FECHADO, phi, q, 2, list(chave), rotulo))
    for chave_r in ordem_r:
        comp = chave_r[0]
        nome = f"N{len(posicoes) + 1}"
        for peca in grupos_r[chave_r]:
            peca.posicao = nome
        k = len(grupos_r[chave_r])
        posicoes.append(Posicao(nome, F_RETA, phi_p, 2 * k, 0, [comp],
                                f"{k}x2 {nome} Ø{bitola(phi_p)} C={_br(comp)} (porta-estribo)"))
    pecas = [p for p, _, _ in estribos] + retas
    pecas.sort(key=lambda p: int(p.posicao[1:]))

    # n_detalhado: pernas das faces, que existem em todas as linhas; as faixas dos cantos
    # (D28) somam pernas só nas linhas em que cabem
    faces_als = [al for _, axs in eixos for al in axs]
    alinhamentos = faces_als + [al for fc in cantos for al in fc.eixos]
    n_det = len(faces_als)
    esp = [math.hypot(b.x0 - a.x0, b.y0 - a.y0)
           for _, axs in eixos for a, b in zip(axs, axs[1:])]
    faces_max = max(esp) if esp else None
    ultima = faces_max or 0.0
    avisos = []
    for fc in cantos:
        ultima = max(ultima, fc.vao)
    falhas = [fc for fc in cantos if fc.vao > dados.se + 1e-6]
    if falhas:
        pior = max(fc.vao for fc in falhas)
        avisos.append(f"Nos cantos do pilar, mesmo com as faixas a 45°, a distância "
                      f"entre pernas vizinhas na última linha chega a {_uma_casa(pior)} cm > "
                      f"2d = {_br(dados.se)} cm (Figs. 19.8 e 19.9): a faixa do canto não "
                      "cabe mais larga sem encostar nas faixas das faces. Confira, ou use o "
                      "detalhamento em pente (página Critérios).")
    det = Detalhamento(
        pilar=dados.pilar, estilo=FECHADO, tipo=dados.tipo, phi=phi, so=dados.so, sr=dados.sr,
        se=dados.se, n_linhas=m, d=dados.d, h=dados.h_laje, cobrimento=dados.cobrimento,
        n_calculo=dados.n, n_detalhado=n_det, espacamento_faces=faces_max,
        espacamento_ultima=ultima, alinhamentos=alinhamentos, pecas=pecas, posicoes=posicoes,
        avisos=avisos, altura=altura, gancho=gancho, phi_porta=phi_p, delta=recuo,
        prolongamento=ext, faixas_canto=cantos)
    if n_det < dados.n:
        det.avisos.append(f"Só {n_det} pernas por linha cabem nas faces do pilar, menos que as "
                          f"{dados.n} barras por contorno do cálculo (τRd3).")
    if removidos or cortadas:
        itens = []
        if removidos:
            pl = "s" if removidos > 1 else ""
            itens.append(f"{removidos} estribo{pl} retirado{pl} (com perna dentro da abertura "
                         f"acrescida de c + Øp/2 + Ø = {_br(recuo)} cm em volta, ou "
                         "atravessando-a)")
        if cortadas:
            pl, v = ("s", "m") if cortadas > 1 else ("", "")
            itens.append(f"{cortadas} eixo{pl} de porta-estribos cortado{pl} onde cruza{v} a "
                         "abertura")
        det.avisos.append(f"Aberturas: {' e '.join(itens)}.")
    det.avisos += _avisos_linhas(det.pernas_por_linha, dados.n, det.retiradas)
    return det


def _sobre(perna: Perna, p: tuple[float, float], q: tuple[float, float], comp: float,
           t0: float, t1: float) -> bool:
    """A perna fica no trecho [t0, t1] da barra p→q?"""
    if comp <= TOL:
        return False
    t = ((perna.x - p[0]) * (q[0] - p[0]) + (perna.y - p[1]) * (q[1] - p[1])) / comp ** 2
    folga = 0.5 / comp
    return t0 - folga <= t <= t1 + folga


# ---------------------------------------------------------------- pilar em L (D37, D38)
#
# O L é detalhado pela seção real (geometria.SecaoL.vertices, origem no CG), com as mesmas
# regras do retângulo em cada face e nas 5 quinas convexas; na quina reentrante, um alinhamento
# (pente, studs) ou uma faixa de estribos (fechado) na bissetriz. O L degenerado (tx = bx ou
# ty = hy) vai pelo caminho do retângulo (DadosDetalhe.vertices None).

_LADO_NORMAL = {(0, -1): pm.INFERIOR, (1, 0): pm.DIREITA, (0, 1): pm.SUPERIOR,
                (-1, 0): pm.ESQUERDA}
PONTA, REENTRANCIA = "(ponta da aba)", "(reentrância)"


def _lado(face: str | None) -> str | None:
    """Lado para o qual a face olha: "superior (reentrância)" → "superior" (no retângulo, a
    própria face)."""
    return face.split(" ")[0] if face else face


def nome_face(face: str) -> str:
    """Nome da face nos textos: "inferior", "direita (ponta da aba)", "superior (reentrância)"."""
    return NOME_FACE.get(face, face)


@dataclass(frozen=True)
class _FaceL:
    """Face real do L: do vértice (x0, y0), no sentido anti-horário, ao longo de (ux, uy), com a
    normal (nx, ny) para fora; t de t0 a t1 é o trecho útil (recuado δ nas pontas junto a uma
    borda livre). nome: o lado ("inferior"...) nas faces que ocupam um lado inteiro do
    envolvente, «lado (ponta da aba)» e «lado (reentrância)» nas demais."""
    nome: str
    x0: float
    y0: float
    ux: float
    uy: float
    nx: float
    ny: float
    comprimento: float
    t0: float
    t1: float
    inicio_livre: bool
    fim_livre: bool
    inicio_reentrante: bool
    fim_reentrante: bool
    livre: bool

    def ponto(self, t: float) -> tuple[float, float]:
        return self.x0 + t * self.ux, self.y0 + t * self.uy

    @property
    def reentrante(self) -> bool:
        return self.inicio_reentrante or self.fim_reentrante

    def da_quina(self, a: float) -> float:
        """t do ponto a `a` da quina reentrante (só nas faces da reentrância)."""
        return a if self.inicio_reentrante else self.comprimento - a

    @property
    def para_fora_da_quina(self) -> tuple[float, float]:
        """Direção ao longo da face, saindo da quina reentrante."""
        return (self.ux, self.uy) if self.inicio_reentrante else (-self.ux, -self.uy)


@dataclass(frozen=True)
class _Reentrante:
    """Quina reentrante do L e a bissetriz (ux, uy), para fora do pilar."""
    x: float
    y: float
    ux: float
    uy: float


def _geometria_l(vertices: list[tuple[float, float]], livres: frozenset[str], delta: float
                 ) -> tuple[list[_FaceL], dict[int, _Canto], _Reentrante, int]:
    """Faces do L (na ordem dos vértices), quinas convexas voltadas para a laje (índice do
    vértice → _Canto), a quina reentrante e o índice do vértice dela (a primeira, no U e no T:
    todas em _geometria_reentrancias)."""
    faces, cantos, quinas = _geometria_reentrancias(vertices, livres, delta)
    i = min(quinas)
    return faces, cantos, quinas[i], i


def _geometria_reentrancias(vertices: list[tuple[float, float]], livres: frozenset[str],
                            delta: float
                            ) -> tuple[list[_FaceL], dict[int, _Canto], dict[int, _Reentrante]]:
    """Faces da seção (na ordem dos vértices), quinas convexas voltadas para a laje (índice do
    vértice → _Canto) e as quinas reentrantes (índice do vértice → _Reentrante): uma no L, duas
    no U e no T (Estructo P.6d8, D-493). Nomes repetidos de face ganham o lado do pilar, como em
    geometria.SecaoPoligonal.faces."""
    v, n = vertices, len(vertices)
    xs, ys = [x for x, _ in v], [y for _, y in v]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    brutas = []
    for i in range(n):
        (xa, ya), (xb, yb) = v[i], v[(i + 1) % n]
        comp = math.hypot(xb - xa, yb - ya)
        ux, uy = (xb - xa) / comp, (yb - ya) / comp
        nx, ny = uy + 0.0, -ux + 0.0
        lado = _LADO_NORMAL[(round(nx), round(ny))]
        plano = {pm.ESQUERDA: abs(xa - x0), pm.DIREITA: abs(xa - x1), pm.INFERIOR: abs(ya - y0),
                 pm.SUPERIOR: abs(ya - y1)}[lado] < 1e-7
        cheia = abs(comp - ((y1 - y0) if lado in (pm.ESQUERDA, pm.DIREITA) else (x1 - x0))) < 1e-7
        nome = lado if plano and cheia else f"{lado} {PONTA if plano else REENTRANCIA}"
        brutas.append([nome, xa, ya, ux, uy, nx, ny, comp])
    nomes = [b[0] for b in brutas]
    for b in brutas:
        if nomes.count(b[0]) > 1:
            mx, my = b[1] + b[3] * b[7] / 2.0, b[2] + b[4] * b[7] / 2.0
            vertical = abs(b[3]) < 0.5
            b[0] += ((" em cima" if my > 0.0 else " embaixo") if vertical
                     else (" à direita" if mx > 0.0 else " à esquerda"))
    reflexos = [i for i in range(n)
                if brutas[i - 1][3] * brutas[i][4] - brutas[i - 1][4] * brutas[i][3] < 0.0]
    livre = [b[0] in livres for b in brutas]
    faces = []
    for i, (nome, xa, ya, ux, uy, nx, ny, comp) in enumerate(brutas):
        li, lf = livre[i - 1], livre[(i + 1) % n]
        faces.append(_FaceL(nome, xa, ya, ux, uy, nx, ny, comp, delta if li else 0.0,
                            comp - (delta if lf else 0.0), li, lf, i in reflexos,
                            (i + 1) % n in reflexos, livre[i]))
    cantos = {}
    for i in range(n):
        if i in reflexos:
            continue
        f0, f1 = faces[i - 1], faces[i]
        if f0.livre or f1.livre:
            continue
        cantos[i] = _Canto(v[i][0], v[i][1], f0.nome, f1.nome,
                           math.degrees(math.atan2(f0.ny, f0.nx)))
    quinas = {}
    for reflexo in reflexos:
        f0, f1 = faces[reflexo - 1], faces[reflexo]
        bx_, by_ = f0.nx + f1.nx, f0.ny + f1.ny
        m = math.hypot(bx_, by_)
        quinas[reflexo] = _Reentrante(v[reflexo][0], v[reflexo][1], bx_ / m, by_ / m)
    return faces, cantos, quinas


def _dist_l(x: float, y: float, vertices: list[tuple[float, float]]) -> float:
    """Distância do ponto à seção real (às faces)."""
    n = len(vertices)
    return min(geo._dist_segmento(x, y, vertices[k], vertices[(k + 1) % n]) for k in range(n))


def dentro_da_secao(x: float, y: float, vertices: list[tuple[float, float]]) -> bool:
    """O ponto está dentro da seção (estritamente; a face não conta)?"""
    if _dist_l(x, y, vertices) < 1e-7:
        return False
    dentro = False
    n = len(vertices)
    for k in range(n):
        (xa, ya), (xb, yb) = vertices[k], vertices[(k + 1) % n]
        if (ya > y) != (yb > y) and x < xa + (y - ya) * (xb - xa) / (yb - ya):
            dentro = not dentro
    return dentro


def _na_bissetriz(vertices, q: _Reentrante, s: float) -> float:
    """λ do ponto da bissetriz a s da seção (a quina da linha a s da face): √2·s enquanto a
    linha tem canto vivo na bissetriz; além da reentrância, o ponto a s das quinas vizinhas."""
    lo, hi = s, math.sqrt(2.0) * s + 1e-9
    for _ in range(80):
        meio = (lo + hi) / 2.0
        if _dist_l(q.x + meio * q.ux, q.y + meio * q.uy, vertices) < s:
            lo = meio
        else:
            hi = meio
    return hi


def _cadeias_linha(vertices, livres, r: float):
    """A linha a r da face real (geometria.contorno_secao) em cadeias de peças encadeadas:
    [(peças, fechada)]."""
    pecas = list(geo.contorno_secao(vertices, r, livres).pecas)
    resto = pecas[:]
    saida = []

    def junto(a, b) -> bool:
        return math.hypot(a[0] - b[0], a[1] - b[1]) < 1e-5

    while resto:
        primeira = next((p for p in resto if not any(junto(p.ponto(0.0), q.ponto(1.0))
                                                     for q in resto if q is not p)), resto[0])
        cadeia = [primeira]
        resto.remove(primeira)
        while True:
            seguinte = next((q for q in resto if junto(cadeia[-1].ponto(1.0), q.ponto(0.0))),
                            None)
            if seguinte is None:
                break
            cadeia.append(seguinte)
            resto.remove(seguinte)
        saida.append((cadeia, junto(cadeia[-1].ponto(1.0), cadeia[0].ponto(0.0))))
    return saida


def _projetar(peca, x: float, y: float) -> tuple[float, float]:
    """(distância, t) do ponto mais próximo da peça (segmento ou arco)."""
    if isinstance(peca, geo.Segmento):
        vx, vy = peca.x1 - peca.x0, peca.y1 - peca.y0
        c2 = vx * vx + vy * vy
        t = 0.0 if c2 < TOL else max(0.0, min(1.0, ((x - peca.x0) * vx + (y - peca.y0) * vy) / c2))
    else:
        t = geo._no_arco(peca, math.atan2(y - peca.cy, x - peca.cx))
        if t is None:
            d0 = math.dist((x, y), peca.ponto(0.0))
            d1 = math.dist((x, y), peca.ponto(1.0))
            t = 0.0 if d0 <= d1 else 1.0
    px, py = peca.ponto(t)
    return math.hypot(x - px, y - py), t


def vao_ultima_linha(vertices, livres, r: float, pontos: list[tuple[float, float]]) -> float:
    """Maior distância, medida ao longo da linha a r da face real, entre pernas vizinhas (as
    pernas são projetadas na linha); nas cadeias abertas (borda livre), sem as pontas. É o
    espaçamento tangencial das Figs. 19.8 e 19.9 na última linha."""
    cadeias = _cadeias_linha(vertices, livres, r)
    acum = []
    for cadeia, _ in cadeias:
        c, soma = [], 0.0
        for p in cadeia:
            c.append(soma)
            soma += p.comprimento
        acum.append((c, soma))
    params: list[list[float]] = [[] for _ in cadeias]
    for x, y in pontos:
        melhor = None
        for i, (cadeia, _) in enumerate(cadeias):
            for j, p in enumerate(cadeia):
                d, t = _projetar(p, x, y)
                if melhor is None or d < melhor[0]:
                    melhor = (d, i, acum[i][0][j] + t * p.comprimento)
        if melhor is not None:
            params[melhor[1]].append(melhor[2])
    maior = 0.0
    for (cadeia, fechada), ps, (_, total) in zip(cadeias, params, acum):
        ps.sort()
        vaos = [b - a for a, b in zip(ps, ps[1:])]
        if fechada and ps:
            vaos.append(total - ps[-1] + ps[0])
        maior = max([maior] + vaos)
    return maior


def _bocas(vertices) -> list[tuple]:
    """Bocas de U (Estructo P.6d8, D-493): reentrância fechada por uma aresta do polígono
    circunscrito paralela a x ou a y. (xm, ym, nx, ny, meia largura, xf, yf, quinas): o meio da
    aresta, a normal para fora, a metade do vão entre as abas, o meio do fundo da boca e as quinas
    reentrantes dela. No L e no T as arestas são diagonais: nenhuma."""
    saida = []
    for a, b, cadeia in geo.SecaoPoligonal(tuple(vertices)).regioes_reentrancia():
        dx, dy = b[0] - a[0], b[1] - a[1]
        comp = math.hypot(dx, dy)
        if min(abs(dx), abs(dy)) > 1e-7 or comp < 1e-7:
            continue
        xm, ym, nx, ny = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0, dy / comp + 0.0, -dx / comp + 0.0
        fundo, _ = _raio_l(vertices, xm, ym, -nx, -ny)
        saida.append((xm, ym, nx, ny, comp / 2.0, xm - fundo * nx, ym - fundo * ny,
                      [q for q in cadeia]))
    return saida


def _na_linha(vertices, x0: float, y0: float, ux: float, uy: float, r: float) -> float | None:
    """Distância t ao longo do raio (x0, y0) + t·(ux, uy), para fora da boca, do ponto da linha a r
    da seção (a distância à seção cresce ao longo do raio); None se o ponto de partida já fica a
    r ou mais (a linha passa por dentro da boca)."""
    if _dist_l(x0, y0, vertices) >= r - 1e-9:
        return None
    xs, ys = [x for x, _ in vertices], [y for _, y in vertices]
    lo, hi = 0.0, 2.0 * r + 1.0 + (max(xs) - min(xs)) + (max(ys) - min(ys))
    for _ in range(80):
        meio = (lo + hi) / 2.0
        if _dist_l(x0 + meio * ux, y0 + meio * uy, vertices) < r:
            lo = meio
        else:
            hi = meio
    return hi


def _cruzamento(a: Alinhamento, b: Alinhamento,
                margem: float = 0.0) -> tuple[float, float] | None:
    """(ta, tb): distâncias, a partir das origens, do cruzamento dos dois alinhamentos (até a
    última perna de cada um mais a margem), ou None."""
    if not a.pernas or not b.pernas:
        return None
    la = math.hypot(a.pernas[-1].x - a.x0, a.pernas[-1].y - a.y0)
    lb = math.hypot(b.pernas[-1].x - b.x0, b.pernas[-1].y - b.y0)
    den = a.ux * b.uy - a.uy * b.ux
    if abs(den) < 1e-9:
        return None
    qx, qy = b.x0 - a.x0, b.y0 - a.y0
    ta, tb = (qx * b.uy - qy * b.ux) / den, (qx * a.uy - qy * a.ux) / den
    if 1e-6 < ta <= la + margem + 1e-6 and 1e-6 < tb <= lb + margem + 1e-6:
        return ta, tb
    return None


def _alinhamentos_l(dados: DadosDetalhe, studs: bool):
    """D38, pente e studs: alinhamentos radiais do L, com as pernas (antes das aberturas).

    - Faces que não são borda livre: como a D21 (alinhamentos nas pontas e igualmente
      espaçados, vãos ≤ s = mín(2d; (π/2)·2d/n_c)); nas 5 quinas convexas voltadas para a laje,
      leques de n_c partes (arco na última linha ≤ 2d).
    - Quina reentrante: um alinhamento na bissetriz, com a perna da linha k na quina da linha
      (a √2·sk da quina reentrante). Nas duas faces da reentrância, os alinhamentos ficam a
      a = i·L/v da quina (a ponta na quina é o da bissetriz) e são truncados na bissetriz: a
      perna da linha k só existe se a − sk ≥ Ø + 2 cm (studs: 3Ø + 2 cm), a folga da D21 até
      a perna da bissetriz; os pentes não se cruzam. Se, na última linha, a primeira perna da
      face ficar a mais de 2d da perna da bissetriz, a face ganha alinhamentos.
    - n_c aumenta de 1 em todas as quinas enquanto alguma linha tiver menos pernas que o
      cálculo (τRd3).
    Devolve (alinhamentos, n_c, s, maior vão numa face, contagem por linha)."""
    v = dados.vertices
    dist = dados.distancias
    r_ult, n, se = dist[-1], dados.n, dados.se
    faces, cantos, quinas = _geometria_reentrancias(v, dados.livres, dados.delta)
    folga = (3.0 if studs else 1.0) * dados.phi / 10.0 + 2.0
    lam = {i: [_na_bissetriz(v, q, r) for r in dist] for i, q in quinas.items()}
    n_v = len(v)
    bocas = _bocas(v)

    def pontas_reentrantes(face: _FaceL):
        """(quina, direção ao longo da face saindo dela) de cada ponta reentrante da face."""
        i = faces.index(face)
        saida = []
        if face.inicio_reentrante:
            saida.append((quinas[i], (face.ux, face.uy)))
        if face.fim_reentrante:
            saida.append((quinas[(i + 1) % n_v], (-face.ux, -face.uy)))
        return saida

    def pernas(x0, y0, ux, uy, face: _FaceL | None) -> list[Perna]:
        saida = []
        pontas = pontas_reentrantes(face) if face is not None and face.reentrante else []
        for k, r in enumerate(dist, start=1):
            x, y = x0 + r * ux, y0 + r * uy
            if any((x - q.x) * ax + (y - q.y) * ay - ((x - q.x) * face.nx + (y - q.y) * face.ny)
                   < folga - 1e-9 for q, (ax, ay) in pontas):
                break
            if _dist_l(x, y, v) < r - 1e-6:
                break
            saida.append(Perna(x, y, k))
        return saida

    def posicoes(f: _FaceL, s: float) -> list[float]:
        if not f.reentrante:
            vaos = _segmentos_face(f.t1 - f.t0, s)
            if vaos == 0:
                return [f.t1 if f.inicio_livre else f.t0]
            return [f.t0 + i * (f.t1 - f.t0) / vaos for i in range(vaos + 1)]
        comp = f.comprimento
        ambas = f.inicio_reentrante and f.fim_reentrante      # fundo da boca do U (P.6d8)
        vaos = _segmentos_face(comp, s)
        while True:
            dists = [i * comp / vaos for i in range(1, vaos + (0 if ambas else 1))]
            uteis = [a for a in dists if a >= r_ult + folga - 1e-9
                     and (not ambas or comp - a >= r_ult + folga - 1e-9)]
            if not uteis or uteis[0] - r_ult <= se + 1e-6 or vaos >= 200:
                break
            vaos += 1
        return [f.da_quina(a) for a in dists]

    def montar(partes: int):
        s = min(se, (math.pi / 2.0) * 2.0 * dados.d / partes)
        als: list[Alinhamento] = []
        vaos_faces = []
        for i, f in enumerate(faces):
            if not f.livre:
                ts = posicoes(f, s)
                if len(ts) > 1:
                    vaos_faces.append(max(abs(b - a) for a, b in zip(ts, ts[1:])))
                for t in ts:
                    x0, y0 = f.ponto(t)
                    ps = pernas(x0, y0, f.nx, f.ny, f)
                    if ps:
                        als.append(Alinhamento(x0, y0, f.nx, f.ny, FACE, f.nome, ps))
            j = (i + 1) % len(faces)
            if j in cantos:
                c = cantos[j]
                for k in range(1, partes):
                    a = math.radians(c.a0 + 90.0 * k / partes)
                    ux, uy = math.cos(a), math.sin(a)
                    ps = pernas(c.x, c.y, ux, uy, None)
                    if ps:
                        als.append(Alinhamento(c.x, c.y, ux, uy, CANTO, None, ps))
            if j in quinas:
                quina = quinas[j]
                ps = []
                for k, (lm, r) in enumerate(zip(lam[j], dist), start=1):
                    x, y = quina.x + lm * quina.ux, quina.y + lm * quina.uy
                    if _dist_l(x, y, v) < r - 1e-6:      # boca estreita do U: a outra aba perto
                        break
                    ps.append(Perna(x, y, k))
                if ps:
                    als.append(Alinhamento(quina.x, quina.y, quina.ux, quina.uy, CANTO, None, ps))
        for _, _, nx_, ny_, _, xm, ym, _ in bocas:
            # U (P.6d8): um alinhamento no meio da boca, do fundo para fora, com uma perna em cada
            # linha (dentro da boca, a s do fundo; fora, onde a linha cruza o eixo da boca); sai o
            # alinhamento da face do fundo que caía no mesmo lugar
            als = [al for al in als if al.origem != FACE or math.hypot(al.x0 - xm, al.y0 - ym) >= folga]
            ps = [Perna(xm + t * nx_, ym + t * ny_, k) for k, r in enumerate(dist, start=1)
                  if (t := _na_linha(v, xm, ym, nx_, ny_, r)) is not None]
            if ps:
                als.append(Alinhamento(xm, ym, nx_, ny_, CANTO, None, ps))
        if bocas:
            # os leques das quinas da boca cruzam o alinhamento do meio e os da outra aba: cada raio
            # para antes do cruzamento, com a folga entre pernas (D21)
            fixos = als[-len(bocas):]
            for al in als:
                if al.origem != CANTO or al in fixos:
                    continue
                for outro in als:
                    if outro is al or (abs(outro.x0 - al.x0) < 1e-7 and abs(outro.y0 - al.y0) < 1e-7):
                        continue
                    c = _cruzamento(al, outro, 2.0 * folga)
                    if c is not None:
                        fim = (outro.pernas[-1].x + folga * outro.ux, outro.pernas[-1].y + folga * outro.uy)
                        al.pernas = [p for p in al.pernas
                                     if math.hypot(p.x - al.x0, p.y - al.y0) < c[0]
                                     and geo._dist_segmento(p.x, p.y, (outro.x0, outro.y0), fim)
                                     >= folga - 1e-9]
        als = [al for al in als if al.pernas]
        conta = [0] * len(dist)
        for al in als:
            for p in al.pernas:
                conta[p.linha - 1] += 1
        return als, s, max(vaos_faces) if vaos_faces else None, conta

    partes = max(1, math.ceil((math.pi / 2.0) * r_ult / se - 1e-9))
    while True:
        als, s, vao_face, conta = montar(partes)
        if min(conta) >= n or partes >= 60:
            break
        partes += 1
    return als, partes, s, vao_face, conta


def _detalhar_radial_l(dados: DadosDetalhe, studs: bool) -> Detalhamento:
    """Pente e studs do pilar em L (D38): _alinhamentos_l, peças e posições como no
    retângulo; no alinhamento da bissetriz, o vão entre pernas é √2·sr (horizontal do pente
    √2·sr + Ø; trilho com o seu espaçamento), e as peças iguais formam uma posição."""
    crit, phi = dados.crit, dados.phi
    als, partes, s, vao_face, conta = _alinhamentos_l(dados, studs)
    n_det = min(conta)
    caixas = _furos_expandidos(dados.furos, dados.delta)
    forma = F_TRILHO if studs else F_PENTE
    ultima = vao_ultima_linha(dados.vertices, dados.livres, dados.distancias[-1],
                              [(al.pernas[-1].x, al.pernas[-1].y) for al in als
                               if al.pernas and al.pernas[-1].linha == dados.n_linhas])
    pecas: list[Peca] = []
    divididos = 0
    for al in als:
        trechos = _trechos(al, caixas)
        divididos += len(trechos) > 1
        for trecho in trechos:
            pecas.append(Peca(forma, "", trecho, [(trecho[0].x, trecho[0].y),
                                                  (trecho[-1].x, trecho[-1].y)]))
    altura = dados.altura
    horizontal = _arred(dados.sr + phi / 10.0)
    ponta = _arred(max(crit.ponta_fator_phi * phi / 10.0, crit.ponta_minima))

    def segmentos(p: Peca) -> tuple[float, ...]:
        vaos = [math.hypot(b.x - a.x, b.y - a.y) for a, b in zip(p.pernas, p.pernas[1:])]
        if studs:
            if all(abs(vv - dados.sr) < 1e-6 for vv in vaos):
                return (altura,)
            return (altura, *[round(vv, 1) for vv in vaos])
        meio = [altura]
        for vv in vaos:
            meio += [horizontal if abs(vv - dados.sr) < 1e-6 else _arred(vv + phi / 10.0),
                     altura]
        return (ponta, *meio, ponta)

    grupos: dict[tuple[float, ...], list[Peca]] = {}
    for p in pecas:
        grupos.setdefault(segmentos(p), []).append(p)
    ordem = sorted(grupos, key=lambda g: (-len(grupos[g]), -sum(g), -len(grupos[g][0].pernas)))
    posicoes = []
    for i, g in enumerate(ordem, start=1):
        nome = f"{'T' if studs else 'N'}{i}"
        q = len(grupos[g])
        j = len(grupos[g][0].pernas)
        for p in grupos[g]:
            p.posicao = nome
        if studs:
            extra = (" C/" + "-".join(_br(x, 1) for x in sorted(set(g[1:])))) if len(g) > 1 else ""
            rotulo = (f"{q} {nome} · {j} conector{'es' if j != 1 else ''} Ø{bitola(phi)} "
                      f"h={_br(altura)}{extra}")
        else:
            rotulo = f"{q} {nome} Ø{bitola(phi)} C={_br(sum(g))}"
        posicoes.append(Posicao(nome, forma, phi, q, j, list(g), rotulo))
    pecas.sort(key=lambda p: int(p.posicao[1:]))
    det = Detalhamento(
        pilar=dados.pilar, estilo=STUDS if studs else PENTE, tipo=dados.tipo, phi=phi,
        so=dados.so, sr=dados.sr, se=dados.se, n_linhas=dados.n_linhas, d=dados.d,
        h=dados.h_laje, cobrimento=dados.cobrimento, n_calculo=dados.n, n_detalhado=n_det,
        espacamento_faces=vao_face, espacamento_ultima=ultima, alinhamentos=als, pecas=pecas,
        posicoes=posicoes, avisos=[], altura=altura,
        ponta=None if studs else ponta, horizontal=None if studs else horizontal,
        delta=dados.delta, partes_canto=partes, espacamento_c1=s)
    if n_det < dados.n:
        det.avisos.append(f"Só {n_det} pernas na linha mais pobre do pilar, menos que as {dados.n} "
                          "barras por contorno do cálculo (τRd3).")
    if ultima > dados.se + 1e-6:
        det.avisos.append(f"Na última linha, a distância entre pernas vizinhas chega a "
                          f"{_uma_casa(ultima)} cm > 2d = {_br(dados.se)} cm (Figs. 19.8 e "
                          "19.9), junto à reentrância do pilar: confira.")
    if det.retiradas or divididos:
        itens = []
        k = det.retiradas
        if k:
            pl = "s" if k > 1 else ""
            oque = (f"conector{'es' if k > 1 else ''} retirado{pl}" if studs
                    else f"perna{pl} retirada{pl}")
            itens.append(f"{k} {oque} (dentro da abertura acrescida de c + Ø/2 = "
                         f"{_br(dados.delta)} cm em volta)")
        if divididos:
            pl = "s" if divididos > 1 else ""
            itens.append(f"{divididos} {'trilho' if studs else 'pente'}{pl} dividido{pl} em "
                         "trechos")
        det.avisos.append(f"Aberturas: {' e '.join(itens)}.")
    det.avisos += _avisos_linhas(det.pernas_por_linha, dados.n, det.retiradas)
    centros = 2.0 * dados.so * math.sin(math.pi / (4.0 * partes))
    minimo = (3.0 * phi / 10.0 if studs else phi / 10.0) + 2.0
    if partes > 1 and centros < minimo - 1e-9:
        det.avisos.append(
            f"Nos leques das quinas ({partes} partes), {'os conectores' if studs else 'as pernas'}"
            f" da linha 1 de alinhamentos vizinhos ficam a {_uma_casa(centros)} cm entre centros, "
            f"menos que {_uma_casa(minimo)} cm: confira a montagem nas quinas.")
    return det


# ----- estribos fechados no L


def _sw(fc: _FaixaCanto, x: float, y: float) -> tuple[float, float]:
    """Coordenadas (ao longo da faixa, através dela) de um ponto, a partir da quina."""
    dx, dy = x - fc.x, y - fc.y
    return dx * fc.ux + dy * fc.uy, -dx * fc.uy + dy * fc.ux


def _zona(fc: _FaixaCanto) -> _Caixa:
    """Região ocupada pela faixa da bissetriz (estribos e porta-estribos), em coordenadas _sw,
    acrescida de FOLGA_CANTO (2 cm livres) em volta."""
    s0, s1 = fc.trecho
    meia = fc.largura / 2.0 + FOLGA_CANTO
    return s0 - FOLGA_CANTO, -meia, s1 + FOLGA_CANTO, meia


def _invade(fc: _FaixaCanto | None, p, q) -> tuple[float, float] | None:
    """Trecho (t0, t1) do segmento p→q dentro da zona da faixa da bissetriz, ou None."""
    if fc is None or not fc.eixos:
        return None
    return _corte(_sw(fc, *p), _sw(fc, *q), _zona(fc))


def _raio_l(vertices, x: float, y: float, dx: float, dy: float) -> tuple[float, int]:
    """Do ponto (x, y) de uma face, na direção (dx, dy) para dentro do pilar: distância até a
    primeira face atingida e o índice dela."""
    melhor = (math.inf, -1)
    n = len(vertices)
    for k in range(n):
        (xa, ya), (xb, yb) = vertices[k], vertices[(k + 1) % n]
        sx, sy = xb - xa, yb - ya
        den = dx * sy - dy * sx
        if abs(den) < TOL:
            continue
        qx, qy = xa - x, ya - y
        t, u = (qx * sy - qy * sx) / den, (qx * dy - qy * dx) / den
        if t > 1e-6 and -1e-9 <= u <= 1.0 + 1e-9 and t < melhor[0]:
            melhor = (t, k)
    return melhor


def _eixos_faces_l(dados: DadosDetalhe, faces: list[_FaceL], quina: _Reentrante,
                   a0: float, e: float) -> list[tuple[_FaceL, list[Alinhamento]]]:
    """D26 nas faces do L que não são borda livre: eixos aos pares (faixas) com a largura
    inteira W, as faixas das pontas rentes às faces vizinhas (ou a c da borda livre). Nas faces
    da reentrância, o trecho começa a a0 da quina reentrante (a faixa da bissetriz fica antes);
    trecho menor que a menor faixa: face sem faixas. Os eixos somam ao menos n − 2 pernas por
    linha (as 2 da faixa da bissetriz completam n), distribuídas pelas faces na proporção dos
    trechos."""
    dist = dados.distancias
    trechos = []
    for f in faces:
        if f.livre:
            continue
        t0 = f.t0 - (e if f.inicio_livre else 0.0)
        t1 = f.t1 + (e if f.fim_livre else 0.0)
        if f.inicio_reentrante:
            t0 = a0
        if f.fim_reentrante:
            t1 = f.comprimento - a0
        if t1 - t0 < _arred(2.0 * e + 4.0) - 1e-9:
            continue
        trechos.append((f, t0, t1))
    total = sum(t1 - t0 for _, t0, t1 in trechos) or 1.0
    alvo = max(0, dados.n - 2)
    ks = {f.nome: max(_par(math.ceil((t1 - t0 - 2.0 * e) / dados.se - 1e-9) + 1),
                      _par(math.ceil(alvo * (t1 - t0) / total - 1e-9)))
          for f, t0, t1 in trechos}
    while trechos and sum(ks.values()) < alvo:
        f, t0, t1 = max(trechos, key=lambda tr: (tr[2] - tr[1]) / ks[tr[0].nome])
        ks[f.nome] += 2
    saida = []
    for f, t0, t1 in trechos:
        k = ks[f.nome]
        faixas = next((r for kk in range(k, k + 21, 2)
                       if (r := _faixas(t0, t1, kk, e, dados.se)) is not None), None)
        if faixas is None:
            faixas = (_arred(t1 - t0), [(t0 + t1) / 2.0])
        w, centros = faixas
        eixos = []
        for tc in centros:
            for t in (tc - (w / 2.0 - e), tc + (w / 2.0 - e)):
                x0, y0 = f.ponto(t)
                ps = _pernas(x0, y0, f.nx, f.ny, dist)
                # U (P.6d8): na boca, a perna não pode chegar a menos de s da outra aba
                k = next((i for i, q in enumerate(ps) if _dist_l(q.x, q.y, dados.vertices)
                          < dist[i] - 1e-6), len(ps))
                eixos.append(Alinhamento(x0, y0, f.nx, f.ny, FACE, f.nome, ps[:k]))
        saida.append((f, eixos))
    return saida


def _faixa_bissetriz(dados: DadosDetalhe, quina: _Reentrante, largura: float,
                     e: float) -> _FaixaCanto:
    """Faixa da quina reentrante (D38): dois porta-estribos paralelos à bissetriz, a a/2 dela
    (a = W − 2e, vão entre eixos), e um estribo por linha, perpendicular à bissetriz, com as
    pernas sobre a linha (as duas pernas da linha k ficam na quina da linha, uma em cada lado,
    e o centro a λk + a/2 da quina reentrante ao longo da bissetriz, λk = √2·sk enquanto a
    linha tem canto vivo). Porta-estribos retos, duas barras por eixo, da face do pilar (a barra
    encosta nas duas faces da reentrância) ou do primeiro estribo menos o prolongamento, ao
    último estribo mais o prolongamento."""
    dist = dados.distancias
    meio = largura / 2.0 - e
    raio_p = dados.crit.phi_porta_estribo / 20.0
    ext = dados.crit.prolongamento_porta_estribo
    vx, vy = -quina.uy, quina.ux
    rs = [_na_bissetriz(dados.vertices, quina, r) + meio for r in dist]
    # U (P.6d8): na boca estreita, só as linhas cujas duas pernas ficam a s da seção
    for k, (r, s) in enumerate(zip(rs, dist)):
        if any(_dist_l(quina.x + sinal * meio * vx + r * quina.ux, quina.y + sinal * meio * vy
                       + r * quina.uy, dados.vertices) < s - 1e-6 for sinal in (1.0, -1.0)):
            rs = rs[:k]
            break
    if not rs:
        return _FaixaCanto(quina.x, quina.y, quina.ux, quina.uy, 0.0, [], (0.0, 0.0), 0.0,
                           reentrante=True)
    als = []
    for sinal in (1.0, -1.0):
        x0, y0 = quina.x + sinal * meio * vx, quina.y + sinal * meio * vy
        als.append(Alinhamento(x0, y0, quina.ux, quina.uy, CANTO, None,
                               [Perna(x0 + r * quina.ux, y0 + r * quina.uy, k)
                                for k, r in enumerate(rs, start=1)]))
    s0 = max(rs[0] - ext, meio + math.sqrt(2.0) * raio_p)
    return _FaixaCanto(quina.x, quina.y, quina.ux, quina.uy, largura, als, (s0, rs[-1] + ext),
                       2.0 * meio, reentrante=True)


def _faixa_boca(dados: DadosDetalhe, boca, largura: float, e: float) -> _FaixaCanto:
    """U (Estructo P.6d8, D-493): faixa no meio da boca, perpendicular à aresta do polígono
    circunscrito que a fecha, com um estribo por linha que passa por fora da boca (as pernas sobre
    a linha, achadas ao longo de cada eixo); as linhas de dentro da boca ficam com as faces e as
    bissetrizes. Porta-estribos do primeiro estribo menos o prolongamento (sem entrar na boca) ao
    último mais o prolongamento."""
    _, _, nx, ny, _, xm, ym, _ = boca            # do fundo da boca: todas as linhas
    dist = dados.distancias
    meio = largura / 2.0 - e
    ext = dados.crit.prolongamento_porta_estribo
    vx, vy = -ny, nx
    origens = [(xm + sinal * meio * vx, ym + sinal * meio * vy) for sinal in (1.0, -1.0)]
    linhas = []
    for k, r in enumerate(dist, start=1):
        ts = [_na_linha(dados.vertices, x0, y0, nx, ny, r) for x0, y0 in origens]
        if all(t is not None for t in ts):
            linhas.append((k, ts))
    if not linhas:
        return _FaixaCanto(xm, ym, nx, ny, 0.0, [], (0.0, 0.0), 0.0, reentrante=True)
    als = [Alinhamento(x0, y0, nx, ny, CANTO, None,
                       [Perna(x0 + ts[i] * nx, y0 + ts[i] * ny, k) for k, ts in linhas])
           for i, (x0, y0) in enumerate(origens)]
    s0 = max(dados.cobrimento, min(linhas[0][1]) - ext)
    s1 = max(linhas[-1][1]) + ext
    return _FaixaCanto(xm, ym, nx, ny, largura, als, (s0, s1), 2.0 * meio, reentrante=True)


def _faixa_canto_l(dados: DadosDetalhe, c: _Canto, f0: _FaceL, f1: _FaceL,
                   vizinhas: list[tuple[float, float]], ref: float, e: float,
                   teto: float = math.inf) -> _FaixaCanto:
    """D28 numa quina convexa do L, como em _faixas_canto, com a diagonal (n0 + n1)/√2.
    `vizinhas`: as pernas da última linha, de cada lado da quina, mais perto dela (a da faixa
    da face ou, na face da reentrância sem faixas, a da faixa da bissetriz)."""
    dist = dados.distancias
    r_l, se = dist[-1], dados.se
    ext = dados.crit.prolongamento_porta_estribo
    raio_p = dados.crit.phi_porta_estribo / 20.0
    r2 = math.sqrt(2.0)
    ux, uy = (f0.nx + f1.nx) / r2, (f0.ny + f1.ny) / r2
    vx, vy = -uy, ux

    def vao(w: float) -> float:
        meio = w / 2.0 - e
        pernas = [(c.x + r_l * ux + s * meio * vx, c.y + r_l * uy + s * meio * vy)
                  for s in (1.0, -1.0)]
        return max([2.0 * meio] + [min(math.hypot(px - fx, py - fy) for px, py in pernas)
                                   for fx, fy in vizinhas])

    sem = math.hypot(vizinhas[0][0] - vizinhas[1][0], vizinhas[0][1] - vizinhas[1][1])
    w_min = _arred(2.0 * e + 4.0)
    w_max = min(teto, float(math.floor(min(2.0 * (r_l - e - r2 * FOLGA_CANTO), se)
                                       + 2.0 * e + 1e-6)))
    if sem <= se + 1e-6 or w_max < w_min:
        return _FaixaCanto(c.x, c.y, ux, uy, 0.0, [], (0.0, 0.0), sem)
    ref = min(max(ref, w_min), w_max)
    opcoes = [ref + i for i in range(int(w_max - ref) + 1)]
    w = next((w for w in opcoes if vao(w) <= se + 1e-6), min(opcoes, key=vao))
    meio = w / 2.0 - e
    linhas = [(k, r) for k, r in enumerate(dist, start=1)
              if r >= meio + e + r2 * FOLGA_CANTO - 1e-6]
    als = []
    for s in (1.0, -1.0):
        x0, y0 = c.x + s * meio * vx, c.y + s * meio * vy
        als.append(Alinhamento(x0, y0, ux, uy, CANTO, None,
                               [Perna(x0 + r * ux, y0 + r * uy, k) for k, r in linhas]))
    s0 = max(meio + raio_p + r2 * FOLGA_CANTO, linhas[0][1] - ext)
    return _FaixaCanto(c.x, c.y, ux, uy, w, als, (s0, r_l + ext), vao(w))


def _detalhar_fechado_l(dados: DadosDetalhe) -> Detalhamento:
    """Estribos fechados com porta-estribos no pilar em L (D38).

    - Faces: como no retângulo (D26), em cada face real que não é borda livre; nas faces da
      reentrância, as faixas começam a a0 = s_m + √2·(W_b/2 + 2 cm) da quina reentrante, de
      modo que todos os estribos delas ficam a 2 cm livres da faixa da bissetriz.
    - Quina reentrante: uma faixa na bissetriz (_faixa_bissetriz), de largura inteira W_b, a
      das faixas das faces vizinhas limitada à que deixa as duas pernas a ≤ 2d ao longo da
      última linha (2√2·(W_b/2 − e) ≤ 2d).
    - Quinas convexas voltadas para a laje: faixa a 45° (D28); se invadir a faixa da bissetriz
      (reentrância rasa), é estreitada de 1 cm em 1 cm e só sai abaixo da largura mínima.
    - Porta-estribos (cruzamentos): só atravessam o pilar na espessura de uma aba, entre uma
      face externa e uma face da reentrância (contínuos quando as duas têm eixo na mesma
      posição; senão até a face oposta menos o cobrimento); os que correriam ao longo de uma aba
      (das pontas das abas e das faces externas em frente a elas) terminam na face do pilar. Assim
      nenhum porta-estribo cruza outro dentro do pilar. Fora do pilar, os porta-estribos das
      faces param a 2 cm da faixa da bissetriz, e os estribos que perdem o apoio saem."""
    crit, phi = dados.crit, dados.phi
    phi_p = crit.phi_porta_estribo
    dist = dados.distancias
    r_ult = dist[-1]
    ext = crit.prolongamento_porta_estribo
    altura = dados.altura
    gancho = _arred(max(crit.gancho_fechado_fator_phi * phi / 10.0, crit.gancho_fechado_minimo))
    recuo = dados.recuo_fechado
    caixas = _furos_expandidos(dados.furos, recuo)
    v = dados.vertices
    faces, cantos_cv, quinas = _geometria_reentrancias(v, dados.livres, recuo)
    quina = quinas[min(quinas)]
    e = phi_p / 20.0 + phi / 10.0             # do eixo do porta-estribo à face do estribo
    r2 = math.sqrt(2.0)
    w_min = _arred(2.0 * e + 4.0)
    w_bis_max = max(w_min, float(math.floor(dados.se / r2 + 2.0 * e + 1e-6)))

    def larguras(eixos):
        return {f.nome: _arred(math.hypot(axs[1].x0 - axs[0].x0, axs[1].y0 - axs[0].y0) + 2 * e)
                for f, axs in eixos if len(axs) >= 2}

    w_bis = w_bis_max
    for _ in range(2):                      # 1ª passada com a maior; 2ª com a das faces
        a0 = r_ult + r2 * (w_bis / 2.0 + FOLGA_CANTO)
        eixos = _eixos_faces_l(dados, faces, quina, a0, e)
        ls = [w for nome, w in larguras(eixos).items() if REENTRANCIA not in nome]
        w_bis = min(w_bis_max, max([w_min] + ls))
    a0 = r_ult + r2 * (w_bis / 2.0 + FOLGA_CANTO)
    eixos = _eixos_faces_l(dados, faces, quina, a0, e)
    face_por_nome_l = {f.nome: f for f in faces}
    bocas = _bocas(v)
    # U (P.6d8): as quinas do fundo da boca não ganham faixa na bissetriz (as duas se cruzariam
    # dentro dela); a faixa da boca, do fundo para fora, leva todas as linhas
    na_boca = {(round(x, 6), round(y, 6)) for b in bocas for x, y in b[7]}
    bises = [_faixa_bissetriz(dados, q, w_bis, e) for _, q in sorted(quinas.items())
             if (round(q.x, 6), round(q.y, 6)) not in na_boca]
    bises += [_faixa_boca(dados, b, w_bis, e) for b in bocas]
    # T (P.6d8): a quina convexa da mesa fica a poucos cm da bissetriz vizinha, com a faixa a 45°
    # paralela à dela; a da bissetriz estreita até caber a da quina com a largura mínima e 2 cm
    # livres entre as duas (no L as quinas ficam longe e nada muda)
    for k, b in enumerate(bises):
        if not b.eixos or not (b.ux * b.uy):
            continue
        for c in cantos_cv.values():
            f0, f1 = face_por_nome_l[c.face0], face_por_nome_l[c.face1]
            cx_, cy_ = (f0.nx + f1.nx) / r2, (f0.ny + f1.ny) / r2
            if cx_ * b.ux + cy_ * b.uy < 1.0 - 1e-6:
                continue
            dp = abs((c.x - b.x) * b.uy - (c.y - b.y) * b.ux)
            if dp < 1e-6 or b.largura / 2.0 + FOLGA_CANTO + w_min / 2.0 <= dp:
                continue
            wb = max(w_min, float(math.floor(2.0 * (dp - FOLGA_CANTO) - w_min + 1e-6)))
            if wb < b.largura:
                q = _Reentrante(b.x, b.y, b.ux, b.uy)
                bises[k] = b = _faixa_bissetriz(dados, q, wb, e)

    def invade(p, q):
        """Trecho de p→q dentro da faixa de uma bissetriz (a primeira atingida), ou None."""
        cortes = [c for b in bises if (c := _invade(b, p, q)) is not None]
        return min(cortes) if cortes else None

    larg = larguras(eixos)
    por_face = {f.nome: axs for f, axs in eixos}
    face_por_nome = {f.nome: f for f in faces}
    cantos: list[_FaixaCanto] = []
    pernas_bis = [al.pernas[-1] for b in bises for al in b.eixos if al.pernas]
    for c in cantos_cv.values():
        vizinhas = []
        for nome in (c.face0, c.face1):
            axs = por_face.get(nome)
            if axs:
                al = min(axs, key=lambda a: math.hypot(a.x0 - c.x, a.y0 - c.y))
                vizinhas.append((al.x0 + r_ult * al.ux, al.y0 + r_ult * al.uy))
            elif face_por_nome[nome].reentrante and pernas_bis:
                pb = min(pernas_bis, key=lambda q: math.hypot(q.x - c.x, q.y - c.y))
                vizinhas.append((pb.x, pb.y))
        if len(vizinhas) < 2:
            continue
        ref = max(larg.get(c.face0, w_min), larg.get(c.face1, w_min))
        teto = math.inf
        while True:
            fc = _faixa_canto_l(dados, c, face_por_nome[c.face0], face_por_nome[c.face1],
                                vizinhas, ref, e, teto)
            if not fc.eixos:
                break
            s0, s1 = fc.trecho
            meio = fc.largura / 2.0
            vx, vy = -fc.uy, fc.ux
            borda = [(fc.x + s * fc.ux + m * vx, fc.y + s * fc.uy + m * vy)
                     for s, m in ((s0, -meio), (s1, -meio), (s1, meio), (s0, meio))]
            if not any(invade(p, q) for p, q in zip(borda, borda[1:] + borda[:1])):
                break
            # invade a faixa da bissetriz (reentrância rasa): mais estreita, até a menor
            if fc.largura <= w_min:
                fc = _FaixaCanto(c.x, c.y, fc.ux, fc.uy, 0.0, [], (0.0, 0.0), fc.vao)
                break
            teto = fc.largura - 1.0
        cantos.append(fc)
    cantos += bises

    # porta-estribos das faces: pontas (fora do pilar, até onde não invadem a faixa da
    # bissetriz) e o que fazem dentro do pilar
    alcance = r_ult + ext
    fora: dict[int, float] = {}               # eixo → distância da ponta externa à face
    for f, axs in eixos:
        for al in axs:
            p, q = (al.x0, al.y0), (al.x0 + alcance * al.ux, al.y0 + alcance * al.uy)
            corte = invade(p, q)
            fora[id(al)] = alcance if corte is None else max(0.0, corte[0] * alcance)
            livre, _ = _raio_l(v, al.x0, al.y0, al.ux, al.uy)     # U: a outra aba em frente
            if livre < math.inf:
                fora[id(al)] = min(fora[id(al)], max(0.0, livre - dados.cobrimento))
    barras = []                               # (p, q, eixos sustentados, face, canto)
    feitos: set[int] = set()
    sobra = e
    for f, axs in eixos:
        for al in axs:
            if id(al) in feitos:
                continue
            feitos.add(id(al))
            p = (al.x0 + fora[id(al)] * al.ux, al.y0 + fora[id(al)] * al.uy)
            d_in, j = _raio_l(v, al.x0, al.y0, -al.ux, -al.uy)
            oposta = faces[j] if j >= 0 else None
            atravessa = oposta is not None and (f.reentrante or oposta.reentrante)
            if atravessa:
                par = next((o for o in por_face.get(oposta.nome, []) if id(o) not in feitos
                            and abs((o.x0 - al.x0) * al.uy - (o.y0 - al.y0) * al.ux)
                            <= TOL_EIXO and o.ux * al.ux + o.uy * al.uy < -0.5), None)
                if par is not None:
                    feitos.add(id(par))
                    q = (par.x0 + fora[id(par)] * par.ux, par.y0 + fora[id(par)] * par.uy)
                    barras.append((p, q, [al, par], f.nome, None))
                else:
                    c = dados.cobrimento
                    q = (al.x0 - (d_in - c) * al.ux, al.y0 - (d_in - c) * al.uy)
                    barras.append((p, q, [al], f.nome, None))
            else:
                barras.append((p, (al.x0, al.y0), [al], f.nome, None))
    for i, fc in enumerate(cantos):
        s0, s1 = fc.trecho
        for al in fc.eixos:
            barras.append(((al.x0 + s0 * al.ux, al.y0 + s0 * al.uy),
                           (al.x0 + s1 * al.ux, al.y0 + s1 * al.uy), [al], None, i))

    # estribos: fora da faixa da bissetriz, com as duas pernas sobre os porta-estribos; depois
    # as aberturas (D23)
    estribos = []
    removidos = conflitos = 0
    grupos = ([(f.nome, axs, None) for f, axs in eixos]
              + [(CANTO, fc.eixos, i) for i, fc in enumerate(cantos)])
    for nome_f, axs, i_canto in grupos:
        for faixa in range(len(axs) // 2):
            a, b = axs[2 * faixa], axs[2 * faixa + 1]
            manter_a, manter_b = [], []
            for pa, pb in zip(a.pernas, b.pernas):
                ux, uy = (pb.x - pa.x), (pb.y - pa.y)
                comp = math.hypot(ux, uy) or 1.0
                ux, uy = ux / comp, uy / comp
                ponta_a = (pa.x - sobra * ux, pa.y - sobra * uy)
                ponta_b = (pb.x + sobra * ux, pb.y + sobra * uy)
                r = dist[pa.linha - 1]
                if i_canto is None and (invade(ponta_a, ponta_b) is not None
                                        or r > min(fora[id(a)], fora[id(b)]) - phi / 20.0):
                    conflitos += 1
                    continue
                manter_a.append(pa)
                manter_b.append(pb)
            a.pernas, b.pernas = manter_a, manter_b
    # n por linha antes das aberturas: faces e bissetriz (as faixas a 45° só completam)
    conta = [0] * dados.n_linhas
    for al in [al for _, axs in eixos for al in axs] + [al for b in bises for al in b.eixos]:
        for p in al.pernas:
            conta[p.linha - 1] += 1
    ultima = vao_ultima_linha(v, dados.livres, r_ult,
                              [(p.x, p.y) for _, axs in eixos for al in axs for p in al.pernas
                               if p.linha == dados.n_linhas]
                              + [(p.x, p.y) for fc in cantos for al in fc.eixos
                                 for p in al.pernas if p.linha == dados.n_linhas])
    for nome_f, axs, i_canto in grupos:
        mantidas = {id(al): [] for al in axs}
        for faixa in range(len(axs) // 2):
            a, b = axs[2 * faixa], axs[2 * faixa + 1]
            largura = _arred(math.hypot(b.x0 - a.x0, b.y0 - a.y0) + 2.0 * sobra)
            for pa, pb in zip(a.pernas, b.pernas):
                if (_no_furo(pa.x, pa.y, caixas) or _no_furo(pb.x, pb.y, caixas)
                        or _cruza_furo((pa.x, pa.y), (pb.x, pb.y), caixas)):
                    removidos += 1
                    a.retiradas += 1
                    b.retiradas += 1
                    continue
                mantidas[id(a)].append(pa)
                mantidas[id(b)].append(pb)
                estribos.append((Peca(F_FECHADO, "", [pa, pb], [(pa.x, pa.y), (pb.x, pb.y)],
                                      face=None if i_canto is not None else nome_f,
                                      canto=i_canto),
                                 (largura, altura, gancho),
                                 (nome_f, faixa if i_canto is None else i_canto)))
        for al in axs:
            al.pernas = mantidas[id(al)]

    retas: list[Peca] = []
    cortadas = 0
    for p, q, axs, face, i_canto in barras:
        pernas = [pp for al in axs for pp in al.pernas]
        if not pernas:
            continue                           # eixo sem estribos
        comp = math.hypot(q[0] - p[0], q[1] - p[1])
        if comp <= TOL:
            continue
        trechos = _cortar(p, q, caixas)
        if trechos != [(0.0, 1.0)]:
            cortadas += 1
        for t0, t1 in trechos:
            a = (p[0] + t0 * (q[0] - p[0]), p[1] + t0 * (q[1] - p[1]))
            b = (p[0] + t1 * (q[0] - p[0]), p[1] + t1 * (q[1] - p[1]))
            if caixas and not any(_sobre(perna, p, q, comp, t0, t1) for perna in pernas):
                continue
            retas.append(Peca(F_RETA, "", [], [a, b], camadas=2, face=face, canto=i_canto))

    grupos_e: dict[tuple[float, float, float], list] = {}
    for peca, chave, faixa in estribos:
        grupos_e.setdefault(chave, []).append((peca, faixa))
    grupos_r: dict[tuple[float, bool], list[Peca]] = {}
    for peca in retas:
        a, b = peca.pontos
        grupos_r.setdefault((_arred(math.hypot(b[0] - a[0], b[1] - a[1])),
                             peca.canto is not None), []).append(peca)

    def c_estribo(chave):
        largura, alt, g = chave
        return 2.0 * (largura + alt) + 2.0 * g

    ordem_e = sorted(grupos_e, key=lambda k: (-len(grupos_e[k]), -c_estribo(k), -k[0]))
    ordem_r = sorted(grupos_r, key=lambda k: (k[1], -len(grupos_r[k]), -k[0]))
    posicoes: list[Posicao] = []
    m = dados.n_linhas
    for chave in ordem_e:
        nome = f"N{len(posicoes) + 1}"
        itens = grupos_e[chave]
        for peca, _ in itens:
            peca.posicao = nome
        q, nfx = len(itens), len({faixa for _, faixa in itens})
        conta_txt = f"{nfx}x{m}" if q == nfx * m and nfx > 1 else str(q)
        posicoes.append(Posicao(nome, F_FECHADO, phi, q, 2, list(chave),
                                f"{conta_txt} {nome} Ø{bitola(phi)} C/{_br(dados.sr)} "
                                f"C={_br(c_estribo(chave))}"))
    for chave_r in ordem_r:
        comp = chave_r[0]
        nome = f"N{len(posicoes) + 1}"
        for peca in grupos_r[chave_r]:
            peca.posicao = nome
        k = len(grupos_r[chave_r])
        posicoes.append(Posicao(nome, F_RETA, phi_p, 2 * k, 0, [comp],
                                f"{k}x2 {nome} Ø{bitola(phi_p)} C={_br(comp)} (porta-estribo)"))
    pecas = [p for p, _, _ in estribos] + retas
    pecas.sort(key=lambda p: int(p.posicao[1:]))

    faces_als = [al for _, axs in eixos for al in axs]
    alinhamentos = faces_als + [al for fc in cantos for al in fc.eixos]
    n_det = min(conta)
    esp = [math.hypot(b.x0 - a.x0, b.y0 - a.y0) for _, axs in eixos for a, b in zip(axs, axs[1:])]
    det = Detalhamento(
        pilar=dados.pilar, estilo=FECHADO, tipo=dados.tipo, phi=phi, so=dados.so, sr=dados.sr,
        se=dados.se, n_linhas=m, d=dados.d, h=dados.h_laje, cobrimento=dados.cobrimento,
        n_calculo=dados.n, n_detalhado=n_det, espacamento_faces=max(esp) if esp else None,
        espacamento_ultima=ultima, alinhamentos=alinhamentos, pecas=pecas, posicoes=posicoes,
        avisos=[], altura=altura, gancho=gancho, phi_porta=phi_p, delta=recuo,
        prolongamento=ext, faixas_canto=cantos)
    if ultima > dados.se + 1e-6:
        det.avisos.append(f"Na última linha, mesmo com as faixas a 45° e a da bissetriz, "
                          f"a distância entre pernas vizinhas chega a {_uma_casa(ultima)} "
                          f"cm > 2d = {_br(dados.se)} cm (Figs. 19.8 e 19.9). Confira, ou use o "
                          "detalhamento em pente (página Critérios).")
    if n_det < dados.n:
        det.avisos.append(f"Só {n_det} pernas na linha mais pobre do pilar, menos que as {dados.n} "
                          "barras por contorno do cálculo (τRd3).")
    if conflitos:
        pl = "s" if conflitos > 1 else ""
        det.avisos.append(f"{conflitos} estribo{pl} das faces da reentrância retirado{pl} para "
                          "não encostar na faixa da bissetriz.")
    if removidos or cortadas:
        itens = []
        if removidos:
            pl = "s" if removidos > 1 else ""
            itens.append(f"{removidos} estribo{pl} retirado{pl} (com perna dentro da abertura "
                         f"acrescida de c + Øp/2 + Ø = {_br(recuo)} cm em volta, ou "
                         "atravessando-a)")
        if cortadas:
            pl, vv = ("s", "m") if cortadas > 1 else ("", "")
            itens.append(f"{cortadas} eixo{pl} de porta-estribos cortado{pl} onde cruza{vv} a "
                         "abertura")
        det.avisos.append(f"Aberturas: {' e '.join(itens)}.")
    det.avisos += _avisos_linhas(det.pernas_por_linha, dados.n, det.retiradas)
    return det


# ---------------------------------------------------------------- detalhamento de um pilar


def detalhar_dados(dados: DadosDetalhe) -> Detalhamento:
    """Detalhamento no estilo do pilar (studs, pente ou fechado), sem o Resultado."""
    est = estilo(dados.tipo, dados.crit)
    if dados.vertices is not None:          # pilar em L (D38)
        det = (_detalhar_fechado_l(dados) if est == FECHADO
               else _detalhar_radial_l(dados, studs=est == STUDS))
    elif est == STUDS:
        det = detalhar_studs(dados)
    elif est == FECHADO:
        det = detalhar_fechado(dados)
    else:
        det = detalhar_pente(dados)
    det.aco = categoria_aco(dados.crit.fyk)
    return det


def _cobrimento_ok(res: calc.Resultado) -> bool:
    laje = res.entrada.laje
    c = laje.cobrimento
    return (c is not None and math.isfinite(c) and c >= 0.0
            and laje.h - 2.0 * c > TOL)


def detalhar(res: calc.Resultado) -> Detalhamento | None:
    """Detalhamento da armadura de punção do pilar, ou None quando não há o que detalhar: o
    pilar dispensa armadura, a armadura não tem solução ou falta o cobrimento (veja
    motivo_sem_detalhamento)."""
    a = res.armadura
    if a is None or not a.ok or not _cobrimento_ok(res):
        return None
    return detalhar_dados(dados_do_resultado(res))


def motivo_sem_detalhamento(res: calc.Resultado) -> str:
    """Por que `detalhar` devolve None ("" quando há detalhamento)."""
    a = res.armadura
    if res.nao_armado:
        return ("Pilar com vigas nas duas direções: não armado à punção, por decisão do "
                "projetista.")
    if a is None:
        if not res.precisa_armadura:
            return "O pilar dispensa armadura de punção (τSd ≤ τRd1 em C′)."
        return "Sem solução de armadura: " + (" ".join(res.erros) or "o contorno C′ não "
                                              "pôde ser verificado.")
    if not a.ok:
        return "Sem solução de armadura: " + (" ".join(res.erros) or "a armadura de punção não "
                                              "atende.")
    laje = res.entrada.laje
    c = laje.cobrimento
    if c is None or not math.isfinite(c) or c < 0.0:
        return "Informe o cobrimento c da laje para detalhar as peças."
    if laje.h - 2.0 * c <= TOL:
        return (f"O cobrimento c = {_br(c)} cm não deixa altura para as pernas: h − 2c = "
                f"{_br(laje.h - 2.0 * c)} cm.")
    return ""


# ================================================================ modelo do desenho

# camada → (cor ACI, cor do CAD em fundo escuro, cor no papel)
CAMADAS = {
    "PUNC-PILAR": (1, "#ff0000", "#d03b3b"),
    "PUNC-ARMADURA": (4, "#00ffff", "#0b7fab"),
    "PUNC-PORTA-ESTRIBO": (150, "#4d7cff", "#2a4fd6"),   # ACI 150: azul claro, legível no preto
    "PUNC-COTAS": (3, "#00ff00", "#0ca30c"),
    "PUNC-TEXTOS": (2, "#ffff00", "#b7791f"),
    "PUNC-TABELA": (2, "#ffff00", "#b7791f"),
    "PUNC-CONTORNOS": (8, "#808080", "#8a8a85"),
    "PUNC-BORDA": (7, "#ffffff", "#1f1f1d"),
    "PUNC-FUROS": (6, "#ff00ff", "#b0309e"),
}
PILAR, ARMADURA, PORTA = "PUNC-PILAR", "PUNC-ARMADURA", "PUNC-PORTA-ESTRIBO"
COTAS, TEXTOS, TABELA = "PUNC-COTAS", "PUNC-TEXTOS", "PUNC-TABELA"
CONTORNOS, BORDA, FUROS = "PUNC-CONTORNOS", "PUNC-BORDA", "PUNC-FUROS"
TRACEJADAS = {CONTORNOS}                  # camadas com tipo de linha tracejado no DXF
TRACEJADO = (1.0, 0.5)                    # traço e intervalo do tracejado, em alturas de texto

ESCALAS = (20, 25, 50)                    # 1:escala do DXF


def tracejado(comprimento: float | None, t: float) -> tuple[float, float]:
    """Traço e intervalo (cm) do tracejado, comuns ao SVG e ao DXF. Com o comprimento de uma
    linha, ficam perto de TRACEJADO·t e ajustados para a linha começar e terminar com um traço:
    o estribo fechado cruza os dois porta-estribos com um traço, como na referência."""
    traco, intervalo = TRACEJADO[0] * t, TRACEJADO[1] * t
    if not comprimento or comprimento <= 0.0:
        return traco, intervalo
    n = max(2, round((comprimento + intervalo) / (traco + intervalo)))
    f = comprimento / (n * traco + (n - 1) * intervalo)
    return traco * f, intervalo * f


@dataclass
class Linha:
    camada: str
    x1: float
    y1: float
    x2: float
    y2: float
    tracejada: bool = False


@dataclass
class Polilinha:
    camada: str
    pontos: list[tuple[float, float]]
    fechada: bool = False
    tracejada: bool = False


@dataclass
class Circulo:
    camada: str
    x: float
    y: float
    r: float


@dataclass
class Arco:
    """Arco de a0 a a1 (graus, sentido anti-horário); 0 a 360 é a circunferência inteira."""
    camada: str
    cx: float
    cy: float
    r: float
    a0: float
    a1: float
    tracejada: bool = False


@dataclass
class Texto:
    """Texto de altura `altura` (cm no desenho; a altura das maiúsculas). (x, y) é o ponto de
    inserção: alinhar = "esquerda" | "centro" | "direita" na direção do texto; vertical = "base"
    (linha de base) | "meio" | "topo". angulo em graus, anti-horário (90 = lido de baixo para
    cima)."""
    camada: str
    x: float
    y: float
    texto: str
    altura: float
    alinhar: str = "esquerda"
    vertical: str = "base"
    angulo: float = 0.0


@dataclass
class Cota:
    """Cota alinhada entre p1 e p2: a linha de cota é paralela a p1→p2, deslocada `distancia`
    para a ESQUERDA de p1→p2 (negativo = direita), com linhas de chamada desde p1 e p2 e
    traços oblíquos (45°) nas pontas. O texto (já formatado: "50", "7", "12,5") fica centrado
    na linha de cota, do lado de cima na leitura, como dimtad = 1 do AutoCAD (veja
    pontos_cota)."""
    camada: str
    x1: float
    y1: float
    x2: float
    y2: float
    distancia: float
    texto: str


@dataclass
class Desenho:
    pilar: str
    itens: list                           # primitivas
    caixa: tuple[float, float, float, float]    # xmin, ymin, xmax, ymax (cm), tudo incluído
    escala: int                           # 1:escala
    altura_texto: float                   # cm = 2 mm no papel: 0,2·escala
    estilo: str | None = None             # do detalhamento (None: sem detalhamento)

    @property
    def camadas(self) -> set[str]:
        return {i.camada for i in self.itens}

    @property
    def textos(self) -> list[str]:
        return [i.texto for i in self.itens if isinstance(i, (Texto, Cota))]


# ---------------------------------------------------------------- medidas das primitivas

# larguras dos caracteres da Arial (milésimos do em); a altura do texto é a das maiúsculas
# (como no DXF), 0,716 do em
_LARGURAS_ARIAL = {
    " ": 278, "!": 278, "(": 333, ")": 333, "*": 389, "+": 584, ",": 278, "-": 333, ".": 278,
    "/": 278, ":": 278, ";": 278, "<": 584, "=": 584, ">": 584, "[": 278, "]": 278, "|": 260,
    "'": 191, "%": 889, "A": 667, "B": 667, "C": 722, "D": 722, "E": 667, "F": 611, "G": 778,
    "H": 722, "I": 278, "J": 500, "K": 667, "L": 556, "M": 833, "N": 722, "O": 778, "P": 667,
    "Q": 778, "R": 722, "S": 667, "T": 611, "U": 722, "V": 667, "W": 944, "X": 667, "Y": 667,
    "Z": 611, "a": 556, "b": 556, "c": 500, "d": 556, "e": 556, "f": 278, "g": 556, "h": 556,
    "i": 222, "j": 222, "k": 500, "l": 222, "m": 833, "n": 556, "o": 556, "p": 556, "q": 556,
    "r": 333, "s": 500, "t": 278, "u": 556, "v": 500, "w": 722, "x": 500, "y": 500, "z": 500,
    "Ø": 778, "ø": 611, "·": 278, "–": 556, "—": 1000, "′": 191, "″": 355, "×": 584, "τ": 520,
    "≤": 549, "≥": 549, "°": 400,
}
ALTURA_MAIUSCULA = 0.716            # altura das maiúsculas da Arial, em fração do em
FONTE_POR_ALTURA = 1.0 / ALTURA_MAIUSCULA    # tamanho da fonte (em) = altura × 1,397


def largura_texto(texto: str, altura: float) -> float:
    """Largura estimada do texto (cm) na Arial, com `altura` = altura das maiúsculas (a altura
    do texto no DXF). No SVG e no PDF, o tamanho da fonte que dá essa altura é
    altura·FONTE_POR_ALTURA. Usada na diagramação (rótulos que não se sobrepõem)."""
    soma = 0.0
    for ch in texto:
        w = _LARGURAS_ARIAL.get(ch)
        if w is None:
            base = unicodedata.normalize("NFD", ch)[:1] or ch
            w = _LARGURAS_ARIAL.get(base, 556 if ch.isdigit() else
                                    (556 if ch.islower() else 722))
        soma += w
    return soma / 1000.0 * FONTE_POR_ALTURA * altura


def _girar(x: float, y: float, ang: float) -> tuple[float, float]:
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    return x * c - y * s, x * s + y * c


def caixa_texto(t: Texto) -> tuple[float, float, float, float]:
    """Caixa envolvente estimada do texto (inclui as descendentes)."""
    w = largura_texto(t.texto, t.altura)
    fa = {"esquerda": 0.0, "centro": 0.5, "direita": 1.0}.get(t.alinhar, 0.0)
    a = t.altura
    y0, y1 = {"base": (-0.3 * a, 1.15 * a), "meio": (-0.75 * a, 0.75 * a),
              "topo": (-1.45 * a, 0.0)}.get(t.vertical, (-0.3 * a, 1.15 * a))
    cantos = [_girar(x, y, t.angulo) for x in (-fa * w, (1 - fa) * w) for y in (y0, y1)]
    xs = [t.x + c[0] for c in cantos]
    ys = [t.y + c[1] for c in cantos]
    return min(xs), min(ys), max(xs), max(ys)


def pontos_cota(c: Cota, altura_texto: float) -> tuple[tuple[float, float], tuple[float, float],
                                                        tuple[float, float], float]:
    """(início e fim da linha de cota, centro do texto, ângulo do texto em graus). O ângulo é o
    de p1→p2 trazido para (−90°, 90°]; o texto fica do lado de cima nessa leitura, com o centro
    a 0,75·altura da linha de cota (folga de 0,25·altura)."""
    dx, dy = c.x2 - c.x1, c.y2 - c.y1
    comp = math.hypot(dx, dy) or 1.0
    ux, uy = dx / comp, dy / comp
    nx, ny = -uy, ux
    a = (c.x1 + c.distancia * nx, c.y1 + c.distancia * ny)
    b = (c.x2 + c.distancia * nx, c.y2 + c.distancia * ny)
    ang = math.degrees(math.atan2(uy, ux))
    if ang <= -90.0 + 1e-9 or ang > 90.0 + 1e-9:
        ang += 180.0 if ang <= 0 else -180.0
    rx, ry = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    cima = (-ry, rx)
    meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    centro = (meio[0] + 0.75 * altura_texto * cima[0], meio[1] + 0.75 * altura_texto * cima[1])
    return a, b, centro, ang


def extensao(item, altura_texto: float) -> tuple[float, float, float, float]:
    """Caixa envolvente (cm) de uma primitiva; a dos textos e das cotas é estimada."""
    if isinstance(item, Linha):
        return (min(item.x1, item.x2), min(item.y1, item.y2), max(item.x1, item.x2),
                max(item.y1, item.y2))
    if isinstance(item, Polilinha):
        xs = [p[0] for p in item.pontos]
        ys = [p[1] for p in item.pontos]
        return min(xs), min(ys), max(xs), max(ys)
    if isinstance(item, Circulo):
        return item.x - item.r, item.y - item.r, item.x + item.r, item.y + item.r
    if isinstance(item, Arco):
        pts = [(item.cx + item.r * math.cos(math.radians(a)),
                item.cy + item.r * math.sin(math.radians(a))) for a in (item.a0, item.a1)]
        k = math.ceil(item.a0 / 90.0 - 1e-9)
        while 90.0 * k <= item.a1 + 1e-9:
            a = math.radians(90.0 * k)
            pts.append((item.cx + item.r * math.cos(a), item.cy + item.r * math.sin(a)))
            k += 1
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        return min(xs), min(ys), max(xs), max(ys)
    if isinstance(item, Texto):
        return caixa_texto(item)
    if isinstance(item, Cota):
        a, b, centro, ang = pontos_cota(item, altura_texto)
        t = Texto("", centro[0], centro[1], item.texto, altura_texto, "centro", "meio", ang)
        cx = caixa_texto(t)
        # linhas de chamada passam 0,3·altura da linha de cota
        dx, dy = item.x2 - item.x1, item.y2 - item.y1
        comp = math.hypot(dx, dy) or 1.0
        sinal = 1.0 if item.distancia >= 0 else -1.0
        nx, ny = -dy / comp * sinal, dx / comp * sinal
        alem = [(p[0] + 0.3 * altura_texto * nx, p[1] + 0.3 * altura_texto * ny)
                for p in (a, b)]
        pts = [(item.x1, item.y1), (item.x2, item.y2), a, b, *alem,
               (cx[0], cx[1]), (cx[2], cx[3])]
        folga = 0.3 * altura_texto                # traços oblíquos
        return (min(p[0] for p in pts) - folga, min(p[1] for p in pts) - folga,
                max(p[0] for p in pts) + folga, max(p[1] for p in pts) + folga)
    raise TypeError(f"primitiva desconhecida: {type(item).__name__}")


def _uniao(caixas) -> tuple[float, float, float, float] | None:
    caixas = list(caixas)
    if not caixas:
        return None
    return (min(c[0] for c in caixas), min(c[1] for c in caixas),
            max(c[2] for c in caixas), max(c[3] for c in caixas))


def _transladar(item, dx: float, dy: float):
    if isinstance(item, (Linha, Cota)):
        return replace(item, x1=item.x1 + dx, y1=item.y1 + dy, x2=item.x2 + dx, y2=item.y2 + dy)
    if isinstance(item, Polilinha):
        return replace(item, pontos=[(x + dx, y + dy) for x, y in item.pontos])
    if isinstance(item, (Circulo, Texto)):
        return replace(item, x=item.x + dx, y=item.y + dy)
    if isinstance(item, Arco):
        return replace(item, cx=item.cx + dx, cy=item.cy + dy)
    raise TypeError(f"primitiva desconhecida: {type(item).__name__}")


# ---------------------------------------------------------------- folha (diagramação)


class _Folha:
    """Itens do desenho e as regiões ocupadas, para os rótulos não caírem uns sobre os outros
    nem sobre o desenho."""

    def __init__(self, t: float):
        self.t = t
        self.quebrar_espacamento = False            # Estructo: chamada em 2 linhas após o C/
        self.cotar_larguras = True                  # Estructo: sem a cota da largura do estribo em planta
        self.evitar_textos = False                  # Estructo: linha de chamada não atravessa texto
        self.croqui_alinhado = False                # Estructo: croqui no eixo da faixa, girado como ela
        self.itens: list = []
        self.ocupadas: list[tuple[float, float, float, float]] = []
        self.camadas_ocupadas: list[str] = []       # camada de cada região ocupada

    def por(self, itens, ocupa: bool = True) -> None:
        for item in itens:
            self.itens.append(item)
            if ocupa:
                regioes = self._regioes(item)
                self.ocupadas.extend(regioes)
                self.camadas_ocupadas.extend([item.camada] * len(regioes))

    def _regioes(self, item) -> list[tuple[float, float, float, float]]:
        """Caixas que a primitiva ocupa: arcos e linhas inclinadas em pedaços (a caixa inteira
        de um arco tomaria o quadrante todo)."""
        if isinstance(item, Arco):
            passos = max(1, math.ceil((item.a1 - item.a0) / 10.0))
            pts = [(item.cx + item.r * math.cos(math.radians(item.a0 + (item.a1 - item.a0) * i
                                                             / passos)),
                    item.cy + item.r * math.sin(math.radians(item.a0 + (item.a1 - item.a0) * i
                                                             / passos)))
                   for i in range(passos + 1)]
            return [_caixa_seg(p, q) for p, q in zip(pts, pts[1:])]
        if isinstance(item, Linha):
            return _pedacos((item.x1, item.y1), (item.x2, item.y2), self.t)
        if isinstance(item, Polilinha):
            pts = item.pontos + (item.pontos[:1] if item.fechada else [])
            return [c for p, q in zip(pts, pts[1:]) for c in _pedacos(p, q, self.t)]
        if isinstance(item, Cota) and abs(item.x2 - item.x1) > TOL and abs(item.y2 - item.y1) > TOL:
            # cota inclinada (faixas a 45° dos cantos, D28): linhas e texto, e não a caixa
            # inteira, que tomaria um quadrado em volta dela
            a, b, centro, ang = pontos_cota(item, self.t)
            texto = Texto("", centro[0], centro[1], item.texto, self.t, "centro", "meio", ang)
            return (_pedacos(a, b, self.t) + _pedacos((item.x1, item.y1), a, self.t)
                    + _pedacos((item.x2, item.y2), b, self.t) + [caixa_texto(texto)])
        return [extensao(item, self.t)]

    def livre(self, caixa: tuple[float, float, float, float], folga: float | None = None,
              ignorar: frozenset[str] = frozenset()) -> bool:
        """A caixa (com a folga) não toca nenhuma região ocupada, fora as das camadas
        `ignorar`."""
        f = 0.35 * self.t if folga is None else folga
        x0, y0, x1, y1 = caixa[0] - f, caixa[1] - f, caixa[2] + f, caixa[3] + f
        return not any(x0 < c[2] and c[0] < x1 and y0 < c[3] and c[1] < y1
                       for c, camada in zip(self.ocupadas, self.camadas_ocupadas)
                       if camada not in ignorar)

    def caixa(self, itens=None) -> tuple[float, float, float, float]:
        itens = self.itens if itens is None else itens
        return _uniao(extensao(i, self.t) for i in itens) or (0.0, 0.0, 0.0, 0.0)

    def bloco(self, itens: list, candidatos, folga: float | None = None) -> tuple[float, float]:
        """Põe o bloco no primeiro deslocamento livre (ou no último candidato)."""
        caixa = self.caixa(itens)
        escolha = (0.0, 0.0)
        for dx, dy in candidatos:
            escolha = (dx, dy)
            if self.livre((caixa[0] + dx, caixa[1] + dy, caixa[2] + dx, caixa[3] + dy), folga):
                break
        self.por([_transladar(i, *escolha) for i in itens])
        return escolha


_MAX_PEDACOS = 400


def _caixa_seg(p, q) -> tuple[float, float, float, float]:
    return min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1])


def _pedacos(p, q, t: float) -> list[tuple[float, float, float, float]]:
    """Caixas de um segmento: inteiro se for horizontal ou vertical, senão em pedaços ≤ t (no
    máximo _MAX_PEDACOS: um segmento enorme não pode encher a memória)."""
    if abs(p[0] - q[0]) < 1e-9 or abs(p[1] - q[1]) < 1e-9:
        return [_caixa_seg(p, q)]
    n = max(1, min(_MAX_PEDACOS, math.ceil(math.hypot(q[0] - p[0], q[1] - p[1]) / t)))
    pts = [(p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n) for i in range(n + 1)]
    return [_caixa_seg(a, b) for a, b in zip(pts, pts[1:])]


def _passos(t: float, direcoes: list[tuple[float, float]], n: int = 60):
    """Deslocamentos candidatos: parado, depois meio texto de cada vez em cada direção."""
    yield 0.0, 0.0
    for i in range(1, n + 1):
        for ux, uy in direcoes:
            yield ux * i * 0.5 * t, uy * i * 0.5 * t


# ---------------------------------------------------------------- partes comuns


def _pilar(f: _Folha, p: calc.Pilar) -> None:
    if p.circular:
        f.por([Circulo(PILAR, 0.0, 0.0, float(p.diametro) / 2.0)])
    elif p.com_reentrancia:
        f.por([Polilinha(PILAR, list(p.secao_l.vertices), fechada=True)])
    else:
        bx, hy = p.b / 2.0, p.h / 2.0
        f.por([Polilinha(PILAR, [(-bx, -hy), (bx, -hy), (bx, hy), (-bx, hy)], fechada=True)])


def _furos(f: _Folha, res: calc.Resultado) -> None:
    """Aberturas: retângulo, as duas diagonais e o rótulo A1, A2... (numeração da página
    Punção)."""
    for k, furo in enumerate(res.entrada.furos, start=1):
        x0, x1 = furo.xc - furo.largura / 2, furo.xc + furo.largura / 2
        y0, y1 = furo.yc - furo.altura / 2, furo.yc + furo.altura / 2
        f.por([Polilinha(FUROS, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fechada=True),
               Linha(FUROS, x0, y0, x1, y1), Linha(FUROS, x0, y1, x1, y0)])
        f.por([Texto(FUROS, furo.xc, furo.yc, f"A{k}", f.t, "centro", "meio")], ocupa=False)


def _contornos(f: _Folha, res: calc.Resultado) -> list[tuple[str, list[tuple[float, float]]]]:
    """C′ (a 2d da face) e o último C″ (a 2d da última linha), tracejados, sem as aberturas.
    Devolve, para cada um, o rótulo e os pontos candidatos ao rótulo (o mais acima e à direita
    primeiro), que _rotulos_contornos põe depois das cotas."""
    e, d = res.entrada, res.d
    lista = [("C′", 2.0 * d)]
    if res.armadura is not None:
        lista.append(("C″", res.armadura.distancia_linha(res.armadura.n_linhas) + 2.0 * d))
    rotulos = []
    for rotulo, r in lista:
        g = calc.montar_contorno(e, rotulo, r, d, com_furos=False)
        pontos = []
        for peca in g.completo.pecas:
            if isinstance(peca, geo.Arco):
                f.por([Arco(CONTORNOS, peca.cx, peca.cy, peca.r, math.degrees(peca.t0),
                            math.degrees(peca.t1), tracejada=True)])
            else:
                f.por([Linha(CONTORNOS, peca.x0, peca.y0, peca.x1, peca.y1, tracejada=True)])
            pontos += [peca.ponto(i / 8.0) for i in range(9)]
        if pontos:
            rotulos.append((rotulo, sorted(pontos, key=lambda q: -(q[0] + q[1]))))
    return rotulos


def _rotulos_contornos(f: _Folha, rotulos: list[tuple[str, list[tuple[float, float]]]]) -> None:
    """«C′» e «C″» junto ao contorno, no ponto mais acima e à direita que não cai sobre as
    cotas, os textos e a armadura (o próprio contorno não conta); se não houver, no primeiro
    que só não cai sobre textos e cotas."""
    t = f.t
    outros = [item for item in f.itens if item.camada != CONTORNOS]
    tudo = [c for item in outros for c in f._regioes(item)]
    textos_cotas = [extensao(item, t) for item in outros if isinstance(item, (Texto, Cota))]

    def livre(caixa, ocupadas) -> bool:
        x0, y0, x1, y1 = (caixa[0] - 0.2 * t, caixa[1] - 0.2 * t, caixa[2] + 0.2 * t,
                          caixa[3] + 0.2 * t)
        return not any(x0 < c[2] and c[0] < x1 and y0 < c[3] and c[1] < y1 for c in ocupadas)

    for rotulo, pontos in rotulos:
        textos = [Texto(CONTORNOS, x + 0.25 * t, y + 0.25 * t, rotulo, 0.8 * t)
                  for x, y in pontos]
        escolha = next((txt for txt in textos if livre(caixa_texto(txt), tudo)),
                       next((txt for txt in textos if livre(caixa_texto(txt), textos_cotas)),
                            textos[0]))
        f.por([escolha])
        tudo.append(caixa_texto(escolha))
        textos_cotas.append(caixa_texto(escolha))


def _bordas(f: _Folha, e: calc.Entrada, caixa: tuple[float, float, float, float]) -> None:
    """Cada borda livre ao longo da face do pilar, passando 2·altura de texto além do
    desenho. Com o contorno da laje na entrada (D-2736), no bordo dela."""
    p = e.pilar
    if p.circular and e.contorno_laje is None:
        return
    x0, y0, x1, y1 = caixa
    m = 2.0 * f.t
    px0, px1, py0, py1 = (0.0,) * 4 if p.circular else p.caixa                 # faces externas (no L, origem no CG)
    for lado in sorted(p.livres):
        c = geo.distancia_ao_bordo(e.contorno_laje, lado, e.vazios_laje) if e.contorno_laje is not None else None
        if c is not None and lado in (pm.ESQUERDA, pm.DIREITA):
            f.por([Linha(BORDA, c, y0 - m, c, y1 + m)])
        elif c is not None:
            f.por([Linha(BORDA, x0 - m, c, x1 + m, c)])
        elif lado == pm.ESQUERDA:
            f.por([Linha(BORDA, px0, y0 - m, px0, y1 + m)])
        elif lado == pm.DIREITA:
            f.por([Linha(BORDA, px1, y0 - m, px1, y1 + m)])
        elif lado == pm.INFERIOR:
            f.por([Linha(BORDA, x0 - m, py0, x1 + m, py0)])
        else:
            f.por([Linha(BORDA, x0 - m, py1, x1 + m, py1)])


def _titulo(f: _Folha, nome: str, escala: int) -> None:
    """«ARMADURA DE PUNÇÃO – P1» e «ESCALA 1:25» acima de tudo, à esquerda."""
    x0, _, _, y1 = f.caixa()
    t = f.t
    base = y1 + 2.0 * t
    f.por([Texto(TEXTOS, x0, base, f"ESCALA 1:{escala}", t),
           Texto(TEXTOS, x0, base + 1.8 * t, f"ARMADURA DE PUNÇÃO – {nome}",
                 TITULO_DETALHE_MM / 2.0 * t)])          # 4 mm (t = 2 mm), título de todo detalhe (27/11/2026)


def _cota_alinhada(p, q, lado: tuple[float, float], afastamento: float, texto: str) -> Cota:
    """Cota de p a q lida da esquerda para a direita (ou de baixo para cima), com a linha de cota
    deslocada `afastamento` para o lado `lado` (vetor)."""
    if abs(q[0] - p[0]) >= abs(q[1] - p[1]):
        if q[0] < p[0]:
            p, q = q, p
    elif q[1] < p[1]:
        p, q = q, p
    dx, dy = q[0] - p[0], q[1] - p[1]
    comp = math.hypot(dx, dy) or 1.0
    esquerda = (-dy / comp, dx / comp)
    sinal = 1.0 if esquerda[0] * lado[0] + esquerda[1] * lado[1] >= 0 else -1.0
    return Cota(COTAS, p[0], p[1], q[0], q[1], sinal * afastamento, texto)


def _cadeia(pontos: list[tuple[float, float]], lado: tuple[float, float], afastamento: float,
            textos: list[str], t: float) -> list[Cota]:
    """Cadeia de cotas de ponto a ponto. Quando algum texto não cabe no seu trecho (escala
    pequena), os trechos iguais depois do primeiro viram uma cota só, «3x11» (so | k·sr, como
    no CAD); se ainda não couber, as cotas de ordem par vão para uma segunda fileira, 1,8·altura
    mais longe, e os textos vizinhos não se sobrepõem."""
    def apertada(trechos) -> bool:
        return any(largura_texto(txt, t) + 0.4 * t > math.hypot(q[0] - p[0], q[1] - p[1])
                   for p, q, txt in trechos)

    trechos = list(zip(pontos, pontos[1:], textos))
    if apertada(trechos) and len(trechos) >= 3 and len(set(textos[1:])) == 1:
        trechos = [trechos[0], (pontos[1], pontos[-1], f"{len(trechos) - 1}x{textos[1]}")]
    desencontrar = apertada(trechos)
    return [_cota_alinhada(p, q, lado, afastamento + (1.8 * t if desencontrar and i % 2 else 0.0),
                           txt) for i, (p, q, txt) in enumerate(trechos)]


def _texto_cadeia(det: Detalhamento) -> list[str]:
    return [_br(det.so)] + [_br(det.sr)] * (det.n_linhas - 1)


def _quebrar(texto: str, maximo: int = 64) -> list[str]:
    linhas, atual = [], ""
    for palavra in texto.split():
        if atual and len(atual) + 1 + len(palavra) > maximo:
            linhas.append(atual)
            atual = palavra
        else:
            atual = f"{atual} {palavra}".strip()
    if atual:
        linhas.append(atual)
    return linhas or [""]


def _cotas_pilar(f: _Folha, p: calc.Pilar, alcance: tuple[float, float, float, float]) -> float:
    """b acima do pilar e h à esquerda (ou Ø), 1,5·altura de texto além de `alcance` (pernas e
    contornos); devolve o y da linha de cota de cima. Uma abertura que cairia sobre a cota (e o
    seu texto) a empurra para fora dela."""
    t = f.t
    x0, _, _, y1 = alcance
    furos = [extensao(i, t) for i in f.itens if i.camada == FUROS and isinstance(i, Polilinha)]

    def acima(y: float, xa: float, xb: float) -> float:
        """y da cota horizontal de xa a xb, acima das aberturas que ela atravessaria."""
        mudou = True
        while mudou:
            mudou = False
            for c in furos:
                if c[0] < xb + t and c[2] > xa - t and c[1] < y + 2.0 * t and c[3] > y - 0.5 * t:
                    y, mudou = c[3] + 1.5 * t, True
        return y

    def esquerda(x: float, ya: float, yb: float) -> float:
        """x da cota vertical de ya a yb, à esquerda das aberturas que ela atravessaria."""
        mudou = True
        while mudou:
            mudou = False
            for c in furos:
                if c[1] < yb + t and c[3] > ya - t and c[2] > x - 2.0 * t and c[0] < x + 0.5 * t:
                    x, mudou = c[0] - 1.5 * t, True
        return x

    if p.circular:
        r = float(p.diametro) / 2.0
        y_cota = acima(max(y1, r) + 1.5 * t, -r, r)
        f.por([Cota(COTAS, -r, 0.0, r, 0.0, y_cota, "Ø" + _br(float(p.diametro)))])
        return y_cota
    px0, px1, py0, py1 = p.caixa                 # no L, o retângulo envolvente
    y_cota = acima(max(y1, py1) + 1.5 * t, px0, px1)
    x_cota = esquerda(min(x0, px0) - 1.5 * t, py0, py1)
    if f.evitar_textos and not _em_l(p) and p.livres:
        # Estructo (Rodrigo, 22/11): nos pilares de borda e de canto, a cota paralela à borda livre
        # vai para o lado dela, onde não há armadura; a outra fica onde estava
        livres = p.livres
        d = 3.0 * t                               # afastada da borda (Rodrigo, 22/11 14h10)
        if pm.INFERIOR in livres:
            cota_b = Cota(COTAS, px0, py0, px1, py0, -d, _br(p.b))
        elif pm.SUPERIOR in livres:
            cota_b = Cota(COTAS, px0, py1, px1, py1, d, _br(p.b))
        else:
            cota_b = Cota(COTAS, px0, py1, px1, py1, y_cota - py1, _br(p.b))
        if pm.ESQUERDA in livres:
            cota_h = Cota(COTAS, px0, py0, px0, py1, d, _br(p.h))
        elif pm.DIREITA in livres:
            cota_h = Cota(COTAS, px1, py0, px1, py1, -d, _br(p.h))
        else:
            cota_h = Cota(COTAS, px0, py0, px0, py1, px0 - x_cota, _br(p.h))
        f.por([cota_b, cota_h])
        return y_cota
    if _em_l(p):
        # L: abas na primeira fileira (tx | bx − tx e ty | hy − ty) e as dimensões totais na
        # segunda, 1,8 altura de texto além
        # U e T (P.6d8): a cadeia por todos os níveis das faces (no L, um só em cada direção)
        xs = [x for x, _ in p.secao_l.vertices]
        ys = [y for _, y in p.secao_l.vertices]
        nx_ = [px0] + [x for x in sorted(set(round(x, 9) for x in xs)) if px0 + 1e-6 < x < px1 - 1e-6] + [px1]
        ny_ = [py0] + [y for y in sorted(set(round(y, 9) for y in ys)) if py0 + 1e-6 < y < py1 - 1e-6] + [py1]
        f.por([Cota(COTAS, a, py1, b, py1, y_cota - py1, _br(b - a)) for a, b in zip(nx_, nx_[1:])]
              + [Cota(COTAS, px0, a, px0, b, px0 - x_cota, _br(b - a)) for a, b in zip(ny_, ny_[1:])])
        y_cota += 1.8 * t
        x_cota -= 1.8 * t
    f.por([Cota(COTAS, px0, py1, px1, py1, y_cota - py1, _br(p.b)),
           Cota(COTAS, px0, py0, px0, py1, px0 - x_cota, _br(p.h))])
    return y_cota


# ---------------------------------------------------------------- tabela de aço

# categoria do aço pela resistência característica (NBR 7480): CA-25 e CA-50 em barras (A), CA-60
# em fios (B). Outro fyk (critério editado) fica como CA-50, o aço das barras do app.
ACOS = {250.0: "25A", 500.0: "50A", 600.0: "60B"}
CAB_ACO = ("AÇO", "POS", "BIT (mm)", "QUANT", "UNIT (cm)", "TOTAL (cm)")
CAB_RESUMO = ("AÇO", "BIT (mm)", "COMPR (m)", "PESO (kg)")


def categoria_aco(fyk: float) -> str:
    """Categoria do aço na tabela: "50A" (CA-50), "60B" (CA-60) ou "25A" (CA-25)."""
    return next((s for f, s in ACOS.items() if abs(fyk - f) < 1e-6), "50A")


@dataclass
class TabelaAco:
    """Tabela de aço no formato usual das pranchas: AÇO | POS | BIT (mm) | QUANT | UNIT (cm) |
    TOTAL (cm), sob o título do grupo, e o resumo por bitola (AÇO | BIT (mm) | COMPR (m) |
    PESO (kg)) com o peso total. Textos prontos (vírgula decimal), comuns ao desenho, à página
    Detalhamento e ao memorial."""
    titulo: str                           # "PILAR P1 - ARMADURA DE PUNÇÃO"
    linhas: list[list[str]]               # uma por posição, nas colunas de CAB_ACO
    titulo_resumo: str                    # "RESUMO AÇO CA 50"
    resumo: list[list[str]]               # uma por bitola, nas colunas de CAB_RESUMO
    aco: str                              # "50A"
    peso_total: str                       # "10,7" (kg)

    @property
    def texto_total(self) -> str:
        return f"Peso Total {self.aco} = {self.peso_total} kg"


def numero_posicao(nome: str) -> str:
    """POS da tabela: o número da posição ("N1" → "1", "T2" → "2")."""
    return nome.lstrip("NT") or nome


def tabela_aco(det: Detalhamento) -> TabelaAco:
    """Tabela de aço do detalhamento. Studs: QUANT é o número de conectores e UNIT, a altura de
    cada um (só os fustes). TOTAL = QUANT × UNIT (cm); COMPR e PESO com uma casa decimal, massa
    nominal de pm.massa_linear."""
    nome = _nome_desenho(det.pilar).upper()
    if not nome.startswith("PILAR"):
        nome = f"PILAR {nome}"
    linhas = []
    for pos in det.posicoes:
        if pos.forma == F_TRILHO:
            quant, unit = pos.conectores, float(pos.segmentos[0])
        else:
            quant, unit = pos.quantidade, pos.comprimento
        linhas.append([det.aco, numero_posicao(pos.nome), bitola(pos.phi), str(quant),
                       _br(unit, 1), _br(quant * unit, 1)])
    resumo = [[det.aco, bitola(phi), _uma_casa(m), _uma_casa(kg)]
              for phi, (m, kg) in det.por_bitola.items()]
    categoria = det.aco.rstrip("AB")
    return TabelaAco(f"{nome} - ARMADURA DE PUNÇÃO", linhas, f"RESUMO AÇO CA {categoria}", resumo,
                     det.aco, _uma_casa(det.massa))


def _tabela(det: Detalhamento, t: float) -> list:
    """Tabela de aço (tabela_aco) desenhada com linhas e textos de altura t, com o canto
    superior esquerdo em (0, 0): cabeçalho AÇO | POS | BIT (mm) | QUANT | COMPRIMENTO (UNIT e
    TOTAL, em cm), o título do grupo e uma linha por posição, números à direita; abaixo, o
    resumo por bitola com o peso total."""
    tab = tabela_aco(det)
    folga, alt, lin = 1.4 * t, 1.7 * t, 1.8 * t     # folga horizontal, linha de dados, cabeçalho
    # cabeçalho em até três linhas de texto por coluna
    cab = [("AÇO",), ("POS",), ("BIT", "(mm)"), ("QUANT",), ("UNIT", "(cm)"), ("TOTAL", "(cm)")]
    larg = [max(largura_texto(s, t) for s in list(c) + [l[j] for l in tab.linhas]) + folga
            for j, c in enumerate(cab)]
    # COMPRIMENTO sobre UNIT e TOTAL
    falta = largura_texto("COMPRIMENTO", t) + folga - (larg[4] + larg[5])
    if falta > 0:
        larg[4] += falta / 2
        larg[5] += falta / 2
    # resumo: AÇO | BIT (mm) | COMPR (m) | PESO (kg)
    cab_r = [("AÇO",), ("BIT", "(mm)"), ("COMPR", "(m)"), ("PESO", "(kg)")]
    larg_r = [max(largura_texto(s, t) for s in list(c) + [l[j] for l in tab.resumo]) + 2 * folga
              for j, c in enumerate(cab_r)]
    larg_r[0] = max(larg_r[0], largura_texto("Peso Total", t) + folga)
    larg_r[-1] = max(larg_r[-1], largura_texto(f"{tab.peso_total} kg", t) + folga)
    total = max(sum(larg), sum(larg_r), largura_texto(tab.titulo, t) + folga,
                largura_texto(tab.titulo_resumo, t) + folga)
    larg = [w * total / sum(larg) for w in larg]
    larg_r = [w * total / sum(larg_r) for w in larg_r]
    xs = [sum(larg[:j]) for j in range(len(larg) + 1)]
    xr = [sum(larg_r[:j]) for j in range(len(larg_r) + 1)]

    itens: list = []
    h_cab = 3 * lin
    y_tit = -h_cab - alt                            # base da linha do título do grupo
    fundo = y_tit - len(tab.linhas) * alt - 0.4 * t
    itens.append(Polilinha(TABELA, [(0.0, 0.0), (total, 0.0), (total, fundo), (0.0, fundo)],
                           fechada=True))
    itens.append(Linha(TABELA, 0.0, -h_cab, total, -h_cab))
    itens.append(Linha(TABELA, 0.0, y_tit, total, y_tit))
    itens.append(Linha(TABELA, xs[4], -lin, total, -lin))       # sob COMPRIMENTO
    for j in range(1, len(larg)):
        itens.append(Linha(TABELA, xs[j], -lin if j == 5 else 0.0, xs[j], -h_cab))
        itens.append(Linha(TABELA, xs[j], y_tit, xs[j], fundo))
    for j, textos in enumerate(cab):
        if j >= 4:
            linhas_cab = [(1, textos[0]), (2, textos[1])]
        else:
            linhas_cab = list(enumerate(textos))
        for k, s in linhas_cab:
            itens.append(Texto(TABELA, (xs[j] + xs[j + 1]) / 2, -(k + 0.5) * lin, s, t,
                               "centro", "meio"))
    itens.append(Texto(TABELA, (xs[4] + total) / 2, -0.5 * lin, "COMPRIMENTO", t, "centro",
                       "meio"))
    itens.append(Texto(TABELA, 0.5 * folga, -h_cab - 0.5 * alt, tab.titulo, t, "esquerda",
                       "meio"))
    for i, valores in enumerate(tab.linhas):
        y = y_tit - (i + 0.5) * alt
        for j, v in enumerate(valores):
            itens.append(Texto(TABELA, xs[j + 1] - 0.5 * folga, y, v, t, "direita", "meio"))

    # resumo por bitola, abaixo
    y0 = fundo - 2.5 * t
    y_cab = y0 - alt                                # título do resumo
    y_dados = y_cab - 2 * lin                       # cabeçalho em duas linhas
    y_total = y_dados - len(tab.resumo) * alt - 0.4 * t
    y_fim = y_total - alt
    itens.append(Polilinha(TABELA, [(0.0, y0), (total, y0), (total, y_fim), (0.0, y_fim)],
                           fechada=True))
    itens.append(Linha(TABELA, 0.0, y_dados, total, y_dados))
    itens.append(Linha(TABELA, 0.0, y_total, total, y_total))
    itens.append(Texto(TABELA, total / 2, y0 - 0.5 * alt, tab.titulo_resumo, t, "centro",
                       "meio"))
    for j, textos in enumerate(cab_r):
        for k, s in enumerate(textos):
            itens.append(Texto(TABELA, xr[j + 1] - folga, y_cab - (k + 0.5) * lin, s, t,
                               "direita", "meio"))
    for i, valores in enumerate(tab.resumo):
        y = y_dados - (i + 0.5) * alt
        for j, v in enumerate(valores):
            itens.append(Texto(TABELA, xr[j + 1] - folga, y, v, t, "direita", "meio"))
    y = y_total - 0.5 * alt
    itens.append(Texto(TABELA, 0.5 * folga, y, "Peso Total", t, "esquerda", "meio"))
    itens.append(Texto(TABELA, xr[2] - folga, y, f"{tab.aco} =", t, "direita", "meio"))
    itens.append(Texto(TABELA, xr[4] - folga, y, f"{tab.peso_total} kg", t, "direita", "meio"))
    return itens


# ---------------------------------------------------------------- croquis das peças


def _croqui_pente(pos: Posicao, t: float) -> list:
    """Forma do pente na escala da planta (medidas verdadeiras, 1 cm = 1 unidade, como as
    peças na planta), como no DET-ARMADURA: ponta, pernas e horizontais alternando em cima e
    embaixo, com as medidas (a altura das pernas uma vez, à esquerda); a chamada embaixo."""
    seg = pos.segmentos
    ponta, altura = seg[0], seg[1]
    horizontais = seg[2:-1:2]
    m = (len(seg) - 1) // 2
    a = altura                                  # na escala da planta (antes, fora de escala)
    itens: list = []
    pts = [(0.0, 0.0)]
    x, y = ponta, 0.0
    pts.append((x, y))
    itens.append(Texto(TEXTOS, x / 2, -0.35 * t, _br(ponta), t, "centro", "topo"))
    # a altura uma vez só, à esquerda do croqui (as pernas são iguais; na escala da planta, um
    # texto em cada perna cairia sobre as medidas das horizontais)
    itens.append(Texto(TEXTOS, -0.35 * t, a / 2, _br(altura), t, "centro", "base", 90.0))
    for j in range(m):
        y = a if y == 0.0 else 0.0
        pts.append((x, y))
        if j < m - 1:
            w = horizontais[j]
            x += w
            pts.append((x, y))
            if y > 0.0:
                itens.append(Texto(TEXTOS, x - w / 2, y + 0.35 * t, _br(horizontais[j]), t,
                                   "centro", "base"))
            else:
                itens.append(Texto(TEXTOS, x - w / 2, -0.35 * t, _br(horizontais[j]), t,
                                   "centro", "topo"))
    w = ponta
    x += w
    pts.append((x, y))
    if y > 0.0:
        itens.append(Texto(TEXTOS, x - w / 2, y + 0.35 * t, _br(ponta), t, "centro", "base"))
    else:
        itens.append(Texto(TEXTOS, x - w / 2, -0.35 * t, _br(ponta), t, "centro", "topo"))
    itens.insert(0, Polilinha(TEXTOS, pts))
    return itens


def _croqui_trilho(pos: Posicao, sr: float, t: float) -> list:
    """Trilho com os conectores (fuste e cabeça) na escala da planta (a altura e o sr
    verdadeiros, 1 cm = 1 unidade), com a altura e os sr («2x11»). A cabeça, a espessura do trilho e as
    sobras nas pontas são simbólicas, limitadas pela altura e pelo sr: não mudam as medidas."""
    altura, j = pos.segmentos[0], pos.n_pernas
    a, passo = altura, sr                       # na escala da planta (antes, fora de escala)
    sobra = min(0.8 * t, 0.5 * passo) if j > 1 else 0.8 * t
    meia = min(0.4 * t, 0.3 * passo) if j > 1 else 0.4 * t
    cabeca, trilho = min(0.25 * t, 0.15 * a), min(0.3 * t, 0.15 * a)
    largura = (j - 1) * passo + 2.0 * sobra
    itens: list = [Polilinha(TEXTOS, [(0.0, -trilho), (largura, -trilho), (largura, 0.0),
                                      (0.0, 0.0)], fechada=True)]
    for i in range(j):
        x = sobra + i * passo
        itens += [Linha(TEXTOS, x, 0.0, x, a),
                  Polilinha(TEXTOS, [(x - meia, a), (x + meia, a), (x + meia, a + cabeca),
                                     (x - meia, a + cabeca)], fechada=True)]
    # os sr numa medida só embaixo, «2x11» (na escala da planta, um texto em cada vão
    # passaria da largura do vão)
    if j > 1:
        itens.append(Texto(TEXTOS, sobra + (j - 1) * passo / 2, -trilho - 0.35 * t,
                           (f"{j - 1}x" if j > 2 else "") + _br(sr), t, "centro", "topo"))
    itens.append(Texto(TEXTOS, -0.35 * t, a / 2, _br(altura), t, "centro", "base", 90.0))
    return itens


def _croqui_fechado(pos: Posicao, vertical: bool, t: float) -> list:
    """Estribo fechado na escala da planta (largura × altura verdadeiras, 1 cm = 1 unidade,
    como os estribos na planta: em qualquer escala as proporções entre os croquis e a planta
    são as reais), como no DET-ARMADURA-ESTRIBO: retângulo
    largura × altura com os dois ganchos de 135° no canto superior direito, como na referência:
    uma ponta dobrada para dentro, junto à face lateral, e a outra desdobrada em diagonal por
    cima do estribo, para dentro, com o arremate para baixo; as medidas ao lado. Orientado como
    o estribo na planta: a largura fica na direção do estribo (horizontal nas faces de cima e de
    baixo, vertical nas laterais)."""
    largura, altura, gancho = pos.segmentos
    w0, h0 = largura, altura                    # na escala da planta (antes, fora de escala)
    # afastamento da ponta dobrada para dentro: simbólico, sem passar de 1/5 do estribo
    e = min(0.3 * t, 0.2 * min(w0, h0))
    # comprimento da diagonal: o do gancho, no máximo a largura (um gancho absurdo vindo de
    # um arquivo não cresce o desenho)
    g = min(gancho, w0)
    ang = math.radians(150.0)
    ex, ey = w0 + g * math.cos(ang), h0 + g * math.sin(ang)
    pts = [(w0 - e, h0 - 1.5 * e), (w0 - e, h0), (0.0, h0), (0.0, 0.0), (w0, 0.0), (w0, h0),
           (ex, ey), (ex - 0.3 * e, ey - 1.2 * e)]
    if not vertical:
        return [Polilinha(ARMADURA, pts),
                Texto(TEXTOS, w0 / 2, -0.35 * t, _br(largura), t, "centro", "topo"),
                Texto(TEXTOS, w0 + 1.35 * t, h0 / 2, _br(altura), t, "centro", "base", 90.0)]
    # girado de 90° no sentido horário, (x, y) → (y, w0 − x): largura na vertical, ganchos no
    # canto inferior direito, com a diagonal ao lado da largura
    girados = [(y, w0 - x) for x, y in pts]
    return [Polilinha(ARMADURA, girados),
            Texto(TEXTOS, h0 / 2, -0.35 * t, _br(altura), t, "centro", "topo"),
            Texto(TEXTOS, -0.35 * t, w0 / 2, _br(largura), t, "centro", "base", 90.0)]


def _girar_item(item, ang: float):
    """Estructo: a primitiva girada de `ang` graus em torno da origem (Linha, Polilinha e Texto)."""
    def g(x, y):
        return _girar(x, y, ang)
    if isinstance(item, Linha):
        (x1, y1), (x2, y2) = g(item.x1, item.y1), g(item.x2, item.y2)
        return replace(item, x1=x1, y1=y1, x2=x2, y2=y2)
    if isinstance(item, Polilinha):
        return replace(item, pontos=[g(x, y) for x, y in item.pontos])
    if isinstance(item, Texto):
        x, y = g(item.x, item.y)
        return replace(item, x=x, y=y, angulo=item.angulo + ang)
    raise TypeError(f"primitiva sem giro: {type(item).__name__}")


def _croqui_alinhado(f: _Folha, det: Detalhamento, p: calc.Pilar, pos: Posicao, pecas: list[Peca],
                     vertical: bool | None, rotulo: str, planta) -> None:
    """Estructo (Eng. Rodrigo, 22/11/2026: «deixe o croqui do estribo alinhado com o desenho da planta»): o croqui
    fica no eixo da faixa que ele detalha, além da ponta dela, com a largura na direção dos estribos da planta (girado
    a 45° nas faixas dos cantos); a chamada vai embaixo do croqui, na horizontal. Sem lugar, afasta-se ao longo do
    eixo da faixa."""
    t = f.t
    if vertical is None:
        fc = _canto_preferido(det, {q.canto for q in pecas}, (1.0, 1.0))
        ux, uy = fc.ux, fc.uy
        ang = math.degrees(math.atan2(ux, -uy))              # a largura na direção dos estribos (⟂ ao eixo)
        while ang > 90.0 + 1e-9:
            ang -= 180.0
        while ang <= -90.0 + 1e-9:
            ang += 180.0
        geo = [_girar_item(i, ang) for i in _croqui_fechado(pos, False, t)]
        alcance = det.distancias[-1] + (det.prolongamento or 0.0)
        ponta = (fc.x + alcance * ux, fc.y + alcance * uy)
    else:
        geo = _croqui_fechado(pos, bool(vertical), t)
        if vertical:
            direita = any(_lado(q.face) == pm.DIREITA for q in pecas)
            sel = [q for q in pecas if (_lado(q.face) == pm.DIREITA) == direita]
            ys = [y for q in sel for _, y in q.pontos]
            ux, uy = (1.0, 0.0) if direita else (-1.0, 0.0)
            ponta = ((planta[2] if direita else planta[0]), (min(ys) + max(ys)) / 2.0)
        else:
            embaixo = any(_lado(q.face) == pm.INFERIOR for q in pecas)
            sel = [q for q in pecas if (_lado(q.face) == pm.INFERIOR) == embaixo]
            xs = [x for q in sel for x, _ in q.pontos]
            ux, uy = (0.0, -1.0) if embaixo else (0.0, 1.0)
            ponta = ((min(xs) + max(xs)) / 2.0, (planta[1] if embaixo else planta[3]))
    # o meio do retângulo do estribo (sem o gancho e as medidas) vai no eixo
    cantos = geo[0].pontos[2:6]
    meio = (sum(x for x, _ in cantos) / 4.0, sum(y for _, y in cantos) / 4.0)
    bloco = _com_chamada(geo, rotulo, t, f)
    cb = f.caixa(bloco)
    # meia extensão do bloco na direção do eixo, a partir do meio do croqui
    alcance_b = max(abs((x - meio[0]) * ux + (y - meio[1]) * uy)
                    for x in (cb[0], cb[2]) for y in (cb[1], cb[3]))
    if vertical is None:
        alvo = (ponta[0] + (2.0 * t + alcance_b) * ux, ponta[1] + (2.0 * t + alcance_b) * uy)
    elif vertical:
        alvo = (ponta[0] + (3.0 * t + alcance_b) * ux, ponta[1])
    else:
        alvo = (ponta[0], ponta[1] + (3.0 * t + alcance_b) * uy)
    base = (alvo[0] - meio[0], alvo[1] - meio[1])
    # um texto de folga em volta (rótulos encostados leem como um só); sem lugar no eixo, de lado
    candidatos = list(_passos(t, [(ux, uy)])) + list(_passos(t, [(ux, uy), (-uy, ux), (uy, -ux)]))
    f.bloco(bloco, [(base[0] + dx, base[1] + dy) for dx, dy in candidatos], folga=1.1 * t)


def _com_chamada(itens: list, rotulo: str, t: float, f: _Folha) -> list:
    """O croqui com a chamada embaixo, alinhada à esquerda."""
    x0, y0, _, _ = f.caixa(itens)
    if f.quebrar_espacamento and " C/" not in rotulo and " Ø" in rotulo and " h=" in rotulo:
        # Estructo (Eng. Rodrigo, 22/11/2026): studs em duas linhas, quebrando a partir da bitola
        # («7 T1 – 3 conectores» / «Ø8 h=15»), com o mesmo passo de linha, centradas sob o croqui; o pente numa
        # linha só
        cabeca, resto = rotulo.split(" Ø", 1)
        xc = (x0 + f.caixa(itens)[2]) / 2.0
        return itens + [Texto(TEXTOS, xc, y0 - 0.6 * t, cabeca, t, "centro", "topo"),
                        Texto(TEXTOS, xc, y0 - 2.4 * t, "Ø" + resto, t, "centro", "topo")]
    if f.quebrar_espacamento and " C/" in rotulo and " C=" in rotulo.split(" C/", 1)[1]:
        # Estructo (Eng. Rodrigo, 22/11/2026): quebra depois do espaçamento, «C=» na 2ª linha, com o mesmo passo
        # de linha da chamada dos porta-estribos (0,8·t entre a base da 1ª e o topo da 2ª)
        cabeca, resto = rotulo.split(" C/", 1)
        esp, comp = resto.split(" C=", 1)
        return itens + [Texto(TEXTOS, x0, y0 - 0.6 * t, f"{cabeca} C/{esp}", t, "esquerda", "topo"),
                        Texto(TEXTOS, x0, y0 - 2.4 * t, f"C={comp}", t, "esquerda", "topo")]
    return itens + [Texto(TEXTOS, x0, y0 - 0.6 * t, rotulo, t, "esquerda", "topo")]


# ---------------------------------------------------------------- desenho: pente e studs


def _desenho_radial(f: _Folha, res: calc.Resultado, det: Detalhamento,
                    contornos: bool, tabela: bool = True) -> None:
    """Como o DET-ARMADURA: pernas (círculos), cotas b e h, cadeia so | sr | ... ao
    longo de um alinhamento, forma das peças com a chamada e a tabela de aço à direita."""
    p = res.entrada.pilar
    t = f.t
    _pilar(f, p)
    r_perna = det.phi / 10.0
    pernas = [perna for al in det.alinhamentos for perna in al.pernas]
    f.por([Circulo(ARMADURA, q.x, q.y, r_perna) for q in pernas])
    if det.estilo == STUDS:
        f.por([Linha(ARMADURA, *peca.pontos[0], *peca.pontos[1]) for peca in det.pecas
               if len(peca.pernas) > 1])
    _furos(f, res)
    rotulos = _contornos(f, res) if contornos else []
    _bordas(f, res.entrada, f.caixa())
    # cotas além das pernas e dos contornos (as bordas livres e as aberturas não contam)
    alcance = f.caixa([i for i in f.itens if i.camada in (PILAR, ARMADURA, CONTORNOS)])
    y_cota = _cotas_pilar(f, p, alcance)
    x_nome = (-float(p.diametro) / 2.0 if p.circular else p.caixa[0] if p.com_reentrancia
              else -p.b / 2.0)
    f.por([Texto(PILAR, x_nome, y_cota + 2.1 * t, _nome_desenho(p.nome), 1.5 * t)])

    # cadeia so | sr | ... no alinhamento da extremidade de baixo da face direita (D21)
    escolha = _alinhamento_cadeia_l(det, p) if _em_l(p) else _alinhamento_cadeia(det, p)
    if escolha is not None and f.evitar_textos and _em_l(p):
        # Estructo (sem sobreposições): o primeiro lugar em que nenhum texto da cadeia cai sobre uma perna
        barras = [r for r, camada in zip(f.ocupadas, f.camadas_ocupadas) if camada in (ARMADURA, PORTA, BORDA)]
        folga = 0.1 * t
        for al, lado in _candidatos_cadeia_l(det, p):
            pontos = [(al.x0, al.y0)] + [(al.x0 + r * al.ux, al.y0 + r * al.uy) for r in det.distancias]
            caixas = []
            for cota in _cadeia(pontos, lado, 1.5 * t, _texto_cadeia(det), t):
                if isinstance(cota, Cota) and cota.texto:
                    _a, _b, centro, ang = pontos_cota(cota, t)
                    caixas.append(caixa_texto(Texto("", centro[0], centro[1], cota.texto, t, "centro", "meio", ang)))
            if not any(x0 + folga < b[2] and b[0] < x1 - folga and y0 + folga < b[3] and b[1] < y1 - folga
                       for x0, y0, x1, y1 in caixas for b in barras):
                escolha = (al, lado)
                break
    if escolha is not None:
        al, lado = escolha
        pontos = [(al.x0, al.y0)] + [(al.x0 + r * al.ux, al.y0 + r * al.uy)
                                     for r in det.distancias]
        f.por(_cadeia(pontos, lado, 1.5 * t, _texto_cadeia(det), t))
    _rotulos_contornos(f, rotulos)

    # formas das peças e tabela, à direita
    x0, _, x1, y1 = f.caixa()
    x = x1 + 3.0 * t
    topo = y_cota
    for pos in det.posicoes:
        croqui = (_croqui_trilho(pos, det.sr, t) if pos.forma == F_TRILHO
                  else _croqui_pente(pos, t))
        if f.evitar_textos:
            # Estructo (Eng. Rodrigo, 22/11/2026): o ferro do croqui do pente e do stud na camada da armadura
            # (azul), como o croqui do estribo; as medidas ficam nos textos
            croqui = [replace(i, camada=ARMADURA) if isinstance(i, (Linha, Polilinha)) else i for i in croqui]
        bloco = _com_chamada(croqui, pos.rotulo, t, f)
        cx = f.caixa(bloco)
        dx, dy = x - cx[0], topo - cx[3]
        f.por([_transladar(i, dx, dy) for i in bloco])
        topo = cx[1] + dy - 1.5 * t
    if tabela:
        f.por([_transladar(i, x, topo - 0.5 * t) for i in _tabela(det, t)])


def _alinhamento_cadeia(det: Detalhamento,
                        p: calc.Pilar) -> tuple[Alinhamento, tuple[float, float]] | None:
    """Alinhamento da cadeia de cotas e o lado da linha de cota: na extremidade de baixo da face
    direita, com a cota embaixo (ou na primeira face que não é borda livre entre direita,
    esquerda, superior e inferior; nas faces de cima e de baixo, a extremidade da direita, com a
    cota à direita). Quando esse lado é borda livre, a outra extremidade, com a cota voltada
    para a laje: a cota não fica sobre a borda nem fora da laje. No circular, o de 0°."""
    if p.circular:
        # perto do bordo (VI.11e6b), o completo mais próximo de um eixo: o de 0°, ou o seguinte
        al = min(det.alinhamentos, key=lambda a: (-len(a.pernas), round(min(abs(a.ux), abs(a.uy)), 6), abs(math.atan2(a.uy, a.ux)), -a.ux),
                 default=None)
        return None if al is None else (al, (0.0, -1.0) if abs(al.ux) >= abs(al.uy) else (1.0, 0.0))
    for face in (pm.DIREITA, pm.ESQUERDA, pm.SUPERIOR, pm.INFERIOR):
        als = [a for a in det.alinhamentos if a.origem == FACE and a.face == face]
        if not als:
            continue
        if face in (pm.DIREITA, pm.ESQUERDA):
            if pm.INFERIOR in p.livres:
                return max(als, key=lambda a: a.y0), (0.0, 1.0)
            return min(als, key=lambda a: a.y0), (0.0, -1.0)
        if pm.DIREITA in p.livres:
            return min(als, key=lambda a: a.x0), (-1.0, 0.0)
        return max(als, key=lambda a: a.x0), (1.0, 0.0)
    if not det.alinhamentos:
        return None
    al = det.alinhamentos[0]
    return al, ((1.0, 0.0) if abs(al.uy) > abs(al.ux) else (0.0, -1.0))


# ---------------------------------------------------------------- desenho: estribos fechados


def _desenho_fechado(f: _Folha, res: calc.Resultado, det: Detalhamento,
                     contornos: bool, tabela: bool = True) -> None:
    """Como o DET-ARMADURA-ESTRIBO (P201): porta-estribos em linha cheia, estribos tracejados,
    nome e b/h do pilar junto ao canto inferior direito, cadeias so | sr | ... em uma faixa de
    cada direção, chamadas dos porta-estribos com linha de chamada, croqui de cada estribo com a
    chamada e a tabela de aço."""
    p = res.entrada.pilar
    t = f.t
    em_l = _em_l(p)
    px0, px1, py0, py1 = p.caixa                 # no L, o retângulo envolvente
    _pilar(f, p)
    retas = [peca for peca in det.pecas if peca.forma == F_RETA]
    estribos = [peca for peca in det.pecas if peca.forma == F_FECHADO]
    f.por([Linha(PORTA, *peca.pontos[0], *peca.pontos[1]) for peca in retas])
    sobra = (det.phi_porta or 0.0) / 20.0 + det.phi / 10.0     # do eixo à face do estribo
    for peca in estribos:
        (xa, ya), (xb, yb) = peca.pontos
        comp = math.hypot(xb - xa, yb - ya) or 1.0
        ux, uy = (xb - xa) / comp, (yb - ya) / comp
        f.por([Linha(ARMADURA, xa - sobra * ux, ya - sobra * uy, xb + sobra * ux,
                     yb + sobra * uy, tracejada=True)])
    _furos(f, res)
    if em_l:
        _cadeias_fechado_l(f, det, p)
    else:
        _cadeias_fechado(f, det, p, sobra)
    canto_cotas = _cotas_canto(f, det)
    if f.cotar_larguras:
        _cotas_larguras(f, det, sobra, canto_cotas)
    rotulos = _contornos(f, res) if contornos else []
    _bordas(f, res.entrada, f.caixa())
    planta = f.caixa()

    # chamadas dos porta-estribos: primeiro as posições com chamada possível numa ponta só
    # (trechos cortados por aberturas), para as outras ficarem com a ponta oposta
    usados: dict[tuple[str, int], int] = {}
    chamadas = []
    for pos in det.posicoes:
        if pos.forma == F_RETA:
            pecas = [q for q in retas if q.posicao == pos.nome]
            pontas = (0 if em_l else
                      sum(bool(_estacao(det, p, pecas, lado, 0, t)[1]) for lado in (-1.0, 1.0)))
            chamadas.append((pontas, pos, pecas))
    for _, pos, pecas in sorted(chamadas, key=lambda c: c[0]):
        cantos = [q for q in pecas if q.canto is not None]
        if cantos:
            _chamada_canto(f, det, pos, cantos, canto_cotas)
        if len(cantos) < len(pecas):
            if em_l:
                _chamada_porta_l(f, det, pos, [q for q in pecas if q.canto is None], planta)
            else:
                _chamada_porta(f, det, p, pos, [q for q in pecas if q.canto is None], planta,
                               usados)

    # nome e b/h junto ao canto inferior direito, fora da armadura (como «P201 19/100»), ou no
    # primeiro canto que não fica além de uma borda livre. Depois das chamadas, para não cair
    # sobre as linhas de chamada; se não houver lugar livre por dentro dos contornos C′ e C″,
    # o primeiro que só os atravessa
    nome = [Texto(PILAR, 0.0, -1.5 * t, _nome_desenho(p.nome), 1.5 * t),
            Texto(PILAR, 0.0, -1.5 * t - 1.8 * t, f"{_br(p.b)}/{_br(p.h)}"
                  + (f" ({p.secao_l.rotulo})" if em_l else ""), t)]
    folga = sobra + 0.6 * t
    caixa_nome = f.caixa(nome)
    candidatos = []
    quadrantes = sorted(((1, -1), (1, 1), (-1, -1), (-1, 1)), key=lambda q: (
        ((pm.DIREITA if q[0] > 0 else pm.ESQUERDA) in p.livres)
        + ((pm.SUPERIOR if q[1] > 0 else pm.INFERIOR) in p.livres)))
    for sx, sy in quadrantes:
        ax = px1 + folga if sx > 0 else px0 - folga - (caixa_nome[2] - caixa_nome[0])
        ay = py0 - folga if sy < 0 else py1 + folga + (caixa_nome[3] - caixa_nome[1])
        for i in range(0, 41):
            candidatos.append((ax + sx * i * 0.5 * t, ay + sy * i * 0.5 * t))

    def cabe(d: tuple[float, float], ignorar: frozenset[str]) -> bool:
        return f.livre((caixa_nome[0] + d[0], caixa_nome[1] + d[1], caixa_nome[2] + d[0],
                        caixa_nome[3] + d[1]), ignorar=ignorar)

    escolha = next((d for d in candidatos if cabe(d, frozenset())),
                   next((d for d in candidatos if cabe(d, frozenset({CONTORNOS}))),
                        candidatos[0]))
    f.por([_transladar(i, *escolha) for i in nome])
    _rotulos_contornos(f, rotulos)

    # croquis dos estribos, junto às faixas: um por posição e orientação
    # (posição, orientação): True nas faces laterais, False nas de cima e de baixo e None nas
    # faixas dos cantos (D28)
    grupos: dict[tuple[str, bool | None], list[Peca]] = {}
    for peca in estribos:
        grupos.setdefault((peca.posicao, None if peca.canto is not None
                           else _lado(peca.face) in (pm.ESQUERDA, pm.DIREITA)), []).append(peca)
    por_nome = {pos.nome: pos for pos in det.posicoes}
    if f.croqui_alinhado:
        # Estructo (Eng. Rodrigo, 22/11/2026: «agrupe as posições que se repetem em cada detalhe»): um croqui por
        # posição, com a quantidade de todas as orientações, alinhado à faixa da orientação com mais estribos
        por_pos: dict[str, list] = {}
        for (nome_pos, vertical), pecas in grupos.items():
            por_pos.setdefault(nome_pos, []).append((vertical, pecas))
        for nome_pos, lista in por_pos.items():
            pos = por_nome[nome_pos]
            todas = [q for _, pecas in lista for q in pecas]
            vertical, pecas = max(lista, key=lambda vp: len(vp[1]))
            rotulo = _rotulo_grupo(pos, todas, det) if len(lista) > 1 else _rotulo_grupo(pos, pecas, det)
            _croqui_alinhado(f, det, p, pos, pecas, vertical, rotulo, planta)
        grupos = {}
    for (nome_pos, vertical), pecas in grupos.items():
        pos = por_nome[nome_pos]
        rotulo = _rotulo_grupo(pos, pecas, det)
        bloco = _com_chamada(_croqui_fechado(pos, bool(vertical), t), rotulo, t, f)
        cx = f.caixa(bloco)
        largura_b, altura_b = cx[2] - cx[0], cx[3] - cx[1]
        if vertical is None:
            # junto à ponta de uma faixa de canto, de preferência a de cima à direita (as
            # cotas ficam na de baixo à esquerda e a chamada dos porta-estribos na de cima à
            # esquerda)
            fc = _canto_preferido(det, {q.canto for q in pecas}, (1.0, 1.0))
            alcance = det.distancias[-1] + (det.prolongamento or 0.0)
            sx, sy = math.copysign(1.0, fc.ux), math.copysign(1.0, fc.uy)
            px, py = fc.x + alcance * fc.ux + sx * t, fc.y + alcance * fc.uy + sy * t
            base = (px - (cx[0] if sx > 0 else cx[2]), py - (cx[1] if sy > 0 else cx[3]))
            dirs = [(sx, 0.0), (0.0, sy)]
        elif vertical:
            direita = any(_lado(q.face) == pm.DIREITA for q in pecas)
            ys = [y for q in pecas for _, y in q.pontos]
            yc = (min(ys) + max(ys)) / 2.0
            x_alvo = planta[2] + 3.0 * t if direita else planta[0] - 3.0 * t - largura_b
            base = (x_alvo - cx[0], yc - (cx[1] + cx[3]) / 2.0)
            dirs = [(0.0, -1.0), (0.0, 1.0), ((1.0 if direita else -1.0), 0.0)]
        else:
            embaixo = any(_lado(q.face) == pm.INFERIOR for q in pecas)
            y_alvo = planta[1] - 3.0 * t - altura_b if embaixo else planta[3] + 3.0 * t
            base = (planta[0] - cx[0], y_alvo - cx[1])
            dirs = [(1.0, 0.0), ((0.0, -1.0) if embaixo else (0.0, 1.0))]
        f.bloco(bloco, [(base[0] + dx, base[1] + dy) for dx, dy in _passos(t, dirs)])

    # tabela à direita de tudo, no alto da planta
    if tabela:
        caixa = f.caixa()
        f.por([_transladar(i, caixa[2] + 3.0 * t, planta[3]) for i in _tabela(det, t)])


def _rotulo_grupo(pos: Posicao, pecas: list[Peca], det: Detalhamento) -> str:
    """Chamada dos estribos de uma posição numa orientação: «faixas x linhas» quando todas as
    faixas têm todas as linhas (senão a quantidade). Nas faixas dos cantos (D28), «faixas x
    estribos» quando todas têm os mesmos estribos."""
    if pecas and pecas[0].canto is not None:
        conta_c: dict[int, int] = {}
        for q in pecas:
            conta_c[q.canto] = conta_c.get(q.canto, 0) + 1
        valores = set(conta_c.values())
        conta = (f"{len(conta_c)}x{valores.pop()}" if len(valores) == 1 and len(conta_c) > 1
                 else str(len(pecas)))
        return f"{conta} {pos.nome} Ø{bitola(pos.phi)} C/{_br(det.sr)} C={_br(pos.comprimento)}"
    faixas = {(q.face, round(min(q.pontos[0][0], q.pontos[1][0]), 3)
               if _lado(q.face) in (pm.INFERIOR, pm.SUPERIOR)
               else round(min(q.pontos[0][1], q.pontos[1][1]), 3)) for q in pecas}
    q = len(pecas)
    m = det.n_linhas
    conta = f"{len(faixas)}x{m}" if q == len(faixas) * m and len(faixas) > 1 else str(q)
    return f"{conta} {pos.nome} Ø{bitola(pos.phi)} C/{_br(det.sr)} C={_br(pos.comprimento)}"


def _canto_preferido(det: Detalhamento, indices, quadrante: tuple[float, float]) -> _FaixaCanto:
    """A faixa de canto (D28), entre `indices`, no quadrante (sinais de x e y) pedido ou a mais
    próxima dele."""
    return min((det.faixas_canto[i] for i in indices),
               key=lambda fc: (math.copysign(1.0, fc.ux) != quadrante[0])
               + (math.copysign(1.0, fc.uy) != quadrante[1]))


def _caixa_texto_cota(c: Cota, t: float) -> tuple[float, float, float, float]:
    _, _, centro, ang = pontos_cota(c, t)
    return caixa_texto(Texto("", centro[0], centro[1], c.texto, t, "centro", "meio", ang))


def _textos_sobre_barras(f: _Folha, cotas: list[Cota]) -> bool:
    """Estructo: algum texto das cotas (retângulo girado, altura das maiúsculas) cruza uma linha de armadura,
    porta-estribo ou borda já posta?"""
    t = f.t
    linhas = [i for i in f.itens if isinstance(i, Linha) and i.camada in (ARMADURA, PORTA, BORDA)]
    for c in cotas:
        if not c.texto:
            continue
        _, _, (cx, cy), ang = pontos_cota(c, t)
        w, h = largura_texto(c.texto, t) / 2.0 + 0.1 * t, 0.6 * t
        ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        for ln in linhas:
            pts = []
            for x, y in ((ln.x1, ln.y1), (ln.x2, ln.y2)):
                dx, dy = x - cx, y - cy
                pts.append((dx * ca + dy * sa, -dx * sa + dy * ca))
            (x0, y0), (x1, y1) = pts
            t0, t1 = 0.0, 1.0
            ok = True
            for pp, q in ((-(x1 - x0), x0 + w), (x1 - x0, w - x0), (-(y1 - y0), y0 + h), (y1 - y0, h - y0)):
                if abs(pp) < 1e-12:
                    if q < 0:
                        ok = False
                        break
                    continue
                k = q / pp
                if pp < 0:
                    t0 = max(t0, k)
                else:
                    t1 = min(t1, k)
                if t0 > t1:
                    ok = False
                    break
            if ok:
                return True
    return False


def _linhas_sobre_textos(f: _Folha, cotas: list[Cota]) -> bool:
    """Estructo: alguma linha das cotas (de cota e de chamada) passa sobre um texto já posto?"""
    t = f.t
    caixas = [caixa_texto(i) for i in f.itens if isinstance(i, Texto)]
    caixas += [_caixa_texto_cota(i, t) for i in f.itens if isinstance(i, Cota) and i.texto]
    folga = 0.15 * t
    for c in cotas:
        a, b, _, _ = pontos_cota(c, t)
        for p0, p1 in ((a, b), ((c.x1, c.y1), a), ((c.x2, c.y2), b)):
            for x0, y0, x1, y1 in _pedacos(p0, p1, 0.5 * t):
                if any(x0 < k[2] - folga and k[0] + folga < x1 and y0 < k[3] - folga and k[1] + folga < y1
                       for k in caixas):
                    return True
    return False


def _cotas_canto(f: _Folha, det: Detalhamento) -> int | None:
    """Cadeia que situa uma faixa de canto (D28): do canto do pilar a cada estribo, ao longo do
    eixo da faixa (a diagonal), de preferência na de baixo à esquerda. Quando os textos não
    cabem nos trechos (escala pequena), só a cota do canto ao primeiro estribo (os demais
    seguem sr, como nas cadeias das faces); se nem ela cabe, nenhuma. Devolve o índice da
    faixa cotada (None sem faixas de canto ou sem cota)."""
    t = f.t
    com = [i for i, fc in enumerate(det.faixas_canto)
           if fc.eixos and fc.eixos[0].pernas and not fc.reentrante]
    ordem = sorted(com, key=lambda i: (math.copysign(1.0, det.faixas_canto[i].ux) != -1.0)
                   + (math.copysign(1.0, det.faixas_canto[i].uy) != -1.0))
    for i in ordem:
        fc = det.faixas_canto[i]
        rs = [det.distancias[q.linha - 1] for q in fc.eixos[0].pernas]
        pontos = [(fc.x, fc.y)] + [(fc.x + r * fc.ux, fc.y + r * fc.uy) for r in rs]
        textos = [_br(rs[0])] + [_br(b - a) for a, b in zip(rs, rs[1:])]

        def cabe(k: int) -> bool:
            comp = math.hypot(pontos[k + 1][0] - pontos[k][0], pontos[k + 1][1] - pontos[k][1])
            return largura_texto(textos[k], t) + 0.4 * t <= comp

        for n in ((len(textos), 1) if all(cabe(k) for k in range(len(textos))) else
                  (1,) if cabe(0) else ()):
            if f.evitar_textos:
                # Estructo: no eixo da faixa se os textos não cobrem barra; senão por fora dela, para um lado
                # e para o outro, cada vez mais longe
                for afast in [0.0] + [sg * k * 0.5 * t for k in range(2, 9) for sg in (1.0, -1.0)]:
                    cotas = _cadeia(pontos[:n + 1], (-fc.uy, fc.ux), 0.0, textos[:n], t)
                    cotas = [replace(c, distancia=c.distancia + math.copysign(afast, c.distancia or 1.0)
                                     if c.distancia else afast) for c in cotas]
                    if not _textos_sobre_barras(f, cotas) and not _linhas_sobre_textos(f, cotas) and all(
                            f.livre(_caixa_texto_cota(c, t), folga=0.1 * t,
                                    ignorar=frozenset({ARMADURA, PORTA, BORDA})) for c in cotas):
                        f.por(cotas)
                        return i
                continue
            cotas = _cadeia(pontos[:n + 1], (-fc.uy, fc.ux), 0.0, textos[:n], t)
            caixas = []
            for c in cotas:
                _, _, centro, ang = pontos_cota(c, t)
                caixas.append(caixa_texto(Texto("", centro[0], centro[1], c.texto, t,
                                                "centro", "meio", ang)))
            # os textos ficam entre os porta-estribos e os estribos da própria faixa; a 45°,
            # as caixas de textos vizinhos podem se tocar
            juntas = any(a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
                         for a, b in zip(caixas, caixas[1:]))
            if not juntas and all(f.livre(cx, folga=0.1 * t,
                                          ignorar=frozenset({ARMADURA, PORTA}))
                                  for cx in caixas):
                f.por(cotas)
                return i
    return None


def _cotas_larguras(f: _Folha, det: Detalhamento, sobra: float, canto: int | None) -> None:
    """Largura externa do estribo em planta, a mesma do croqui: uma cota por posição e
    orientação, no último estribo de uma faixa, com a linha de cota além da ponta dos
    porta-estribos, quando o texto cabe entre as linhas de chamada e não cai sobre o desenho.
    Nas faixas dos cantos, de preferência na faixa cotada por _cotas_canto."""
    t = f.t
    alem = (det.prolongamento or 0.0) + 1.2 * t
    r_ult = det.distancias[-1]
    grupos: dict[tuple[str, bool | None], list[Peca]] = {}
    for q in det.pecas:
        if q.forma == F_FECHADO:
            grupos.setdefault((q.posicao, None if q.canto is not None
                               else _lado(q.face) in (pm.ESQUERDA, pm.DIREITA)), []).append(q)
    por_nome = {pos.nome: pos for pos in det.posicoes}
    for (nome, _), pecas in grupos.items():
        largura = por_nome[nome].segmentos[0]
        texto = _br(largura)
        if largura_texto(texto, t) + 0.6 * t > largura:
            continue
        # o estribo mais afastado do pilar de cada faixa
        ultimos: dict[tuple, Peca] = {}
        for q in pecas:
            chave = (q.canto, q.face, round(q.pontos[0][0] if _lado(q.face) in (pm.INFERIOR,
                                                                             pm.SUPERIOR)
                                            else q.pontos[0][1], 3) if q.canto is None else 0)
            if chave not in ultimos or q.pernas[0].linha > ultimos[chave].pernas[0].linha:
                ultimos[chave] = q
        candidatos = sorted(ultimos.values(), key=lambda q: (
            q.canto != canto if q.canto is not None else 0,
            {pm.INFERIOR: 0, pm.DIREITA: 1, pm.SUPERIOR: 2, pm.ESQUERDA: 3}.get(_lado(q.face), 4)))
        for q in candidatos:
            (xa, ya), (xb, yb) = q.pontos
            comp = math.hypot(xb - xa, yb - ya) or 1.0
            dx, dy = (xb - xa) / comp, (yb - ya) / comp
            if q.canto is not None:
                fc = det.faixas_canto[q.canto]
                ux, uy = fc.ux, fc.uy
            else:
                ux, uy = _NORMAL[_lado(q.face)]
            p0 = (xa - sobra * dx, ya - sobra * dy)
            p1 = (xb + sobra * dx, yb + sobra * dy)
            afast = r_ult - det.distancias[q.pernas[0].linha - 1] + alem
            cota = _cota_alinhada(p0, p1, (ux, uy), afast, texto)
            a, b, centro, ang = pontos_cota(cota, t)
            caixa_txt = caixa_texto(Texto("", centro[0], centro[1], texto, t, "centro", "meio",
                                          ang))
            if f.livre(caixa_txt, folga=0.2 * t) and all(
                    f.livre(c, folga=0.1 * t) for c in _pedacos(a, b, t)):
                f.por([cota])
                break


def _chamada_canto(f: _Folha, det: Detalhamento, pos: Posicao, pecas: list[Peca],
                   canto_cotas: int | None) -> None:
    """Chamada de dois andares dos porta-estribos das faixas de canto (D28), «8x2 N5 Ø8 C=27» /
    «(porta-estribo)», numa faixa: linha de chamada perpendicular às barras, no meio do
    prolongamento, com uma seta em cada barra, e o rótulo para fora do pilar. De preferência
    na faixa de cima à esquerda e numa faixa sem as cotas de _cotas_canto. Barras cortadas por
    aberturas que não chegam ao prolongamento: no meio delas. Sem lugar livre para o rótulo na
    linha perpendicular (nos dois sentidos), o rótulo vai além da ponta da faixa, com uma linha
    de chamada até cada barra."""
    t = f.t
    linha1, linha2 = pos.rotulo.replace(" (porta-estribo)", ""), "(porta-estribo)"
    larg = max(largura_texto(linha1, t), largura_texto(linha2, t)) + 0.6 * t
    prolong = det.prolongamento or 0.0
    s_est = det.distancias[-1] + (prolong / 2.0 if prolong >= 2.0 else -det.sr / 2.0)
    por_canto: dict[int, list[Peca]] = {}
    for q in pecas:
        por_canto.setdefault(q.canto, []).append(q)
    ordem = sorted(por_canto, key=lambda i: (
        i == canto_cotas, (math.copysign(1.0, det.faixas_canto[i].ux) != -1.0)
        + (math.copysign(1.0, det.faixas_canto[i].uy) != 1.0)))
    soltas = []                                # (canto, pontos das barras) para o recurso final
    for i, w_lado in ((i, w_lado) for i in ordem for w_lado in (1.0, -1.0)):
        fc = det.faixas_canto[i]
        ux, uy = fc.ux, fc.uy
        wx, wy = (-uy, ux) if -uy * ux > 0 else (uy, -ux)       # para fora, do lado de ux
        wx, wy = w_lado * wx, w_lado * wy
        faixas_s = [sorted(((ax - fc.x) * ux + (ay - fc.y) * uy, (bx - fc.x) * ux
                            + (by - fc.y) * uy)) for (ax, ay), (bx, by)
                    in (q.pontos for q in por_canto[i])]
        s_c = (s_est if any(s0 - 1e-6 <= s_est <= s1 + 1e-6 for s0, s1 in faixas_s)
               else sum(faixas_s[0]) / 2.0)
        cruz = []
        for q in por_canto[i]:
            (ax, ay), (bx, by) = q.pontos
            sa = (ax - fc.x) * ux + (ay - fc.y) * uy
            sb = (bx - fc.x) * ux + (by - fc.y) * uy
            if abs(sb - sa) > TOL and min(sa, sb) - 1e-6 <= s_c <= max(sa, sb) + 1e-6:
                k = (s_c - sa) / (sb - sa)
                cruz.append((ax + k * (bx - ax), ay + k * (by - ay)))
        if not cruz:
            continue
        if w_lado > 0:
            soltas.append((fc, cruz, max(s1 for _, s1 in faixas_s)))
        cruz.sort(key=lambda c: c[0] * wx + c[1] * wy)
        longe, perto = cruz[0], cruz[-1]
        sentido = math.copysign(1.0, wx)
        for j in range(0, 31):
            comp = 2.0 * t + j * 0.5 * t
            xa, ya = perto[0] + comp * wx, perto[1] + comp * wy
            rot = _rotulo_dois_andares(xa, ya, xa + sentido * larg, linha1, linha2, t, _recuo(f))
            trecho = _pedacos((perto[0] + 0.8 * t * wx, perto[1] + 0.8 * t * wy), (xa, ya), t)
            if f.livre(f.caixa(rot)) and all(f.livre(c, folga=0.1 * t) for c in trecho):
                f.por([Linha(TEXTOS, longe[0], longe[1], xa, ya)]
                      + [s for x, y in cruz for s in _seta(x, y, -wx, -wy, t)] + rot)
                return
    if not soltas:
        return
    fc, cruz, s_fim = soltas[0]
    sx, sy = math.copysign(1.0, fc.ux), math.copysign(1.0, fc.uy)
    base = (fc.x + (s_fim + 1.5 * t) * fc.ux, fc.y + (s_fim + 1.5 * t) * fc.uy)
    def linhas_livres(xa: float, ya: float, ignorar: frozenset[str]) -> bool:
        """As linhas de chamada (fora da última altura de texto, junto à barra) não passam
        sobre o desenho (fora as camadas `ignorar`)."""
        for x, y in cruz:
            comp = math.hypot(x - xa, y - ya) or 1.0
            fim = (x - t * (x - xa) / comp, y - t * (y - ya) / comp)
            if comp > t and not all(f.livre(c, folga=0.1 * t, ignorar=ignorar)
                                    for c in _pedacos((xa, ya), fim, t)):
                return False
        return True

    # rótulo e linhas livres; depois as linhas podendo cruzar aberturas e contornos; por fim
    # só o rótulo livre
    escolha = None
    for ignorar in (frozenset(), frozenset({FUROS, CONTORNOS}), None):
        for dx, dy in _passos(t, [(sx, 0.0), (0.0, sy), (0.7 * sx, 0.7 * sy)]):
            xa, ya = base[0] + dx, base[1] + dy
            rot = _rotulo_dois_andares(xa, ya, xa + sx * larg, linha1, linha2, t, _recuo(f))
            if f.livre(f.caixa(rot)) and (ignorar is None or linhas_livres(xa, ya, ignorar)):
                escolha = (xa, ya, rot)
                break
        if escolha is not None:
            break
    xa, ya, rot = escolha or (base[0], base[1], _rotulo_dois_andares(
        base[0], base[1], base[0] + sx * larg, linha1, linha2, t, _recuo(f)))
    itens: list = []
    for x, y in cruz:
        itens.append(Linha(TEXTOS, xa, ya, x, y))
        comp = math.hypot(x - xa, y - ya) or 1.0
        itens += _seta(x, y, (x - xa) / comp, (y - ya) / comp, t)
    f.por(itens + rot)


def _cadeias_fechado(f: _Folha, det: Detalhamento, p: calc.Pilar, sobra: float) -> None:
    """Cadeia so | sr | ... junto a uma faixa de cada direção, por fora dela, como as cadeias
    «13 13 13» da referência: na face de baixo (ou na de cima, se a de baixo for borda livre), à
    esquerda da faixa mais à esquerda (à direita da mais à direita, se a esquerda for borda
    livre); numa face lateral, acima da faixa mais alta ou abaixo da mais baixa, de preferência
    sem passar de uma borda livre e nunca no mesmo canto da primeira cadeia, para as duas não
    se cruzarem (esquerda em cima, esquerda embaixo, direita em cima, direita embaixo). Com
    faixa a 45° nesse canto (D28), que ocupa o lado de fora, a cadeia vai no eixo da faixa,
    entre os porta-estribos."""
    t = f.t
    bx, hy = p.b / 2.0, p.h / 2.0
    textos = _texto_cadeia(det)

    def com_canto(sx: float, sy: float) -> bool:
        return any(fc.eixos and math.copysign(1.0, fc.ux) == sx
                   and math.copysign(1.0, fc.uy) == sy for fc in det.faixas_canto)

    def meio(coords: list[float], ponta: float) -> float:
        """Meio da faixa da ponta (−1: a de coordenada menor; 1: a maior)."""
        cs = sorted(coords, reverse=ponta > 0)
        return (cs[0] + cs[1]) / 2.0 if len(cs) > 1 else cs[0]

    por_face: dict[str | None, list[Alinhamento]] = {}
    for al in det.alinhamentos:
        por_face.setdefault(al.face, []).append(al)
    canto_h = None                         # canto (sinal em x, sinal em y) da primeira cadeia
    f_h = next((fc for fc in (pm.INFERIOR, pm.SUPERIOR) if por_face.get(fc)), None)
    if f_h is not None:
        als = por_face[f_h]
        sinal = -1.0 if f_h == pm.INFERIOR else 1.0
        if pm.ESQUERDA in p.livres:
            x, lado = max(a.x0 for a in als) + sobra, (1.0, 0.0)
        else:
            x, lado = min(a.x0 for a in als) - sobra, (-1.0, 0.0)
        canto_h = (lado[0], sinal)
        afastamento = 1.5 * t
        if com_canto(*canto_h):
            x, afastamento = meio([a.x0 for a in als], lado[0]), 0.0
        if f.evitar_textos:
            x, afastamento = _cadeia_livre(
                f, x, [a.x0 for a in als], lado,
                lambda c: [(c, sinal * hy)] + [(c, sinal * (hy + r)) for r in det.distancias], textos, afastamento)
        pontos = [(x, sinal * hy)] + [(x, sinal * (hy + r)) for r in det.distancias]
        f.por(_cadeia(pontos, lado, afastamento, textos, t))
    opcoes = []
    for i, (face, sy) in enumerate(((pm.ESQUERDA, 1.0), (pm.ESQUERDA, -1.0),
                                    (pm.DIREITA, 1.0), (pm.DIREITA, -1.0))):
        if not por_face.get(face):
            continue
        sx = -1.0 if face == pm.ESQUERDA else 1.0
        alem = (pm.SUPERIOR if sy > 0 else pm.INFERIOR) in p.livres
        opcoes.append((2 * ((sx, sy) == canto_h) + alem, i, face, sx, sy))
    if opcoes:
        custo, _, face, sinal, sy = min(opcoes)
        als = por_face[face]
        if sy > 0:
            y, lado = max(a.y0 for a in als) + sobra, (0.0, 1.0)
        else:
            y, lado = min(a.y0 for a in als) - sobra, (0.0, -1.0)
        pontos = [(sinal * bx, y)] + [(sinal * (bx + r), y) for r in det.distancias]
        # além da borda livre (a face do estribo fica a c dela), a cota passa a linha da borda
        # com o texto, que fica do lado do pilar
        afastamento = max(1.5 * t, det.cobrimento + 2.0 * t if custo % 2 else 1.5 * t)
        if com_canto(sinal, sy):
            y, afastamento = meio([a.y0 for a in als], sy), 0.0
        if f.evitar_textos:
            y, afastamento = _cadeia_livre(
                f, y, [a.y0 for a in als], lado,
                lambda c: [(sinal * bx, c)] + [(sinal * (bx + r), c) for r in det.distancias], textos, afastamento)
        if com_canto(sinal, sy) or f.evitar_textos:
            pontos = [(sinal * bx, y)] + [(sinal * (bx + r), y) for r in det.distancias]
        f.por(_cadeia(pontos, lado, afastamento, textos, t))


def _cadeia_livre(f: _Folha, preferida: float, coords: list[float], lado, pontos_em,
                  textos: list[str], afast_preferido: float = 0.0) -> tuple[float, float]:
    """Estructo (Eng. Rodrigo, 22/11/2026: sem sobreposições): (posição, afastamento) da cadeia junto à faixa de
    canto. No eixo da faixa quando os textos cabem entre os porta-estribos; senão no vão entre duas faixas; senão por
    fora da última barra do lado `lado`, até 4 alturas de texto, com as linhas de chamada até ela. A primeira opção
    em que nenhum texto da cadeia cai sobre uma barra; sem nenhuma, a posição do CalcPunc."""
    t = f.t
    cs = sorted(coords)
    sinal = lado[0] + lado[1]
    ponta = cs[-1] if sinal > 0 else cs[0]
    meios = sorted(((a + b) / 2.0 for a, b in zip(cs, cs[1:])), key=lambda c: abs(c - preferida))
    cands = ([(preferida, afast_preferido)] + [(c, 0.0) for c in meios]
             + [(ponta, k * 0.5 * t) for k in range(3, 9)])       # até 4 textos: mais longe, a cota se perde
    barras = [r for r, camada in zip(f.ocupadas, f.camadas_ocupadas) if camada in (ARMADURA, PORTA, BORDA)]
    folga = 0.1 * t
    for c, afast in cands:
        caixas = []
        for cota in _cadeia(pontos_em(c), lado, afast, textos, t):
            if cota.texto:
                _a, _b, centro, ang = pontos_cota(cota, t)
                caixas.append(caixa_texto(Texto("", centro[0], centro[1], cota.texto, t, "centro", "meio", ang)))
        if not any(x0 + folga < b[2] and b[0] < x1 - folga and y0 + folga < b[3] and b[1] < y1 - folga
                   for x0, y0, x1, y1 in caixas for b in barras):
            return c, afast
    return preferida, afast_preferido


def _seta(x: float, y: float, ux: float, uy: float, t: float) -> list:
    """Pequena seta aberta com a ponta em (x, y), apontando na direção (ux, uy)."""
    s = 0.6 * t
    itens = []
    for ang in (155.0, -155.0):
        vx, vy = _girar(ux, uy, ang)
        itens.append(Linha(TEXTOS, x, y, x + s * vx, y + s * vy))
    return itens


def _chamada_porta(f: _Folha, det: Detalhamento, p: calc.Pilar, pos: Posicao,
                   pecas: list[Peca], planta: tuple[float, float, float, float],
                   usados: dict) -> None:
    """Chamada de dois andares «4x2 N3 Ø8 C=98» / «(porta-estribo)» com a linha de chamada
    perpendicular às barras, no trecho do prolongamento, e uma seta em cada barra que cruza."""
    t = f.t
    horizontal = _horizontal(pecas[0])
    linha1, linha2 = pos.rotulo.replace(" (porta-estribo)", ""), "(porta-estribo)"
    larg = max(largura_texto(linha1, t), largura_texto(linha2, t)) + 0.6 * t
    faces = {al.face for al in det.alinhamentos}
    if horizontal:
        # barras ao longo de x (faces esquerda e direita): linha de chamada vertical, no lado
        # direito; o rótulo vai para o lado oposto ao da chamada das barras verticais (em cima
        # se elas são chamadas embaixo), para as linhas de chamada não se cruzarem
        lados = [1.0, -1.0] if pm.DIREITA in faces else [-1.0, 1.0]
        sobe = pm.INFERIOR in faces or pm.SUPERIOR not in faces
    else:
        # barras ao longo de y: linha de chamada horizontal, embaixo, e o rótulo à direita
        lados = [-1.0, 1.0] if pm.INFERIOR in faces else [1.0, -1.0]
        sobe = True
    # o lado ainda sem chamada primeiro: com aberturas, posições diferentes nas mesmas barras
    # (trechos cortados) têm chamadas em pontas opostas, sem uma linha passar pelas setas da
    # outra
    lados.sort(key=lambda lado: usados.get((("h" if horizontal else "v"), int(lado)), 0))
    escolha = None
    reserva = None
    for lado in lados:
        n_uso = usados.get((("h" if horizontal else "v"), int(lado)), 0)
        estacao, cruz = _estacao(det, p, pecas, lado, n_uso, t)
        if not cruz:
            continue
        # segunda chamada na mesma estação: o rótulo vai para o outro lado da planta, para a
        # linha de chamada não passar sob o rótulo da primeira
        s0 = (not sobe) if n_uso % 2 else sobe
        opcoes = [s0, not s0] if f.evitar_textos else [s0]
        for s_op in opcoes:
            if f.evitar_textos and _linha_cruza_texto(f, estacao, cruz, planta, horizontal, s_op):
                # Estructo (Eng. Rodrigo, 22/11/2026): a linha de chamada passaria sobre um texto já posto; tenta o
                # outro sentido e o outro lado e, sem saída, fica com o primeiro
                reserva = reserva or (lado, estacao, cruz, n_uso, s0)
                continue
            escolha = (lado, estacao, cruz, n_uso, s_op)
            break
        if escolha is not None:
            break
    escolha = escolha or reserva
    if escolha is None:
        _chamada_solta(f, pos, pecas, planta, linha1, linha2, larg)
        return
    lado, estacao, cruz, n_uso, sobe = escolha
    usados[(("h" if horizontal else "v"), int(lado))] = n_uso + 1
    itens: list = []
    if horizontal:
        ys = sorted(y for _, y in cruz)
        sentido = 1.0 if sobe else -1.0
        for i in range(0, 41):
            # Estructo (Eng. Rodrigo, 22/11/2026): o rótulo junto à última barra, não além da planta toda
            inicio = ((ys[-1] if sobe else ys[0]) + sentido * 2.0 * t if f.evitar_textos
                      else (planta[3] + 2.0 * t if sobe else planta[1] - 2.0 * t))
            y_a = inicio + sentido * i * t
            x_fim = estacao + lado * larg
            rot = _rotulo_dois_andares(estacao, y_a, x_fim, linha1, linha2, t, _recuo(f))
            if f.livre(f.caixa(rot)) or i == 40:
                break
        longe = ys[0] if sobe else ys[-1]
        itens += [Linha(TEXTOS, estacao, y_a, estacao, longe)]
        for _, y in cruz:
            itens += _seta(estacao, y, 0.0, -sentido, t)
        itens += rot
    else:
        xs = sorted(x for x, _ in cruz)
        sentido = 1.0 if sobe else -1.0
        for i in range(0, 41):
            inicio = ((xs[-1] if sobe else xs[0]) + sentido * 2.0 * t if f.evitar_textos
                      else (planta[2] + 2.0 * t if sobe else planta[0] - 2.0 * t))
            x_a = inicio + sentido * i * t
            x_fim = x_a + sentido * larg
            rot = _rotulo_dois_andares(x_a, estacao, x_fim, linha1, linha2, t, _recuo(f))
            if f.livre(f.caixa(rot)) or i == 40:
                break
        longe = xs[0] if sobe else xs[-1]
        itens += [Linha(TEXTOS, x_a, estacao, longe, estacao)]
        for x, _ in cruz:
            itens += _seta(x, estacao, -sentido, 0.0, t)
        itens += rot
    f.por(itens)


def _linha_cruza_texto(f: _Folha, estacao: float, cruz, planta, horizontal: bool, sobe: bool) -> bool:
    """Estructo: a linha de chamada na estação, da barra mais afastada até além da borda da planta (onde fica o
    rótulo, em cima/à direita com `sobe`), passa sobre algum texto já posto (textos soltos e das cotas)?"""
    t = f.t
    caixas = [caixa_texto(i) for i in f.itens if isinstance(i, Texto)]
    for i in f.itens:
        if isinstance(i, Cota) and i.texto:
            _a, _b, centro, ang = pontos_cota(i, t)
            caixas.append(caixa_texto(Texto("", centro[0], centro[1], i.texto, t, "centro", "meio", ang)))
    if horizontal:
        ys = sorted(y for _, y in cruz)
        y0, y1 = (ys[0], planta[3] + 2.0 * t) if sobe else (planta[1] - 2.0 * t, ys[-1])
        x0 = x1 = estacao
    else:
        xs = sorted(x for x, _ in cruz)
        x0, x1 = (xs[0], planta[2] + 2.0 * t) if sobe else (planta[0] - 2.0 * t, xs[-1])
        y0 = y1 = estacao
    folga = 0.2 * t
    return any(c[0] - folga < x1 and x0 < c[2] + folga and c[1] - folga < y1 and y0 < c[3] + folga
               for c in caixas)


def _horizontal(peca: Peca) -> bool:
    (xa, ya), (xb, yb) = peca.pontos
    return abs(xb - xa) >= abs(yb - ya)


def _estacao(det: Detalhamento, p: calc.Pilar, pecas: list[Peca], lado: float, n_uso: int,
             t: float) -> tuple[float, list[tuple[float, float]]]:
    """Estação da linha de chamada das barras no lado `lado` (±1) do pilar, no meio do
    prolongamento (ou entre os dois últimos estribos), afastada 0,6·t por chamada que já usa o
    mesmo lado, e os pontos onde ela cruza as barras."""
    prolong = det.prolongamento or 0.0
    if prolong >= 2.0:
        recuo = det.distancias[-1] + prolong / 2.0
    elif det.n_linhas > 1:
        recuo = det.distancias[-1] - det.sr / 2.0
    else:
        recuo = det.so / 2.0
    # com faixas a 45° nos cantos (D28), além delas, para a linha de chamada não as cruzar,
    # sem passar da ponta das barras
    # (e da cota da largura da faixa, além da ponta das barras: _cotas_larguras)
    alcance = [(fc.trecho[1] + 2.7 * t + fc.largura / 2.0) / math.sqrt(2.0)
               for fc in det.faixas_canto if fc.eixos]
    if alcance and prolong > 0.0:
        recuo = max(recuo, min(max(alcance), det.distancias[-1] + prolong - 0.3 * t))
    if _horizontal(pecas[0]):
        estacao = lado * (p.b / 2.0 + recuo) + lado * n_uso * 0.6 * t
        return estacao, [(estacao, q.pontos[0][1]) for q in pecas
                         if min(q.pontos[0][0], q.pontos[1][0]) - 1e-6 <= estacao
                         <= max(q.pontos[0][0], q.pontos[1][0]) + 1e-6]
    estacao = lado * (p.h / 2.0 + recuo) + lado * n_uso * 0.6 * t
    return estacao, [(q.pontos[0][0], estacao) for q in pecas
                     if min(q.pontos[0][1], q.pontos[1][1]) - 1e-6 <= estacao
                     <= max(q.pontos[0][1], q.pontos[1][1]) + 1e-6]


# Estructo (Eng. Rodrigo, 22/11/2026): o texto da chamada de dois andares começa mais longe da ponta da linha, onde
# chega a linha de chamada, para «(porta-estribo)» não encostar nela
_RECUO_ESTRUCTO = 1.0


def _recuo(f: "_Folha") -> float:
    return _RECUO_ESTRUCTO if f.evitar_textos else 0.3


def _rotulo_dois_andares(x_a: float, y_a: float, x_fim: float, linha1: str, linha2: str,
                         t: float, recuo: float = 0.3) -> list:
    """Linha horizontal de x_a a x_fim na altura y_a, com a chamada em cima e
    «(porta-estribo)» embaixo, as duas alinhadas à esquerda, como as demais chamadas."""
    x_txt = min(x_a, x_fim) + 0.3 * t
    if recuo > 0.3:
        # Estructo: a linha cresce e o texto se afasta da ponta x_a, onde chega a linha de chamada
        x_fim += math.copysign((recuo - 0.3) * t, x_fim - x_a)
        x_txt = x_a + recuo * t if x_fim > x_a else x_fim + 0.3 * t
    return [Linha(TEXTOS, x_a, y_a, x_fim, y_a),
            Texto(TEXTOS, x_txt, y_a + 0.4 * t, linha1, t, "esquerda", "base"),
            Texto(TEXTOS, x_txt, y_a - 0.4 * t, linha2, t, "esquerda", "topo")]


def _chamada_solta(f: _Folha, pos: Posicao, pecas: list[Peca],
                   planta: tuple[float, float, float, float], linha1: str, linha2: str,
                   larg: float) -> None:
    """Barras que não cruzam a estação da chamada (trechos cortados por aberturas): linhas de
    chamada do rótulo, à direita da planta, até o meio de cada barra."""
    t = f.t
    meios = [((q.pontos[0][0] + q.pontos[1][0]) / 2, (q.pontos[0][1] + q.pontos[1][1]) / 2)
             for q in pecas]
    y_a = max(y for _, y in meios)
    for i in range(0, 41):
        x_a = planta[2] + 2.0 * t + i * t
        rot = _rotulo_dois_andares(x_a, y_a, x_a + larg, linha1, linha2, t, _recuo(f))
        if f.livre(f.caixa(rot)) or i == 40:
            break
    itens: list = []
    for x, y in meios:
        itens.append(Linha(TEXTOS, x_a, y_a, x, y))
        comp = math.hypot(x - x_a, y - y_a) or 1.0
        itens += _seta(x, y, (x - x_a) / comp, (y - y_a) / comp, t)
    f.por(itens + rot)


# ---------------------------------------------------------------- desenho: pilar em L (D38)


def _em_l(p: calc.Pilar) -> bool:
    """Pilar em L, U ou T de verdade (o L degenerado é desenhado como o retângulo)."""
    return p.com_reentrancia and not p.secao_l.degenerada


def _faces_desenho(p: calc.Pilar) -> dict[str, _FaceL]:
    faces, _, _, _ = _geometria_l(list(p.secao_l.vertices), p.livres, 0.0)
    return {f.nome: f for f in faces}


def _ordem_faces(nome: str) -> int:
    """Faces externas inteiras primeiro, depois as pontas das abas e as da reentrância."""
    return 2 if REENTRANCIA in nome else 1 if PONTA in nome else 0


def _alinhamento_cadeia_l(det: Detalhamento,
                          p: calc.Pilar) -> tuple[Alinhamento, tuple[float, float]] | None:
    """Pente e studs no L: a cadeia so | sr | ... num alinhamento de face com todas as linhas,
    de preferência numa face externa, na ponta da face junto a uma quina convexa voltada para a
    laje, com a cota do lado dessa quina."""
    return next(_candidatos_cadeia_l(det, p), None)


def _candidatos_cadeia_l(det: Detalhamento, p: calc.Pilar):
    """Os lugares da cadeia do L, U e T na ordem de preferência: primeiro os de
    _alinhamento_cadeia_l (CalcPunc); depois todo alinhamento de face com todas as linhas, dos
    dois lados (Estructo P.6d8: no T, o primeiro cai sobre as pernas do leque da quina)."""
    faces = _faces_desenho(p)
    por_face: dict[str, list[Alinhamento]] = {}
    for a in det.alinhamentos:
        if a.origem == FACE and len(a.pernas) == det.n_linhas:
            por_face.setdefault(a.face, []).append(a)
    for nome in sorted(por_face, key=lambda nm: (_ordem_faces(nm), -len(por_face[nm]))):
        f = faces[nome]
        als = sorted(por_face[nome], key=lambda a: (a.x0 - f.x0) * f.ux + (a.y0 - f.y0) * f.uy)
        if not (f.fim_livre or f.fim_reentrante):
            yield als[-1], (f.ux, f.uy)
        if not (f.inicio_livre or f.inicio_reentrante):
            yield als[0], (-f.ux, -f.uy)
    for nome in sorted(por_face, key=lambda nm: (_ordem_faces(nm), -len(por_face[nm]))):
        f = faces[nome]
        for a in por_face[nome]:
            for lado in ((f.ux, f.uy), (-f.ux, -f.uy)):
                if not (f.livre or (f.fim_livre if lado == (f.ux, f.uy) else f.inicio_livre)):
                    yield a, lado


def _cadeias_fechado_l(f: _Folha, det: Detalhamento, p: calc.Pilar) -> None:
    """Estribos fechados no L: uma cadeia so | sr | ... em cada direção, no eixo de uma faixa
    com todas as linhas (entre os porta-estribos, como nas faixas de canto do retângulo), de
    preferência numa face externa e na faixa mais perto do meio da face."""
    t = f.t
    textos = _texto_cadeia(det)
    faces = _faces_desenho(p)
    por_face: dict[str, list[Alinhamento]] = {}
    for a in det.alinhamentos:
        if a.origem == FACE:
            por_face.setdefault(a.face, []).append(a)
    for horizontais in (True, False):
        nomes = [nm for nm in por_face
                 if (_lado(nm) in (pm.INFERIOR, pm.SUPERIOR)) == horizontais]
        for nome in sorted(nomes, key=lambda nm: (_ordem_faces(nm), -len(por_face[nm]))):
            fc = faces[nome]
            axs = por_face[nome]
            meio_face = (fc.comprimento / 2.0)
            faixas = [(axs[2 * i], axs[2 * i + 1]) for i in range(len(axs) // 2)
                      if len(axs[2 * i].pernas) == len(axs[2 * i + 1].pernas) == det.n_linhas]
            if not faixas:
                continue

            def t_de(a: Alinhamento) -> float:
                return (a.x0 - fc.x0) * fc.ux + (a.y0 - fc.y0) * fc.uy

            a, b = min(faixas, key=lambda ab: abs((t_de(ab[0]) + t_de(ab[1])) / 2.0 - meio_face))
            cx, cy = (a.x0 + b.x0) / 2.0, (a.y0 + b.y0) / 2.0
            lado, afast = (fc.ux, fc.uy), 0.0
            if f.evitar_textos and abs(fc.ux) + abs(fc.uy) > 0.0:
                # Estructo (sem sobreposições, 28/11/2026): no L, a mesma busca do retângulo (`_cadeia_livre`): no
                # eixo da faixa se os textos não cobrem barra; senão num vão entre faixas ou por fora da última barra
                em_x = abs(fc.ux) > abs(fc.uy)           # face horizontal: as faixas se sucedem em x
                lado = (math.copysign(1.0, fc.ux), 0.0) if em_x else (0.0, math.copysign(1.0, fc.uy))
                base = a.y0 if em_x else a.x0

                def pontos_em(c, a=a, em_x=em_x, base=base):
                    p0 = (c, base) if em_x else (base, c)
                    return [p0] + [(p0[0] + r * a.ux, p0[1] + r * a.uy) for r in det.distancias]

                coords = [x.x0 if em_x else x.y0 for x in axs]
                c, afast = _cadeia_livre(f, cx if em_x else cy, coords, lado, pontos_em, textos, 0.0)
                cx, cy = (c, base) if em_x else (base, c)
            pontos = [(cx, cy)] + [(cx + r * a.ux, cy + r * a.uy) for r in det.distancias]
            f.por(_cadeia(pontos, lado, afast, textos, t))
            break


def _chamada_porta_l(f: _Folha, det: Detalhamento, pos: Posicao, pecas: list[Peca],
                     planta: tuple[float, float, float, float]) -> None:
    """Chamada de dois andares dos porta-estribos de uma posição no L: no grupo de barras de
    uma mesma face (o maior), uma linha de chamada ao longo da face, no meio do prolongamento,
    com uma seta em cada barra, e o rótulo além da última barra, onde houver lugar livre. Sem
    lugar, como a chamada solta do retângulo."""
    t = f.t
    linha1, linha2 = pos.rotulo.replace(" (porta-estribo)", ""), "(porta-estribo)"
    larg = max(largura_texto(linha1, t), largura_texto(linha2, t)) + 0.6 * t
    por_face: dict[str, list[Peca]] = {}
    for q in pecas:
        por_face.setdefault(q.face, []).append(q)
    prolong = det.prolongamento or 0.0
    candidatos = []
    for face in sorted(por_face, key=lambda nm: -len(por_face[nm])):
        nx, ny = _NORMAL[_lado(face)]
        tx_, ty_ = -ny, nx
        estacoes = []                          # (s0, s1, barra), s ao longo da normal
        for q in por_face[face]:
            (ax, ay), (bx_, by_) = q.pontos
            sa, sb = ax * nx + ay * ny, bx_ * nx + by_ * ny
            estacoes.append((min(sa, sb), max(sa, sb), q))
        # a linha de chamada precisa de uma estação comum: a mais próxima do pilar entre as
        # pontas externas menos meio prolongamento
        st = min(max(s0, s1 - (prolong / 2.0 if prolong >= 2.0 else (s1 - s0) / 2.0))
                 for s0, s1, _ in estacoes)
        cruz = []
        for s0, s1, q in estacoes:
            if s0 - 1e-6 <= st <= s1 + 1e-6:
                (ax, ay), (bx_, by_) = q.pontos
                den = (bx_ - ax) * nx + (by_ - ay) * ny
                k = 0.0 if abs(den) < TOL else (st - (ax * nx + ay * ny)) / den
                cruz.append((ax + k * (bx_ - ax), ay + k * (by_ - ay)))
        if not cruz:
            continue
        cruz.sort(key=lambda c: c[0] * tx_ + c[1] * ty_)
        candidatos.append((cruz, tx_, ty_, nx))
    # a linha de chamada pode cruzar os contornos tracejados (na 2ª passada, as aberturas; na
    # 3ª, estribos e porta-estribos de outras faixas, como no retângulo); o rótulo fica livre
    for ignorar in (frozenset({CONTORNOS}), frozenset({CONTORNOS, FUROS}),
                    frozenset({CONTORNOS, FUROS, ARMADURA, PORTA})):
        for cruz, tx_, ty_, nx in candidatos:
            for sentido in (1.0, -1.0):
                longe, perto = (cruz[0], cruz[-1]) if sentido > 0 else (cruz[-1], cruz[0])
                wx, wy = sentido * tx_, sentido * ty_
                lado_txt = 1.0 if (wx > 0.5 or (abs(wx) < 0.5 and nx >= 0.0)) else -1.0
                for j in range(0, 41):
                    comp = 2.0 * t + j * 0.5 * t
                    xa, ya = perto[0] + comp * wx, perto[1] + comp * wy
                    rot = _rotulo_dois_andares(xa, ya, xa + lado_txt * larg, linha1, linha2, t, _recuo(f))
                    trecho = _pedacos((perto[0] + 0.8 * t * wx, perto[1] + 0.8 * t * wy),
                                      (xa, ya), t)
                    if f.livre(f.caixa(rot)) and all(f.livre(c, folga=0.1 * t, ignorar=ignorar)
                                                     for c in trecho):
                        f.por([Linha(TEXTOS, longe[0], longe[1], xa, ya)]
                              + [s for x, y in cruz for s in _seta(x, y, -wx, -wy, t)] + rot)
                        return
    _chamada_solta(f, pos, pecas, planta, linha1, linha2, larg)


# ---------------------------------------------------------------- desenho


def desenho(res: calc.Resultado, det: Detalhamento | None, escala: int = 25,
            contornos: bool = False, tabela: bool = True, quebrar_espacamento: bool = False,
            cotar_larguras: bool = True, evitar_textos: bool = False,
            croqui_alinhado: bool = False) -> Desenho:
    """Modelo do desenho do detalhamento (cm, origem no centro do pilar, y para cima), comum ao
    SVG, ao DXF e ao memorial. Pente e studs como o DET-ARMADURA; estribos fechados como
    o DET-ARMADURA-ESTRIBO (P201). Sem detalhamento (det None): pilar, nome, cotas, bordas livres
    e o motivo. `contornos`: C′ e o último C″, tracejados. Os textos têm 2 mm no papel na escala
    1:escala (altura_texto = 0,2·escala cm). `tabela` False: sem a tabela de aço (o TQS junta
    as tabelas de todos os pilares numa só)."""
    t = 0.2 * escala
    f = _Folha(t)
    f.quebrar_espacamento = quebrar_espacamento     # Estructo: «C=» das chamadas dos estribos na 2ª linha
    f.cotar_larguras = cotar_larguras               # Estructo: False, a largura fica só no croqui
    f.evitar_textos = evitar_textos                 # Estructo: a chamada troca de lado se a linha cruzar texto
    f.croqui_alinhado = croqui_alinhado             # Estructo: croqui do estribo alinhado com a faixa da planta
    p = res.entrada.pilar
    nome = _nome(p.nome)
    if det is None:
        _desenho_sem(f, res, contornos)
    elif det.estilo == FECHADO:
        _desenho_fechado(f, res, det, contornos, tabela)
    else:
        _desenho_radial(f, res, det, contornos, tabela)
    if det is not None:
        _notas(f, res, det)
    _titulo(f, _nome_desenho(nome), escala)
    x0, y0, x1, y1 = f.caixa()
    return Desenho(nome, f.itens, (x0 - t, y0 - t, x1 + t, y1 + t), escala, t,
                   det.estilo if det is not None else None)


def notas(res: calc.Resultado, det: Detalhamento) -> list[str]:
    """Bloco NOTAS da prancha (padrão das pranchas EstructoCalc): unidades, materiais,
    cobrimento, altura útil e a norma; nos studs, a exigência de produto com desempenho
    comprovado (20.4)."""
    laje = res.entrada.laje
    categoria = det.aco.rstrip("AB")
    itens = ["Medidas em cm.",
             f"Concreto fck = {_br(laje.fck, 0)} MPa; aço CA-{categoria}."]
    if laje.cobrimento:
        itens.append(f"Cobrimento c = {_br(laje.cobrimento, 1)} cm; altura útil "
                     f"d = {_br(res.d, 1)} cm.")
    else:
        itens.append(f"Altura útil d = {_br(res.d, 1)} cm.")
    if det.estilo == STUDS:
        itens.append("Conectores tipo stud: produto com desempenho comprovado (NBR 6118, 20.4).")
    else:
        itens.append("Estribos em contato mecânico com a armadura longitudinal (NBR 6118, 20.4).")
    itens.append("Verificação à punção: NBR 6118:2026, 19.5 e 20.4.")
    return [f"{i}. {texto}" for i, texto in enumerate(itens, start=1)]


def _notas(f: _Folha, res: calc.Resultado, det: Detalhamento) -> None:
    """«NOTAS» e os itens numerados abaixo do desenho, à esquerda."""
    t = f.t
    x0, y0, _, _ = f.caixa()
    y = y0 - 2.0 * t
    f.por([Texto(TEXTOS, x0, y, "NOTAS", 1.2 * t, "esquerda", "topo")])
    y -= 2.0 * t
    for nota in notas(res, det):
        for k, linha in enumerate(_quebrar(nota, 56)):
            f.por([Texto(TEXTOS, x0 + (1.5 * t if k else 0.0), y, linha, t, "esquerda",
                         "topo")])
            y -= 1.6 * t


def _desenho_sem(f: _Folha, res: calc.Resultado, contornos: bool) -> None:
    """Pilar sem detalhamento: pilar, nome, cotas, bordas livres e o motivo."""
    p = res.entrada.pilar
    t = f.t
    _pilar(f, p)
    _furos(f, res)
    rotulos = _contornos(f, res) if contornos else []
    _bordas(f, res.entrada, f.caixa())
    alcance = f.caixa([i for i in f.itens if i.camada in (PILAR, CONTORNOS)])
    y_cota = _cotas_pilar(f, p, alcance)
    x_nome = -float(p.diametro) / 2.0 if p.circular else p.caixa[0]
    f.por([Texto(PILAR, x_nome, y_cota + 2.1 * t, _nome_desenho(p.nome), 1.5 * t)])
    _rotulos_contornos(f, rotulos)
    if res.armadura is None and not res.precisa_armadura:
        motivo = "Dispensa armadura de punção (τSd ≤ τRd1 em C′)."
    else:
        motivo = motivo_sem_detalhamento(res) or "Sem detalhamento."
    x0, y0, _, _ = f.caixa()
    for i, linha in enumerate(_quebrar(motivo)):
        f.por([Texto(TEXTOS, x_nome, y0 - 1.5 * t - i * 1.6 * t, linha, t, "esquerda", "topo")])


def desenho_sem_calculo(pilar: str, mensagem: str, escala: int = 25) -> Desenho:
    """Desenho de um pilar que não pôde ser calculado (erro de entrada): só o título e a
    mensagem, para o DXF de todos os pilares."""
    t = 0.2 * escala
    f = _Folha(t)
    for i, linha in enumerate(_quebrar(mensagem)):
        f.por([Texto(TEXTOS, 0.0, -i * 1.6 * t, linha, t, "esquerda", "topo")])
    nome = _nome(pilar)
    _titulo(f, _nome_desenho(nome), escala)
    x0, y0, x1, y1 = f.caixa()
    return Desenho(nome, f.itens, (x0 - t, y0 - t, x1 + t, y1 + t), escala, t, None)
