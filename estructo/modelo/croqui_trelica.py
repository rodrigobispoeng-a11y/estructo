"""MET.44b: a treliça desenhada barra a barra no plano dela (pedido do Eng. Rodrigo de 01 e 02/01/2027). Sem Qt e sem cálculo estrutural.

O croqui fica guardado na própria macro (`ConjuntoMetalico.croqui`). O plano é o da tesoura: x na horizontal a partir do primeiro apoio, z para cima a partir da
cota dele; o segundo apoio está em (vão, desnível). A chave de cada barra é a dela na macro («BS1», «BI1», «M3», «D4»): as letras dizem a função, e portanto o
layer, e a barra mudada no croqui continua sendo a mesma no edifício, com as ligações dela.

Nó é o ponto em que as barras se encontram. O banzo é contínuo: montantes e diagonais chegam nele em qualquer ponto, e quando a forma dele muda as pontas deles
vão junto (`mover`). A barra travada guarda a abscissa, e só a altura das pontas dela se ajusta.

No pilar treliçado (MET.44c) o plano é o da face da largura, e a treliça vem deitada: x sobe da base ao topo, z é a largura, da linha marcada para o lado do
banzo 2. Assim toda a edição é a mesma; quem põe o pilar de pé é a tela. «BI» é o banzo 1, «BS» o banzo 2 e «M» a travessa.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, replace

from estructo.modelo import conjuntos_metalicos as cj

Ponto = tuple[float, float]
TOL = 1e-3                       # m: pontos mais perto do que isso são o mesmo nó
MINIMO = 0.05                    # m: a menor barra que se desenha
SUPERIOR, INFERIOR, MONTANTE, DIAGONAL = "Banzo superior", "Banzo inferior", "Montante", "Diagonal"
LETRAS = {SUPERIOR: "BS", INFERIOR: "BI", MONTANTE: "M", DIAGONAL: "D"}
FUNCOES = tuple(LETRAS)
# o sentido das diagonais na divisão em espaços iguais
PARA_O_MEIO, DO_MEIO, ALTERNADAS, EM_X, NENHUMA = "Descem para o meio", "Sobem para o meio", "Alternadas", "Em X", "Nenhuma"
SENTIDOS = (PARA_O_MEIO, DO_MEIO, ALTERNADAS, EM_X, NENHUMA)
A_DIREITA, A_ESQUERDA = "Sobem para a direita", "Sobem para a esquerda"
SENTIDOS_DO_PILAR = (ALTERNADAS, A_DIREITA, A_ESQUERDA, EM_X, NENHUMA)
LINEAR, ANGULAR = "linear", "angular"


class CroquiInvalido(cj.ConjuntoInvalido):
    """O motivo pelo qual a mudança não se faz."""


@dataclass(frozen=True)
class Barra:
    a: Ponto
    b: Ponto
    travada: bool = False
    flecha: float = 0.0          # m, do banzo calandrado, para cima

    @property
    def comprimento(self) -> float:
        return math.dist(self.a, self.b)

    @property
    def pontas(self) -> tuple[Ponto, Ponto]:
        return self.a, self.b


@dataclass(frozen=True)
class Cota:
    """`pontos`: os dois medidos ou, na de ângulo, o vértice no meio. `lugar`: onde passa a linha dela."""
    tipo: str
    pontos: tuple[Ponto, ...]
    lugar: Ponto


@dataclass
class Croqui:
    vao: float
    desnivel: float = 0.0
    barras: dict[str, Barra] = field(default_factory=dict)
    cotas: list[Cota] = field(default_factory=list)
    pilar: bool = False          # MET.44c: o do pilar treliçado, com o vão da base ao topo

    @property
    def apoios(self) -> tuple[Ponto, ...]:
        """Os dois da treliça; no pilar, os pés dos banzos na base."""
        if self.pilar:
            return tuple(dict.fromkeys(p for letra in ("BI", "BS") for p in _quinas(self, letra)[:1] if abs(p[0]) <= TOL))
        return (0.0, 0.0), (self.vao, self.desnivel)

    def com(self, barras=None, cotas=None) -> "Croqui":
        return Croqui(self.vao, self.desnivel, dict(self.barras if barras is None else barras), list(self.cotas if cotas is None else cotas), self.pilar)


def funcao(chave: str) -> str:
    return next(f for f, letra in LETRAS.items() if chave.startswith(letra))


def familia(chave: str) -> str:
    return LETRAS[funcao(chave)]


def do_banzo(chave: str) -> bool:
    return chave[:1] == "B"


def chave_nova(barras, f: str) -> str:
    letra = LETRAS[f]
    return f"{letra}{max((int(k[len(letra):]) for k in barras if k.startswith(letra)), default=0) + 1}"


# --- guardar e ler --------------------------------------------------------------------------------------------------
def para_dados(c: Croqui) -> dict:
    return {"vao": c.vao, "desnivel": c.desnivel, "barras": {k: [*b.a, *b.b, b.travada, b.flecha] for k, b in c.barras.items()},
            "cotas": [[x.tipo, *(list(p) for p in x.pontos), list(x.lugar)] for x in c.cotas], **({"pilar": True} if c.pilar else {})}


def de_dados(dados: dict) -> Croqui:
    try:
        barras = {k: Barra((float(x[0]), float(x[1])), (float(x[2]), float(x[3])), bool(x[4]), float(x[5])) for k, x in dados["barras"].items()}
        for k in barras:
            funcao(k), int(k[len(familia(k)):])
        cotas = [Cota(x[0], tuple((float(p[0]), float(p[1])) for p in x[1:-1]), (float(x[-1][0]), float(x[-1][1]))) for x in dados.get("cotas", ())]
        c = Croqui(float(dados["vao"]), float(dados["desnivel"]), barras, cotas, bool(dados.get("pilar", False)))
    except (KeyError, IndexError, TypeError, ValueError, StopIteration, AttributeError):
        raise CroquiInvalido("o croqui da treliça está incompleto") from None
    numeros = [c.vao, c.desnivel, *(x for b in barras.values() for x in (*b.a, *b.b, b.flecha)), *(x for q in cotas for p in (*q.pontos, q.lugar) for x in p)]
    if not all(map(math.isfinite, numeros)) or c.vao <= 0.0 or any(q.tipo not in (LINEAR, ANGULAR) or len(q.pontos) != (2 if q.tipo == LINEAR else 3) for q in cotas):
        raise CroquiInvalido("o croqui da treliça tem medida inválida")
    return c


def no_vao(c: Croqui, vao: float, desnivel: float) -> Croqui:
    """O croqui entre apoios que mudaram de lugar: estica na horizontal e acompanha o desnível, com as alturas que tinha."""
    if abs(vao - c.vao) <= 1e-9 and abs(desnivel - c.desnivel) <= 1e-9:
        return c
    k, sobe = vao / c.vao, (desnivel - c.desnivel) / c.vao

    def levar(p: Ponto) -> Ponto:
        return p[0] * k, p[1] + sobe * p[0]
    barras = {i: replace(b, a=levar(b.a), b=levar(b.b)) for i, b in c.barras.items()}
    for i, b in c.barras.items():                             # o banzo calandrado guarda a flecha: o arco é outro, e a alma vai até ele
        for ponta, p in zip("ab", b.pontas) if not do_banzo(i) else ():
            arco = next((j for j, x in c.barras.items() if x.flecha and encosta(x, p)), None)
            if arco is not None and (z := altura_em(barras[arco], p[0] * k)) is not None:
                barras[i] = replace(barras[i], **{ponta: (p[0] * k, z)})
    return Croqui(vao, desnivel, barras, [Cota(x.tipo, _cota_levada(c, barras, x.pontos, levar), levar(x.lugar)) for x in c.cotas], c.pilar)


def _cota_levada(c: Croqui, novas: dict[str, Barra], pontos, senao=lambda p: p) -> tuple[Ponto, ...]:
    """Os pontos medidos, com as pontas de barra que eles eram."""
    def levar(p: Ponto) -> Ponto:
        return next((novas[k].pontas[i] for k, b in c.barras.items() if k in novas for i, q in enumerate(b.pontas) if mesmo(p, q)), None) or senao(p)
    return tuple(map(levar, pontos))


def medidas_dos_apoios(conjunto) -> tuple[float, float]:
    """(vão, desnível); no pilar treliçado, o comprimento e zero."""
    a, b = conjunto.pontos
    return (math.dist(a, b), 0.0) if conjunto.tipo == cj.PILAR else (math.dist(a[:2], b[:2]), b[2] - a[2])


def da_macro(conjunto) -> Croqui:
    """O croqui guardado ou, na macro que ainda segue os valores do painel, o desenho dela, com os montantes dos apoios, ou a travessa do topo do pilar, travados."""
    vao, desnivel = medidas_dos_apoios(conjunto)
    if conjunto.croqui:
        return no_vao(de_dados(conjunto.croqui), vao, desnivel)
    if conjunto.tipo == cj.PILAR:
        return _do_pilar(conjunto, vao)
    uma = replace(conjunto, parametros={**conjunto.parametros, "quantidade": 1}, barras={}, eixos=(), pontos=[(0.0, 0.0, 0.0), (vao, 0.0, desnivel)],
                  u=(1.0, 0.0, 0.0), normal=(0.0, 1.0, 0.0))
    saida = {}
    for k, b in cj.gerar(uma).items():
        p, q = (b.inicio[0], b.inicio[2]), (b.fim[0], b.fim[2])
        no_apoio = k.startswith("M") and abs(p[0] - q[0]) <= TOL and min(abs(p[0]), abs(p[0] - vao)) <= TOL
        saida[k] = Barra(p, q, no_apoio, b.flecha)
    return Croqui(vao, desnivel, saida)


def _do_pilar(conjunto, H: float) -> Croqui:
    """A face da largura, com o primeiro e o segundo banzo."""
    um = replace(conjunto, parametros={**conjunto.parametros, "quantidade": 1}, barras={}, eixos=(), pontos=[(0.0, 0.0, 0.0), (0.0, 0.0, H)],
                 u=(1.0, 0.0, 0.0), normal=(0.0, 1.0, 0.0))
    saida = {}
    for k, b in cj.gerar(um).items():
        if k in ("BZ1", "BZ2") or k[0] in "TD" and k[1] not in "BCD":
            chave = {"BZ1": "BI1", "BZ2": "BS1"}.get(k) or {"T": "M", "D": "D"}[k[0]] + k.lstrip("TDA")
            p, q = (b.inicio[2], b.inicio[0]), (b.fim[2], b.fim[0])
            saida[chave] = Barra(p, q, k[0] == "T" and abs(p[0] - H) <= TOL)
    return Croqui(H, 0.0, saida, pilar=True)


def modelos(conjunto) -> list[tuple[str, dict]]:
    """(nome, valores) das treliças prontas que servem entre estes apoios, para começar o croqui por uma delas."""
    if conjunto.tipo == cj.PILAR:
        return [(alma, {"trelicado": alma}) for alma in cj.opcoes(cj.PILAR, "trelicado", {**cj.padroes(cj.PILAR), **conjunto.parametros})]
    _vao, desnivel = medidas_dos_apoios(conjunto)
    saida = []
    for contorno in cj.CONTORNOS:
        if abs(desnivel) > 0.01 and contorno not in (cj.UMA_AGUA, cj.PARALELOS):
            continue
        for alma in cj.opcoes(cj.TESOURA, "trelicado", {**cj.padroes(cj.TESOURA), **conjunto.parametros, "contorno": contorno}):
            saida.append((f"{contorno}: {alma}", {"contorno": contorno, "trelicado": alma}))
    return saida


def do_modelo(conjunto, valores: dict) -> Croqui:
    return da_macro(replace(conjunto, croqui={}, parametros={**conjunto.parametros, **valores}))


# --- pontos e barras -------------------------------------------------------------------------------------------------
def mesmo(p, q) -> bool:
    return math.dist(p, q) <= TOL


def _centro(b: Barra) -> tuple[Ponto, float]:
    """Do círculo do banzo calandrado, com a barriga para cima."""
    corda = b.comprimento
    raio = (corda * corda / 4 + b.flecha ** 2) / (2 * b.flecha)
    (xa, za), (xb, zb) = sorted(b.pontas)
    nx, nz = -(zb - za) / corda, (xb - xa) / corda
    d = raio - b.flecha
    return ((xa + xb) / 2 - d * nx, (za + zb) / 2 - d * nz), raio


def _giros(b: Barra) -> tuple[Ponto, float, float, float]:
    """Do banzo calandrado: o centro, o raio, o ângulo da ponta `a` e o giro, com sinal, até a `b`, passando por cima."""
    centro, raio = _centro(b)
    abre = 2 * math.asin(min(1.0, b.comprimento / 2 / raio))
    return centro, raio, math.atan2(b.a[1] - centro[1], b.a[0] - centro[0]), -abre if b.a <= b.b else abre


def ponto_em(b: Barra, t: float) -> Ponto:
    """A fração `t` da barra, medida ao longo dela, também na calandrada."""
    if b.flecha:
        (cx, cz), raio, de, gira = _giros(b)
        return cx + raio * math.cos(de + t * gira), cz + raio * math.sin(de + t * gira)
    return b.a[0] + t * (b.b[0] - b.a[0]), b.a[1] + t * (b.b[1] - b.a[1])


def altura_em(b: Barra, x: float) -> float | None:
    """A cota da barra na abscissa `x`; None fora dela ou com ela a prumo."""
    (xa, za), (xb, zb) = sorted(b.pontas)
    if xb - xa <= TOL or not xa - TOL <= x <= xb + TOL:
        return None
    x = min(xb, max(xa, x))
    if b.flecha:
        (cx, cz), r = _centro(b)
        return cz + math.sqrt(max(0.0, r * r - (x - cx) ** 2))
    return za + (x - xa) / (xb - xa) * (zb - za)


def fracao(b: Barra, p) -> float:
    """Onde cai em `b` a perpendicular de `p`, de 0 a 1."""
    if b.flecha:
        (cx, cz), _raio, de, gira = _giros(b)
        meio = de + gira / 2                                  # o desvio do meio do arco fica entre −180° e 180°, sem salto dentro dele
        return min(1.0, max(0.0, 0.5 + math.remainder(math.atan2(p[1] - cz, p[0] - cx) - meio, 2 * math.pi) / gira))
    dx, dz = b.b[0] - b.a[0], b.b[1] - b.a[1]
    return min(1.0, max(0.0, ((p[0] - b.a[0]) * dx + (p[1] - b.a[1]) * dz) / max(dx * dx + dz * dz, 1e-12)))


def mais_perto(b: Barra, p) -> Ponto:
    return ponto_em(b, fracao(b, p))


def encosta(b: Barra, p) -> bool:
    return mesmo(mais_perto(b, p), p)


def na_ponta(b: Barra, p) -> bool:
    return mesmo(b.a, p) or mesmo(b.b, p)


def nos(c: Croqui) -> list[Ponto]:
    saida: list[Ponto] = []
    for b in c.barras.values():
        for p in b.pontas:
            if not any(mesmo(p, q) for q in saida):
                saida.append(p)
    return saida


def pontos_de_controle(c: Croqui) -> list[Ponto]:
    """Os vértices dos banzos: a cumeeira, as quebras e as pontas."""
    saida: list[Ponto] = []
    for k, b in c.barras.items():
        for p in b.pontas if do_banzo(k) else ():
            if not any(mesmo(p, q) for q in saida):
                saida.append(p)
    return saida


def inclinacao(b: Barra) -> float | None:
    """Subida por metro, da esquerda para a direita; None a prumo."""
    (xa, za), (xb, zb) = sorted(b.pontas)
    return (zb - za) / (xb - xa) if xb - xa > TOL else None


def graus(b: Barra) -> float:
    (xa, za), (xb, zb) = sorted(b.pontas)
    return math.degrees(math.atan2(zb - za, xb - xa))


def angulo(p, vertice, q) -> float:
    """Em graus, de 0 a 180."""
    u, v = ((x[0] - vertice[0], x[1] - vertice[1]) for x in (p, q))
    return math.degrees(abs(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])))


def _altura_da(barras, letra: str, x: float, perto: float) -> float | None:
    """A cota do banzo `letra` na abscissa `x`, a mais perto de `perto` se ele passa mais de uma vez por ela."""
    zs = [z for k, b in barras.items() if k.startswith(letra) and (z := altura_em(b, x)) is not None]
    return min(zs, key=lambda z: abs(z - perto), default=None)


# --- mudar o desenho -------------------------------------------------------------------------------------------------
def _conferida(barras: dict[str, Barra]) -> dict[str, Barra]:
    """`CroquiInvalido` quando alguma barra some ou repete outra."""
    vistas = []
    for k, b in barras.items():
        if b.comprimento < MINIMO + 1e-6:                       # no limite, a tesoura gerada a perderia
            raise CroquiInvalido(f"a barra {k} ficaria com {100 * MINIMO:.0f} cm ou menos")
        if (igual := next((j for j, x in vistas if {True} == {na_ponta(x, p) for p in b.pontas} and not mesmo(*b.pontas) and abs(x.flecha - b.flecha) <= TOL), None)):
            raise CroquiInvalido(f"a barra {k} ficaria em cima da {igual}")
        vistas.append((k, b))
    return barras


def _levar_alma(c: Croqui, banzos: dict[str, Barra], x_novo) -> Croqui:
    """O croqui com os `banzos` novos: cada ponta de montante ou diagonal que estava num banzo vai para `x_novo(x, travada)` nele, e a que estava no meio de
    outra barra da alma guarda a fração. O nó numa quebra ou ponta de banzo que não se moveu fica nela, a não ser o do montante cujo outro nó andou, que segue
    no prumo. As cotas seguem os pontos que mediam."""
    parados = [p for k, b in banzos.items() for p, antes in zip(b.pontas, c.barras[k].pontas) if mesmo(p, antes)]
    andaram = [antes for k, b in banzos.items() for p, antes in zip(b.pontas, c.barras[k].pontas) if abs(p[0] - antes[0]) > TOL]
    parados = [p for p in parados if not any(mesmo(p, q) for q in andaram)]
    novas = {k: banzos[k] if do_banzo(k) else b for k, b in c.barras.items()}
    travados = [p for k, b in c.barras.items() if b.travada and not do_banzo(k) for p in b.pontas]

    def levar(p: Ponto, segue: bool) -> Ponto | None:
        if not segue and any(mesmo(p, q) for q in parados):
            return p
        for k, b in c.barras.items():
            if do_banzo(k) and encosta(b, p):
                inc = inclinacao(b)
                if inc is None:                               # o banzo a prumo leva pela fração
                    return ponto_em(banzos[k], fracao(b, p))
                travada = any(mesmo(p, t) for t in travados)
                x = x_novo(p[0], travada)
                z = _altura_da(banzos, familia(k), x, p[1])
                if z is not None:
                    return x, z
                if travada:
                    raise CroquiInvalido("o banzo deixaria de chegar a uma barra travada; solte o cadeado dela antes")
                return min((q for j, h in banzos.items() if j.startswith(familia(k)) for q in h.pontas), key=lambda q: abs(q[0] - x))
        return None
    alma = [k for k in c.barras if not do_banzo(k)]
    faltam = []
    for k in alma:
        b = c.barras[k]
        segue = k[:1] == "M" and abs(b.a[0] - b.b[0]) <= TOL and any(mesmo(p, q) for p in b.pontas for q in andaram)
        pontas = [levar(p, segue) for p in b.pontas]
        novas[k] = replace(b, a=pontas[0] or b.a, b=pontas[1] or b.b)
        faltam += [(k, i) for i, p in enumerate(pontas) if p is None]
    for _ in range(3):                                        # a ponta no meio de outra barra da alma, que pode depender de uma terceira
        for k, i in faltam:
            p = c.barras[k].pontas[i]
            dona = next((j for j in alma if j != k and encosta(c.barras[j], p) and not na_ponta(c.barras[j], p)), None)
            if dona is not None:
                novas[k] = replace(novas[k], **{"ab"[i]: ponto_em(novas[dona], fracao(c.barras[dona], p))})

    cotas = [replace(x, pontos=_cota_levada(c, novas, x.pontos)) for x in c.cotas]
    return c.com(_conferida(novas), cotas)


def _travadas(c: Croqui, p, exceto=()) -> list[str]:
    return [k for k, b in c.barras.items() if b.travada and k not in exceto and na_ponta(b, p)]


def mover(c: Croqui, de, para) -> Croqui:
    """O ponto de controle `de` de um banzo vai para `para` (com a quebra do outro banzo, se estão no mesmo prumo), e a alma se ajusta: as barras livres se
    repartem na proporção em que estavam, os montantes sem sair do prumo, e as travadas guardam a abscissa."""
    return _mover_vertices(c, [(de, para)])


def _mover_vertices(c: Croqui, mudancas: list[tuple[Ponto, Ponto]]) -> Croqui:
    banzos = {k: b for k, b in c.barras.items() if do_banzo(k)}
    mudancas = list(mudancas)
    for de, para in tuple(mudancas):                          # a quebra do outro banzo no mesmo prumo anda junto, e o montante entre elas não se inclina
        if abs(de[0] - para[0]) > TOL and any(na_ponta(b, de) for b in banzos.values()):
            for letra in ("BS", "BI"):
                do_outro = not any(k.startswith(letra) and na_ponta(b, de) for k, b in banzos.items())
                mudancas += [(q, (para[0], q[1])) for q in _quinas(c, letra)[1:-1] if do_outro and abs(q[0] - de[0]) <= TOL]

    def vai(p: Ponto) -> Ponto:
        return next((para for de, para in mudancas if mesmo(de, p)), p)
    novos = {k: replace(b, a=vai(b.a), b=vai(b.b)) for k, b in banzos.items()}
    presas = [k for k, b in banzos.items() if b.travada and novos[k] != b]
    if presas:
        raise CroquiInvalido(f"a barra {presas[0]} está travada; solte o cadeado dela antes")
    # a régua horizontal: os pontos que ficam e os que andam; entre eles, a proporção
    regua = {round(p[0], 6): p[0] for b in banzos.values() for p in b.pontas}
    regua.update({round(de[0], 6): para[0] for de, para in mudancas})
    for k, b in c.barras.items():
        if b.travada and not do_banzo(k):
            regua.update({round(p[0], 6): p[0] for p in b.pontas})
    xs = sorted(regua.items())
    if any(q[1] <= p[1] + TOL for p, q in zip(xs, xs[1:])) and any(abs(de[0] - para[0]) > TOL for de, para in mudancas):
        raise CroquiInvalido("o ponto não passa da quebra do banzo nem da barra travada ao lado")

    def x_novo(x: float, travada: bool) -> float:
        if travada or not xs:
            return x
        if x <= xs[0][0]:
            return x + xs[0][1] - xs[0][0]
        for (x0, n0), (x1, n1) in zip(xs, xs[1:]):
            if x <= x1:
                return n0 + (x - x0) / (x1 - x0) * (n1 - n0)
        return x + xs[-1][1] - xs[-1][0]
    return _levar_alma(c, novos, x_novo)


def mover_no(c: Croqui, de, para) -> Croqui:
    """O nó que se arrasta: o vértice do banzo leva a forma; o que está ao longo de um banzo corre nele; o solto vai para onde se largou."""
    if any(mesmo(de, p) for p in pontos_de_controle(c)):
        return mover(c, de, para)
    if presas := _travadas(c, de):
        raise CroquiInvalido(f"a barra {presas[0]} está travada; solte o cadeado dela antes")
    dono = next((k for k, b in c.barras.items() if do_banzo(k) and encosta(b, de)), None)
    if dono is None:                                          # o do meio do montante, na K, corre nele
        dona = next((k for k, b in c.barras.items() if encosta(b, de) and not na_ponta(b, de)), None)
        para = para if dona is None else mais_perto(c.barras[dona], para)
    else:
        b = c.barras[dono]
        if inclinacao(b) is None:
            para = mais_perto(b, para)
        else:
            z = _altura_da(c.barras, familia(dono), para[0], de[1])
            if z is None:
                raise CroquiInvalido("o nó não sai do banzo")
            para = para[0], z
    return _ligadas_vao(c, [(de, tuple(para))])


def _ligadas_vao(c: Croqui, levados, exceto=()) -> Croqui:
    """As pontas da alma que estavam nos nós `levados` vão com eles; os banzos ficam."""
    antes = {k: b for k, b in c.barras.items() if not do_banzo(k)}
    novas = dict(c.barras)
    for k, b in antes.items():
        novas[k] = replace(b, **{"ab"[i]: q for i, p in enumerate(b.pontas) for o, q in levados if mesmo(o, p)})
    for k, b in antes.items():                                # a que chega no meio de uma barra que andou
        for i, p in enumerate(b.pontas):
            if any(mesmo(o, p) for o, _q in levados) or any(do_banzo(j) and encosta(x, p) for j, x in c.barras.items()):
                continue
            dona = next((j for j, x in antes.items() if j != k and novas[j] != x and encosta(x, p) and not na_ponta(x, p)), None)
            if dona is not None:
                novas[k] = replace(novas[k], **{"ab"[i]: ponto_em(novas[dona], fracao(antes[dona], p))})
    cotas = [replace(x, pontos=tuple(next((q for o, q in levados if mesmo(o, p)), p) for p in x.pontos)) for x in c.cotas]
    return c.com(_conferida(novas), cotas)


def mover_montante(c: Croqui, chave: str, dx: float) -> Croqui:
    """O montante anda `dx` na horizontal com os banzos fixos: cada ponta corre no banzo dela, e as diagonais ligadas vão junto."""
    b = c.barras[chave]
    if b.travada:
        raise CroquiInvalido(f"a barra {chave} está travada; solte o cadeado dela antes")
    x = sum(p[0] for p in b.pontas) / 2
    for k, outro in c.barras.items():
        if k != chave and k[:1] == "M" and abs(outro.a[0] - outro.b[0]) <= TOL < abs(outro.a[0] - x) and (outro.a[0] - x) * (outro.a[0] - x - dx) <= 0.0:
            raise CroquiInvalido(f"o montante não passa do vizinho, {k}")
    levados = []
    for p in b.pontas:
        if presas := _travadas(c, p, (chave,)):
            raise CroquiInvalido(f"a barra {presas[0]}, ligada a este montante, está travada")
        dono = next((k for k, x in c.barras.items() if do_banzo(k) and encosta(x, p)), None)
        z = p[1] if dono is None else _altura_da(c.barras, familia(dono), p[0] + dx, p[1])
        if z is None:
            raise CroquiInvalido("o montante não sai dos banzos")
        levados.append((p, (p[0] + dx, z)))
    return _ligadas_vao(c, levados)


def tem_os_banzos(c: Croqui) -> bool:
    return {SUPERIOR, INFERIOR} <= {funcao(k) for k in c.barras}


def desenhar(c: Croqui, f: str, a, b) -> tuple[Croqui, str]:
    """Mais uma barra, na função dada; a chave dela vai junto. Montante e diagonal, só depois dos dois banzos (pedido do Eng. Rodrigo, 02/01/2027)."""
    if f in (MONTANTE, DIAGONAL) and not tem_os_banzos(c):
        raise CroquiInvalido("desenhe antes os dois banzos: os montantes e as diagonais ficam entre eles")
    k = chave_nova(c.barras, f)
    return c.com(_conferida({**c.barras, k: Barra(tuple(a), tuple(b))})), k


def qual_banzo(c: Croqui, a, b) -> str:
    """O banzo de que a barra de `a` a `b` faz parte: o de cima ou o de baixo, comparada com os que passam no mesmo trecho; sem nenhum ali, o que ela continua."""
    nova, lados = Barra(tuple(a), tuple(b)), set()
    for k, y in c.barras.items():
        x0, x1 = (g(h(p[0] for p in q.pontas) for q in (y, nova)) for g, h in ((max, min), (min, max)))
        if do_banzo(k) and x1 - x0 > TOL:
            dz = altura_em(nova, (x0 + x1) / 2) - altura_em(y, (x0 + x1) / 2)
            lados.add(funcao(k) if abs(dz) <= TOL else SUPERIOR if dz > 0 else INFERIOR)
    if len(lados) == 1:
        return lados.pop()
    continua = {funcao(k) for k, x in c.barras.items() if do_banzo(k) for p in (a, b) if na_ponta(x, p)}
    if len(continua) == 1:
        return continua.pop()
    x, z = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    cotas = {}
    for f in (SUPERIOR, INFERIOR):
        pontos = [(abs(p[0] - x), p[1]) for k, y in c.barras.items() if funcao(k) == f for p in y.pontas]
        if pontos:
            no_lugar = _altura_da(c.barras, LETRAS[f], x, z)
            cotas[f] = min(pontos)[1] if no_lugar is None else no_lugar
    if len(cotas) == 2:
        return min(cotas, key=lambda f: abs(cotas[f] - z))
    if cotas:
        [(f, cota)] = cotas.items()
        return f if abs(z - cota) <= TOL else SUPERIOR if z > cota else INFERIOR
    return SUPERIOR if z > c.desnivel * x / c.vao + TOL else INFERIOR


def montante_em(c: Croqui, p) -> tuple[Ponto, Ponto] | None:
    """As pontas do montante que passa por `p`, de um banzo ao outro; None onde faltam os dois ou eles se encontram."""
    baixo, alto = (_altura_da(c.barras, letra, p[0], p[1]) for letra in ("BI", "BS"))
    return None if baixo is None or alto is None or abs(alto - baixo) < MINIMO + 1e-6 else ((p[0], baixo), (p[0], alto))


def criar_montante(c: Croqui, p) -> tuple[Croqui, str]:
    """Um clique no banzo: o montante vai dali, a prumo, até o outro. A diagonal do painel vira duas, uma de cada lado dele, com a mesma queda: a que existia termina
    no nó novo do banzo para onde ia, e outra segue do nó oposto (Eng. Rodrigo, 02/01/2027). A diagonal travada fica como está."""
    pontas = montante_em(c, p)
    if pontas is None and tem_os_banzos(c):
        raise CroquiInvalido("clique num ponto do banzo em que haja o outro acima ou abaixo")
    novo, chave = desenhar(c, MONTANTE, *(pontas or (p, p)))
    barras, no = dict(novo.barras), dict(zip(("BI", "BS"), pontas))

    def banzo_de(q: Ponto) -> set[str]:
        return {k[:2] for k, b in c.barras.items() if do_banzo(k) and encosta(b, q)}

    def cabe(i: str, b: Barra) -> bool:
        return b.comprimento >= MINIMO + 1e-6 and not any(na_ponta(x, b.a) and na_ponta(x, b.b) for j, x in barras.items() if j != i) and not any(
            do_banzo(j) and encosta(x, b.a) and encosta(x, b.b) for j, x in barras.items())
    for k, b in c.barras.items():
        de, ate = sorted(b.pontas)
        if k[:1] != "D" or b.travada or not de[0] + TOL < p[0] < ate[0] - TOL:
            continue
        for x, y in (("BI", "BS"), ("BS", "BI")):
            if x in banzo_de(de) and y in banzo_de(ate):
                partes = [q for q in (replace(b, a=de, b=no[y]), replace(b, a=no[x], b=ate)) if cabe(k, q)]
                del barras[k]                                             # no canto, onde os banzos se encontram, só uma das duas cabe
                for i, q in enumerate(partes):
                    barras[k if i == 0 else chave_nova({**c.barras, **barras}, DIAGONAL)] = q
                break
    return novo.com(_conferida(barras)), chave


def apagar(c: Croqui, chaves) -> Croqui:
    return c.com({k: b for k, b in c.barras.items() if k not in set(chaves)})


def travar(c: Croqui, chaves, travada: bool) -> Croqui:
    return c.com({k: replace(b, travada=travada) if k in set(chaves) else b for k, b in c.barras.items()})


def trocar_funcao(c: Croqui, chaves, f: str) -> tuple[Croqui, list[str]]:
    """As barras em outro layer: mudam de chave, e as dos banzos calandrados só trocam de um banzo para o outro."""
    barras, novas = dict(c.barras), []
    for k in chaves:
        if funcao(k) == f:
            novas.append(k)
            continue
        if barras[k].flecha and not f.startswith("Banzo"):
            raise CroquiInvalido(f"a barra {k} é calandrada, e só banzo pode ser")
        nova = chave_nova(barras, f)
        barras = {nova if j == k else j: b for j, b in barras.items()}
        novas.append(nova)
    return c.com(barras), novas


def criar_ponto(c: Croqui, p) -> Croqui:
    """Um ponto de controle no banzo que passa por `p`: a barra se divide ali, e a partir daí o ponto se arrasta."""
    for k, b in c.barras.items():
        if do_banzo(k) and encosta(b, p):
            if na_ponta(b, p):
                raise CroquiInvalido("já há um ponto de controle aqui")
            if b.flecha:
                raise CroquiInvalido("o banzo calandrado é uma peça só; troque o modelo da treliça para quebrá-lo")
            p = mais_perto(b, p)
            barras = {}
            for j, x in c.barras.items():
                barras[j] = replace(b, b=p) if j == k else x
            barras[chave_nova(barras, funcao(k))] = replace(b, a=p)
            return c.com(_conferida(barras))
    raise CroquiInvalido("clique em cima de um banzo")


def tirar_ponto(c: Croqui, p) -> Croqui:
    """O contrário de `criar_ponto`: os dois trechos do banzo viram uma barra reta só, e a alma se ajusta a ela."""
    for letra in ("BS", "BI"):
        juntas = [k for k, b in c.barras.items() if k.startswith(letra) and na_ponta(b, p)]
        if len(juntas) == 2:
            k, j = juntas
            if presas := [x for x in juntas if c.barras[x].travada]:
                raise CroquiInvalido(f"a barra {presas[0]} está travada; solte o cadeado dela antes")
            pontas = [next(q for q in c.barras[x].pontas if not mesmo(q, p)) for x in juntas]
            inteira = Barra(*sorted(pontas))
            feito = _alma_no_banzo(c, {k: inteira, j: inteira})
            return c.com(_conferida({x: b for x, b in feito.barras.items() if x != j}),
                         [replace(x, pontos=_cota_levada(c, {y: b for y, b in feito.barras.items() if not do_banzo(y)}, x.pontos)) for x in c.cotas])
    raise CroquiInvalido("este ponto não liga dois trechos do mesmo banzo")


def _alma_no_banzo(c: Croqui, banzos: dict[str, Barra]) -> Croqui:
    barras = {**c.barras, **banzos}
    for k, b in c.barras.items():
        if do_banzo(k):
            continue
        novas = []
        for p in b.pontas:
            dono = next((x for x, h in c.barras.items() if do_banzo(x) and encosta(h, p)), None)
            z = altura_em(banzos[dono], p[0]) if dono in banzos else None
            novas.append(p if z is None else (p[0], z))
        barras[k] = replace(b, a=novas[0], b=novas[1])
    return c.com(barras)


# --- alturas e inclinações --------------------------------------------------------------------------------------------
def _quinas(c: Croqui, letra: str) -> list[Ponto]:
    return sorted({(round(p[0], 6), round(p[1], 6)) for k, b in c.barras.items() if k.startswith(letra) for p in b.pontas})


def altura_no(c: Croqui, x: float) -> float | None:
    """Entre os dois banzos, em `x`."""
    alto = max((z for k, b in c.barras.items() if k.startswith("BS") and (z := altura_em(b, x)) is not None), default=None)
    baixo = min((z for k, b in c.barras.items() if k.startswith("BI") and (z := altura_em(b, x)) is not None), default=None)
    return None if alto is None or baixo is None else alto - baixo


def altura_no_apoio(c: Croqui) -> float | None:
    return altura_no(c, 0.0)


def cumeeira(c: Croqui) -> Ponto | None:
    """O vértice mais alto do banzo superior, quando não é uma das pontas dele."""
    quinas = _quinas(c, "BS")
    return max(quinas[1:-1], key=lambda p: p[1], default=None)


def mudar_altura_no_apoio(c: Croqui, h: float) -> Croqui:
    """O banzo que não está nos apoios sobe ou desce inteiro, com as inclinações que tem: o superior ou, na treliça apoiada por ele, o inferior."""
    agora = altura_no_apoio(c)
    if agora is None:
        raise CroquiInvalido("sobre o primeiro apoio faltam os dois banzos")
    if h < 0.0:
        raise CroquiInvalido("a altura não pode ser negativa")

    def apoiado(letra: str) -> bool:
        return any(encosta(b, a) for k, b in c.barras.items() if k.startswith(letra) for a in c.apoios)
    desce = apoiado("BS") and not apoiado("BI")
    return _subir(c, "BI" if desce else "BS", _quinas(c, "BI" if desce else "BS"), (agora - h) if desce else h - agora)


def mudar_altura_na_cumeeira(c: Croqui, h: float) -> Croqui:
    """Só a cumeeira sobe ou desce: muda a inclinação das águas."""
    p = cumeeira(c)
    agora = None if p is None else altura_no(c, p[0])
    if agora is None:
        raise CroquiInvalido("o banzo superior não tem cumeeira; crie um ponto de controle nele")
    if h <= 0.0:
        raise CroquiInvalido("a altura deve ser positiva")
    return _subir(c, "BS", [p], h - agora)


def _subir(c: Croqui, letra: str, quinas, dz: float) -> Croqui:
    """Só o banzo `letra` anda, mesmo onde o vértice é dos dois."""
    banzos = {k: replace(b, a=(b.a[0], b.a[1] + dz * any(mesmo(b.a, q) for q in quinas)), b=(b.b[0], b.b[1] + dz * any(mesmo(b.b, q) for q in quinas)))
              if k.startswith(letra) else b for k, b in c.barras.items() if do_banzo(k)}
    if presas := [k for k, b in banzos.items() if b != c.barras[k] and b.travada and abs(dz) > 1e-9]:
        raise CroquiInvalido(f"a barra {presas[0]} está travada; solte o cadeado dela antes")
    return _levar_alma(c, banzos, lambda x, _travada: x)


def largura_no_topo(c: Croqui) -> float | None:
    return altura_no(c, c.vao)


def mudar_largura_na_base(c: Croqui, h: float) -> Croqui:
    """No pilar: os banzos se afastam ou se aproximam por igual em toda a altura, com as inclinações que têm."""
    return _alargar(c, 0.0, h, lambda _x: True)


def mudar_largura_no_topo(c: Croqui, h: float) -> Croqui:
    """No pilar: só as pontas de cima dos banzos andam, e eles se inclinam."""
    return _alargar(c, c.vao, h, lambda x: abs(x - c.vao) <= TOL)


def _alargar(c: Croqui, onde: float, h: float, anda) -> Croqui:
    """A largura em `onde` passa a `h`: a linha marcada não sai do lugar, e cada banzo anda na proporção em que está afastado dela."""
    zs = [_altura_da(c.barras, letra, onde, 0.0) for letra in ("BI", "BS")]
    if None in zs:
        raise CroquiInvalido(f"{'na base' if onde == 0.0 else 'no topo'} faltam os dois banzos")
    if h < MINIMO:
        raise CroquiInvalido(f"a largura é de ao menos {100 * MINIMO:.0f} cm")
    um, dois = zs
    parte = -um / (dois - um) if um < -TOL and dois > TOL else 0.0 if abs(um) <= TOL else 1.0 if abs(dois) <= TOL else 0.5
    dz = {"BI": -(h - dois + um) * parte, "BS": (h - dois + um) * (1 - parte)}
    banzos = {k: replace(b, a=(b.a[0], b.a[1] + dz[familia(k)] * anda(b.a[0])), b=(b.b[0], b.b[1] + dz[familia(k)] * anda(b.b[0])))
              for k, b in c.barras.items() if do_banzo(k)}
    if presas := [k for k, b in banzos.items() if c.barras[k].travada and math.dist((*b.a, *b.b), (*c.barras[k].a, *c.barras[k].b)) > 1e-9]:
        raise CroquiInvalido(f"a barra {presas[0]} está travada; solte o cadeado dela antes")
    return _levar_alma(c, banzos, lambda x, _travada: x)


def inclinar(c: Croqui, chave: str, tangente: float) -> Croqui:
    """A barra do banzo com outra inclinação (subida por metro, da esquerda para a direita): gira na ponta que é só dela e leva a outra a prumo; a água vizinha
    acompanha a ponta levada. Livre nas duas, ou presa nas duas, gira na da esquerda."""
    b = c.barras[chave]
    if not do_banzo(chave) or inclinacao(b) is None:
        raise CroquiInvalido("a inclinação se muda nos banzos que não estão a prumo")
    esquerda, direita = sorted(b.pontas)
    vizinhas = [sum(k != chave and k.startswith(familia(chave)) and na_ponta(x, p) for k, x in c.barras.items()) for p in (esquerda, direita)]
    fica, vai = (direita, esquerda) if vizinhas[0] and not vizinhas[1] else (esquerda, direita)
    para = vai[0], fica[1] + tangente * (vai[0] - fica[0])
    banzos = {k: replace(x, a=para if mesmo(x.a, vai) else x.a, b=para if mesmo(x.b, vai) else x.b) if k.startswith(familia(chave)) else x
              for k, x in c.barras.items() if do_banzo(k)}
    if presas := [k for k, x in banzos.items() if x != c.barras[k] and x.travada]:
        raise CroquiInvalido(f"a barra {presas[0]} está travada; solte o cadeado dela antes")
    return _levar_alma(c, banzos, lambda x, _travada: x)


# --- espaços iguais ---------------------------------------------------------------------------------------------------
def trecho_comum(c: Croqui, entre=None) -> tuple[float, float]:
    """Onde a treliça se divide: entre os dois montantes dados ou de apoio a apoio, no que os dois banzos cobrem."""
    if entre:
        xs = sorted(sum(p[0] for p in c.barras[k].pontas) / 2 for k in entre)
        return xs[0], xs[-1]
    faixas = [[p[0] for p in _quinas(c, letra)] for letra in ("BS", "BI")]
    if not all(faixas):
        raise CroquiInvalido("desenhe os dois banzos antes de dividir")
    x0, x1 = max(0.0, *(min(f) for f in faixas)), min(c.vao, *(max(f) for f in faixas))
    if x1 - x0 < 2 * MINIMO:
        raise CroquiInvalido("os dois banzos não ficam um em cima do outro")
    return x0, x1


def dividir(c: Croqui, paineis: int, sentido: str = PARA_O_MEIO, montantes: bool = True, entre=None, trecho=None) -> Croqui:
    """A alma refeita em espaços iguais, com montantes em cada divisão e as diagonais no `sentido` dado. As barras travadas ficam, e os espaços se repartem
    entre os montantes travados. `entre`: as chaves de dois montantes, para dividir só entre eles. `trecho`: as
    duas abscissas em que se divide, sem tirar o que já existe."""
    if paineis < 1:
        raise CroquiInvalido("dê ao menos um espaço")
    x0, x1 = trecho or trecho_comum(c, entre)
    limites = set(entre or ())

    def sai(k: str, b: Barra) -> bool:
        return not trecho and not do_banzo(k) and not b.travada and k not in limites and all(x0 - TOL <= p[0] <= x1 + TOL for p in b.pontas)
    sairam = {k: b for k, b in c.barras.items() if sai(k, b)}
    barras = {k: b for k, b in c.barras.items() if k not in sairam}
    fixos = {round(b.a[0], 6) for k, b in barras.items() if k[:1] == "M" and abs(b.a[0] - b.b[0]) <= TOL and x0 - TOL <= b.a[0] <= x1 + TOL}
    cortes = sorted({x0, x1} | {x for x in fixos if x0 + TOL < x < x1 - TOL})
    if paineis < len(cortes) - 1:
        raise CroquiInvalido(f"com as barras travadas, são ao menos {len(cortes) - 1} espaços")
    quantos = [1] * (len(cortes) - 1)
    for _ in range(paineis - len(quantos)):                   # o próximo espaço vai para o trecho de espaços mais largos
        maior = max(range(len(quantos)), key=lambda i: ((cortes[i + 1] - cortes[i]) / quantos[i], -i))
        quantos[maior] += 1
    xs = [x0] + [a + (b - a) * i / n for a, b, n in zip(cortes, cortes[1:], quantos) for i in range(1, n + 1)]
    pes, topos = ([(x, _altura_da(barras, letra, x, 0.0 if letra == "BI" else math.inf)) for x in xs] for letra in ("BI", "BS"))
    if any(p[1] is None for p in (*pes, *topos)):
        raise CroquiInvalido("os dois banzos precisam cobrir o trecho todo")
    livres = {"M": sorted((k for k in sairam if k[:1] == "M"), key=lambda k: min(sairam[k].pontas)),
              "D": sorted((k for k in sairam if k[:1] == "D"), key=lambda k: min(sairam[k].pontas))}
    usadas = dict(c.barras)

    def por(f: str, p: Ponto, q: Ponto) -> None:
        if math.dist(p, q) < MINIMO + 1e-6 or any(na_ponta(b, p) and na_ponta(b, q) for b in barras.values()) or \
                any(do_banzo(k) and encosta(b, p) and encosta(b, q) for k, b in barras.items()):          # no canto, a diagonal correria dentro do banzo
            return
        k = livres[LETRAS[f]].pop(0) if livres[LETRAS[f]] else chave_nova(usadas, f)
        barras[k] = usadas[k] = Barra(p, q)
    for p, q in zip(pes, topos):
        if c.pilar and p[0] <= TOL or not montantes and not (c.pilar and p[0] >= c.vao - TOL):          # o pilar não leva travessa na base, e sempre no topo
            continue
        por(MONTANTE, p, q)
    for i in range(len(xs) - 1):
        desce, sobe = (topos[i], pes[i + 1]), (pes[i], topos[i + 1])          # da esquerda para a direita
        antes = (xs[i] + xs[i + 1]) / 2 < c.vao / 2 - 1e-9
        for d in {PARA_O_MEIO: (desce if antes else sobe,), DO_MEIO: (sobe if antes else desce,), ALTERNADAS: (desce if i % 2 else sobe,),
                  EM_X: (desce, sobe), NENHUMA: (), A_DIREITA: (sobe,), A_ESQUERDA: (desce,)}[sentido]:
            por(DIAGONAL, *sorted(d))
    return c.com(_conferida(barras))


def dividir_entre(c: Croqui, p, q, paineis: int, sentido: str = PARA_O_MEIO, montantes: bool = True) -> Croqui:
    """O trecho do banzo entre dois pontos dele, em espaços iguais (pedido do Eng. Rodrigo, 02/01/2027). Não divide onde já há montante ou diagonal."""
    if not tem_os_banzos(c):
        raise CroquiInvalido("desenhe antes os dois banzos")
    if not any(all(any(k.startswith(letra) and encosta(b, x) for k, b in c.barras.items()) for x in (p, q)) for letra in ("BS", "BI")):
        raise CroquiInvalido("marque os dois pontos no mesmo banzo")
    x0, x1 = sorted((p[0], q[0]))
    if x1 - x0 < 2 * MINIMO:
        raise CroquiInvalido("marque dois pontos mais afastados")
    ja = [k for k, b in c.barras.items() if not do_banzo(k) and (max(b.a[0], b.b[0]) > x0 + TOL and min(b.a[0], b.b[0]) < x1 - TOL)]
    if ja:
        raise CroquiInvalido(f"já há divisão entre os dois pontos ({', '.join(sorted(ja, key=lambda k: (k[:1], int(k[1:])))[:6])}{' e mais' if len(ja) > 6 else ''}): apague-a antes")
    return dividir(c, paineis, sentido, montantes, trecho=(x0, x1))


def apagar_no(c: Croqui, p) -> Croqui:
    """O nó sai com os montantes e as diagonais que chegam nele (Eng. Rodrigo, 02/01/2027). O banzo fica: no ponto de controle, os dois trechos dele viram um."""
    alma = [k for k, b in c.barras.items() if not do_banzo(k) and na_ponta(b, p)]
    controle = any(len([k for k, b in c.barras.items() if k.startswith(letra) and na_ponta(b, p)]) == 2 for letra in ("BS", "BI"))
    if not alma and not controle:
        raise CroquiInvalido("este nó é a ponta do banzo: ele sai com a barra")
    c = apagar(c, alma) if alma else c
    return tirar_ponto(c, p) if controle else c


def inverter(c: Croqui, chaves) -> Croqui:
    """As diagonais viradas no mesmo painel (Eng. Rodrigo, 02/01/2027): cada ponta passa ao outro banzo, pelo montante que chega nela ou, sem montante, no mesmo prumo."""
    diagonais = [k for k in chaves if k[:1] == "D"]
    if not diagonais:
        raise CroquiInvalido("escolha ao menos uma diagonal")
    if presas := [k for k in diagonais if c.barras[k].travada]:
        raise CroquiInvalido(f"a barra {presas[0]} está travada; solte o cadeado dela antes")

    def outro_lado(k: str, p: Ponto) -> Ponto:
        for j, b in c.barras.items():
            if j[:1] == "M" and na_ponta(b, p):
                return b.b if mesmo(b.a, p) else b.a
        letra = next((x for x in ("BS", "BI") if any(j.startswith(x) and encosta(b, p) for j, b in c.barras.items())), None)
        z = None if letra is None else _altura_da(c.barras, "BI" if letra == "BS" else "BS", p[0], 0.0 if letra == "BS" else math.inf)
        if z is None:
            raise CroquiInvalido(f"a {k} não vai de um banzo ao outro: não há como inverter")
        return p[0], z
    return c.com(_conferida({**c.barras, **{k: replace(c.barras[k], a=x, b=y) for k in diagonais
                                            for x, y in [sorted(outro_lado(k, p) for p in c.barras[k].pontas)]}}))


def espelhar(c: Croqui, chaves, p) -> tuple[Croqui, list[str]]:
    """As barras escolhidas, copiadas do outro lado do ponto `p` (Eng. Rodrigo, 02/01/2027), e os nomes das cópias. As alturas se medem da linha dos apoios, que
    pode ter desnível. Montante e diagonal só se copiam para onde há banzo espelhado, que já existia ou que foi escolhido junto."""
    if not (escolhidas := [k for k in c.barras if k in set(chaves)]):
        raise CroquiInvalido("escolha antes as barras a espelhar")
    plano = no_vao(c, c.vao, 0.0)
    barras, eixo, novas = dict(plano.barras), p[0], []

    def virada(b: Barra) -> Barra:
        return replace(b, a=(2 * eixo - b.b[0], b.b[1]), b=(2 * eixo - b.a[0], b.a[1]))

    def por(k: str, b: Barra) -> None:
        novas.append(chave_nova({**c.barras, **barras}, funcao(k)))
        barras[novas[-1]] = b
    for k in filter(do_banzo, escolhidas):
        b, v = plano.barras[k], virada(plano.barras[k])
        x0, x1 = sorted(x[0] for x in v.pontas)
        ja = [j for j, x in plano.barras.items() if do_banzo(j) and j[:2] == k[:2] and min(max(q[0] for q in x.pontas), x1) - max(min(q[0] for q in x.pontas), x0) > TOL]
        if ja and all(any(encosta(plano.barras[j], ponto_em(v, i / 8)) for j in ja) for i in range(9)):
            continue                                                      # o banzo espelhado já existe
        if ja:
            raise CroquiInvalido(f"a {k} espelhada cairia sobre a {ja[0]}: " + ("termine-a no ponto do espelho" if k in ja else "apague-a antes"))
        junto = next((i for i, q in enumerate(b.pontas) if abs(q[0] - eixo) <= TOL), None)
        if junto is not None and not b.flecha and abs(b.a[1] - b.b[1]) <= TOL:          # deitado e encostado no ponto, segue como uma barra só
            barras[k] = replace(b, **{"ab"[junto]: virada(b).pontas[junto]})
            novas.append(k)
        else:
            por(k, v)
    for k in escolhidas:
        b = plano.barras[k]
        v = virada(b)
        if do_banzo(k) or any(na_ponta(x, v.a) and na_ponta(x, v.b) for x in barras.values()):
            continue
        for q, antes in zip(v.pontas, (b.b, b.a)):
            no_banzo = [j for j, x in plano.barras.items() if do_banzo(j) and encosta(x, antes)]
            if no_banzo and not any(do_banzo(j) and j[:2] == no_banzo[0][:2] and encosta(x, q) for j, x in barras.items()):
                raise CroquiInvalido(f"a {k} não tem banzo espelhado do outro lado: selecione também a {no_banzo[0]}")
        por(k, v)
    if not novas:
        raise CroquiInvalido("do outro lado do ponto já há barras iguais")
    return no_vao(plano.com(_conferida(barras)), c.vao, c.desnivel), novas


# --- o que foge do usual ----------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Atencao:
    chave: str                    # a barra; "" quando é da treliça toda
    ponto: Ponto
    texto: str


def atencoes(c: Croqui) -> list[Atencao]:
    """O que se aceita mas foge do usual (D-4621): a barra que empurra outra no meio, fora de um nó, a ponta solta, a quebra do banzo sem barra da alma e o
    apoio em que nada chega."""
    saida = []
    so_travessas = c.pilar and not any(k[:1] == "D" for k in c.barras)          # engastadas nos banzos, e não num nó de treliça
    for k, b in c.barras.items():
        if do_banzo(k):
            continue
        fora = []
        for p in b.pontas:
            outras = [j for j, x in c.barras.items() if j != k and encosta(x, p)]
            if not outras:
                fora.append((p, "solta"))
            elif not any(na_ponta(c.barras[j], p) for j in outras) and len(outras) == 1:
                fora.append((p, outras[0]))
            elif len(outras) == 1 and not do_banzo(outras[0]):
                saida.append(Atencao(k, p, f"{k}: encontra só a {outras[0]}, e nenhuma outra barra segura o nó."))
        for p, onde in fora:
            if onde == "solta":
                saida.append(Atencao(k, p, f"{k}: a ponta não chega a nenhuma barra."))
            elif k[:1] == "D" or len(fora) == 2 and not so_travessas or not do_banzo(onde):          # o montante sozinho de um lado só é o do nó com a terça
                saida.append(Atencao(k, p, f"{k}: chega na {onde} fora de um nó e a flete. Não é recomendável."))
    for letra in ("BS", "BI"):
        meus = {k: b for k, b in c.barras.items() if k.startswith(letra)}
        for p in _quinas(c, letra):
            juntas = [k for k, b in meus.items() if na_ponta(b, p)]
            if len(juntas) == 2 and not any(encosta(b, p) for k, b in c.barras.items() if k not in meus) and not any(mesmo(p, a) for a in c.apoios):
                saida.append(Atencao(juntas[0], p, f"{juntas[0]} e {juntas[1]}: o banzo quebra num ponto sem montante nem diagonal."))
    if c.pilar:
        for letra, nome in (("BI", "banzo 1"), ("BS", "banzo 2")):
            if not any(abs(p[0]) <= TOL for p in _quinas(c, letra)):
                saida.append(Atencao("", (0.0, 0.0), f"O {nome} não chega à base."))
        motivo = composicao(c)[2]
        if "travessa do topo" not in motivo and not any(k[:1] == "M" and min(p[0] for p in b.pontas) >= c.vao - TOL for k, b in c.barras.items()):
            saida.append(Atencao("", (c.vao, 0.0), "Falta a travessa do topo, que liga os banzos entre si. É recomendável."))
        if motivo:
            saida.append(Atencao("", next((ponto_em(b, 0.5) for k, b in c.barras.items() if k.startswith("BS")), (c.vao / 2, 0.0)), f"A flambagem do pilar inteiro não será verificada: {motivo}."))
        return saida
    for nome, p in zip(("primeiro", "segundo"), c.apoios):
        if not any(encosta(b, p) for b in c.barras.values()):
            saida.append(Atencao("", p, f"Nenhuma barra chega ao {nome} apoio."))
    return saida


# --- o pilar como barra composta e as barras dele ---------------------------------------------------------------------
def composicao(c: Croqui) -> tuple[tuple[float, ...], bool, str]:
    """(níveis em que a alma chega aos banzos, da base ao topo; se as travessas levam o cortante de uma diagonal à outra; por que o pilar inteiro fica fora do
    cálculo de barra composta, ou ""). A conta (D-3144) é de dois lados iguais, com uma diagonal inteira, ou só travessas, em cada painel (D-4623)."""
    banzos = [[b for k, b in c.barras.items() if k.startswith(letra)] for letra in ("BI", "BS")]
    alma = {k: b for k, b in c.barras.items() if not do_banzo(k)}
    if any(len(x) != 1 or x[0].flecha for x in banzos):
        return (), False, "os banzos não são de uma peça reta só"
    (um,), (dois,) = banzos
    pontas = [sorted(b.pontas) for b in (um, dois)]
    if any(abs(p[0]) > TOL or abs(q[0] - c.vao) > TOL for p, q in pontas):
        return (), False, "os banzos não vão da base ao topo"
    if abs((pontas[1][0][1] - pontas[0][0][1]) - (pontas[1][1][1] - pontas[0][1][1])) > TOL:
        return (), False, "os banzos não são paralelos"
    if abs(pontas[0][1][1] - pontas[0][0][1]) > TOL:          # a conta é no eixo do pilar: a distância entre os banzos é a de través
        return (), False, "os banzos estão inclinados em relação à linha marcada"
    lado = {k: [0 if encosta(um, p) else 1 if encosta(dois, p) else None for p in b.pontas] for k, b in alma.items()}
    if solta := next((k for k, x in lado.items() if set(x) != {0, 1}), None):
        return (), False, f"a {solta} não vai de um banzo ao outro"
    if torta := next((k for k, b in alma.items() if k[:1] == "M" and abs(b.a[0] - b.b[0]) > TOL), None):
        return (), False, f"a {torta} está inclinada"
    niveis = [0.0]
    for x in sorted([p[0] for b in alma.values() for p in b.pontas] + [c.vao]):
        if x - niveis[-1] > TOL:
            niveis.append(x)

    def nivel(x: float) -> int:
        return min(range(len(niveis)), key=lambda i: abs(niveis[i] - x))
    com_travessa = {nivel(b.a[0]) for k, b in alma.items() if k[:1] == "M"}
    diagonais = [(k, sorted((nivel(p[0]), x) for p, x in zip(b.pontas, lado[k]))) for k, b in alma.items() if k[:1] == "D"]
    if not diagonais:
        faltam = set(range(1, len(niveis))) - com_travessa
        return tuple(niveis), False, "falta a travessa do topo" if faltam else ""
    if longa := next((k for k, (p, q) in diagonais if q[0] - p[0] != 1), None):
        return (), False, f"a {longa} passa por um nível em que chega outra barra"
    if {p[0] for _k, (p, _q) in diagonais} != set(range(len(niveis) - 1)):
        return (), False, "há trecho sem diagonal"
    levam = False
    for i in range(1, len(niveis) - 1):                       # onde a diagonal de baixo acaba num banzo e a de cima sai do outro, quem liga as duas é a travessa
        chegam, saem = {q[1] for _k, (_p, q) in diagonais if q[0] == i}, {p[1] for _k, (p, _q) in diagonais if p[0] == i}
        if not chegam & saem:
            if i not in com_travessa:
                return (), False, "falta travessa entre duas diagonais que não se encontram"
            levam = True
    return tuple(niveis), levam, ""


def no_pilar(chave: str) -> str:
    """O nome da barra no pilar: «BZ1», «T4», «D2»; o segundo trecho de um banzo é «BZ1.2»."""
    letra, n = familia(chave), int(chave[len(familia(chave)):])
    return {"M": f"T{n}", "D": f"D{n}"}.get(letra) or ("BZ1" if letra == "BI" else "BZ2") + (f".{n}" if n > 1 else "")


_DITOS = (("os montantes", "as travessas"), ("o outro acima ou abaixo", "o outro ao lado"), ("Montante", "Travessa"), ("do montante vizinho", "da travessa vizinha"), ("o montante não passa do vizinho", "a travessa não passa da vizinha"), ("a este montante", "a esta travessa"),
          ("O montante", "A travessa"), ("o montante", "a travessa"), ("sem montante nem", "sem travessa nem"), ("montante", "travessa"),
          ("da treliça", "do pilar"), ("a treliça", "o pilar"),
          ("nos banzos que não estão a prumo", "nos banzos que não estão na horizontal"), ("um em cima do outro", "lado a lado"), ("No prumo", "No nível"))


def dito(c: Croqui, texto: str) -> str:
    """O texto feito para a treliça, com os nomes do pilar quando o croqui é de um."""
    if not c.pilar:
        return texto
    for de, para in _DITOS:
        texto = texto.replace(de, para)
    return re.sub(r"\b(?:BS|BI|M|D)\d+\b", lambda m: no_pilar(m[0]), texto)


def pilar(c, quatro: bool, por_barra) -> bool:
    """Chama `por_barra(chave na macro, p, q, canto)` para cada barra do pilar do croqui guardado em `c`; `p` e `q` são (subida, largura, fração da profundidade,
    de 0 na frente a 1 atrás). Com 4 banzos, o croqui vale nas duas faces da largura, a de trás espelhada, e as da profundidade levam a mesma alma, nos mesmos
    níveis (D-4623). True quando não há diagonal: as travessas são engastadas."""
    d = no_vao(de_dados(c.croqui), *medidas_dos_apoios(c))
    _conferida(d.barras)
    if not all(any(k.startswith(letra) for k in d.barras) for letra in ("BI", "BS")):
        raise CroquiInvalido("o pilar treliçado precisa dos dois banzos")
    for k, b in sorted(d.barras.items(), key=lambda x: (FUNCOES.index(funcao(x[0])), x[0])):
        if do_banzo(k):
            p, q = sorted(b.pontas)
            nome = no_pilar(k)
            for canto, fundo in ((nome[2], 0.0), *((({"1": "4", "2": "3"}[nome[2]], 1.0),) if quatro else ())):
                por_barra(f"BZ{canto}{nome[3:]}", (*p, fundo), (*q, fundo))

    def banzo(letra: str, p: Ponto) -> float:
        z = _altura_da(d.barras, letra, p[0], p[1])
        if z is None:
            raise CroquiInvalido("com 4 banzos, as travessas e as diagonais ficam entre os dois banzos do croqui")
        return z
    alma = [(k, sorted(b.pontas, key=lambda x: (x[1], x[0])) if k[:1] == "M" else b.pontas) for k, b in d.barras.items() if not do_banzo(k)]
    alma.sort(key=lambda x: (x[0][:1] == "D", int(x[0][1:])))
    for face in "ABCD" if quatro else ("",):
        for k, pontas in alma:
            saida = []
            for p in pontas:
                x, z = p
                if face in ("", "A"):
                    saida.append((x, z, 0.0))
                    continue
                um, dois = banzo("BI", p), banzo("BS", p)
                fr = (z - um) / (dois - um) if abs(dois - um) > TOL else 0.5
                saida.append({"B": (x, dois, fr), "C": (x, um + dois - z, 1.0), "D": (x, um, 1.0 - fr)}[face])
            por_barra({"M": "T", "D": "D"}[k[:1]] + face + k[1:], *saida)
    return not any(k[:1] == "D" for k in d.barras)


# --- as barras da tesoura ---------------------------------------------------------------------------------------------
def tesoura(c, por_barra) -> None:
    """Chama `por_barra(chave, p, q, solta_em_p, solta_em_q)` para cada barra do croqui guardado em `c`, na ordem da macro: os banzos da esquerda para a direita,
    os montantes de baixo para cima e as diagonais como foram desenhadas. A ponta do banzo sem outro trecho dele é onde ele acaba, se ali chega alguma barra
    ou se ela está na linha de um apoio; no beiral ela é livre."""
    d = no_vao(de_dados(c.croqui), *medidas_dos_apoios(c))
    _conferida(d.barras)
    for k, b in sorted(d.barras.items(), key=lambda x: (FUNCOES.index(funcao(x[0])), int(x[0][len(familia(x[0])):]))):
        p, q = b.pontas if k[:1] == "D" else sorted(b.pontas, key=(lambda x: (x[1], x[0])) if k[:1] == "M" else None)
        acaba = [do_banzo(k) and not any(j != k and j.startswith(familia(k)) and na_ponta(x, e) for j, x in d.barras.items())
                 and (any(j != k and encosta(x, e) for j, x in d.barras.items()) or any(abs(e[0] - a[0]) <= TOL for a in d.apoios)) for e in (p, q)]
        por_barra(k, b, p, q, *acaba)


# --- apontar e medir --------------------------------------------------------------------------------------------------
NO, APOIO, MEIO, SOBRE, PERPENDICULAR, PRUMO = "Nó", "Apoio", "Meio", "Sobre a barra", "Perpendicular", "No prumo"


@dataclass(frozen=True)
class Captura:
    tipo: str
    ponto: Ponto
    barra: str = ""


def _cruzamento(p, q, b: Barra) -> Ponto | None:
    """Onde a reta por `p` e `q` corta a barra reta `b`."""
    (ax, az), (bx, bz) = b.pontas
    dx, dz, ex, ez = q[0] - p[0], q[1] - p[1], bx - ax, bz - az
    det = dx * ez - dz * ex
    if abs(det) < 1e-9 * math.hypot(dx, dz) * math.hypot(ex, ez) + 1e-15:
        return None
    t = ((p[0] - ax) * dz - (p[1] - az) * dx) / (ex * dz - ez * dx)
    return (ax + t * ex, az + t * ez) if -1e-9 <= t <= 1.0 + 1e-9 else None


def capturar(c: Croqui, p, raio: float, origem=None) -> Captura | None:
    """O ponto notável a até `raio` de `p`: nó e apoio primeiro; depois, na barra, o meio, o prumo e a perpendicular da `origem`, e a própria barra."""
    exatos = [Captura(APOIO, a) for a in c.apoios] + [Captura(NO, n) for n in nos(c)]
    perto = [(math.dist(x.ponto, p), i, x) for i, x in enumerate(exatos) if math.dist(x.ponto, p) <= raio]
    if perto:
        return min(perto)[2]
    sobre = []
    for k, b in c.barras.items():
        q = mais_perto(b, p)
        if math.dist(q, p) > raio:
            continue
        sobre.append((math.dist(q, p), k, Captura(SOBRE, q, k)))
        notaveis = [Captura(MEIO, ponto_em(b, 0.5), k)]
        if origem is not None:
            z = altura_em(b, origem[0])
            if z is not None:
                notaveis.append(Captura(PRUMO, (origem[0], z), k))
            t = ((origem[0] - b.a[0]) * (b.b[0] - b.a[0]) + (origem[1] - b.a[1]) * (b.b[1] - b.a[1])) / max(b.comprimento ** 2, 1e-12)
            if not b.flecha and 0.0 < t < 1.0:
                notaveis.append(Captura(PERPENDICULAR, ponto_em(b, t), k))
        for x in notaveis:
            if math.dist(x.ponto, p) <= raio and (origem is None or not mesmo(x.ponto, origem)):
                perto.append((math.dist(x.ponto, p), len(perto), x))
    if perto:
        return min(perto)[2]
    # o cruzamento de duas barras, como o do X, também é ponto de chegada
    for i, (_d, k, _x) in enumerate(sobre):
        for _e, j, _y in sobre[i + 1:]:
            if not c.barras[k].flecha and not c.barras[j].flecha and (q := _cruzamento(*c.barras[k].pontas, c.barras[j])) is not None and math.dist(q, p) <= raio:
                return Captura("Cruzamento", q, k)
    return min(sobre)[2] if sobre else None


def no_eixo(de, p, folga: float, sempre: bool = False) -> tuple[Ponto, str]:
    """`p` preso na horizontal ou na vertical que passa por `de`, quando está a até `folga` dela (ou `sempre`): o ponto e o eixo, "x", "z" ou ""."""
    dx, dz = abs(p[0] - de[0]), abs(p[1] - de[1])
    if min(dx, dz) > folga and not sempre:
        return tuple(p), ""
    return ((p[0], de[1]), "x") if dx >= dz else ((de[0], p[1]), "z")


def montantes_cotados(c: Croqui) -> list[str]:
    """Os que a tela cota sempre: o primeiro, o da cumeeira (ou o mais perto do meio do vão) e o último."""
    prumos = sorted((b.a[0], k) for k, b in c.barras.items() if k[:1] == "M" and abs(b.a[0] - b.b[0]) <= TOL)
    if not prumos:
        return []
    topo = cumeeira(c)
    meio = min(prumos, key=lambda x: abs(x[0] - (c.vao / 2 if topo is None else topo[0])))
    return list(dict.fromkeys(k for _x, k in (prumos[0], meio, prumos[-1])))


def linha_da_cota(cota: Cota) -> tuple[Ponto, Ponto, float]:
    """As pontas da linha de cota e a medida. Puxada para cima ou para baixo dos dois pontos mede na horizontal; para o lado, na vertical; na diagonal, ao longo
    deles."""
    (xa, za), (xb, zb) = cota.pontos
    x, z = cota.lugar
    dentro_x, dentro_z = min(xa, xb) - TOL <= x <= max(xa, xb) + TOL, min(za, zb) - TOL <= z <= max(za, zb) + TOL
    if abs(xb - xa) > TOL and (dentro_x and not dentro_z or abs(zb - za) <= TOL):
        return (xa, z), (xb, z), abs(xb - xa)
    if abs(zb - za) > TOL and (dentro_z and not dentro_x or abs(xb - xa) <= TOL):
        return (x, za), (x, zb), abs(zb - za)
    comprimento = math.dist(*cota.pontos)
    n = (-(zb - za) / comprimento, (xb - xa) / comprimento)
    d = (x - xa) * n[0] + (z - za) * n[1]
    return (xa + d * n[0], za + d * n[1]), (xb + d * n[0], zb + d * n[1]), comprimento
