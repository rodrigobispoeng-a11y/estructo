"""P.6a1: aplicação de sapata, posições da armadura de flexão com as regras de detalhamento do SapataCalc
(docs/desenho/REFERENCIA-SAPATACALC.md, seção 4; o código do app não foi copiado, as regras foram reescritas). Sem Qt.

Entrada: a forma (B, L, h e, na trapezoidal, h0, em m), o cobrimento, o aço e o arranjo de cada malha
(bitola, quantidade e espaçamento do dimensionamento). O dimensionamento entra depois, com os esforços (G04T/G10A);
até lá o arranjo é dado no formulário.

Regras, em cm (as medidas da peça):
- barra em U, medidas externas: reta = vão − 2c; perna = h_borda − 2c (h0 na trapezoidal), cada trecho arredondado
  para cima em cm inteiros; C = soma dos trechos, sem correção de dobra (convenção "simples" da D-139);
- a 2ª camada (inferior em y sobre a inferior em x; superior em y sob a superior em x) tem a perna menor de um ø da
  1ª, para as pontas chegarem à mesma cota (modo SapataCalc e malha superior); na malha inferior, fora do modo
  SapataCalc, 2ø a menos, arredondada para cima, como as pranchas do escritório (D-423, `perna_segunda_camada`);
- coordenadas no eixo de distribuição, origem no centro: a 1ª barra com o eixo a c + ø/2 + folga da borda; folga =
  ø + D/2 das barras da outra direção na mesma face (as pernas delas ocupam a borda); com folga, o espaçamento é
  redistribuído para as n barras caberem (nunca maior que s);
- espaçamento escrito: o do dimensionamento, para baixo em 0,5 cm;
- avisos: malha superior em trapezoidal (faces inclinadas, detalhar à parte); perna menor que a do gancho a 90°
  (NBR 6118:2023 9.4.2.3: 8ø + D/2 + ø); barra maior que a comercial de 12 m.
P.6a4a: faixas transversais sob os pilares (`SapataDados.faixas`), depois das malhas inferiores. Malha da associada
só fora das faixas, estribos e viga alavanca ficam para os itens seguintes do P.6a.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from estructo.desenho import barra as br
from estructo.desenho.ferros import BITOLAS, massa_linear
from estructo.fundacoes import placa_de_base

ORDEM_MALHAS = ("inferior_x", "inferior_y", "superior_x", "superior_y")
NOME_MALHA = {"inferior_x": "Malha inferior, barras paralelas a x",
              "inferior_y": "Malha inferior, barras paralelas a y",
              "superior_x": "Malha superior, barras paralelas a x",
              "superior_y": "Malha superior, barras paralelas a y"}
BARRA_COMERCIAL = 1200.0          # cm
PONTA_GANCHO_90 = 8.0             # ø: ponta reta do gancho a 90° (NBR 6118:2023 9.4.2.3)
PONTA_ESTRIBO = 5.0               # ø: ponta reta do gancho a 135° do estribo (NBR 6118:2023 9.4.6.1)
PONTA_ESTRIBO_MIN = 5.0           # cm, mínimo dessa ponta (9.4.6.1)


def br_num(v: float, casas: int = 2) -> str:
    """Número com vírgula decimal e sem zeros à direita (formato da família): 12,5; 7; 8,33."""
    texto = f"{round(v, casas):.{casas}f}"
    if "." in texto:
        texto = texto.rstrip("0").rstrip(".")
    if texto in ("-0", ""):
        texto = "0"
    return texto.replace(".", ",")


def meio_cm(s: float) -> str:
    """Espaçamento em cm para baixo em 0,5 cm: 9,52 → "9,5"; 9,07 → "9"."""
    return br_num(math.floor(2 * s + 1e-6) / 2, 1)


def arred(x: float) -> int:
    """Medida de peça em cm: para cima, em cm inteiros (tolerância de 1e−6)."""
    if not math.isfinite(x):
        raise ValueError(f"medida de peça não finita: {x}")
    return int(math.ceil(x - 1e-6))


def pino_gancho_cm(phi_mm: float, aco: str) -> float | None:
    d = br.pino_minimo(phi_mm, aco, "longitudinal")
    return None if d is None else d / 10.0


def gancho_estribo_cm(phi_mm: float, aco: str) -> float | None:
    """cm de cada gancho do estribo fechado, além das medidas externas b × h (SapataCalc rules.gancho_estribo): gancho a
    135° com ponta reta max(5ø; 5 cm) (NBR 6118:2023 9.4.6.1) mais o arco da dobra no eixo, (135/360)·π·(D + ø), com o
    pino D da Tabela 9.2. None sem pino na tabela."""
    d = br.pino_minimo(phi_mm, aco, "estribo")
    if d is None:
        return None
    return max(PONTA_ESTRIBO * phi_mm / 10.0, PONTA_ESTRIBO_MIN) + 135.0 / 360.0 * math.pi * (d + phi_mm) / 10.0


def perna_minima_gancho(phi_mm: float, aco: str) -> float | None:
    """cm: perna externa mínima da barra com gancho a 90°, 8ø + D/2 + ø (NBR 6118:2023 9.4.2.3, Tabela 9.1)."""
    d = pino_gancho_cm(phi_mm, aco)
    return None if d is None else PONTA_GANCHO_90 * phi_mm / 10.0 + d / 2.0 + phi_mm / 10.0


@dataclass(frozen=True)
class Malha:
    phi: float                     # mm
    n: int
    s: float                       # m, espaçamento do dimensionamento
    # P.6a4c (SapataCalc): na associada o dimensionamento pode dar as posições das barras (m, no eixo de distribuição,
    # origem no centro; a malha mínima só fora das faixas sob os pilares) ou o trecho de distribuição e o vão da barra
    # (m; a malha no topo plano da plataforma da trapezoidal). Sem eles, a malha cobre a base inteira.
    coordenadas: tuple | None = None
    trecho: tuple | None = None
    vao: tuple | None = None


def _numeros(v) -> bool:
    return isinstance(v, (tuple, list)) and all(isinstance(x, (int, float)) and not isinstance(x, bool)
                                                and math.isfinite(x) for x in v)


@dataclass(frozen=True)
class Estribos:
    """P.6a4d1: malha única de estribos (punção e cortante juntos, SapataCalc design.malha_transversal). O
    dimensionamento dá a grade (s igual nas duas direções) e os pares de ramos de cada estribo fechado."""
    phi: float                     # mm
    s: float                       # m, grade
    pares: tuple                   # ((x0, y0, x1, y1), ...) m, os dois ramos de cada estribo, a s um do outro


@dataclass(frozen=True)
class FaixaPilar:
    """P.6a4a: faixa transversal sob um pilar (sapata associada, SapataCalc): barras paralelas a `eixo`, centradas no
    pilar na direção de distribuição."""
    eixo: str                      # x | y: eixo a que as barras são paralelas
    phi: float                     # mm
    n: int
    s: float                       # m


def centro_pilar(contorno) -> tuple:
    """Centro da caixa do contorno (m); no retângulo é o centro dele. Hipótese D-154 para o pilar não retangular."""
    xs, ys = zip(*contorno)
    return ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)


@dataclass
class SapataDados:
    nome: str = "S1"
    B: float = 2.0                 # m, lado em x
    L: float = 3.0                 # m, lado em y
    h: float = 0.6                 # m
    h0: float | None = None        # m, altura na borda (trapezoidal); None = retangular
    cobrimento: float = 0.04       # m
    aco: str = "50A"
    fck: float | None = None       # MPa
    malhas: dict = field(default_factory=dict)
    pilares: list = field(default_factory=list)    # [(id, contorno [(x, y)] m, origem no centro da base)]
    # m, trapezoidal: a plataforma é a caixa dos pilares mais a folga, limitada à base (como o SapataCalc, que pede a
    # folga sem valor padrão; o desenho recusa a trapezoidal com pilares e sem folga)
    folga: float | None = None
    faixas: dict = field(default_factory=dict)     # P.6a4a: {id do pilar: FaixaPilar}
    estribos: Estribos | None = None               # P.6a4d1
    # D-382: True volta às regras do SapataCalc (perna para cima, superior no eixo da inferior, malhas sem os estribos)
    compativel_sapatacalc: bool = False
    # D-423 (Eng. Rodrigo, 20/11/2026): barras da camada de baixo (externa), a direção de maior momento por metro do
    # motor (`motor.camada_externa`); x por padrão. A numeração não muda: N1 = paralelas a x, como nas pranchas
    camada_externa: str = "x"
    # sapata corrida sob parede (sapatas especiais, fatia 3, 27/11/2026): o «pilar» é a parede de alvenaria, sem
    # arranques nem «PREVER ARRANQUES» nos cortes
    parede: bool = False
    # T.5N3e: posições do desenho da sapata do TQS (`tqs.armadura_sapatas`, a forma de `Sapata.armadura_tqs`); vazio =
    # a armação do Estructo. As malhas de baixo já vêm do TQS; o detalhamento põe os números e as medidas do TQS
    tqs: dict = field(default_factory=dict)
    # pilar metálico (Eng. Rodrigo, 25/12/2026): {id do pilar: [contorno de cada perfil]}, no mesmo sistema de `pilares`; o
    # detalhe mostra os perfis e não leva arranques. Vazio nos pilares de concreto
    perfis: dict = field(default_factory=dict)
    # as placas de base dele, quando estão no 3D (MET.20l): {id do pilar: [`fundacoes.placa_de_base.Placa`]}
    placas: dict = field(default_factory=dict)


def validar(d: SapataDados) -> list[str]:
    erros = []
    if not (isinstance(d.nome, str) and d.nome.strip()):
        erros.append("nome da sapata deve ser texto não vazio")
    if d.fck is not None and not (isinstance(d.fck, (int, float)) and not isinstance(d.fck, bool)
                                  and math.isfinite(d.fck) and d.fck > 0):
        erros.append("fck deve ser número positivo (MPa) ou não informado")
    for nome in ("B", "L", "h", "cobrimento"):
        v = getattr(d, nome)
        if not (isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0):
            erros.append(f"{nome} deve ser positivo")
    if erros:
        return erros
    if d.camada_externa not in ("x", "y"):
        erros.append("camada externa da malha deve ser x ou y")
    if d.h0 is not None and not (0 < d.h0 < d.h):
        erros.append("h0 deve estar entre 0 e h")
    hb = d.h0 if d.h0 is not None else d.h
    if d.cobrimento >= hb / 2:
        erros.append("cobrimento deve ser menor que a metade da altura na borda")
    if d.folga is not None and not (isinstance(d.folga, (int, float)) and math.isfinite(d.folga) and d.folga >= 0):
        erros.append("folga da plataforma deve ser zero ou positiva")
    for k, pil in enumerate(d.pilares):
        try:
            nome, contorno = pil
            ok = (isinstance(nome, str) and nome.strip() and len(contorno) >= 3
                  and all(len(p) == 2 and all(isinstance(c, (int, float)) and math.isfinite(c) for c in p)
                          for p in contorno))
        except (TypeError, ValueError):
            ok = False
        if not ok:
            erros.append(f"pilar {k + 1}: nome e contorno de 3 pontos ou mais")
        elif any(abs(x) > d.B / 2 + 1e-9 or abs(y) > d.L / 2 + 1e-9 for x, y in contorno):
            erros.append(f"pilar {nome}: contorno ultrapassa a sapata")
    nomes = [p[0].strip() for p in d.pilares if isinstance(p, (tuple, list)) and p and isinstance(p[0], str)]
    for nome in sorted({n for n in nomes if nomes.count(n) > 1}):
        erros.append(f"pilar {nome}: nome repetido (a faixa e o rótulo são por nome)")
    ids = {p[0] for p in d.pilares if isinstance(p, (tuple, list)) and p}
    for pid, fx in (d.faixas.items() if isinstance(d.faixas, dict) else []):
        if pid not in ids:
            erros.append(f"faixa sob {pid}: pilar não existe")
        elif not (isinstance(fx, FaixaPilar) and fx.eixo in ("x", "y") and isinstance(fx.n, int)
                  and not isinstance(fx.n, bool) and fx.n >= 1
                  and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0
                          for v in (fx.phi, fx.s))):
            erros.append(f"faixa sob {pid}: eixo x ou y, bitola, quantidade e espaçamento positivos")
        elif d.aco in BITOLAS and not any(abs(fx.phi - b) < 1e-9 for b in BITOLAS[d.aco]):
            erros.append(f"faixa sob {pid}: ø{br_num(fx.phi, 1)} não é bitola nominal do {d.aco} (NBR 7480)")
        elif not erros:
            contorno = next(c for n, c in d.pilares if n == pid)
            c = centro_pilar(contorno)[0 if fx.eixo == "y" else 1]
            meia = (d.B if fx.eixo == "y" else d.L) / 2 - d.cobrimento
            if abs(c) + (fx.n - 1) * fx.s / 2 > meia - fx.phi / 2000 + 1e-9:     # face da barra, não o eixo
                erros.append(f"faixa sob {pid}: as barras passam do cobrimento da base")
    if not isinstance(d.faixas, dict):
        erros.append("faixas devem ser um dicionário por pilar")
    if d.aco not in br.PINO_GANCHO:
        erros.append("aço deve ser 50A ou 60A")
    for chave, m in d.malhas.items():
        if chave not in ORDEM_MALHAS:
            erros.append(f"malha desconhecida: {chave}")
        elif not (m.phi > 0 and isinstance(m.n, int) and not isinstance(m.n, bool) and m.n >= 1 and m.s > 0):
            erros.append(f"{chave}: bitola, quantidade e espaçamento devem ser positivos")
        elif d.aco in BITOLAS and not any(abs(m.phi - b) < 1e-9 for b in BITOLAS[d.aco]):
            erros.append(f"{chave}: ø{br_num(m.phi, 1)} não é bitola nominal do {d.aco} (NBR 7480)")
        else:
            erros += _erros_trechos(d, chave, m)
    if d.estribos is not None:
        erros += _erros_estribos(d)
    return erros


def _erros_estribos(d: SapataDados) -> list:
    e = d.estribos
    if not (isinstance(e, Estribos) and _numeros((e.phi, e.s)) and e.phi > 0 and e.s > 0
            and isinstance(e.pares, (tuple, list)) and e.pares):
        return ["estribos: bitola, grade positiva e ao menos um par de ramos"]
    if d.aco in BITOLAS and not any(abs(e.phi - b) < 1e-9 for b in BITOLAS[d.aco]):
        return [f"estribos: ø{br_num(e.phi, 1)} não é bitola nominal do {d.aco} (NBR 7480)"]
    if d.aco in BITOLAS and br.pino_minimo(e.phi, d.aco, "estribo") is None:
        return [f"estribos: ø{br_num(e.phi, 1)} sem pino na Tabela 9.2 para o {d.aco}"]
    erros, ramos = [], set()
    mx, my = d.B / 2 - d.cobrimento - e.phi / 2000, d.L / 2 - d.cobrimento - e.phi / 2000
    for k, par in enumerate(e.pares, start=1):
        if not (_numeros(par) and len(par) == 4):
            erros.append(f"estribo {k}: par de ramos (x0, y0, x1, y1) em m")
            continue
        x0, y0, x1, y1 = par
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        if not ((dx < 1e-6 or dy < 1e-6) and abs(max(dx, dy) - e.s) < 1e-4):
            erros.append(f"estribo {k}: os ramos ficam a s = {br_num(e.s * 100, 1)} cm, alinhados em x ou em y")
        for x, y in ((x0, y0), (x1, y1)):
            if abs(x) > mx + 1e-9 or abs(y) > my + 1e-9:
                erros.append(f"estribo {k}: ramo em ({br_num(x)}; {br_num(y)}) além do cobrimento da base")
            chave = (round(x, 4), round(y, 4))
            if chave in ramos:
                erros.append(f"estribo {k}: ramo em ({br_num(x)}; {br_num(y)}) repetido (estribos sobrepostos)")
            ramos.add(chave)
        # revisão do P.6a4d1: perto da borda da trapezoidal a altura de 5 em 5 cm cai a zero
        if d.h0 is None or (d.pilares and d.folga is not None):
            if altura_estribo(d, par) <= 0:
                erros.append(f"estribo {k}: altura nula na borda da trapezoidal (espessura − 2c abaixo de 5 cm)")
    return erros


def plataforma(d: SapataDados) -> tuple:
    """(x0, x1, y0, y1) m: a base na retangular; na trapezoidal, a caixa dos pilares mais a folga, limitada à base."""
    bx, ly = d.B / 2, d.L / 2
    if d.h0 is None:
        return (-bx, bx, -ly, ly)
    if not d.pilares or d.folga is None:
        raise ValueError("sapata trapezoidal: informe os pilares e a folga da plataforma")
    pts = [q for _, c in d.pilares for q in c]
    g = d.folga
    return (max(min(q[0] for q in pts) - g, -bx), min(max(q[0] for q in pts) + g, bx),
            max(min(q[1] for q in pts) - g, -ly), min(max(q[1] for q in pts) + g, ly))


def espessura(d: SapataDados, x: float, y: float) -> float:
    """m, altura da sapata no ponto (SapataCalc forma.espessura): h na plataforma; fora dela, h0 + (h − h0)·min(fx, fy),
    com f caindo linearmente de 1 na borda da plataforma a 0 na borda da base."""
    if d.h0 is None:
        return d.h
    x0, x1, y0, y1 = plataforma(d)

    def frac(u, a, b, meia):
        if a <= u <= b:
            return 1.0
        borda, ext = (a, -meia) if u < a else (b, meia)
        return max(0.0, min(1.0, (ext - u) / (ext - borda))) if abs(ext - borda) > 1e-12 else 0.0
    return d.h0 + (d.h - d.h0) * min(frac(x, x0, x1, d.B / 2), frac(y, y0, y1, d.L / 2))


def _erros_trechos(d: SapataDados, chave: str, m: Malha) -> list:
    """Posições dadas, trecho de distribuição e vão da barra (P.6a4c) dentro da base."""
    erros = []
    eixo = chave.split("_")[1]
    meia_d = (d.L if eixo == "x" else d.B) / 2               # barras paralelas a x: distribuídas em y
    meia_b = (d.B if eixo == "x" else d.L) / 2
    if m.coordenadas is not None:
        if not (_numeros(m.coordenadas) and len(m.coordenadas) == m.n):
            erros.append(f"{chave}: posições das barras devem ser {m.n} números")
        elif any(abs(c) > meia_d - d.cobrimento - m.phi / 2000 + 1e-9 for c in m.coordenadas):
            erros.append(f"{chave}: posições das barras passam do cobrimento da base")
    for nome, faixa, meia in (("trecho", m.trecho, meia_d), ("vão", m.vao, meia_b)):
        if faixa is not None and not (_numeros(faixa) and len(faixa) == 2 and faixa[0] < faixa[1]
                                      and -meia - 1e-9 <= faixa[0] and faixa[1] <= meia + 1e-9):
            erros.append(f"{chave}: {nome} deve ser (início, fim) crescente dentro da base")
    if not erros and m.coordenadas is None:
        # as n barras a s cabem no vão de distribuição (base inteira ou trecho), com a face da última barra no
        # cobrimento: as mesmas coordenadas do detalhamento (revisão do P.6a4c; o furo vinha do P.6a1)
        cob = d.cobrimento * 100
        if m.trecho is not None:
            t0, t1 = (v * 100 for v in m.trecho)
            coords = [u + (t0 + t1) / 2 for u in _coords_malha(t1 - t0, cob, m.phi, m.n, m.s * 100)]
        else:
            t0, t1 = -meia_d * 100, meia_d * 100
            # sem a folga das dobras: ela só tira milímetros do espaçamento no desenho (DET-3), não acomoda barra a
            # mais; com ela a conta redistribuiria e o rótulo C/s mentiria (revisão do P.6a4c, 2ª rodada)
            coords = _coords_malha(t1 - t0, cob, m.phi, m.n, m.s * 100)
        if coords[-1] + m.phi / 20 > t1 - cob + 1e-6 or coords[0] - m.phi / 20 < t0 + cob - 1e-6:
            onde = "no trecho" if m.trecho is not None else "na base"
            erros.append(f"{chave}: {m.n} barras a {br_num(m.s * 100, 1)} cm não cabem {onde} "
                         "(face da última barra além do cobrimento)")
    return erros


@dataclass
class Posicao:
    """Barras iguais de uma posição (N1, N2...), em cm."""
    nome: str
    chave: str
    face: str                      # inferior | superior
    direcao: str                   # x | y: eixo a que as barras são paralelas
    phi: float                     # mm
    quantidade: int
    espacamento: float             # cm, do dimensionamento
    reta: int                      # cm, externo
    perna: int                     # cm, externo
    coordenadas: list              # cm, eixo de cada barra no eixo de distribuição (origem no centro)
    origem: str
    pilar: str | None = None       # P.6a4a: faixa transversal sob este pilar
    centro: float = 0.0            # cm, P.6a4c: meio da barra ao longo dela (barra só no vão da plataforma)

    @property
    def segmentos(self) -> list:
        return [self.perna, self.reta, self.perna]

    @property
    def comprimento(self) -> int:
        return sum(self.segmentos)

    @property
    def espacamento_rotulo(self) -> str:
        return meio_cm(self.espacamento)

    @property
    def rotulo(self) -> str:
        return (f"{self.quantidade} {self.nome} φ {br_num(self.phi, 1)} C/{self.espacamento_rotulo} "
                f"C={self.comprimento}")

    @property
    def rotulo_curto(self) -> str:
        return f"{self.quantidade} {self.nome} C/{self.espacamento_rotulo}"

    @property
    def massa(self) -> float:
        """kg, nominal (NBR 7480), sem perdas."""
        return self.quantidade * self.comprimento / 100.0 * massa_linear(self.phi)


@dataclass
class PosicaoEstribo:
    """Estribos fechados iguais da malha única (SapataCalc PosicaoEstribo), em cm: b × h externos, dois ganchos a 135°.
    Na trapezoidal a altura varia de estribo para estribo; h é a maior e o comprimento, a média."""
    nome: str
    phi: float                     # mm
    b: int                         # cm, externo: s + ø
    alturas: list                  # cm, h de cada estribo
    gancho: int                    # cm, cada gancho
    tracos: list                   # cm, (x0, y0, x1, y1): os ramos de cada estribo na planta
    espacamento: float             # cm, grade
    origem: str

    @property
    def quantidade(self) -> int:
        return len(self.tracos)

    @property
    def h(self) -> int:
        return max(self.alturas)

    @property
    def variavel(self) -> bool:
        return len(set(self.alturas)) > 1

    def comprimento_de(self, altura: int) -> int:
        return 2 * (self.b + altura) + 2 * self.gancho

    @property
    def comprimento(self) -> float:
        return sum(self.comprimento_de(a) for a in self.alturas) / len(self.alturas)

    @property
    def rotulo(self) -> str:
        c = self.comprimento
        texto = str(int(round(c))) if abs(c - round(c)) < 1e-9 else br_num(c, 1)
        return f"{self.quantidade} {self.nome} φ {br_num(self.phi, 1)} C={texto}"

    @property
    def massa(self) -> float:
        """kg, nominal, sem perdas: a soma estribo a estribo (a altura de cada um)."""
        return sum(self.comprimento_de(a) for a in self.alturas) / 100.0 * massa_linear(self.phi)


@dataclass
class ArmacaoSapata:
    dados: SapataDados
    posicoes: list
    avisos: list
    estribos: list = field(default_factory=list)   # P.6a4d1: PosicaoEstribo, numeradas depois das de flexão
    compativel_sapatacalc: bool = False            # D-382: regras do SapataCalc (sem as recomendações adotadas)

    @property
    def massa(self) -> float:
        return sum(p.massa for p in self.posicoes) + sum(e.massa for e in self.estribos)


def _coords_malha(span: float, cob: float, phi: float, n: int, s: float, folga: float = 0.0) -> list:
    x0 = -span / 2 + cob + phi / 20.0 + folga
    if folga > 0 and n > 1:
        s = min(s, (span - 2 * (cob + phi / 20.0 + folga)) / (n - 1))
    return [x0 + i * s for i in range(n)]


def _folga_dobra(malhas: dict, chave: str, aco: str) -> float:
    face, eixo = chave.split("_")
    outra = malhas.get(f"{face}_{'y' if eixo == 'x' else 'x'}")
    if outra is None:
        return 0.0
    d = pino_gancho_cm(outra.phi, aco)
    return outra.phi / 10.0 + (0.0 if d is None else d / 2.0)


def recuo_superior(d: SapataDados, eixo: str, compativel_sapatacalc: bool = False) -> float:
    """D-382 (recomendação adotada em 15/11/2026): quanto (cm, de cada lado) a camada superior paralela a `eixo` entra
    em relação às barras de baixo paralelas a ela (a malha inferior e as faixas sob os pilares no mesmo eixo): o maior
    ø + D/2 entre elas (o fim da dobra de baixo, a mesma folga da 2ª camada em `_folga_dobra`) + ø_sup de folga
    livre. As pernas de cima descem por dentro das de baixo e se apoiam no trecho reto da malha inferior, longe do arco
    da dobra (a regra ø_inf + ø_sup da 1ª redação da D-382 punha a ponta sobre o arco; o detector de colisão mostrou).
    Sem barra de baixo paralela ou no modo SapataCalc, zero (a superior sem inferior paralela fica como no SapataCalc;
    D-382). Bitola sem pino na Tabela 9.1: só ø (o aviso «gancho não conferido» já sai)."""
    sup = d.malhas.get(f"superior_{eixo}")
    baixo = [m.phi for m in (d.malhas.get(f"inferior_{eixo}"),) if m is not None]
    baixo += [f.phi for f in d.faixas.values() if f.eixo == eixo]
    if compativel_sapatacalc or sup is None or not baixo:
        return 0.0

    def dobra(phi):
        pino = pino_gancho_cm(phi, d.aco)
        return phi / 10.0 + (0.0 if pino is None else pino / 2.0)
    return max(dobra(phi) for phi in baixo) + sup.phi / 10.0


def _reta_superior(d: SapataDados, eixo: str, compativel_sapatacalc: bool) -> int:
    """cm, reta externa da superior paralela a `eixo` sem `vao` (vão inteiro): para baixo com o recuo (D-382)."""
    vao = (d.B if eixo == "x" else d.L) * 100
    recuo = 2 * recuo_superior(d, eixo, compativel_sapatacalc)
    return (para_baixo if recuo else arred)(vao - 2 * d.cobrimento * 100 - recuo)


def _recuo_da_outra(d: SapataDados, chave: str, compativel_sapatacalc: bool) -> float:
    """D-382: cm a mais na folga das pontas da camada superior, porque as pernas da outra camada superior entram o
    recuo efetivo dela, (vão − 2c − reta)/2 com a reta já arredondada para baixo (as barras da camada ficam fora da
    dobra delas, como na inferior)."""
    face, eixo = chave.split("_")
    outro = "y" if eixo == "x" else "x"
    m = d.malhas.get(f"superior_{outro}")
    if face != "superior" or m is None or m.vao is not None or m.trecho is not None:
        return 0.0
    if not recuo_superior(d, outro, compativel_sapatacalc):
        return 0.0
    vao = (d.B if outro == "x" else d.L) * 100
    return (vao - 2 * d.cobrimento * 100 - _reta_superior(d, outro, compativel_sapatacalc)) / 2.0


def para_baixo(x: float) -> int:
    """D-382 (recomendação adotada em 15/11/2026): perna que vai até o cobrimento, em cm inteiros para baixo (a ponta
    não come o cobrimento nominal; tolerância de 1e−6)."""
    if not math.isfinite(x):
        raise ValueError(f"medida de peça não finita: {x}")
    return int(math.floor(x + 1e-6))


def primeira_e_segunda(d: SapataDados) -> tuple[str, str]:
    """(eixo das barras da camada externa, da 2ª camada), D-423."""
    ext = d.camada_externa if d.camada_externa in ("x", "y") else "x"
    return ext, ("y" if ext == "x" else "x")


def perna_segunda_camada(perna_externa_cm: float, phi_1a_cm: float) -> int:
    """Perna da 2ª camada da malha inferior (a que apoia sobre a 1ª): a perna da 1ª menos 2ø da 1ª, arredondada para
    cima ao cm. Padrão das pranchas do escritório (004 e 006, D-423): as 26 sapatas têm a 1ª camada com h_borda − 2c e
    a 2ª com 2 cm a menos (24/22 com ø10 e h0 = 30; 34/32 com ø12,5 e h0 = 40). A barra apoia um ø acima e a ponta fica
    um ø abaixo da ponta da 1ª, por isso o arredondamento para cima não come o cobrimento (D-382)."""
    return arred(perna_externa_cm - 2 * phi_1a_cm)


PHI_PORTA_ESTRIBO_MIN = 8.0       # mm, D-427 (hipótese): porta-estribo no mínimo ø 8 e nunca menor que o estribo


def porta_estribos(d: SapataDados) -> Malha | None:
    """D-427 (decidida pelo Eng. Rodrigo em 20/11/2026): sem malha superior de cálculo, os estribos da malha única ganham
    barras construtivas no topo, uma em cada linha de ramos (os cantos de cima do estribo fechado precisam de barra
    longitudinal para o gancho a 135° envolver, NBR 6118:2023 9.4.6). Os ramos de cada estribo estão ao longo de x
    (SapataCalc design.malha_transversal), então as barras são paralelas a y, nas abscissas dos ramos. None sem
    estribos ou com armadura superior de cálculo."""
    e = d.estribos
    if e is None or any(k.startswith("superior") for k in d.malhas):
        return None
    xs = sorted({round(v, 4) for x0, _y0, x1, _y1 in e.pares for v in (x0, x1)})
    if not xs:
        return None
    # Eng. Rodrigo (21/11/2026, substitui o «só na região armada» de 20/11): a barra vai de cobrimento a cobrimento,
    # com a mesma reta da inferior paralela (sem o recuo D-382 da malha superior; confirmado por ele às 20h58 UTC)
    return Malha(phi=max(PHI_PORTA_ESTRIBO_MIN, float(e.phi)), n=len(xs), s=float(e.s), coordenadas=tuple(xs),
                 vao=(-d.L / 2, d.L / 2))


PHI_CONSTRUTIVA = 8.0      # mm, Eng. Rodrigo (27/11/2026, D-621): bitola mínima da construtiva do topo


def superior_construtiva(d: SapataDados) -> tuple[str, Malha] | None:
    """Pedido do Eng. Rodrigo (27/11/2026, sapatas especiais): com armadura superior de cálculo numa direção só, a outra
    direção do topo recebe armadura construtiva (secundária), para fechar a malha superior. Regra da armadura
    secundária de flexão (NBR 6118:2023, Tabela 19.1, a mesma do SapataCalc na distribuição da sapata de divisa,
    `sapatacalc.alavanca`): As/m ≥ 20 % da principal por metro, ≥ 0,9 cm²/m e ≥ 0,5·ρmín·h; espaçamento ≤ 33 cm
    (20.1). Bitola: Ø 8 (Eng. Rodrigo, 27/11/2026, D-621). Barras de cobrimento a cobrimento, distribuídas na
    largura inteira. None sem superior de cálculo, com as duas direções ou na trapezoidal (topo inclinado)."""
    from estructo.fundacoes.sapatas.sapatacalc import rules
    sup = [k for k in ("superior_x", "superior_y") if k in d.malhas]
    if len(sup) != 1 or d.h0 is not None:
        return None
    principal = d.malhas[sup[0]]
    if principal.trecho is not None or principal.vao is not None:
        return None
    eixo = sup[0][-1]
    outra = "y" if eixo == "x" else "x"
    largura_principal = d.L if eixo == "x" else d.B          # barras paralelas a x distribuídas ao longo de y
    largura = d.B if outra == "y" else d.L                    # as construtivas, paralelas a `outra`, ao longo dela
    phi = PHI_CONSTRUTIVA
    ab = rules.area_barra(phi)
    fyk = 600.0 if str(d.aco).startswith("60") else 500.0
    rho_min = rules.rho_min_material(float(d.fck or 20.0), fyk, 1.4, 1.15)
    as_m = max(principal.n * ab / largura_principal / 5, 0.9e-4, 0.5 * rho_min * d.h)
    util = largura - 2 * d.cobrimento - phi / 1000
    n = max(2, math.ceil(as_m * largura / ab - 1e-9), math.ceil(util / 0.33 - 1e-9) + 1)
    # Eng. Rodrigo (27/11/2026): reta e pernas como as da positiva paralela, até o limite sem interferência; como o
    # porta-estribos (D-427), sem o recuo D-382 da malha superior (vão = a sapata inteira)
    comp = d.L if outra == "y" else d.B
    return f"superior_{outra}", Malha(phi=phi, n=n, s=util / (n - 1), vao=(-comp / 2, comp / 2))


def detalhar(d: SapataDados, compativel_sapatacalc: bool | None = None) -> ArmacaoSapata:
    """Posições e estribos da sapata. D-382 (recomendações adotadas em 15/11/2026, aguardam o Eng. Rodrigo):
    - a perna que vai até o cobrimento é arredondada para baixo (o SapataCalc arredonda para cima e a ponta come até
      1 cm do cobrimento);
    - a malha superior fica por dentro da inferior: a reta da superior perde 2·(ø_inf + D_inf/2 + ø_sup)
      (`recuo_superior`),
      e as pernas descem por dentro das de baixo até se apoiarem no trecho reto da malha inferior; as barras da
      superior começam depois da dobra da outra camada superior, já recuada;
    - com estribos, as malhas ficam por dentro deles: as camadas sobem (e as pernas perdem) um ø do estribo.
    `compativel_sapatacalc=True` (ou o campo dos dados) volta às regras do SapataCalc (referência de aceite do desenho,
    D-149)."""
    if compativel_sapatacalc is None:
        compativel_sapatacalc = bool(d.compativel_sapatacalc)
    erros = validar(d)
    if erros:
        raise ValueError("; ".join(erros))
    porta = None if compativel_sapatacalc or d.h0 is not None else porta_estribos(d)
    if porta is not None:
        d = replace(d, malhas={**d.malhas, "superior_y": porta})
    construtiva = None if compativel_sapatacalc else superior_construtiva(d)
    if construtiva is not None:
        d = replace(d, malhas={**d.malhas, construtiva[0]: construtiva[1]})
    B, L, cob = d.B * 100, d.L * 100, d.cobrimento * 100
    trap = d.h0 is not None
    hb = (d.h0 if trap else d.h) * 100
    avisos = []
    for phi in sorted({m.phi for m in d.malhas.values()} | {f.phi for f in d.faixas.values()}):
        pmin = perna_minima_gancho(phi, d.aco)
        if pmin is None:
            avisos.append(f"ø{br_num(phi, 1)}: pino fora da Tabela 9.1 para o aço {d.aco}; gancho não conferido.")
        elif hb - 2 * cob < pmin - 1e-6:
            avisos.append(f"ø{br_num(phi, 1)}: perna de {br_num(hb - 2 * cob, 1)} cm menor que a do gancho a 90° "
                          f"(8ø + D/2 + ø = {br_num(pmin, 1)} cm; NBR 6118 9.4.2.3): reduza ø ou aumente "
                          + ("h0." if trap else "h."))
    phi_cm = {ch: m.phi / 10.0 for ch, m in d.malhas.items()}
    ext, inter = primeira_e_segunda(d)
    desconto = {f"inferior_{inter}": phi_cm.get(f"inferior_{ext}", 0.0),
                f"superior_{inter}": phi_cm.get(f"superior_{ext}", 0.0)}
    perna_de = arred if compativel_sapatacalc else para_baixo
    # D-382: com estribos, as malhas ficam por dentro deles (um ø do estribo em cima e embaixo)
    est = 0.0 if (compativel_sapatacalc or d.estribos is None) else d.estribos.phi / 10.0
    # D-382: as pernas da superior descem por dentro das de baixo e se apoiam na malha inferior (espessura das duas
    # camadas de baixo; a 2ª camada é a maior bitola entre a malha em y e as faixas)
    apoio = 0.0 if compativel_sapatacalc else (
        phi_cm.get(f"inferior_{ext}", 0.0)
        + max([phi_cm.get(f"inferior_{inter}", 0.0)] + [f.phi / 10.0 for f in d.faixas.values()]))
    posicoes = []
    for chave in ORDEM_MALHAS:
        if chave == "superior_x":
            _faixas(d, posicoes, avisos, cob, hb, phi_cm.get(f"inferior_{ext}", 0.0), perna_de, est)
        m = d.malhas.get(chave)
        if m is None:
            continue
        face, eixo = chave.split("_")
        if face == "superior" and trap and m.trecho is None:
            avisos.append(f"{NOME_MALHA[chave]}: armadura superior em sapata trapezoidal não detalhada (faces "
                          "inclinadas); detalhe à parte.")
            continue
        span_d = L if eixo == "x" else B
        vao = B if eixo == "x" else L
        origem, centro, altura = NOME_MALHA[chave], 0.0, hb
        if m.trecho is not None:                       # topo plano da plataforma (SapataCalc "trecho")
            t0, t1 = (v * 100 for v in m.trecho)
            coords = [u + (t0 + t1) / 2 for u in _coords_malha(t1 - t0, cob, m.phi, m.n, m.s * 100)]
            origem += ", no topo plano da plataforma"
        elif m.coordenadas is not None:                # associada: só fora das faixas (SapataCalc E10)
            coords = [v * 100 for v in m.coordenadas]
            origem += ", mínima fora das faixas sob os pilares"
        else:
            coords = _coords_malha(span_d, cob, m.phi, m.n, m.s * 100,
                                   _folga_dobra(d.malhas, chave, d.aco)
                                   + _recuo_da_outra(d, chave, compativel_sapatacalc))
        if m.vao is not None:                          # barras só no comprimento da plataforma, perna pela altura h
            v0, v1 = (v * 100 for v in m.vao)
            vao, centro, altura = v1 - v0, (v0 + v1) / 2, d.h * 100
        # D-382: a superior por dentro da inferior paralela a ela (`recuo_superior` de cada lado); a reta vai ao cm
        # para baixo para o arredondamento não pôr a ponta de volta sobre a dobra de baixo
        # (só no vão inteiro: a superior só da plataforma, `vao`, tem as pernas longe das dobras de baixo)
        recuo = 2 * recuo_superior(d, eixo, compativel_sapatacalc) if (face == "superior" and m.vao is None) else 0.0
        if chave == f"inferior_{inter}" and not compativel_sapatacalc:
            perna = perna_segunda_camada(altura - 2 * cob - est, phi_cm.get(f"inferior_{ext}", 0.0))
        else:
            perna = perna_de(altura - 2 * cob - est - desconto.get(chave, 0.0)
                             - (est + apoio if face == "superior" else 0.0))
        pos = Posicao(nome=f"N{len(posicoes) + 1}", chave=chave, face=face, direcao=eixo, phi=float(m.phi),
                      quantidade=m.n, espacamento=m.s * 100,
                      reta=(para_baixo if recuo else arred)(vao - 2 * cob - recuo),
                      perna=perna, coordenadas=coords,
                      origem=origem, centro=centro)
        if porta is not None and chave == "superior_y":
            pos.origem = "Porta-estribos (construtiva, D-427): uma barra no topo em cada linha de ramos dos estribos"
            avisos.append(f"{pos.nome}: porta-estribos construtivos no topo, nos cantos de cima dos estribos (D-427, "
                          "decidida pelo Eng. Rodrigo em 20/11/2026).")
        if construtiva is not None and chave == construtiva[0]:
            pos.origem = ("Construtiva (armadura secundária, NBR 6118 Tabela 19.1: ≥ 20 % da principal, ≥ 0,9 cm²/m, "
                          "≥ 0,5·ρmín·h; s ≤ 33 cm; D-621)")
        posicoes.append(pos)
        if pos.comprimento > BARRA_COMERCIAL + 1e-6:
            avisos.append(f"{pos.nome}: C = {pos.comprimento} cm passa da barra comercial de 12 m; emendas por "
                          "traspasse não detalhadas.")
    if not compativel_sapatacalc:
        avisos.append("Hipótese da D-382, aguardando o Eng. Rodrigo: pernas arredondadas para baixo; malha superior "
                      "por dentro da inferior, com as pernas apoiadas nela; malhas por dentro dos estribos.")
    arm = ArmacaoSapata(d, posicoes, avisos, _estribos(d, len(posicoes) + 1, avisos), compativel_sapatacalc)
    if d.tqs:                                          # T.5N3e: números e medidas do desenho do TQS
        from estructo.tqs.armadura_sapatas import aplicar
        arm = aplicar(arm, d.tqs)
    return arm


def altura_estribo(d: SapataDados, par) -> int:
    """cm, altura externa do estribo: altura da sapata − 2c no ponto; na trapezoidal a menor dos dois ramos, de 5 em 5
    cm para baixo (SapataCalc design.malha_transversal)."""
    x0, y0, x1, y1 = par
    hh = min(espessura(d, x0, y0), espessura(d, x1, y1)) - 2 * d.cobrimento
    return arred(math.floor(hh * 20 + 1e-9) / 20 * 100) if d.h0 is not None else arred(hh * 100)


def _estribos(d: SapataDados, primeiro: int, avisos: list) -> list:
    """A malha única de estribos numa posição (SapataCalc armacao._estribos): b = s + ø; h = altura − 2c no ponto,
    na trapezoidal a menor dos dois ramos, de 5 em 5 cm para baixo (design.malha_transversal)."""
    e = d.estribos
    if e is None:
        return []
    alturas = [altura_estribo(d, par) for par in e.pares]
    pos = PosicaoEstribo(nome=f"N{primeiro}", phi=float(e.phi), b=arred((e.s + e.phi / 1000) * 100),
                         alturas=alturas, gancho=arred(gancho_estribo_cm(e.phi, d.aco)),
                         tracos=[tuple(v * 100 for v in par) for par in e.pares], espacamento=e.s * 100,
                         origem=f"Malha única de estribos, grade regular de {br_num(e.s * 100, 0)} × "
                                f"{br_num(e.s * 100, 0)} cm")
    avisos.append("Estribos nos pares de ramos do dimensionamento (punção e cortante numa malha única, sem estribos "
                  "sobrepostos); a conferência à punção e ao cortante é a do dimensionamento.")
    return [pos]


def _aviso_12m(pos: Posicao, avisos: list) -> None:
    if pos.comprimento > BARRA_COMERCIAL + 1e-6:
        avisos.append(f"{pos.nome}: C = {pos.comprimento} cm passa da barra comercial de 12 m; emendas por "
                      "traspasse não detalhadas.")


def _faixas(d: SapataDados, posicoes: list, avisos: list, cob: float, hb: float, phi_x: float, perna_de=arred,
            est: float = 0.0) -> None:
    """Faixas transversais sob os pilares, na ordem dos pilares, depois das malhas inferiores (SapataCalc): barras
    inferiores centradas no pilar, perna menor de um ø da malha inferior em x (2ª camada), reta pelo vão inteiro."""
    for pid, _contorno in d.pilares:
        fx = d.faixas.get(pid)
        if fx is None:
            continue
        centro = centro_pilar(_contorno)[0 if fx.eixo == "y" else 1] * 100
        s = fx.s * 100
        coords = [centro + (i - (fx.n - 1) / 2) * s for i in range(fx.n)]
        vao = (d.B if fx.eixo == "x" else d.L) * 100
        pos = Posicao(nome=f"N{len(posicoes) + 1}", chave=f"faixa_{pid}", face="inferior", direcao=fx.eixo,
                      phi=float(fx.phi), quantidade=fx.n, espacamento=s, reta=arred(vao - 2 * cob),
                      perna=(arred(hb - 2 * cob - est - phi_x) if perna_de is arred
                             else perna_segunda_camada(hb - 2 * cob - est, phi_x)), coordenadas=coords,
                      origem=f"Faixa transversal sob {pid}, barras paralelas a {fx.eixo}", pilar=pid)
        posicoes.append(pos)
        _aviso_12m(pos, avisos)


# --- gravação (P.6a3a): os dados no documento, em JSON ------------------------------------------------------------
CAMPOS_DADOS = ("nome", "B", "L", "h", "h0", "cobrimento", "aco", "fck", "folga")


def para_dict(d: SapataDados) -> dict:
    erros = validar(d)
    if erros:
        raise ValueError("; ".join(erros))
    return {**{c: getattr(d, c) for c in CAMPOS_DADOS},
            "malhas": {k: [m.phi, m.n, m.s] + _extras_malha(m) for k, m in d.malhas.items()},
            "pilares": [[nome, [list(p) for p in contorno]] for nome, contorno in d.pilares],
            "faixas": {pid: [f.eixo, f.phi, f.n, f.s] for pid, f in d.faixas.items()},
            **({"estribos": [d.estribos.phi, d.estribos.s, [list(p) for p in d.estribos.pares]]}
               if d.estribos is not None else {}),
            **({"compativel_sapatacalc": True} if d.compativel_sapatacalc else {}),
            **({"camada_externa": d.camada_externa} if d.camada_externa != "x" else {}),
            **({"parede": True} if d.parede else {}),
            **({"tqs": d.tqs} if d.tqs else {}),
            **({"perfis": {n: [[list(p) for p in c] for c in cs] for n, cs in d.perfis.items()}} if d.perfis else {}),
            **({"placas": {n: [placa_de_base.para_dict(p) for p in ps] for n, ps in d.placas.items()}} if d.placas else {})}


def _extras_malha(m: Malha) -> list:
    extras = {nome: list(v) for nome, v in (("coordenadas", m.coordenadas), ("trecho", m.trecho), ("vao", m.vao))
              if v is not None}
    return [extras] if extras else []


def _malha_de_lista(v) -> Malha:
    """[ø, n, s] ou [ø, n, s, {coordenadas, trecho, vao}] (P.6a4c)."""
    if not isinstance(v, list) or len(v) not in (3, 4):
        raise ValueError("malha: esperado [ø, n, s] ou [ø, n, s, {...}]")
    extras = v[3] if len(v) == 4 else {}
    if not isinstance(extras, dict) or set(extras) - {"coordenadas", "trecho", "vao"}:
        raise ValueError("malha: extras desconhecidos")
    if not all(isinstance(x, list) for x in extras.values()):
        raise ValueError("malha: posições, trecho e vão em lista")
    return Malha(float(v[0]), v[1], float(v[2]), **{k: tuple(x) for k, x in extras.items()})


def de_dict(dados: dict) -> SapataDados:
    if not isinstance(dados, dict):
        raise ValueError("dados da sapata: esperado objeto")
    desconhecidos = (set(dados) - set(CAMPOS_DADOS)
                     - {"malhas", "pilares", "faixas", "estribos", "compativel_sapatacalc",
                                              "camada_externa", "parede", "tqs", "perfis", "placas"})
    if desconhecidos:
        raise ValueError(f"dados da sapata: campos desconhecidos {sorted(desconhecidos)}")
    for campo, tipo in (("malhas", dict), ("faixas", dict), ("pilares", list), ("estribos", list), ("tqs", dict), ("perfis", dict), ("placas", dict)):
        if dados.get(campo) is not None and not isinstance(dados[campo], tipo):
            raise ValueError(f"dados da sapata: {campo} em formato inválido")
    try:
        malhas = {k: _malha_de_lista(v) for k, v in (dados.get("malhas") or {}).items()}
        pilares = [(str(nome), [tuple(p) for p in contorno]) for nome, contorno in (dados.get("pilares") or [])]
        perfis = {str(n): [[(float(x), float(y)) for x, y in c] for c in cs] for n, cs in (dados.get("perfis") or {}).items()}
        placas = {str(n): [placa_de_base.de_dict(p) for p in ps] for n, ps in (dados.get("placas") or {}).items()}
        faixas = {str(pid): FaixaPilar(str(v[0]), float(v[1]), v[2], float(v[3]))
                  for pid, v in (dados.get("faixas") or {}).items()}
    except (TypeError, ValueError, IndexError) as erro:
        raise ValueError(f"dados da sapata: malhas ou pilares inválidos ({erro})") from erro
    try:
        est = dados.get("estribos")
        estribos = (None if est is None else
                    Estribos(float(est[0]), float(est[1]), tuple(tuple(float(v) for v in p) for p in est[2])))
    except (TypeError, ValueError, IndexError) as erro:
        raise ValueError(f"dados da sapata: estribos inválidos ({erro})") from erro
    d = SapataDados(**{c: dados[c] for c in CAMPOS_DADOS if c in dados}, malhas=malhas, pilares=pilares,
                    faixas=faixas, estribos=estribos,
                    compativel_sapatacalc=dados.get("compativel_sapatacalc", False) is True,
                    camada_externa=dados.get("camada_externa", "x"), parede=dados.get("parede", False) is True,
                    tqs=dict(dados.get("tqs") or {}), perfis=perfis, placas=placas)
    erros = validar(d)
    if erros:
        raise ValueError("; ".join(erros))
    return d


def dados_iniciais() -> SapataDados:
    """Sapata nova: o caso 2,00 × 3,00 × 0,60 m do SapataCalc (c = 5 cm, ø12,5 nas duas direções, pilar 40 × 40)."""
    return SapataDados(nome="S1", B=2.0, L=3.0, h=0.6, cobrimento=0.05, aco="50A",
                          malhas={"inferior_x": Malha(12.5, 23, (3.00 - 0.10 - 0.0125) / 22),
                                  "inferior_y": Malha(12.5, 15, (2.00 - 0.10 - 0.0125) / 14)},
                          pilares=[("P1", [(-0.2, -0.2), (0.2, -0.2), (0.2, 0.2), (-0.2, 0.2)])])


def dados_da_corrida(nome: str, resultado, comprimento: float, bw: float, h: float, cobrimento: float,
                     fck: float | None, phi: float, aco: str = "50A") -> SapataDados:
    """Sapata corrida sob parede (sapatas especiais, fatia 3, 27/11/2026) no detalhe da sapata: x = largura B
    (transversal à parede), y = o trecho de `comprimento` (m) ao longo dela; a parede é o «pilar» (`parede=True`, sem
    arranques). Principal (paralela a x) com o espaçamento do cálculo por metro (`corrida.calcular`) no comprimento;
    distribuição (paralela a y) com as barras do cálculo na largura."""
    util = comprimento - 2 * cobrimento - phi / 1000
    n = math.ceil(util / resultado.s_principal - 1e-9) + 1
    B = resultado.B
    return SapataDados(nome=nome, B=B, L=comprimento, h=h, cobrimento=cobrimento, aco=aco, fck=fck,
                       malhas={"inferior_x": Malha(phi, n, util / (n - 1)),
                               "inferior_y": Malha(phi, resultado.n_dist, resultado.s_dist)},
                       pilares=[("PAREDE", [(-bw / 2, -comprimento / 2), (bw / 2, -comprimento / 2),
                                            (bw / 2, comprimento / 2), (-bw / 2, comprimento / 2)])],
                       parede=True)
