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

from estructo.modelo import perfis_metalicos as pf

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
def _conferir_folgas(t: Trelica, vao: float, banzo: float) -> None:
    sup, inf = ([t.nos[k] for k in nos] for nos in (t.superior, t.inferior))
    if min(_z(sup, x) - _z(inf, x) for x, _ in t.nos if TOL < x < vao - TOL) <= banzo:
        raise ValueError("os banzos se encostam dentro do vão: aumente a altura ou diminua o perfil")
    if min(math.dist(t.nos[a], t.nos[b]) for _, a, b in t.barras) <= banzo:
        raise ValueError("os nós ficam mais perto que o lado do banzo: diminua a quantidade ou o perfil")


def _faixa(eixo: list[Ponto], t0: float, t1: float, sobras: tuple[float, float]) -> list[Ponto]:
    """Contorno da faixa entre as distâncias `t0` e `t1` do eixo (x crescente; positivas para cima), com as dobras em
    meia-esquadria e as pontas cortadas na vertical, `sobras` além do apoio inicial e do final."""
    from estructo.geometria.volumetria import _juntas
    pts = [eixo[0]]
    for a, b, c in zip(eixo, eixo[1:], eixo[2:]):                       # só as quebras: nó alinhado não dobra a peça
        if abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) > TOL * math.dist(a, b) * math.dist(b, c):
            pts.append(b)
    pts.append(eixo[-1])
    w = _juntas(pts)
    baixo, cima = ([(p[0] + t * q[0], p[1] + t * q[1]) for p, q in zip(pts, w)] for t in (t0, t1))
    for k, viz, x in ((0, 1, eixo[0][0] - sobras[0]), (-1, -2, eixo[-1][0] + sobras[1])):
        g = (pts[k][1] - pts[viz][1]) / (pts[k][0] - pts[viz][0])
        z, c = pts[k][1] + g * (x - pts[k][0]), math.hypot(1.0, g)
        baixo[k], cima[k] = (x, z + t0 * c), (x, z + t1 * c)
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
    _conferir_folgas(t, float(medidas["vao"]), banzo)
    saida = []
    com_apoio = {round(t.nos[a][0], 6) for p, a, _ in t.barras if p == "Montante"}
    sobras = tuple(alma / 2 if round(x, 6) in com_apoio else 0.0        # o banzo cobre o montante do apoio
                   for x in (0.0, float(medidas["vao"])))
    for papel, nos in (("Banzo inferior", t.inferior), ("Banzo superior", t.superior)):
        saida.append((papel, banzo, _faixa([t.nos[k] for k in nos], -banzo / 2, banzo / 2, sobras)))
    for papel, a, b in t.barras:
        if papel.startswith("Banzo"):
            continue
        (xa, za), (xb, zb) = t.nos[a], t.nos[b]
        c = math.dist(t.nos[a], t.nos[b])
        nx, nz = -(zb - za) / c * alma / 2, (xb - xa) / c * alma / 2
        saida.append((papel, alma, [(xa - nx, za - nz), (xb - nx, zb - nz), (xb + nx, zb + nz), (xa + nx, za + nz)]))
    z0 = min(z for _, _, pts in saida for _, z in pts)
    return [(papel, lado, [(x + 0.0, z - z0) for x, z in pts]) for papel, lado, pts in saida]


# --- perfis reais (N.8) -------------------------------------------------------------------------------------------
@dataclass
class PecaReal:
    """A seção real corrida pelo `eixo` (plano x–z) e aparada pelo `limite`, polígono do mesmo plano (MET.33b). `secoes`: contornos (t, y),
    t para cima do eixo e y na largura da treliça; são dois no par. `massa` em kg."""
    papel: str
    perfil: str
    massa: float
    eixo: list[Ponto]
    secoes: list[list[Ponto]]
    limite: list[Ponto]


def _perfis(medidas) -> tuple[pf.Perfil, dict[str, pf.Perfil], float]:
    """(banzo, perfil de cada posição da alma, largura livre dentro do banzo em m). ValueError se um par não cabe."""
    faltam = [k for k in ("perfil_banzo", "perfil_diagonal", "perfil_montante", "perfil_extremo") if k not in medidas]
    if faltam:
        raise ValueError(f"faltam os perfis {', '.join(faltam)}")
    banzo = pf.perfil(medidas["perfil_banzo"])
    if banzo.forma not in ("U", "Ue", "I", "T"):
        raise ValueError("o banzo é um perfil U, Ue, W, HP ou T")
    livre = banzo.h - 2 * (banzo.enrijecedor or _mesa_no_raio(banzo))
    alma = {k: pf.perfil(medidas[f"perfil_{k}"]) for k in ("diagonal", "montante", "extremo")}
    for posicao, p in alma.items():
        if p.forma in ("I", "T"):
            raise ValueError(f"{posicao}: use cantoneira, U ou Ue")
        if banzo.forma != "T" and 2 * p.b > livre + TOL:
            raise ValueError(f"{posicao}: o par de {p.nome} ocupa {2 * p.b:.0f} mm e o banzo só tem {livre:.0f} mm livres "
                             "por dentro")
    return banzo, alma, livre / 1000


def _raio(p: pf.Perfil) -> float:
    """Raio entre a alma e a mesa (m)."""
    return pf.raios(p)[0]


def _mesa_no_raio(p: pf.Perfil) -> float:
    """Espessura da mesa (mm) onde acaba o raio da alma: é ali que a peça de dentro encosta. No U laminado a mesa engrossa para a alma."""
    if p.familia != pf.U_LAMINADO:
        return p.tf
    return 1000 * pf.espessura_da_mesa(p, p.tw / 1000 + _raio(p))


def _fundo(p: pf.Perfil) -> float:
    """Do eixo do banzo até onde a peça de dentro pode chegar (m, para dentro da treliça): o fim do raio da alma, para a quina dela não
    entrar na curva (MET.33b). O T fica com a alma no plano da treliça e a mesa para fora."""
    if p.forma == "T":
        return -p.h / 2000 + p.tf / 1000 + _raio(p)
    return (p.tw / 2000 if p.forma == "I" else -p.b / 2000 + p.tw / 1000) + _raio(p)


def _no_plano(p: pf.Perfil) -> float:
    """A altura do banzo no plano da treliça (m): a do T, com a alma nele; a largura dos outros, com uma mesa de cada lado."""
    return (p.h if p.forma == "T" else p.b) / 1000


def _par(p: pf.Perfil, livre: float, banzo: pf.Perfil, vira: bool = False) -> list[list[Ponto]]:
    """Os dois contornos do par (t, y), t no plano da treliça: a alma do U, ou uma aba da cantoneira, encosta em cada mesa
    do banzo, e a abertura fica para o meio. No banzo T, encosta em cada face da alma, e a abertura fica para fora. `vira` troca o lado do t."""
    s = -1 if vira else 1
    y = (lambda x: banzo.tw / 2000 + x + p.b / 2000) if banzo.forma == "T" else lambda x: livre / 2 - (x + p.b / 2000)
    return [[(s * t, lado * y(x)) for x, t in pf.contorno(p)] for lado in (-1, 1)]


def _secao_do_banzo(p: pf.Perfil, dentro: int) -> list[Ponto]:
    """O mesmo para o banzo; `dentro` = 1 se o interior da treliça fica acima dele e −1 se fica abaixo."""
    if p.forma == "T":
        return [(-dentro * y, x) for x, y in pf.contorno(p)]
    return [(dentro * x, y) for x, y in pf.contorno(p)]


def secoes_do_no(medidas) -> list[tuple[str, list, list]]:
    """Cortes para o desenho da janela: (título, contornos do banzo, contornos do par), cada contorno em pontos (x, y) em m, com o x
    na largura da treliça. O primeiro é o corte do banzo inferior, com as abas do montante que encostam nas mesas dele; os outros são o
    corte de cada par, entre as mesas do banzo (no Ue, entre os enrijecedores) ou dos dois lados da alma do T."""
    banzo, alma, livre = _perfis(medidas)
    b, h, fundo = _no_plano(banzo), banzo.h / 1000, _fundo(banzo)
    t, no_t = alma["montante"].tw / 1000, banzo.tw / 2000 if banzo.forma == "T" else None

    def chapa(x0: float, x1: float, y0: float, y1: float) -> list[Ponto]:
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

    x0, x1 = (livre / 2 - t, livre / 2) if no_t is None else (no_t, no_t + t)
    saida = [("Banzo", [[(y, x) for x, y in _secao_do_banzo(banzo, 1)]], [chapa(-x1, -x0, fundo, b), chapa(x0, x1, fundo, b)])]
    for titulo, posicao in (("Diagonal", "diagonal"), ("Montante", "montante"), ("Montante do apoio", "extremo")):
        p = alma[posicao]
        meia = p.h / 2000 + 0.01
        mesas = [chapa(-h / 2, -livre / 2, -meia, meia), chapa(livre / 2, h / 2, -meia, meia)] if no_t is None else [chapa(-no_t, no_t, -meia, meia)]
        saida.append((titulo, mesas, [[(y, t_) for t_, y in s] for s in _par(p, livre, banzo)]))
    return saida


def _cortar(poligono: list[Ponto], ponto: Ponto, normal: Ponto) -> list[Ponto]:
    """A parte do polígono convexo do lado da normal da reta que passa no ponto."""
    lado = [(x - ponto[0]) * normal[0] + (z - ponto[1]) * normal[1] for x, z in poligono]
    saida: list[Ponto] = []
    for k, (p, d) in enumerate(zip(poligono, lado)):
        a, da = poligono[k - 1], lado[k - 1]
        if (d > TOL and da < -TOL) or (d < -TOL and da > TOL):
            f = da / (da - d)
            saida.append((a[0] + f * (p[0] - a[0]), a[1] + f * (p[1] - a[1])))
        if d >= -TOL:
            saida.append(p)
    limpo = [p for k, p in enumerate(saida) if math.dist(p, saida[k - 1]) > 10 * TOL]
    return limpo if len(limpo) >= 3 else []


def _barras_da_alma(t: Trelica) -> list[tuple[str, int, int]]:
    """Montantes e diagonais, com os montantes em dois trechos (treliça K) inteiros."""
    alma = [b for b in t.barras if not b[0].startswith("Banzo")]
    saida, no_banzo = [], {*t.superior, *t.inferior}
    for papel, a, b in alma:
        if papel == "Montante" and a not in no_banzo:
            continue                                    # entrou com o trecho de baixo
        if papel == "Montante" and b not in no_banzo:
            b = next(j for p, i, j in alma if p == "Montante" and i == b)
        saida.append((papel, a, b))
    return saida


def pecas_reais(tipo: str, medidas: dict) -> list[PecaReal]:
    """As peças com os perfis do catálogo. O eixo do banzo fica no meio da mesa (no T, no meio da altura); o montante e a diagonal entram
    no banzo até o raio da alma dele (no T, o da mesa). No nó a diagonal para na face do montante, e duas diagonais param na bissetriz delas."""
    from estructo.geometria import poligonos as pg
    banzo, alma, livre = _perfis(medidas)
    t = gerar(tipo, medidas)
    vao, b, face = float(medidas["vao"]), _no_plano(banzo), _fundo(banzo)       # face: da alma, no lado em que a peça encosta
    _conferir_folgas(t, vao, b)
    barras = []                                                        # (papel, a, b, perfil)
    for papel, i, j in _barras_da_alma(t):
        no_apoio = all(min(abs(t.nos[k][0]), abs(t.nos[k][0] - vao)) <= TOL for k in (i, j))
        barras.append((papel, i, j, alma["diagonal" if papel == "Diagonal" else "extremo" if no_apoio else "montante"]))
    sobras = tuple(max((p.h / 2000 for papel, i, j, p in barras if papel == "Montante"
                        and all(abs(t.nos[k][0] - x) <= TOL for k in (i, j))), default=0.0) for x in (0.0, vao))
    saida, zs = [], []
    alto = max(abs(z) for _, z in t.nos) + 2 * b + 1.0
    for papel, nos, dentro in (("Banzo inferior", t.inferior, 1), ("Banzo superior", t.superior, -1)):
        eixo = [t.nos[k] for k in nos]
        zs += [z for _, z in _faixa(eixo, -b / 2, b / 2, sobras)]
        L = sum(math.dist(p, q) for p, q in zip(eixo, eixo[1:])) + sum(sobras)
        x0, x1 = eixo[0][0] - sobras[0], eixo[-1][0] + sobras[1]
        meio = _faixa(eixo, 0.0, 0.0, (sobras[0] + 2 * b, sobras[1] + 2 * b))
        saida.append(PecaReal(papel, banzo.nome, L * banzo.massa, meio[:len(meio) // 2], [_secao_do_banzo(banzo, dentro)],
                              [(x0, -alto), (x1, -alto), (x1, alto), (x0, alto)]))

    def cortes(k: int, viz: int, este: int) -> list[tuple[Ponto, Ponto]]:
        """Retas que limitam a barra `este` no nó k (ela vai para o nó viz)."""
        P, Q = t.nos[k], t.nos[viz]
        L = math.dist(P, Q)
        u = ((Q[0] - P[0]) / L, (Q[1] - P[1]) / L)
        retas = []
        for nos, dentro in ((t.inferior, 1), (t.superior, -1)):
            if k not in nos:
                continue
            m, trechos = nos.index(k), []
            for n in (m - 1, m + 1):
                if 0 <= n < len(nos):
                    R = t.nos[nos[n]]
                    c = math.copysign(math.dist(P, R), R[0] - P[0])
                    trechos.append((R, (-dentro * (R[1] - P[1]) / c, dentro * (R[0] - P[0]) / c)))
            if len(trechos) == 2 and abs(u[0]) > TOL:
                (_, n0), (R1, _) = trechos
                if (R1[0] - P[0]) * n0[0] + (R1[1] - P[1]) * n0[1] < -TOL:      # quebra para fora: só o trecho do lado dela
                    trechos = [tr for tr in trechos if (tr[0][0] - P[0]) * u[0] > 0]
            retas += [((P[0] + face * n[0], P[1] + face * n[1]), n) for _, n in trechos]
        if barras[este][0] == "Montante":
            return retas
        for outra, (papel, i, j, p) in enumerate(barras):
            if outra == este:
                continue
            A, B = t.nos[i], t.nos[j]
            c = math.dist(A, B)
            v = ((B[0] - A[0]) / c, (B[1] - A[1]) / c)
            if papel == "Montante":
                if abs(math.dist(A, P) + math.dist(P, B) - c) > TOL:
                    continue
                n = (-v[1], v[0]) if u[1] * v[0] - u[0] * v[1] > 0 else (v[1], -v[0])
                retas.append(((P[0] + n[0] * p.h / 2000, P[1] + n[1] * p.h / 2000), n))
            elif k in (i, j):
                s = 1 if k == i else -1
                retas.append((P, (u[0] - s * v[0], u[1] - s * v[1])))
        return [(q, (n[0] / math.hypot(*n), n[1] / math.hypot(*n))) for q, n in retas]

    for este, (papel, i, j, p) in enumerate(barras):
        A, B = t.nos[i], t.nos[j]
        L = math.dist(A, B)
        u, folga = ((B[0] - A[0]) / L, (B[1] - A[1]) / L), 4 * (b + p.h / 1000)
        n = (-u[1], u[0])
        vira = n[1] < 0 if papel == "Diagonal" else n[0] * (vao / 2 - A[0]) < 0     # a aba solta embaixo, ou do lado do apoio
        retas = cortes(i, j, este) + cortes(j, i, este)

        def aparada(meia: float) -> list[Ponto]:
            """A faixa de meia altura `meia` em volta do eixo, até as retas."""
            pol = [(q[0] + s * u[0] * folga + m * n[0], q[1] + s * u[1] * folga + m * n[1])
                   for q, s, m in ((A, -1, -meia), (B, 1, -meia), (B, 1, meia), (A, -1, meia))]
            for ponto, normal in retas:
                pol = _cortar(pol, ponto, normal) if pol else []
            return pol
        chapa = aparada(p.h / 2000)                     # a chapa encostada no banzo tem a altura toda do perfil: dá o comprimento
        if not chapa:
            raise ValueError(f"{papel.lower()} curta demais para estes perfis: diminua a quantidade ou o perfil")
        zs += [z for _, z in chapa]
        saida.append(PecaReal(papel, f"2 {p.nome}", 2 * p.massa * abs(pg.area_assinada(chapa)) / (p.h / 1000),
                              [(q[0] + s * u[0] * 2 * folga, q[1] + s * u[1] * 2 * folga) for q, s in ((A, -1), (B, 1))],
                              _par(p, livre, banzo, vira), aparada(p.h / 2000 + 0.01)))
    z0 = min(zs)
    for peca in saida:
        peca.eixo, peca.limite = ([(x + 0.0, z - z0) for x, z in pts] for pts in (peca.eixo, peca.limite))
    return saida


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
    perfis = [(chave, pm.Parametro(chave, padrao, descricao=d, lista=lista)) for chave, padrao, lista, d in (
        ("geometria", pf.QUADRADO, "geometria da treliça", "perfil quadrado simplificado ou perfis de catálogo"),
        ("perfil_banzo", "U 100 × 50 × 3,00", "perfis dos banzos", "banzos, abertos para dentro da treliça"),
        ("perfil_diagonal", 'L 1.1/2" × 1/8"', "perfis da alma", "diagonais: par dentro do banzo"),
        ("perfil_montante", 'L 1.1/2" × 1/8"', "perfis da alma", "montantes: par dentro do banzo"),
        ("perfil_extremo", "U 75 × 40 × 2,65", "perfis da alma", "montantes dos apoios: par dentro do banzo"))]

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
        pars += [p for _, p in perfis]
        dims |= {chave: chave for chave, _ in perfis}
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
