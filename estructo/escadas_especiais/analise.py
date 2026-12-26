"""K.9d1: análise das escadas especiais em cascas, com o solver próprio (ADR-0012). Sem Qt. Hipóteses na D-2723.

Tipos (`EscadaEspecial.tipo`):
- «Helicoidal»: laje em helicoide de raio R (no eixo) e largura b, sem apoio no meio;
- «Em L» e «Em U»: dois lances inclinados e o patamar entre eles, com ou sem apoio na borda de fora do patamar;
- «Balanço» e «Viga central»: viga inclinada em barras e cada degrau uma placa em casca, presa à viga.

Modelo:
- a laje fica na superfície média, com a espessura perpendicular a ela; os degraus entram só como peso (rigidez a favor
  da segurança nos deslocamentos). Elemento `casca.Casca` (MITC4 e membrana); no helicoide, `empenada=True`;
- viga: barra de Euler-Bernoulli no eixo da seção; os nós da raiz de cada degrau seguem o nó da viga (corpo rígido);
- pé e topo «Engastado» (6 GL) ou «Apoiado» (3 translações, giros livres; na viga, a torção travada);
- casos «G» (peso próprio, degraus e revestimento) e «Q» (acidental), por m² em planta, e, na Viga central, «Q1» (a
  acidental só de um lado); análise elástica linear, módulo
  secante e seção bruta.

Resultados por elemento, por metro, nos eixos da escada: 1 no sentido da subida, 2 transversal (para a esquerda de quem
sobe); no patamar, os do primeiro lance. N > 0 traciona; M > 0 traciona a face de BAIXO (M11 arma a direção 1); Q1 tem o
sinal de `v`. `esforcos_na_secao` soma os esforços de uma seção transversal de lance pelas forças nodais dos elementos, em equilíbrio exato com as cargas.

Eixos globais: x no sentido da subida do primeiro lance, y para a esquerda dele, z para cima; origem no eixo do pé.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from estructo.analitico.solver import casca as cs
from estructo.analitico.solver import nucleo as nu

TIPOS = ("Helicoidal", "Em L", "Em U", "Balanço", "Viga central")
COM_VIGA = ("Balanço", "Viga central")
APOIOS = ("Engastado", "Apoiado")
CASOS = ("G", "Q")
CASO_UM_LADO = "Q1"               # Viga central: a acidental só nos degraus da esquerda de quem sobe (torção da viga)
DRILLING = 1.0                    # γ/G do giro no plano da casca: o helicoide precisa dele inteiro (D-2725)
ELEMENTOS_ALVO = 1200             # a malha engrossa acima disto, para a tela não esperar mais que alguns segundos
SECIONAVEIS = ("Lance", "Lance 1", "Lance 2")
GRANDEZAS = ("n11", "n22", "n12", "m11", "m22", "m12", "q1", "q2")
NU = 0.2                         # NBR 6118:2023, 8.2.9
GAMA = 25.0                      # kN/m³, concreto armado
PRESO = (True,) * 6
ARTICULADO = (True, True, True, False, False, False)


class ErroEscada(ValueError):
    """Dados que o modelo não aceita (mensagem para a tela)."""


@dataclass
class EscadaEspecial:
    tipo: str
    largura: float               # m, b
    espessura: float             # m, da laje (perpendicular) ou da placa do degrau (Balanço, Viga central)
    piso: float                  # m, na linha do eixo
    espelho: float               # m
    degraus: int                 # do primeiro lance (ou da escada toda, sem patamar)
    degraus_2: int = 0           # do segundo lance (Em L, Em U)
    patamar: float = 0.0         # m, comprimento do patamar no sentido do primeiro lance (Em U; no L é a largura)
    vao_central: float = 0.0     # m, o vão livre entre os lances (Em U)
    raio: float = 0.0            # m, do eixo da escada em planta (Helicoidal)
    viga_b: float = 0.0          # m
    viga_h: float = 0.0          # m, perpendicular ao eixo
    revestimento: float = 1.0    # kN/m² em planta
    acidental: float = 3.0       # kN/m² em planta (NBR 6120:2019, com acesso público)
    fck: float = 25.0            # MPa
    apoio_pe: str = "Engastado"
    apoio_topo: str = "Engastado"
    patamar_apoiado: bool = False
    modulo: float | None = None  # kN/m²; None = o secante da NBR 6118:2023, 8.2.8
    # VI.10e8 (D-3000, D-3001): os lances lisos do modelo com o patamar que só eles sustentam (Em L e Em U)
    espessura_patamar: float = 0.0    # m; 0 = a dos lances
    largura_2: float = 0.0            # m, do segundo lance; 0 = a do primeiro
    degrau_no_patamar: bool = False   # o último piso de cada lance é o patamar ou a chegada: n espelhos e n − 1 pisos
    revestimento_patamar: float | None = None     # kN/m²; None = o dos lances
    acidental_patamar: float | None = None        # kN/m²; None = a dos lances

    @property
    def b2(self) -> float:
        return self.largura_2 or self.largura

    @property
    def planta_1(self) -> float:
        """m, o comprimento do primeiro lance em planta."""
        return (self.degraus - self.degrau_no_patamar) * self.piso

    @property
    def planta_2(self) -> float:
        return (self.degraus_2 - self.degrau_no_patamar) * self.piso

    @property
    def patamar_x(self) -> float:
        """m, o patamar no sentido do primeiro lance."""
        return self.patamar if self.tipo == "Em U" else self.b2

    @property
    def patamar_y(self) -> float:
        """m, o patamar na largura do primeiro lance."""
        return self.largura + self.vao_central + self.b2 if self.tipo == "Em U" else self.largura

    def planta_de(self, trecho: str) -> float:
        """m, o comprimento do lance em planta."""
        return self.planta_2 if trecho == "Lance 2" else self.planta_1

    def espessura_de(self, trecho: str) -> float:
        return self.espessura_patamar or self.espessura if trecho == "Patamar" else self.espessura

    def largura_de(self, trecho: str) -> float:
        """m, a largura do lance."""
        return self.b2 if trecho == "Lance 2" else self.largura


@dataclass
class Malha:
    nos: list = field(default_factory=list)
    cascas: list = field(default_factory=list)               # quádruplas de nós, 1→2 no sentido da subida
    faixas: list = field(default_factory=list)               # por trecho: filas de elementos, do pé para o topo
    nomes: list = field(default_factory=list)                # o nome de cada trecho
    pe: list = field(default_factory=list)
    topo: list = field(default_factory=list)
    patamar: list = field(default_factory=list)              # nós da borda apoiada do patamar
    viga: list = field(default_factory=list)                 # nós do eixo da viga, do pé para o topo
    ligacoes: list = field(default_factory=list)             # (nó da viga, nó da raiz do degrau)


@dataclass
class ResultadoCaso:
    deslocamentos: np.ndarray    # nós × 6, globais (m, rad)
    elementos: np.ndarray        # cascas × 8 (GRANDEZAS), kN e m por metro
    reacoes: dict                # {"pe" | "topo" | "patamar": (força global, momento global no centro dos nós)}
    carga: float                 # kN, a carga vertical total aplicada
    viga: list                   # por barra da viga: 12 forças de ponta, eixos locais (`nucleo.Resultado.esforcos`)
    forcas: list = field(default_factory=list, repr=False)   # por casca: as 24 forças nodais globais


def validar(e: EscadaEspecial) -> None:
    if e.tipo not in TIPOS:
        raise ErroEscada(f"tipo de escada desconhecido: {e.tipo}")
    for nome in ("patamar", "vao_central", "raio", "viga_b", "viga_h", "revestimento", "acidental"):
        if not math.isfinite(getattr(e, nome)):
            raise ErroEscada(f"{nome}: valor inválido")
    for nome in ("largura", "espessura", "piso", "espelho", "fck"):
        if not (math.isfinite(getattr(e, nome)) and getattr(e, nome) > 0):
            raise ErroEscada(f"{nome}: precisa ser maior que zero")
    if e.degraus < 1:
        raise ErroEscada("degraus: pelo menos um")
    if min(e.revestimento, e.acidental, e.revestimento_patamar or 0.0, e.acidental_patamar or 0.0) < 0:
        raise ErroEscada("cargas negativas")
    if e.apoio_pe not in APOIOS or e.apoio_topo not in APOIOS:
        raise ErroEscada(f"apoio: {' ou '.join(APOIOS)}")
    if e.tipo == "Helicoidal":
        if e.raio <= e.largura / 2:
            raise ErroEscada("raio: no eixo da escada, maior que metade da largura")
        if e.apoio_pe != "Engastado" or e.apoio_topo != "Engastado":
            raise ErroEscada("a escada helicoidal sem apoio no meio precisa ser engastada no pé e no topo")
    if e.tipo in ("Em L", "Em U") and e.degraus_2 < 1:
        raise ErroEscada("degraus do segundo lance: pelo menos um")
    if e.tipo == "Em U" and (e.patamar <= 0 or e.vao_central < 0):
        raise ErroEscada("patamar: comprimento maior que zero e vão central não negativo")
    if (e.espessura_patamar or e.largura_2 or e.degrau_no_patamar) and e.tipo not in ("Em L", "Em U"):
        raise ErroEscada("patamar com espessura própria, lances de larguras diferentes e degrau no patamar: só em L e em U")
    if not all(math.isfinite(v) and v >= 0 for v in (e.espessura_patamar, e.largura_2)):
        raise ErroEscada("espessura do patamar e largura do segundo lance: não negativas")
    if e.degrau_no_patamar and min(e.degraus, e.degraus_2) < 2:
        raise ErroEscada("degraus: pelo menos dois por lance")
    if e.tipo in COM_VIGA:
        if e.viga_b <= 0 or e.viga_h <= 0:
            raise ErroEscada("viga: largura e altura maiores que zero")
        if e.tipo == "Viga central" and e.viga_b >= e.largura:
            raise ErroEscada("viga: mais estreita que a escada")


# ------------------------------------------------------------------------------------------------------------ malha
def _div(comprimento: float, tamanho: float) -> int:
    return max(1, math.ceil(comprimento / tamanho - 1e-9))


def _grade(m: Malha, ponto, ns: int, nt: int, nome: str, existentes: dict | None = None) -> list[list[int]]:
    """A grade de `ponto(i, j)` com i na subida (0..ns) e j para a esquerda (0..nt); `existentes` {(i, j): nó}."""
    ids = [[(existentes or {}).get((i, j), -1) for j in range(nt + 1)] for i in range(ns + 1)]
    for i in range(ns + 1):
        for j in range(nt + 1):
            if ids[i][j] < 0:
                ids[i][j] = len(m.nos)
                m.nos.append(tuple(float(v) for v in ponto(i, j)))
    filas = []
    for i in range(ns):
        filas.append(list(range(len(m.cascas), len(m.cascas) + nt)))
        m.cascas += [(ids[i][j], ids[i + 1][j], ids[i + 1][j + 1], ids[i][j + 1]) for j in range(nt)]
    m.faixas.append(filas)
    m.nomes.append(nome)
    return ids


def gerar_malha(e: EscadaEspecial, tamanho: float = 0.15) -> Malha:
    validar(e)
    m = Malha()
    b, p, h = e.largura, e.piso, e.espelho
    nt = max(2, _div(b, tamanho))
    if e.tipo == "Helicoidal":
        nt += nt % 2                           # par: a acidental em meia largura (`partes_da_acidental`)
        R, ang, H = e.raio, e.degraus * p / e.raio, e.degraus * h
        # o arco também pela borda de fora e a no máximo 5° por elemento
        ns = max(_div((R + b / 2) * ang, tamanho), _div(ang, math.radians(5.0)))

        def ponto(i, j):                       # o eixo sai da origem no sentido +x e vira para a esquerda
            fi, r = ang * i / ns, R + b / 2 - b * j / nt
            return r * math.sin(fi), R - r * math.cos(fi), H * i / ns
        ids = _grade(m, ponto, ns, nt, "Lance")
        m.pe, m.topo = ids[0], ids[-1]
        return m
    if e.tipo in COM_VIGA:
        return _malha_com_viga(e, m, tamanho)
    L1, H1, L2, H2 = e.planta_1, e.degraus * h, e.planta_2, e.degraus_2 * h
    b2, nt2 = e.b2, max(2, _div(e.b2, tamanho))
    n1, n2 = _div(math.hypot(L1, H1), tamanho), _div(math.hypot(L2, H2), tamanho)
    a = _grade(m, lambda i, j: (L1 * i / n1, -b / 2 + b * j / nt, H1 * i / n1), n1, nt, "Lance 1")
    m.pe = a[0]
    if e.tipo == "Em L":
        np_ = nt2
        c = _grade(m, lambda i, j: (L1 + b2 * i / np_, -b / 2 + b * j / nt, H1), np_, nt, "Patamar",
                   {(0, j): a[-1][j] for j in range(nt + 1)})
        # o segundo lance sobe para a esquerda (+y); a esquerda dele é −x
        d = _grade(m, lambda i, j: (L1 + b2 - b2 * j / nt2, b / 2 + L2 * i / n2, H1 + H2 * i / n2), n2, nt2, "Lance 2",
                   {(0, j): c[np_ - j][nt] for j in range(nt2 + 1)})
        m.topo = d[-1]
        m.patamar = c[-1] if e.patamar_apoiado else []
        return m
    ng = _div(e.vao_central, tamanho) if e.vao_central > 1e-9 else 0
    ys = [-b / 2 + b * j / nt for j in range(nt + 1)] + [b / 2 + e.vao_central * j / ng for j in range(1, ng + 1)]
    y2 = b / 2 + e.vao_central
    ys += [y2 + b2 * j / nt2 for j in range(1, nt2 + 1)]
    np_ = _div(e.patamar, tamanho)
    c = _grade(m, lambda i, j: (L1 + e.patamar * i / np_, ys[j], H1), np_, len(ys) - 1, "Patamar",
               {(0, j): a[-1][j] for j in range(nt + 1)})
    ult = len(ys) - 1                                      # o segundo lance volta (−x); a esquerda dele é −y
    d = _grade(m, lambda i, j: (L1 - L2 * i / n2, y2 + b2 - b2 * j / nt2, H1 + H2 * i / n2), n2, nt2, "Lance 2",
               {(0, j): c[0][ult - j] for j in range(nt2 + 1)})
    m.topo = d[-1]
    m.patamar = c[-1] if e.patamar_apoiado else []
    return m


def _malha_com_viga(e: EscadaEspecial, m: Malha, tamanho: float) -> Malha:
    """Viga: nós no pé, no meio de cada degrau e no topo, no eixo da seção (o topo da viga encosta no fundo das placas na
    Viga central e no topo delas no Balanço). Placas soltas entre si, da face da viga para fora."""
    p, h, n = e.piso, e.espelho, e.degraus
    cos = p / math.hypot(p, h)
    zs = [h * (k + 1) - e.espessura / 2 for k in range(n)]                 # plano médio das placas
    folga = (e.espessura / 2 if e.tipo == "Balanço" else -e.espessura / 2) - e.viga_h / 2 / cos
    # a face de cima da viga passa pelo canto de trás da placa: no meio do degrau, meio espelho abaixo
    m.nos = [(0.0, 0.0, zs[0] - h + folga)] + [(p * (k + 0.5), 0.0, zs[k] - h / 2 + folga) for k in range(n)]
    m.nos.append((p * n, 0.0, zs[-1] + folga))
    m.viga = list(range(n + 2))
    m.pe, m.topo = [0], [n + 1]
    ns = max(2, _div(p, tamanho))
    y0 = e.viga_b / 2
    # Viga central: o degrau de um lado e do outro; Balanço: as placas à direita de quem sobe
    lados = [(-e.largura / 2, -y0), (y0, e.largura / 2)] if e.tipo == "Viga central" else [(-y0 - e.largura, -y0)]
    for k in range(n):
        for ya, yb in lados:
            nt = max(2, _div(yb - ya, tamanho))
            ids = _grade(m, lambda i, j, k=k, ya=ya, yb=yb, nt=nt: (p * (k + i / ns), ya + (yb - ya) * j / nt, zs[k]),
                         ns, nt, f"Degrau {k + 1}")
            raiz = 0 if abs(ya) < abs(yb) else nt
            m.ligacoes += [(k + 1, linha[raiz]) for linha in ids]
    return m


# --------------------------------------------------------------------------------------------------------- resolução
def tamanho_da_malha(e: EscadaEspecial, tamanho: float = 0.15, alvo: int = ELEMENTOS_ALVO) -> float:
    """`tamanho`, ou o primeiro maior que deixa a escada com até `alvo` elementos (no máximo 60 cm)."""
    while tamanho < 0.60 and len(gerar_malha(e, tamanho).cascas) > alvo:
        tamanho = min(0.60, tamanho * 1.1)
    return tamanho


def modulo(e: EscadaEspecial) -> float:
    if e.modulo is not None:
        return e.modulo
    from estructo.analitico.solver.snapshot import modulos
    return modulos(e.fck)[0]


def _parte_do_degrau(e: EscadaEspecial) -> float:
    vao = (e.largura - e.viga_b) / 2
    return e.largura ** 2 / 8 / (vao * (e.viga_b + vao) / 2)


def _cargas_por_area(e: EscadaEspecial, caso: str, patamar: bool) -> tuple[float, float]:
    """(por m² da superfície média, por m² em planta), kN/m², para baixo."""
    if caso == "Q":
        return 0.0, e.acidental if not patamar or e.acidental_patamar is None else e.acidental_patamar
    if caso == CASO_UM_LADO:
        # meia largura carregada, q·b/2 no braço b/4; o degrau (vão l, a partir da face da viga) leva a parte que dá o
        # mesmo momento de torção no eixo da viga, e a viga o resto da carga, sem excentricidade (`_barras`)
        return 0.0, e.acidental * _parte_do_degrau(e)
    degraus = 0.0 if patamar or e.tipo in COM_VIGA else GAMA * e.espelho / 2       # triângulo e·p/2 por piso p
    revestimento = e.revestimento if not patamar or e.revestimento_patamar is None else e.revestimento_patamar
    return GAMA * e.espessura_de("Patamar" if patamar else "Lance"), revestimento + degraus


def partes_da_acidental(e: EscadaEspecial, m: Malha) -> dict[str, set[int]]:
    """{caso: elementos carregados} das partes em que a acidental pode atuar sozinha nas escadas em laje (K.9d3, D-2726);
    a soma das partes é o caso «Q». Em L e Em U: cada lance e o patamar. Helicoidal: a metade de fora e a de dentro da
    largura, na metade de baixo e na de cima da escada. Com viga não há partes: o apoio da viga tem a linha de influência de um sinal só."""
    if m.viga:
        return {}
    if e.tipo != "Helicoidal":
        return {f"Q {nome}": {k for fila in filas for k in fila} for nome, filas in zip(m.nomes, m.faixas)}
    filas, saida = m.faixas[0], {}
    for lance, trecho in (("em baixo", filas[:len(filas) // 2]), ("em cima", filas[len(filas) // 2:])):
        meio = len(filas[0]) // 2                          # j cresce para a esquerda, que é o lado de dentro da curva
        saida[f"Q fora, {lance}"] = {k for fila in trecho for k in fila[:meio]}
        saida[f"Q dentro, {lance}"] = {k for fila in trecho for k in fila[meio:]}
    return {c: ks for c, ks in saida.items() if ks}


def _cascas(e: EscadaEspecial, m: Malha, caso: str, mod: float, reducao: dict | None = None) -> list:
    """`reducao`: {trecho: Ecs·Ic/(EI)eq}, a rigidez do trecho dividida por ele (17.3.2.1.1)."""
    saida = []
    parte = partes_da_acidental(e, m).get(caso)
    for nome, filas in zip(m.nomes, m.faixas):
        propria, planta = _cargas_por_area(e, "Q" if parte is not None else caso, nome == "Patamar")
        for k in (k for fila in filas for k in fila):
            nz = float(cs.eixos(np.array([m.nos[i] for i in m.cascas[k]]))[2][2])        # área em planta / área
            fora = k not in parte if parte is not None else caso == CASO_UM_LADO and m.nos[m.cascas[k][0]][1] < 0
            q = 0.0 if fora else planta
            saida.append(cs.Casca(m.cascas[k], mod / (reducao or {}).get(nome, 1.0), NU, e.espessura_de(nome),
                                  carga=(0.0, 0.0, -(propria + q * abs(nz))),
                                  empenada=e.tipo == "Helicoidal", drilling=DRILLING))
    return saida


def _barras(e: EscadaEspecial, m: Malha, caso: str, mod: float) -> list:
    from estructo.geometria.secoes import j_retangulo
    if not m.viga:
        return []
    bv, hv, p, h = e.viga_b, e.viga_h, e.piso, e.espelho
    cos = p / math.hypot(p, h)
    q = GAMA * bv * hv if caso == "G" else 0.0             # por metro do eixo da viga
    if e.tipo == "Viga central":                           # a faixa do degrau em cima da viga, que não tem casca
        q += cos * (bv * e.acidental if caso == "Q" else
                    e.acidental * (e.largura - _parte_do_degrau(e) * (e.largura - bv)) / 2 if caso == CASO_UM_LADO else
                    bv * (GAMA * (e.espessura + h / 2) + e.revestimento))
    return [nu.Elemento(i, j, mod, mod / (2 * (1 + NU)), bv * hv, bv * hv ** 3 / 12, hv * bv ** 3 / 12,
                        j_retangulo(bv, hv), q=(0.0, 0.0, -q)) for i, j in zip(m.viga, m.viga[1:])]


def _problema(e: EscadaEspecial, m: Malha, caso: str, reducao: dict | None = None) -> nu.Problema:
    mod = modulo(e)
    p = nu.Problema(list(m.nos), _barras(e, m, caso, mod), cascas=_cascas(e, m, caso, mod, reducao))
    livre = (True, True, True, True, False, False) if m.viga else ARTICULADO        # na viga, Mx global trava a torção
    for nos, tipo in ((m.pe, e.apoio_pe), (m.topo, e.apoio_topo)):
        for n in nos:
            p.restricoes[n] = PRESO if tipo == "Engastado" else livre
    for n in m.patamar:
        p.restricoes[n] = (False, False, True, False, False, False)
    p.ligacoes = [nu.Ligacao(a, b) for a, b in m.ligacoes]
    return p


def analisar(e: EscadaEspecial, malha: Malha | None = None, tamanho: float = 0.15, casos=None,
             reducao: dict | None = None) -> tuple[Malha, dict]:
    """(malha, {caso: ResultadoCaso}) dos casos G, Q e, na Viga central, Q1, elásticos lineares; as combinações somam os casos
    (`combinar`). `casos`: só estes, entre eles os de `partes_da_acidental`. `reducao`: a de `_cascas`."""
    m = malha or gerar_malha(e, tamanho)
    saida = {}
    for caso in casos or ((*CASOS, CASO_UM_LADO) if e.tipo == "Viga central" else CASOS):
        p = _problema(e, m, caso, reducao)
        r = nu.resolver(p)
        u = np.array(r.deslocamentos, float)
        el, forcas, total = [], [], 0.0
        for c, x in zip(p.cascas, r.cascas):
            loc = cs.local(c, p.nos)
            f = loc.t.T @ (loc.k @ (loc.t @ u.ravel()[loc.gl]) - loc.f)
            forcas.append(f)
            total += float(-(loc.t.T @ loc.f)[2::6].sum())
            el.append([x["nx"], x["ny"], x["nxy"], -x["mx"], -x["my"], -x["mxy"], x["qx"], x["qy"]])
        for b in p.elementos:
            total += -b.q[2] * math.dist(p.nos[b.i], p.nos[b.j])
        saida[caso] = ResultadoCaso(u, np.array(el), {
            nome: _soma(m, nos, r.reacoes) for nome, nos in (("pe", m.pe), ("topo", m.topo), ("patamar", m.patamar))
            if nos}, total, [np.array(x) for x in r.esforcos], forcas)
    return m, saida


def _soma(m: Malha, nos, reacoes) -> tuple[np.ndarray, np.ndarray]:
    x = np.array([m.nos[n] for n in nos], float)
    r = np.array([reacoes[n] for n in nos], float)
    centro = x.mean(axis=0)
    return r[:, :3].sum(axis=0), (r[:, 3:] + np.cross(x - centro, r[:, :3])).sum(axis=0)


def combinar(casos: dict, fatores: dict[str, float]) -> ResultadoCaso:
    """A combinação linear Σ fator · caso."""
    itens = [(casos[c], float(f)) for c, f in fatores.items()]

    def soma(fn):
        return sum(f * fn(r) for r, f in itens)
    a = itens[0][0]
    return ResultadoCaso(soma(lambda r: r.deslocamentos), soma(lambda r: r.elementos),
                         {k: tuple(soma(lambda r, k=k, i=i: r.reacoes[k][i]) for i in (0, 1)) for k in a.reacoes},
                         soma(lambda r: r.carga), [soma(lambda r, i=i: r.viga[i]) for i in range(len(a.viga))],
                         [soma(lambda r, i=i: r.forcas[i]) for i in range(len(a.forcas))])


def esforcos_na_raiz(m: Malha, r: ResultadoCaso) -> tuple[float, float]:
    """(M22, Q) de maior módulo na raiz dos degraus (Balanço e Viga central), na face da viga, em kN·m/m e kN/m: a média
    no piso pelas forças nodais, em equilíbrio exato. Os esforços de `elementos` são os do centro, a meio elemento da raiz,
    e ficam abaixo destes. M22 < 0 traciona a face de cima; Q em módulo."""
    raiz = {n for _v, n in m.ligacoes}
    momentos, cortantes = [], []
    for filas in m.faixas:
        mx = fz = 0.0
        xs = []
        for k in (k for fila in filas for k in fila):
            for a, n in enumerate(m.cascas[k]):
                if n in raiz:
                    f = r.forcas[k][6 * a:6 * a + 6]
                    mx, fz = mx + f[3], fz + f[2]
                    xs.append(m.nos[n][0])
        piso = max(xs) - min(xs)
        y = [m.nos[n][1] for fila in filas for k in fila for n in m.cascas[k]]
        lado = 1.0 if sum(y) > 0 else -1.0                 # o degrau sai da viga para +y ou para −y
        momentos.append(float(-lado * mx / piso))
        cortantes.append(float(abs(fz) / piso))
    return max(momentos, key=abs), max(cortantes)


def _centro_da_fila(m: Malha, fila, lado: int) -> np.ndarray:
    """O meio da largura no começo (0) ou no fim (1) da fila de elementos."""
    a, b = m.cascas[fila[0]][lado], m.cascas[fila[-1]][3 - lado]
    return (np.array(m.nos[a], float) + np.array(m.nos[b], float)) / 2


def esforcos_na_secao(m: Malha, r: ResultadoCaso, trecho: str, i: int) -> dict[str, float]:
    """Esforços na seção transversal de um lance entre as filas i − 1 e i (i = 0 no começo dele e i = número de filas no
    fim), em kN e kN·m, no centro da seção, em equilíbrio exato com as cargas acima dela. São as ações da parte de cima sobre a de baixo: `n` (> 0
    traciona), `v` (> 0 na normal, para cima), `v_lat` (> 0 para a esquerda de quem sobe), `m` (> 0 traciona a face de
    baixo), `m_lat` (> 0 em torno da normal para cima, mão direita) e `t` (> 0 em torno do sentido da subida).
    O patamar não tem seção que separe a escada em duas partes (os lances se prendem na borda dele): lá valem os esforços
    por metro de `elementos`."""
    if trecho not in SECIONAVEIS:
        raise ErroEscada(f"sem esforços de seção em «{trecho}»: use os esforços por metro")
    filas = m.faixas[m.nomes.index(trecho)]
    if not 0 <= i <= len(filas):
        raise IndexError("seção fora do trecho")
    fim = i == len(filas)                                  # a seção do fim: os nós de cima da última fila
    fila = filas[-1 if fim else i]
    nos_fila = (1, 2) if fim else (0, 3)
    ini = [m.cascas[k][nos_fila[0]] for k in fila] + [m.cascas[fila[-1]][nos_fila[1]]]
    x0 = np.array([m.nos[n] for n in ini], float)
    centro = (x0[0] + x0[-1]) / 2
    esq = (x0[-1] - x0[0]) / np.linalg.norm(x0[-1] - x0[0])
    F, M = np.zeros(3), np.zeros(3)
    for k in fila:
        for loc_no in nos_fila:                             # os nós da seção em cada elemento da fila
            f = r.forcas[k][6 * loc_no:6 * loc_no + 6]
            F += f[:3]
            M += f[3:] + np.cross(np.array(m.nos[m.cascas[k][loc_no]]) - centro, f[:3])
    # a tangente do eixo, pela linha do meio (não a média na largura: na helicoidal a inclinação muda do bordo de dentro
    # para o de fora e o momento no plano da laje entraria na torção)
    meio = [_centro_da_fila(m, f, 0) for f in filas] + [_centro_da_fila(m, filas[-1], 1)]
    if fim and len(filas) > 1:                             # extrapolada das duas últimas cordas
        tang = 1.5 * (meio[-1] - meio[-2]) - 0.5 * (meio[-2] - meio[-3])
    elif 0 < i < len(filas):
        tang = meio[i + 1] - meio[i - 1]
    elif len(filas) > 1:                                   # extrapolada das duas primeiras cordas
        tang = 1.5 * (meio[1] - meio[0]) - 0.5 * (meio[2] - meio[1])
    else:
        tang = meio[1] - meio[0]
    tang = tang - (tang @ esq) * esq
    tang /= np.linalg.norm(tang)
    normal = np.cross(tang, esq)
    # F e M agem sobre a parte de cima; na face voltada para a subida (parte de baixo) agem com o sinal trocado. No fim
    # do lance, as forças dos nós de cima já são as da parte de cima sobre a de baixo
    if not fim:
        F, M = -F, -M
    return {"n": float(F @ tang), "v": float(F @ normal), "v_lat": float(F @ esq), "m": float(-(M @ esq)),
            "m_lat": float(M @ normal), "t": float(M @ tang)}
