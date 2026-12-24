"""Treliças de cobertura para os objetos paramétricos de volumetria (N.7, D-2711). Sem Qt e sem cálculo estrutural.

`gerar(tipo, medidas)` devolve os nós e as barras de uma treliça plana no plano local x–z: o x vai do apoio inicial
(x = 0) ao final (x = vão) e o z sobe a partir do eixo do banzo inferior no apoio. `pecas` transforma o resultado em
sólidos de seção quadrada: cada banzo é uma peça contínua, dobrada nas quebras, e cada montante ou diagonal é uma peça de
eixo a eixo. As alturas são entre os eixos dos banzos.

Tipologias (nomes correntes; Hibbeler, Análise das Estruturas, 8ª ed., seção 3.1, treliças de cobertura e de ponte):
- Pratt: diagonais no sentido que as traciona sob carga para baixo. Howe (inglesa): no sentido contrário, comprimidas.
- Warren: diagonais alternadas, com ou sem montantes. X: duas diagonais por painel. K: duas meias-diagonais por painel.
- Fink: ziguezague em W; belga: montantes perpendiculares ao banzo superior; Polonceau: tirante erguido no meio do vão.

Sentido das diagonais (Pratt × Howe): sob carga uniforme a força no banzo superior tem componente horizontal
H(x) = M(x)/h(x), M ∝ x·(L − x) e h a altura da treliça (equilíbrio da seção; Hibbeler, seção 3.4). A diagonal do painel
recebe a diferença de H entre os dois nós dela. Por isso a diagonal tracionada desce para o lado em que H cresce, e o
desenho da Pratt de banzos paralelos é o contrário do da triangular. Na trapezoidal o sentido certo muda dentro da mesma
metade; o desenho mantém um só por metade (`_diagonais_descem`), e parte das diagonais trabalha ao contrário.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

Ponto = tuple[float, float]
TOL = 1e-6
MAXIMO_DE_PAINEIS = 60

PARALELOS, DUAS_AGUAS, UMA_AGUA, ARCO = "banzos paralelos", "duas águas", "uma água", "arco"
_SIMETRICOS = (DUAS_AGUAS, ARCO)
# tipo → (alma, contorno)
TIPOS: dict[str, tuple[str, str]] = {
    "Pratt duas águas": ("Pratt", DUAS_AGUAS), "Howe duas águas": ("Howe", DUAS_AGUAS),
    "Warren duas águas": ("Warren", DUAS_AGUAS),
    "Warren com montantes duas águas": ("Warren com montantes", DUAS_AGUAS), "Fink": ("Fink", DUAS_AGUAS),
    "Belga": ("Belga", DUAS_AGUAS), "Polonceau": ("Polonceau", DUAS_AGUAS),
    "Pratt banzos paralelos": ("Pratt", PARALELOS), "Howe banzos paralelos": ("Howe", PARALELOS),
    "Warren banzos paralelos": ("Warren", PARALELOS),
    "Warren com montantes banzos paralelos": ("Warren com montantes", PARALELOS), "X banzos paralelos": ("X", PARALELOS),
    "K banzos paralelos": ("K", PARALELOS), "Pratt uma água": ("Pratt", UMA_AGUA), "Howe uma água": ("Howe", UMA_AGUA),
    "Warren com montantes uma água": ("Warren com montantes", UMA_AGUA), "Pratt arco": ("Pratt", ARCO),
    "Warren com montantes arco": ("Warren com montantes", ARCO),
}
COM_MONTANTES = ("Pratt", "Howe", "Warren com montantes", "X", "K")    # a quantidade é a de montantes; nas outras, painéis


def medidas_do_tipo(tipo: str) -> tuple[str, ...]:
    """As medidas obrigatórias do tipo. `altura_inferior` (subida do banzo inferior no meio do vão) é opcional."""
    if tipo not in TIPOS:
        raise ValueError(f"tipo de treliça desconhecido: {tipo or 'vazio'}")
    alma, contorno = TIPOS[tipo]
    alturas = ("altura_inicial",) if contorno == PARALELOS else ("altura_inicial", "altura_final")
    quantas = () if alma == "Polonceau" else ("montantes",) if alma in COM_MONTANTES else ("paineis",)
    return ("vao", *alturas, *quantas, "lado_banzo", "lado_alma")


@dataclass
class Trelica:
    """`barras`: (papel, nó a, nó b), com papel "Banzo superior", "Banzo inferior", "Montante" ou "Diagonal"."""
    nos: list[Ponto] = field(default_factory=list)
    barras: list[tuple[str, int, int]] = field(default_factory=list)
    superior: list[int] = field(default_factory=list)
    inferior: list[int] = field(default_factory=list)

    def no(self, p: Ponto) -> int:
        for k, q in enumerate(self.nos):
            if math.dist(p, q) <= TOL:
                return k
        self.nos.append((float(p[0]), float(p[1])))
        return len(self.nos) - 1

    def barra(self, papel: str, p: Ponto, q: Ponto) -> None:
        """Barra de comprimento nulo (altura zero no apoio) ou que repete outra não entra."""
        a, b = self.no(p), self.no(q)
        if a != b and not any({a, b} == {i, j} for _, i, j in self.barras):
            self.barras.append((papel, a, b))

    def banzo(self, papel: str, pontos: list[Ponto]) -> list[int]:
        for p, q in zip(pontos, pontos[1:]):
            self.barra(papel, p, q)
        return list(dict.fromkeys(self.no(p) for p in pontos))


def _forma(contorno: str, vao: float, x: float) -> float:
    """Fração (0 a 1) da subida entre a altura inicial e a final na abscissa x."""
    if contorno == PARALELOS:
        return 0.0
    if contorno == UMA_AGUA:
        return x / vao
    return 1.0 - abs(2.0 * x / vao - 1.0)


def _subida(contorno: str, vao: float, altura: float, x: float) -> float:
    """Subida do banzo em x: linear, ou arco de círculo pelos apoios com a flecha `altura` no meio."""
    if contorno != ARCO or abs(altura) <= TOL:
        return altura * _forma(contorno, vao, x)
    f = abs(altura)
    if f > vao / 2 + TOL:
        raise ValueError("a flecha do arco não pode passar de metade do vão")
    raio = (vao * vao / 4 + f * f) / (2 * f)
    return math.copysign(math.sqrt(max(0.0, raio * raio - (x - vao / 2) ** 2)) - (raio - f), altura)


def _inteiro(v: float, nome: str, minimo: int) -> int:
    if abs(v - round(v)) > 1e-9 or not minimo <= round(v) <= MAXIMO_DE_PAINEIS:
        raise ValueError(f"{nome} deve ser um número inteiro de {minimo} a {MAXIMO_DE_PAINEIS} ({v:g})".replace(".", ","))
    return int(round(v))


def gerar(tipo: str, medidas: dict[str, float]) -> Trelica:
    """Nós e barras do tipo. A quantidade de montantes é a que aparece no desenho: com altura zero no apoio, o montante
    dali não existe e não conta. ValueError com o motivo."""
    faltam = [k for k in medidas_do_tipo(tipo) if k not in medidas]
    if faltam:
        raise ValueError(f"faltam as medidas {', '.join(faltam)}")
    alma, contorno = TIPOS[tipo]
    vao, h0 = float(medidas["vao"]), float(medidas["altura_inicial"])
    h1 = h0 if contorno == PARALELOS else float(medidas["altura_final"])
    hb = float(medidas.get("altura_inferior", 0.0))
    if vao <= TOL:
        raise ValueError("o vão deve ser positivo")
    if h0 < 0 or h1 < 0 or max(h0, h1) <= TOL:
        raise ValueError("as alturas não podem ser negativas, e uma delas deve ser positiva")
    if hb < 0 or (hb > 0 and contorno not in _SIMETRICOS):
        raise ValueError("a subida do banzo inferior só vale, positiva, na treliça de duas águas ou em arco")
    if contorno in _SIMETRICOS and h1 - hb <= TOL:
        raise ValueError("a altura final deve ser maior que a subida do banzo inferior")
    h0, h1 = (0.0 if h <= TOL else h for h in (h0, h1))
    topo = lambda x: (x, h0 + _subida(contorno, vao, h1 - h0, x))      # noqa: E731
    fundo = lambda x: (x, _subida(contorno, vao, hb, x))                # noqa: E731
    if alma in ("Fink", "Belga", "Polonceau"):
        return _alma_de_cobertura(alma, vao, h0, h1, hb, medidas, topo)
    if alma in COM_MONTANTES:
        m = _inteiro(medidas["montantes"], "a quantidade de montantes", 1)
        nas_pontas = (h0 > 0) + ((h0 if contorno != UMA_AGUA else h1) > 0)
        n = m + 1 - nas_pontas
        if n < 2:
            raise ValueError(f"a quantidade mínima de montantes com estas alturas é {nas_pontas + 1}")
        if n % 2 and (contorno in _SIMETRICOS or alma == "K"):
            raise ValueError("a quantidade de montantes deve ser ímpar: um deles fica no meio do vão")
    else:                                                               # Warren sem montantes
        n = _inteiro(medidas["paineis"], "o número de painéis", 2)
        if n % 2:
            raise ValueError("o número de painéis da Warren deve ser par")
    xs = [vao * i / n for i in range(n + 1)]
    T, B = [topo(x) for x in xs], [fundo(x) for x in xs]
    alturas = [t[1] - b[1] for t, b in zip(T, B)]
    if any(h <= TOL for h in alturas[1:-1]):
        raise ValueError("o banzo superior encosta no inferior dentro do vão")
    if alma == "K" and alturas[0] <= TOL:
        raise ValueError("a treliça K precisa de altura nos apoios")
    t = Trelica()
    if alma == "Warren":
        meio = n // 2
        cumeeira = contorno != PARALELOS and meio % 2 == 0      # a quebra precisa de nó: entra um montante nela
        i_topo = [i for i in range(n + 1) if i % 2 or i in (0, n) or (cumeeira and i == meio)]
        t.superior = t.banzo("Banzo superior", [T[i] for i in i_topo])
        t.inferior = t.banzo("Banzo inferior", B[::2])
        montantes = [0, n] + ([meio] if cumeeira else [])
    else:
        t.superior, t.inferior = t.banzo("Banzo superior", T), t.banzo("Banzo inferior", B)
        montantes = list(range(n + 1))
    if alma == "K":
        _alma_k(t, T, B, n)
        return t
    for i in montantes:
        t.barra("Montante", B[i], T[i])
    if alma.startswith("Warren"):
        for i in range(n):
            t.barra("Diagonal", *((B[i], T[i + 1]) if i % 2 == 0 else (T[i], B[i + 1])))
        return t
    if alma == "X":
        for i in range(n):
            t.barra("Diagonal", T[i], B[i + 1])
            t.barra("Diagonal", B[i], T[i + 1])
        return t
    for i, desce in enumerate(_diagonais_descem(xs, alturas, vao, contorno, alma == "Pratt")):
        t.barra("Diagonal", *((T[i], B[i + 1]) if desce else (B[i], T[i + 1])))
    return t


def _diagonais_descem(xs, alturas, vao: float, contorno: str, tracionada: bool) -> list[bool]:
    """Por painel: a diagonal desce da esquerda para a direita? (H = M/h, no cabeçalho.) Na treliça simétrica cada
    metade tem um sentido só, o que predomina depois do primeiro painel: a soma das diferenças de H do primeiro nó
    interno ao meio é H(meio) − H(primeiro nó interno)."""
    n = len(xs) - 1
    H = [None if h <= TOL else x * (vao - x) / h for x, h in zip(xs, alturas)]
    if H[0] is None:                       # altura zero no apoio: a diagonal do primeiro painel é o próprio banzo
        H[0] = H[1]
    if H[-1] is None:
        H[-1] = H[-2]
    folga = 1e-9 * max(H)
    if contorno == UMA_AGUA:
        cresce = [H[i + 1] >= H[i] - folga for i in range(n)]
    else:
        metade = n // 2
        sobe = contorno == PARALELOS or H[metade] >= H[1] - folga
        cresce = [sobe if i < (n + 1) // 2 else not sobe for i in range(n)]
    return [c if tracionada else not c for c in cresce]


def _alma_k(t: Trelica, T, B, n: int) -> None:
    """Meio de cada montante ligado às duas pontas do montante seguinte, no sentido do meio do vão."""
    for i in range(n + 1):
        if i == n // 2:
            t.barra("Montante", B[i], T[i])
            continue
        meio, viz = (T[i][0], (T[i][1] + B[i][1]) / 2), i + (1 if i < n // 2 else -1)
        t.barra("Montante", B[i], meio)
        t.barra("Montante", meio, T[i])
        t.barra("Diagonal", meio, T[viz])
        t.barra("Diagonal", meio, B[viz])


def _alma_de_cobertura(alma: str, vao: float, h0: float, h1: float, hb: float, medidas, topo) -> Trelica:
    """Fink, belga e Polonceau: duas metades espelhadas em torno do meio do vão. `q` painéis por água."""
    if h1 <= h0:
        raise ValueError(f"na treliça {alma} a altura final (cumeeira) deve ser maior que a inicial")
    if hb > 0 and alma != "Polonceau":
        raise ValueError(f"na treliça {alma} o banzo inferior é reto")
    if alma == "Polonceau":
        q = 2
    else:
        n = _inteiro(medidas["paineis"], "o número de painéis", 4)
        if n % 2:
            raise ValueError(f"o número de painéis do banzo superior da {alma} deve ser par")
        q = n // 2
    tg = (h1 - h0) / (vao / 2)
    sup = [topo(vao / 2 * i / q) for i in range(q + 1)]
    if alma == "Fink":
        pes = [(vao * j / (2 * q - 1), 0.0) for j in range(1, q)]
    else:                                   # o pé fica na perpendicular ao banzo superior que passa no nó
        pes = [(x + (z - hb) * tg, hb) for x, z in sup[1:-1]]
        if pes[0][1] >= sup[1][1] - TOL:
            raise ValueError("a subida do banzo inferior passa do nó do banzo superior")
        if pes[-1][0] >= vao / 2 - TOL:
            raise ValueError(f"a inclinação é alta demais para a treliça {alma} com estas medidas (os montantes "
                             "perpendiculares se cruzam no meio do vão)")
    espelho = lambda p: (vao - p[0], p[1])                              # noqa: E731
    t = Trelica()
    t.superior = t.banzo("Banzo superior", sup + [espelho(p) for p in sup[-2::-1]])
    apoio = (0.0, 0.0)
    t.inferior = t.banzo("Banzo inferior", [apoio, *pes, *(espelho(p) for p in pes[::-1]), espelho(apoio)])
    for lado in (lambda p: p, espelho):
        t.barra("Montante", lado(apoio), lado(sup[0]))
        t.barra("Diagonal", lado(apoio), lado(sup[1]))                  # com altura zero no apoio é o próprio banzo
        for j, pe in enumerate(pes, start=1):
            t.barra("Diagonal" if alma == "Fink" else "Montante", lado(sup[j]), lado(pe))
            t.barra("Diagonal", lado(pe), lado(sup[j + 1]))
    return t


# --- sólidos ------------------------------------------------------------------------------------------------------
def _faixa(eixo: list[Ponto], lado: float, sobra: float) -> list[Ponto]:
    """Contorno da faixa de altura `lado` centrada no eixo (x crescente), com as dobras em meia-esquadria e as pontas
    cortadas na vertical, `sobra` além dos apoios."""
    from estructo.geometria.volumetria import _juntas
    pts = [eixo[0]]
    for a, b, c in zip(eixo, eixo[1:], eixo[2:]):                       # só as quebras: nó alinhado não dobra a peça
        if abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) > TOL * math.dist(a, b) * math.dist(b, c):
            pts.append(b)
    pts.append(eixo[-1])
    w, m = _juntas(pts), lado / 2
    cima = [(p[0] + m * q[0], p[1] + m * q[1]) for p, q in zip(pts, w)]
    baixo = [(p[0] - m * q[0], p[1] - m * q[1]) for p, q in zip(pts, w)]
    for k, viz, x in ((0, 1, eixo[0][0] - sobra), (-1, -2, eixo[-1][0] + sobra)):
        g = (pts[k][1] - pts[viz][1]) / (pts[k][0] - pts[viz][0])
        z, dz = pts[k][1] + g * (x - pts[k][0]), m * math.hypot(1.0, g)
        cima[k], baixo[k] = (x, z + dz), (x, z - dz)
    return baixo + cima[::-1]


def _z(eixo: list[Ponto], x: float) -> float:
    """Cota do banzo na abscissa x."""
    for (xa, za), (xb, zb) in zip(eixo, eixo[1:]):
        if x <= xb + TOL:
            return za + (zb - za) * (x - xa) / (xb - xa)
    return eixo[-1][1]


def pecas(tipo: str, medidas: dict[str, float]) -> list[tuple[str, float, list[Ponto]]]:
    """(papel, lado da seção quadrada, contorno da peça no plano x–z) de cada peça, com o z medido do
    ponto mais baixo da treliça. A peça ocupa ± lado/2 em y."""
    t = gerar(tipo, medidas)
    banzo, alma = float(medidas["lado_banzo"]), float(medidas["lado_alma"])
    if banzo <= TOL or alma <= TOL:
        raise ValueError("o lado dos perfis deve ser positivo")
    if alma > banzo + TOL:
        raise ValueError("o perfil dos montantes e das diagonais não pode ser maior que o dos banzos")
    sup, inf = ([t.nos[k] for k in nos] for nos in (t.superior, t.inferior))
    vao = float(medidas["vao"])
    if min(_z(sup, x) - _z(inf, x) for x, _ in t.nos if TOL < x < vao - TOL) <= banzo:
        raise ValueError("os banzos se encostam dentro do vão: aumente a altura ou diminua o perfil")
    if min(math.dist(t.nos[a], t.nos[b]) for _, a, b in t.barras) <= banzo:
        raise ValueError("os nós ficam mais perto que o lado do banzo: diminua a quantidade ou o perfil")
    saida = []
    com_apoio = {round(t.nos[a][0], 6) for p, a, _ in t.barras if p == "Montante"}
    sobra = alma / 2 if 0.0 in com_apoio else 0.0                       # o banzo cobre o montante do apoio
    for papel, nos in (("Banzo inferior", t.inferior), ("Banzo superior", t.superior)):
        saida.append((papel, banzo, _faixa([t.nos[k] for k in nos], banzo, sobra)))
    for papel, a, b in t.barras:
        if papel.startswith("Banzo"):
            continue
        (xa, za), (xb, zb) = t.nos[a], t.nos[b]
        c = math.dist(t.nos[a], t.nos[b])
        nx, nz = -(zb - za) / c * alma / 2, (xb - xa) / c * alma / 2
        saida.append((papel, alma, [(xa - nx, za - nz), (xb - nx, zb - nz), (xb + nx, zb + nz), (xa + nx, za + nz)]))
    z0 = min(z for _, _, pts in saida for _, z in pts)
    return [(papel, lado, [(x + 0.0, z - z0) for x, z in pts]) for papel, lado, pts in saida]


def inclinacao(tipo: str, medidas: dict[str, float]) -> float | None:
    """Inclinação do banzo superior (tangente), nas treliças de uma e duas águas."""
    contorno = TIPOS[tipo][1]
    if contorno not in (DUAS_AGUAS, UMA_AGUA):
        return None
    return (medidas["altura_final"] - medidas["altura_inicial"]) / (medidas["vao"] / (2 if contorno == DUAS_AGUAS else 1))


# --- modelos de fábrica ---------------------------------------------------------------------------------------------
def definicoes() -> list:
    """Um objeto paramétrico por tipologia, com os valores padrão de um galpão de 12 a 20 m."""
    from estructo.modelo import parametricos as pm
    P = pm.Parametro
    descricoes = {
        "Pratt": "Montantes e diagonais no sentido da Pratt", "Howe": "Montantes e diagonais no sentido da Howe (inglesa)",
        "Warren": "Diagonais alternadas, sem montantes", "Warren com montantes": "Diagonais alternadas, com montantes",
        "X": "Duas diagonais cruzadas em cada painel", "K": "Meias-diagonais que saem do meio dos montantes",
        "Fink": "Diagonais em W", "Belga": "Montantes perpendiculares ao banzo superior",
        "Polonceau": "Tirante erguido no meio do vão"}

    def definicao(nome: str, tipo: str, *, h0=0.5, h1=1.8, quantas=9, inferior=None, constante=None, extra="") -> object:
        alma, contorno = TIPOS[tipo]
        exigidas = medidas_do_tipo(tipo)
        dims = {"vao": "vao", "lado_banzo": "banzo", "lado_alma": "alma"}
        pars = [P("vao", 15.0, 1.0, 100.0, "vão entre os eixos dos apoios (m)")]
        if constante is not None:                                       # os dois banzos sobem juntos
            pars += [P("altura", h0, 0.1, 10.0, "altura da treliça, entre eixos dos banzos (m)"),
                     P("subida", constante, 0.1, 20.0, "subida dos banzos, do apoio ao meio do vão (m)")]
            dims |= {"altura_inicial": "altura", "altura_final": "altura + subida", "altura_inferior": "subida"}
        elif contorno == PARALELOS:
            pars.append(P("altura", h0, 0.1, 10.0, "altura entre eixos dos banzos (m)"))
            dims["altura_inicial"] = "altura"
        else:
            fim = "no outro apoio" if contorno == UMA_AGUA else "no meio do vão"
            pars += [P("altura_inicial", h0, 0.0, 10.0, "altura no apoio, entre eixos dos banzos (m); pode ser 0"),
                     P("altura_final", h1, 0.0, 20.0, f"altura {fim}, entre eixos dos banzos (m)")]
            dims |= {"altura_inicial": "altura_inicial", "altura_final": "altura_final"}
            if inferior is not None:
                pars.append(P("altura_inferior", inferior, 0.0, 10.0, "subida do banzo inferior no meio do vão (m)"))
                dims["altura_inferior"] = "altura_inferior"
        if "montantes" in exigidas:
            impar = contorno in _SIMETRICOS or alma == "K"
            pars.append(P("montantes", quantas, 1, MAXIMO_DE_PAINEIS,
                          "quantidade de montantes" + (" (ímpar)" if impar else "")))
            dims["montantes"] = "montantes"
        elif "paineis" in exigidas:
            onde = "diagonais" if alma == "Warren" else "painéis do banzo superior"
            pars.append(P("paineis", quantas, 2 if alma == "Warren" else 4, MAXIMO_DE_PAINEIS, f"quantidade de {onde} (par)"))
            dims["paineis"] = "paineis"
        pars += [P("banzo", 0.1, 0.02, 0.6, "lado do perfil quadrado dos banzos (m)"),
                 P("alma", 0.06, 0.02, 0.6, "lado do perfil quadrado dos montantes e das diagonais (m)"),
                 P("quantidade", 1, 1, 50, "quantidade de treliças"),
                 P("espacamento", 5.0, 0.5, 30.0, "distância entre treliças (m)")]
        parte = pm.ParteParametrica("Treliça", "Treliça", secao=tipo, dimensoes=dims, material="Metal",
                                    replicar=("quantidade", "0", "espacamento", "0"))
        return pm.DefinicaoParametrica(nome, pars, [parte], f"{extra or descricoes[alma]}. O ponto de inserção é o "
                                                            "apoio inicial.")

    return [
        definicao("Treliça Pratt, duas águas", "Pratt duas águas"),
        definicao("Treliça Howe, duas águas", "Howe duas águas", h0=0.0, h1=2.0, quantas=7),
        definicao("Treliça Warren, duas águas", "Warren duas águas", quantas=10),
        definicao("Treliça Warren com montantes, duas águas", "Warren com montantes duas águas"),
        definicao("Treliça Fink", "Fink", h0=0.0, h1=2.5, quantas=4),
        definicao("Treliça belga", "Belga", h0=0.0, h1=2.5, quantas=6),
        definicao("Treliça Polonceau", "Polonceau", h0=0.0, h1=3.0, inferior=0.4),
        definicao("Treliça tesoura, duas águas", "Howe duas águas", h0=0.0, h1=3.0, quantas=7, inferior=1.0,
                  extra="Banzo inferior também inclinado"),
        definicao("Treliça de duas águas com banzos paralelos", "Pratt duas águas", h0=0.8, constante=1.2,
                  extra="Os dois banzos sobem juntos até a cumeeira, com diagonais do tipo Pratt"),
        definicao("Treliça Pratt, banzos paralelos", "Pratt banzos paralelos", h0=1.2),
        definicao("Treliça Howe, banzos paralelos", "Howe banzos paralelos", h0=1.2),
        definicao("Treliça Warren, banzos paralelos", "Warren banzos paralelos", h0=1.2, quantas=14),
        definicao("Treliça Warren com montantes, banzos paralelos", "Warren com montantes banzos paralelos", h0=1.2,
                  quantas=11),
        definicao("Treliça em X, banzos paralelos", "X banzos paralelos", h0=1.2),
        definicao("Treliça K, banzos paralelos", "K banzos paralelos", h0=2.0),
        definicao("Treliça Pratt, uma água", "Pratt uma água", h1=2.0),
        definicao("Treliça Howe, uma água", "Howe uma água", h1=2.0),
        definicao("Treliça Warren com montantes, uma água", "Warren com montantes uma água", h1=2.0),
        definicao("Treliça Pratt em arco", "Pratt arco", h1=2.5),
        definicao("Treliça Warren com montantes em arco", "Warren com montantes arco", h0=0.0, h1=2.5),
        definicao("Treliça em arco com banzos paralelos", "Warren com montantes arco", h0=0.8, constante=2.0, quantas=13,
                  extra="Os dois banzos em arco, com altura constante"),
    ]
