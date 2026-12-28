"""Barras de aço laminadas, soldadas e tubulares: resistências de cálculo da NBR 8800:2024 (5.2 a 5.5, Anexos D e E).

Entrada em metros (`SecaoAco`, comprimentos) e MPa (`Aco`); saída em kN e kN·m, já dividida por γa1 ou γa2. Cada
resistência devolve os estados-limite calculados e os números da conta, para a memória. σr = 0,30·fy (D.2.8-e).

A flexão do T, da dupla cantoneira e do I de mesas diferentes está em `monossimetricas.py`.

Fora daqui: formados a frio (NBR 14762), flexão de cantoneira simples (a norma remete a outro procedimento). Nesses casos sai `NaoPrevisto`, nunca um número.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from estructo.aco.materiais import GAMA_A1, GAMA_A2, Aco, AcoAliviado, E, G
from estructo.aco.secoes import SecaoAco

KN = 1000.0                                 # MN → kN
SEM_ENRIJECEDOR = math.inf
CB_MAXIMO = 3.0                             # 5.4.2.3


class NaoPrevisto(ValueError):
    """A seção ou a esbeltez está fora do campo da norma ou do que está implementado."""


@dataclass(frozen=True)
class Passo:
    simbolo: str
    valor: float
    unidade: str = ""
    item: str = ""


@dataclass(frozen=True)
class Resistencia:
    rd: float                               # kN ou kN·m
    modo: str                               # estado-limite que governa
    modos: tuple[tuple[str, float], ...]    # todos os calculados
    passos: tuple[Passo, ...] = field(default=(), repr=False)

    def passo(self, simbolo: str) -> float:
        return next(p.valor for p in self.passos if p.simbolo == simbolo)


def _resistencia(modos: list[tuple[str, float]], passos: list[Passo]) -> Resistencia:
    modo, rd = min(modos, key=lambda m: m[1])
    return Resistencia(rd, modo, tuple(modos), tuple(passos))


def _laminada_ou_soldada(s: SecaoAco) -> None:
    if s.forma == "Ue" or (s.forma == "U" and s.raio):
        raise NaoPrevisto("perfil formado a frio: use a NBR 14762")


def altura_plana(s: SecaoAco) -> float:
    """h da alma: entre as mesas, menos os raios nos laminados e tubos (5.1.2.2, 5.4.3.1.1)."""
    if s.mesas:
        return s.h - s.mesas[0][1] - s.mesas[1][1]
    return s.h - 2 * s.raio if s.forma == "TR" else s.h - 2 * s.tf - 2 * s.raio


def kc(s: SecaoAco) -> float:
    h = s.h if s.forma == "T" else altura_plana(s)                              # 5.1.2.2: no T, a altura toda
    return min(max(4 / math.sqrt(h / s.tw), 0.35), 0.76)                        # Tabela 4, nota a


# --- tração -------------------------------------------------------------------------------------------------------
def tracao(s: SecaoAco, aco: Aco, area_liquida: float | None = None, ct: float = 1.0) -> Resistencia:
    """5.2.2. Sem `area_liquida` (m²), só o escoamento da seção bruta; com ela, também a ruptura com Ae = Ct·An."""
    modos = [("Escoamento da seção bruta", s.area * aco.fy / GAMA_A1 * KN)]
    passos = [Passo("Ag", s.area * 1e4, "cm²", "5.2.2")]
    if area_liquida is not None:
        modos.append(("Ruptura da seção líquida", ct * area_liquida * aco.fu / GAMA_A2 * KN))
        passos += [Passo("Ct", ct, "", "5.2.5"), Passo("Ae", ct * area_liquida * 1e4, "cm²", "5.2.3")]
    return _resistencia(modos, passos)


def tracao_rosqueada(s: SecaoAco, aco: Aco) -> Resistencia:
    """5.2.7: a barra redonda com rosca nas pontas."""
    modos = [("Escoamento da barra", s.area * aco.fy / GAMA_A1 * KN), ("Ruptura da rosca", 0.75 * s.area * aco.fu / GAMA_A2 * KN)]
    return _resistencia(modos, [Passo("Ag", s.area * 1e4, "cm²"), *(Passo(nome, q, "kN") for nome, q in modos)])


# --- compressão ---------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Elemento:
    """Parede da seção para a flambagem local: largura, espessura, quantas há, (b/t)lim e os fatores da Tabela 5."""
    nome: str
    b: float
    t: float
    quantos: int
    limite: float
    c1: float
    c2: float

    def largura_efetiva(self, chi: float, fy: float) -> float:
        """5.3.4.2."""
        esbeltez = self.b / self.t
        if esbeltez <= self.limite / math.sqrt(chi):
            return self.b
        raiz = math.sqrt((self.c2 * self.limite / esbeltez) ** 2 / chi)         # √(σel/(χ·fy))
        return self.b * (1 - self.c1 * raiz) * raiz


_AA, _TUBO, _AL = (0.18, 1.31), (0.20, 1.38), (0.22, 1.49)                      # Tabela 5


def elementos(s: SecaoAco, aco: Aco) -> list[Elemento]:
    """Paredes da seção com os limites da Tabela 4. O tubo circular não tem (5.3.4.3)."""
    raiz = math.sqrt(E / aco.fy)
    if s.forma == "TR":
        return [Elemento("mesa", s.b - 2 * s.raio, s.tf, 2, 1.40 * raiz, *_TUBO),
                Elemento("alma", altura_plana(s), s.tw, 2, 1.40 * raiz, *_TUBO)]
    if s.forma == "L":
        return [Elemento("aba", s.h, s.tw, 1, 0.45 * raiz, *_AL), Elemento("aba", s.b, s.tf, 1, 0.45 * raiz, *_AL)]
    if s.forma == "2L":                     # abas com chapa espaçadora: as mesmas da cantoneira isolada
        aba = (s.b - s.folga) / 2
        return [Elemento("aba", s.h, s.tw, 2, 0.45 * raiz, *_AL), Elemento("aba", aba, s.tf, 2, 0.45 * raiz, *_AL)]
    if s.forma == "2UC":
        return [replace(q, quantos=2 * q.quantos) for q in elementos(s.componente, aco)]
    if s.forma not in ("I", "U", "T"):
        return []
    mesa = 0.64 * raiz * math.sqrt(kc(s)) if s.soldado else 0.56 * raiz
    b = s.b if s.forma == "U" else s.b / 2
    if s.forma == "T":
        return [Elemento("mesa", b, s.tf, 2, mesa, *_AL), Elemento("alma", s.h, s.tw, 1, 0.75 * raiz, *_AL)]
    if s.mesas:
        return [*(Elemento("mesa", bf / 2, tf, 2, mesa, *_AL) for bf, tf in s.mesas), Elemento("alma", altura_plana(s), s.tw, 1, 1.49 * raiz, *_AA)]
    return [Elemento("mesa", b, s.tf, 2 if s.forma == "U" else 4, mesa, *_AL),
            Elemento("alma", altura_plana(s), s.tw, 1, 1.49 * raiz, *_AA)]


def area_efetiva(s: SecaoAco, aco: Aco, chi: float) -> float:
    """5.3.4, em m²."""
    if s.forma == "TC":
        esbeltez = s.h / s.tw
        if esbeltez <= 0.11 * E / aco.fy:
            return s.area
        if esbeltez > 0.45 * E / aco.fy:
            raise NaoPrevisto("tubo circular com D/t acima de 0,45·E/fy")
        return (0.038 * E / (esbeltez * aco.fy) + 2 / 3) * s.area
    return s.area - sum(e.quantos * (e.b - e.largura_efetiva(chi, aco.fy)) * e.t for e in elementos(s, aco))


def _flexo_torcao(ne1: float, nez: float, excentricidade: float, r0: float) -> float:
    """5.3.5.2-b: flexão no plano perpendicular ao de simetria acoplada à torção."""
    h = 1 - (excentricidade / r0) ** 2
    soma = ne1 + nez
    return soma / (2 * h) * (1 - math.sqrt(max(1 - 4 * ne1 * nez * h / soma ** 2, 0.0)))


def _menor_raiz(nex: float, ney: float, nez: float, x0: float, y0: float, r0: float) -> float:
    """5.3.5.3: menor raiz da cúbica. Ela fica entre zero e a menor das três forças isoladas; bissecção."""
    def f(n: float) -> float:
        return ((n - nex) * (n - ney) * (n - nez) - n ** 2 * (n - ney) * (x0 / r0) ** 2 - n ** 2 * (n - nex) * (y0 / r0) ** 2)

    baixo, alto = 0.0, min(nex, ney, nez)   # f(0) < 0 e f(alto) ≥ 0
    for _ in range(100):
        meio = (baixo + alto) / 2
        baixo, alto = (meio, alto) if f(meio) < 0 else (baixo, meio)
    return baixo


def forcas_de_flambagem(s: SecaoAco, lx: float, ly: float, lz: float) -> list[tuple[str, float]]:
    """Ne de cada modo, em MN (5.3.5). Na cantoneira os comprimentos de flexão valem para os eixos principais."""
    nez = (math.pi ** 2 * E * s.cw / lz ** 2 + G * s.j) / s.r0 ** 2
    if s.forma == "L":
        l1 = max(lx, ly)
        i1 = s.ix + s.iy - s.i2
        # x0 e y0 nos eixos principais 1 (maior inércia) e 2
        angulo = math.atan2(-s.ixy, (s.ix - s.iy) / 2) / 2
        u0 = s.x0 * math.cos(angulo) + s.y0 * math.sin(angulo)
        v0 = -s.x0 * math.sin(angulo) + s.y0 * math.cos(angulo)
        n1, n2 = (math.pi ** 2 * E * i / l1 ** 2 for i in (i1, s.i2))
        # de abas iguais, o centro de cisalhamento cai no eixo 1 e só a flexão em torno dele se acopla à torção
        acoplada = _flexo_torcao(n1, nez, u0, s.r0) if abs(v0) < 1e-6 * s.r0 else _menor_raiz(n1, n2, nez, u0, v0, s.r0)
        return [("Flexão no eixo de menor inércia", n2), ("Flexo-torção", acoplada)]
    nex, ney = math.pi ** 2 * E * s.ix / lx ** 2, math.pi ** 2 * E * s.iy / ly ** 2
    modos = [("Flexão em x", nex), ("Flexão em y", ney)]
    if s.forma == "U":
        return [modos[1], ("Flexo-torção", _flexo_torcao(nex, nez, s.x0, s.r0))]
    if s.y0:                                # I monossimétrico e T: y é o eixo de simetria
        return [modos[0], ("Flexo-torção", _flexo_torcao(ney, nez, s.y0, s.r0))]
    return [*modos, ("Torção", nez)] if s.forma == "I" else modos


def fator_chi(lambda0: float) -> float:
    return 0.658 ** (lambda0 ** 2) if lambda0 <= 1.5 else 0.877 / lambda0 ** 2  # 5.3.3


def chi_do_tubo_aliviado(lambda0: float) -> float:
    """NBR 16239:2013, 5.2: tubo laminado a quente ou aliviado de tensões."""
    return (1 + lambda0 ** 4.48) ** (-1 / 2.24)


def _compressao(s: SecaoAco, aco: Aco, flambagem: list[tuple[str, float]], passos: list[Passo]) -> Resistencia:
    modos, contas = [], []
    curva, item = (chi_do_tubo_aliviado, "NBR 16239, 5.2") if s.forma in ("TR", "TC") and isinstance(aco, AcoAliviado) else (fator_chi, "5.3.3.1")
    for nome, ne in flambagem:
        lambda0 = math.sqrt(s.area * aco.fy / ne)            # sem o Q da NBR 16239, 5.2, a favor da segurança (D-4420)
        chi = curva(lambda0)
        aef = area_efetiva(s, aco, chi)
        modos.append((nome, chi * aef * aco.fy / GAMA_A1 * KN))
        contas.append((ne, lambda0, chi, aef))
    r = _resistencia(modos, [])
    ne, lambda0, chi, aef = contas[modos.index((r.modo, r.rd))]
    passos = [*passos, Passo("Ne", ne * KN, "kN", "5.3.5"), Passo("λ0", lambda0, "", "5.3.3.2"), Passo("χ", chi, "", item),
              Passo("Ag", s.area * 1e4, "cm²"), Passo("Aef", aef * 1e4, "cm²", "5.3.4")]
    return Resistencia(r.rd, r.modo, r.modos, tuple(passos))


def compressao(s: SecaoAco, aco: Aco, lx: float, ly: float, lz: float | None = None) -> Resistencia:
    """5.3, com os comprimentos destravados (m) de flexão em x, em y e de torção (sem ele, o maior dos dois)."""
    _laminada_ou_soldada(s)
    if s.forma == "2LU":                    # sem presilhas não é uma barra composta: os raios do par não valem (D-3830)
        raise NaoPrevisto("duas cantoneiras em U sem presilhas: cada uma se verifica sozinha, com metade da força")
    esbeltez = max(lx, ly) / s.rmin if s.forma == "L" else max(lx / s.rx, ly / s.ry)
    return _compressao(s, aco, forcas_de_flambagem(s, lx, ly, lz or max(lx, ly)), [Passo("L/r", esbeltez, "", "5.3.7")])


def compressao_por_uma_aba(s: SecaoAco, aco: Aco, comprimento: float, espacial: bool = False) -> Resistencia:
    """5.3.5.4: cantoneira ligada nas pontas pela mesma aba, barra isolada ou de treliça plana (ou espacial). Nas de abas desiguais, a menor das
    resistências pelas duas abas, porque a barra não diz qual foi ligada (D-3572)."""
    if s.forma != "L":
        raise NaoPrevisto("só cantoneira")
    maior, menor = max(s.h, s.b), min(s.h, s.b)
    if maior / s.tf > 0.71 * math.sqrt(E / aco.fy):
        raise NaoPrevisto("b/t acima de 0,71·√(E/fy): flexo-torção (5.3.5.4.4)")
    if maior - menor < 1e-6:
        return _por_uma_aba(s, aco, s.ix, comprimento, espacial)
    if maior > 1.7 * menor + 1e-9:
        raise NaoPrevisto("uma aba tem mais de 1,7 vez a largura da outra (5.3.5.4.1-e)")
    pela_maior, pela_menor = sorted((s.ix, s.iy))            # o eixo é paralelo à aba ligada: o da maior tem a menor inércia
    return min(_por_uma_aba(s, aco, pela_maior, comprimento, espacial),
               _por_uma_aba(s, aco, pela_menor, comprimento, espacial, maior / menor), key=lambda x: x.rd)


def _por_uma_aba(s: SecaoAco, aco: Aco, inercia: float, l1: float, espacial: bool, relacao: float = 1.0) -> Resistencia:
    """`inercia`: em torno do eixo paralelo à aba ligada. `relacao`: a da aba maior para a menor, quando é a menor que se liga."""
    r = math.sqrt(inercia / s.area)
    if espacial:        # a norma repete «≤ 75» nos dois casos; o segundo é o de esbeltez acima de 75 (D-3044)
        leq = 60 * r + 0.80 * l1 if l1 / r <= 75 else 45 * r + l1
    else:
        leq = 72 * r + 0.75 * l1 if l1 / r <= 80 else 32 * r + 1.25 * l1
    if relacao > 1:
        leq = max(leq + (6 if espacial else 4) * (relacao ** 2 - 1) * r, (0.82 if espacial else 0.95) * l1 * r / s.rmin)
    if leq / r > 200:
        raise NaoPrevisto("comprimento equivalente acima de 200·r (5.3.5.4.1-d)")
    return _compressao(s, aco, [("Flexão no eixo paralelo à aba ligada", math.pi ** 2 * E * inercia / leq ** 2)],
                       [Passo("Lx1,eq", leq, "m", "5.3.5.4"), Passo("L/r", leq / r, "", "5.3.7")])


# --- flexão -------------------------------------------------------------------------------------------------------
def parametro_rm(s: SecaoAco, reversa: bool) -> float:
    """5.4.2.3-a: o Rm do Cb. Só difere de 1 no I de mesas diferentes em que o momento troca de lado no trecho destravado (`reversa`)."""
    if not s.mesas or not reversa:
        return 1.0
    return 0.5 + 2 * (min(t * b ** 3 / 12 for b, t in s.mesas) / s.iy) ** 2


def troca_de_lado(m) -> bool:
    """O momento, em vários pontos do trecho, comprime ora uma mesa, ora a outra; a sobra numérica não conta."""
    menor, maior = float(min(m)), float(max(m))
    return min(-menor, maior) > 1e-6 * max(-menor, maior)


def fator_cb(mmax: float, ma: float, mb: float, mc: float, rm: float = 1.0) -> float:
    """5.4.2.3-a: momentos em módulo no trecho destravado, a 1/4, 1/2 e 3/4; `rm` de `parametro_rm`.
    Limitado a 3 também nos dobrados (D-4141)."""
    mmax, ma, mb, mc = map(abs, (mmax, ma, mb, mc))
    return min(12.5 * mmax / (2.5 * mmax + 3 * ma + 4 * mb + 3 * mc) * rm, CB_MAXIMO) if mmax else 1.0


def _patamares(lam: float, lp: float, lr: float, mpl: float, mr: float, mcr: float) -> float:
    """D.2.1 e D.2.2: plastificação, transição reta e flambagem elástica, sem γ."""
    if lam <= lp:
        return mpl
    return mpl - (mpl - mr) * (lam - lp) / (lr - lp) if lam <= lr else mcr


def momento_critico(s: SecaoAco, lb: float, cb: float) -> float:
    """D.2.8-a, em MN·m."""
    return cb * math.pi ** 2 * E * s.iy / lb ** 2 * math.sqrt(s.cw / s.iy * (1 + 0.039 * s.j * lb ** 2 / s.cw))


def _mesa(s: SecaoAco, fy: float) -> tuple[float, float, float, float]:
    """λ, λp, λr e σcr da mesa do I, H ou U (Tabela D.1, D.2.8-f e D.2.8-h)."""
    lam = max(b / 2 / t for b, t in s.mesas) if s.mesas else (s.b if s.forma == "U" else s.b / 2) / s.tf
    lp = 0.38 * math.sqrt(E / fy)
    if s.soldado:
        k = kc(s)
        return lam, lp, 0.95 * math.sqrt(E * k / (0.7 * fy)), 0.90 * E * k / lam ** 2
    return lam, lp, 0.83 * math.sqrt(E / (0.7 * fy)), 0.69 * E / lam ** 2


def flexao_x(s: SecaoAco, aco: Aco, lb: float, cb: float = 1.0, comprime_em_cima: bool = True) -> Resistencia:
    """Momento no plano da alma; nos dois U pelas costas, o dobro de um (D-3269). `lb` é a distância (m) entre travamentos laterais; zero, travamento contínuo.
    `comprime_em_cima` só muda o T, o 2L (mesa em cima) e o I de mesas diferentes."""
    _laminada_ou_soldada(s)
    if s.forma == "2UC":
        return _dobro(flexao_x(s.componente, aco, lb, cb))
    fy, raiz = aco.fy, math.sqrt(E / aco.fy)
    if s.forma == "TC":
        return _flexao_tubo_circular(s, aco)
    if s.forma == "TR":
        return _flexao_tubo_retangular(s, aco, s.h, s.b, s.wx, s.zx, s.ix, s.ry if s.ix > s.iy * 1.0001 else None, lb, cb)
    if s.forma in ("T", "2L") or s.mesas:
        from estructo.aco import monossimetricas as mono
        return mono.flexao_x(s, aco, lb, cb, comprime_em_cima)
    if s.forma not in ("I", "U"):
        raise NaoPrevisto(f"flexão da seção {s.forma} fora do que está implementado")
    alma = altura_plana(s) / s.tw
    if alma > 5.70 * raiz:
        return _flexao_alma_esbelta(s, aco, lb, cb, alma)
    mpl, mr = s.zx * fy, 0.7 * fy * s.wx
    teto = 1.5 * s.wx * fy                                                      # 5.4.2.2
    passos = [Passo("Zx", s.zx * 1e6, "cm³"), Passo("Wx", s.wx * 1e6, "cm³"), Passo("Mpl", mpl * KN, "kN·m"),
              Passo("Mr", mr * KN, "kN·m", "D.2.8-e"), Passo("Cb", cb, "", "5.4.2.3")]
    modos = []
    if lb > 0:
        lam, lp, b1 = lb / s.ry, 1.76 * raiz, 0.7 * fy * s.wx / (E * s.j)
        lr = (1.38 * cb * math.sqrt(s.iy * s.j) / (s.ry * s.j * b1)
              * math.sqrt(1 + math.sqrt(1 + 27 * s.cw * b1 ** 2 / (cb ** 2 * s.iy))))
        mcr = momento_critico(s, lb, cb)
        modos.append(("Flambagem lateral com torção (FLT)", min(_patamares(lam, lp, lr, mpl, mr, mcr), mpl)))
        passos += [Passo("λ FLT", lam, "", "Tabela D.1"), Passo("λp FLT", lp), Passo("λr FLT", lr, "", "D.2.8-a"),
                   Passo("Mcr", mcr * KN, "kN·m", "D.2.8-a")]
    lam, lp, lr, scr = _mesa(s, fy)
    modos.append(("Flambagem local da mesa (FLM)", _patamares(lam, lp, lr, mpl, mr, scr * s.wx)))
    passos += [Passo("λ FLM", lam, "", "Tabela D.1"), Passo("λp FLM", lp), Passo("λr FLM", lr, "", "D.2.8-f")]
    lp, lr = 3.76 * raiz, 5.70 * raiz
    modos.append(("Flambagem local da alma (FLA)", _patamares(alma, lp, lr, mpl, fy * s.wx, 0.0)))
    passos += [Passo("λ FLA", alma, "", "Tabela D.1"), Passo("λp FLA", lp), Passo("λr FLA", lr)]
    return _momentos([*modos, ("Limite de 1,50·W·fy", teto)], passos)


def _dobro(r: Resistencia) -> Resistencia:
    return Resistencia(2 * r.rd, r.modo, tuple((n, 2 * v) for n, v in r.modos), (Passo("Perfis soltos", 2.0), *r.passos))


def _momentos(modos: list[tuple[str, float]], passos: list[Passo]) -> Resistencia:
    """Divide por γa1 e passa a kN·m. Quando nada flamba, o modo que governa é a plastificação."""
    r = _resistencia([(n, m / GAMA_A1 * KN) for n, m in modos], passos)
    mpl = next((p.valor for p in passos if p.simbolo == "Mpl"), None)
    if mpl is not None and abs(r.rd * GAMA_A1 - mpl) < 1e-9 * mpl:
        return Resistencia(r.rd, "Plastificação da seção", r.modos, r.passos)
    return r


def _flexao_alma_esbelta(s: SecaoAco, aco: Aco, lb: float, cb: float, alma: float) -> Resistencia:
    """Anexo E, I soldado de dupla simetria sem enrijecedor a menos de 1,5·h."""
    fy = aco.fy
    if alma > min(260, 0.42 * E / fy):
        raise NaoPrevisto("alma com h/tw acima de 260 ou de 0,42·E/fy (E.5.3)")
    h, raiz = altura_plana(s), math.sqrt(E / fy)
    ar = h * s.tw / (s.b * s.tf)
    if ar > 10:
        raise NaoPrevisto("relação entre a alma e a mesa comprimida acima de 10 (E.6.2)")
    kpg = min(1 - ar / (1200 + 300 * ar) * (alma - 5.70 * raiz), 1.0)
    my, mr = kpg * fy * s.wx, kpg * 0.7 * fy * s.wx
    # mesa comprimida mais um terço da alma comprimida
    ryc = math.sqrt((s.tf * s.b ** 3 / 12 + h / 6 * s.tw ** 3 / 12) / (s.b * s.tf + h / 6 * s.tw))
    modos = [("Escoamento da mesa tracionada", s.wx * fy)]
    passos = [Passo("Wx", s.wx * 1e6, "cm³"), Passo("h/tw", alma, "", "E.5.2"), Passo("kpg", kpg, "", "E.6.2"), Passo("Cb", cb, "", "5.4.2.3")]
    if lb > 0:
        lam, lp, lr = lb / ryc, 1.10 * raiz, math.pi * math.sqrt(E * cb / (0.7 * fy))
        mcr = cb * kpg * math.pi ** 2 * E * s.wx / lam ** 2
        modos.append(("Flambagem lateral com torção (FLT)", min(_patamares(lam, lp, lr, my, mr, mcr), my)))
        passos += [Passo("λ FLT", lam, "", "E.6.2"), Passo("λp FLT", lp), Passo("λr FLT", lr)]
    lam, lp, lr, scr = _mesa(s, fy)
    modos.append(("Flambagem local da mesa (FLM)", _patamares(lam, lp, lr, my, mr, kpg * scr * s.wx)))
    passos += [Passo("λ FLM", lam, "", "E.6.3"), Passo("λp FLM", lp), Passo("λr FLM", lr)]
    return _momentos(modos, passos)


def _flexao_tubo_circular(s: SecaoAco, aco: Aco) -> Resistencia:
    """D.2.6."""
    fy, lam = aco.fy, s.h / s.tw
    lp, lr = 0.07 * E / fy, 0.31 * E / fy
    if lam > 0.45 * E / fy:
        raise NaoPrevisto("tubo circular com D/t acima de 0,45·E/fy (D.1.2)")
    mpl = s.zx * fy
    m = mpl if lam <= lp else (0.021 * E / lam + fy) * s.wx if lam <= lr else 0.33 * E / lam * s.wx
    passos = [Passo("Z", s.zx * 1e6, "cm³"), Passo("W", s.wx * 1e6, "cm³"), Passo("Mpl", mpl * KN, "kN·m"), Passo("D/t", lam, "", "D.2.6"),
              Passo("λp", lp), Passo("λr", lr)]
    return _momentos([("Flambagem local da parede", min(m, mpl)), ("Limite de 1,50·W·fy", 1.5 * s.wx * fy)], passos)


def _flexao_tubo_retangular(s: SecaoAco, aco: Aco, h: float, b: float, w: float, z: float, i: float, r_fraco: float | None,
                            lb: float, cb: float) -> Resistencia:
    """D.2.7 e, no eixo de maior inércia (`r_fraco`), a FLT da Tabela D.1. `h` é o lado no plano da flexão."""
    fy, raiz, t = aco.fy, math.sqrt(E / aco.fy), s.tw
    mpl, my = z * fy, w * fy
    passos = [Passo("Z", z * 1e6, "cm³"), Passo("W", w * 1e6, "cm³"), Passo("Mpl", mpl * KN, "kN·m"), Passo("Cb", cb, "", "5.4.2.3")]
    modos = []
    if r_fraco and lb > 0:
        torcao, mr = math.sqrt(s.j * s.area), 0.7 * fy * w
        lam, lp, lr = lb / r_fraco, 0.13 * E * torcao / mpl, 2 * E * cb * torcao / mr
        modos.append(("Flambagem lateral com torção (FLT)", min(_patamares(lam, lp, lr, mpl, mr, 2 * E * cb * torcao / lam), mpl)))
        passos += [Passo("λ FLT", lam, "", "Tabela D.1"), Passo("λp FLT", lp), Passo("λr FLT", lr)]
    mesa = Elemento("mesa", b - 2 * s.raio, t, 1, 1.40 * raiz, *_TUBO)
    lam = mesa.b / t
    if lam <= 1.12 * raiz:
        m = mpl
    elif lam <= 1.40 * raiz:
        m = mpl - (mpl - my) * (3.57 * lam / raiz - 4.0)
    else:                                   # seção sem a faixa central da mesa comprimida
        perdida = (mesa.b - mesa.largura_efetiva(1.0, fy)) * t
        braco = (h - t) / 2
        desce = perdida * braco / (s.area - perdida)
        m = fy * (i - perdida * braco ** 2 - (s.area - perdida) * desce ** 2) / (h / 2 + desce)
    modos.append(("Flambagem local da mesa (FLM)", min(m, mpl)))
    passos += [Passo("λ FLM", lam, "", "D.2.7"), Passo("λp FLM", 1.12 * raiz), Passo("λr FLM", 1.40 * raiz)]
    lam = (h - 2 * s.raio) / t
    if lam > 5.70 * raiz:
        raise NaoPrevisto("tubo retangular de alma esbelta (Anexo E)")
    m = mpl if lam <= 2.42 * raiz else mpl - (mpl - my) * (0.305 * lam / raiz - 0.738)
    modos.append(("Flambagem local da alma (FLA)", min(m, mpl)))
    passos += [Passo("λ FLA", lam, "", "D.2.7"), Passo("λp FLA", 2.42 * raiz), Passo("λr FLA", 5.70 * raiz)]
    return _momentos([*modos, ("Limite de 1,50·W·fy", 1.5 * my)], passos)


def flexao_y(s: SecaoAco, aco: Aco) -> Resistencia:
    """Momento no plano das mesas. No U vale o menor entre as pontas das mesas e a alma comprimidas; nos dois U pelas costas, o dobro de um (D-3269)."""
    _laminada_ou_soldada(s)
    if s.forma == "2UC":
        return _dobro(flexao_y(s.componente, aco))
    fy, raiz = aco.fy, math.sqrt(E / aco.fy)
    if s.forma == "TC":
        return _flexao_tubo_circular(s, aco)
    if s.forma == "TR":
        return _flexao_tubo_retangular(s, aco, s.b, s.h, s.wy, s.zy, s.iy, None, 0.0, 1.0)
    if s.forma == "T":
        return _flexao_y_t(s, aco)
    if s.forma not in ("I", "U"):
        raise NaoPrevisto(f"flexão da seção {s.forma} fora do que está implementado")
    mpl, mr = s.zy * fy, 0.7 * fy * s.wy
    lam, lp, lr, scr = _mesa(s, fy)
    modos = [("Flambagem local da mesa (FLM)", _patamares(lam, lp, lr, mpl, mr, scr * s.wy))]
    passos = [Passo("Zy", s.zy * 1e6, "cm³"), Passo("Wy", s.wy * 1e6, "cm³"), Passo("Mpl", mpl * KN, "kN·m"), Passo("λ FLM", lam, "", "Tabela D.1"),
              Passo("λp FLM", lp), Passo("λr FLM", lr, "", "D.2.8-f")]
    if s.forma == "U":
        alma = Elemento("alma", altura_plana(s), s.tw, 1, 1.49 * raiz, *_AA)
        perdida, braco = (alma.b - alma.largura_efetiva(1.0, fy)) * s.tw, s.xg - s.tw / 2
        anda = perdida * braco / (s.area - perdida)
        wef = min((s.iy - perdida * braco ** 2 - (s.area - perdida) * anda ** 2) / (s.b - s.xg - anda), s.wy)
        lam, lp, lr = alma.b / s.tw, 1.12 * raiz, 1.40 * raiz
        modos.append(("Flambagem local da alma (FLA)", _patamares(lam, lp, lr, mpl, fy * wef, wef ** 2 / s.wy * fy)))
        passos += [Passo("λ FLA", lam, "", "Tabela D.1"), Passo("λp FLA", lp), Passo("λr FLA", lr), Passo("Wef", wef * 1e6, "cm³", "D.2.8-d")]
    return _momentos([*modos, ("Limite de 1,50·W·fy", 1.5 * s.wy * fy)], passos)


def _flexao_y_t(s: SecaoAco, aco: Aco) -> Resistencia:
    """T no plano da mesa, que o Anexo D não traz (D-3573). A favor da segurança: só a mesa, até o início do escoamento, com a flambagem local
    da ponta dela."""
    w = s.tf * s.b ** 2 / 6
    my = w * aco.fy
    lam, lp, lr, scr = _mesa(s, aco.fy)
    return _momentos([("Início de escoamento", my), ("Flambagem local da mesa (FLM)", _patamares(lam, lp, lr, my, 0.7 * my, scr * w))],
                     [Passo("W da mesa", w * 1e6, "cm³"), Passo("λ FLM", lam, "", "Tabela D.1"), Passo("λp FLM", lp), Passo("λr FLM", lr, "", "D.2.8-f")])


# --- cortante -----------------------------------------------------------------------------------------------------
def _cortante(aw: float, esbeltez: float, kv: float, fy: float, item: str) -> Resistencia:
    """5.4.3.1.1."""
    lp, lr = 1.10 * math.sqrt(kv * E / fy), 1.37 * math.sqrt(kv * E / fy)
    vpl = 0.60 * aw * fy
    fator = 1.0 if esbeltez <= lp else lp / esbeltez if esbeltez <= lr else 1.24 * (lp / esbeltez) ** 2
    modo = "Escoamento por cisalhamento" if fator == 1.0 else "Flambagem por cisalhamento"
    passos = [Passo("Aw", aw * 1e4, "cm²", item), Passo("Vpl", vpl * KN, "kN", "5.4.3.1.2"), Passo("λ", esbeltez, "", item), Passo("kv", kv),
              Passo("λp", lp), Passo("λr", lr)]
    return _resistencia([(modo, fator * vpl / GAMA_A1 * KN)], passos)


def _cortante_tubo_circular(s: SecaoAco, aco: Aco, lv: float | None) -> Resistencia:
    """5.4.3.6. Sem `lv`, só a parcela que não depende dele, a favor da segurança."""
    esbeltez = s.h / s.tw
    tau = 0.78 * E / esbeltez ** 1.5
    if lv:
        tau = max(tau, 1.60 * E / (math.sqrt(lv / s.h) * esbeltez ** 1.25))
    plastica = tau >= 0.60 * aco.fy
    tau = min(tau, 0.60 * aco.fy)
    return _resistencia([("Escoamento por cisalhamento" if plastica else "Flambagem por cisalhamento", 0.5 * tau * s.area / GAMA_A1 * KN)],
                        [Passo("D/t", esbeltez, "", "5.4.3.6"), Passo("τcr", tau, "MPa", "5.4.3.6"), Passo("Ag", s.area * 1e4, "cm²")])


def cortante_y(s: SecaoAco, aco: Aco, enrijecedores: float = SEM_ENRIJECEDOR, lv: float | None = None) -> Resistencia:
    """Força no plano da alma. `enrijecedores`: distância entre eles (m); `lv`: da cortante máxima à nula (m), no tubo circular."""
    _laminada_ou_soldada(s)
    if s.forma == "2UC":
        return _dobro(cortante_y(s.componente, aco, enrijecedores, lv))
    if s.forma == "TC":
        return _cortante_tubo_circular(s, aco, lv)
    h = altura_plana(s)
    if s.forma == "TR":
        return _cortante(2 * h * s.tw, h / s.tw, 5.0, aco.fy, "5.4.3.2")
    if s.forma == "T":
        if s.h / s.tw > 260:
            raise NaoPrevisto("alma do T com b/t acima de 260 (5.4.3.3)")
        return _cortante(s.h * s.tw, s.h / s.tw, 1.2, aco.fy, "5.4.3.3")
    if s.forma == "2L":
        if s.h / s.tw > 260:
            raise NaoPrevisto("aba da cantoneira com b/t acima de 260 (5.4.3.4)")
        return _cortante(2 * s.h * s.tw, s.h / s.tw, 1.2, aco.fy, "5.4.3.4")
    if s.forma == "L":
        raise NaoPrevisto("cortante de cantoneira simples")
    a = enrijecedores / h
    return _cortante(s.h * s.tw, h / s.tw, 5.34 if a > 3 else 5 + 5 / a ** 2, aco.fy, "5.4.3.1")


def cortante_x(s: SecaoAco, aco: Aco, lv: float | None = None) -> Resistencia:
    """Força no plano das mesas."""
    _laminada_ou_soldada(s)
    if s.forma == "2UC":
        return _dobro(cortante_x(s.componente, aco, lv))
    if s.forma == "TC":
        return _cortante_tubo_circular(s, aco, lv)
    if s.forma == "TR":
        plana = s.b - 2 * s.raio
        return _cortante(2 * plana * s.tf, plana / s.tf, 5.0, aco.fy, "5.4.3.2")
    if s.forma == "2L":                     # as duas abas da mesa, como as costas em `cortante_y`
        aba = (s.b - s.folga) / 2
        return _cortante(2 * aba * s.tf, aba / s.tf, 1.2, aco.fy, "5.4.3.4")
    if s.forma == "T":                      # só a mesa (D-3573)
        return _cortante(s.b * s.tf, s.b / 2 / s.tf, 1.2, aco.fy, "5.4.3.5")
    if s.forma not in ("I", "U"):
        raise NaoPrevisto(f"cortante da seção {s.forma} no plano das mesas")
    if s.mesas:                             # a esbeltez da pior mesa, a favor da segurança
        return _cortante(sum(b * t for b, t in s.mesas), max(b / 2 / t for b, t in s.mesas), 1.2, aco.fy, "5.4.3.5")
    return _cortante(2 * s.b * s.tf, (s.b if s.forma == "U" else s.b / 2) / s.tf, 1.2, aco.fy, "5.4.3.5")


# --- esforços combinados ------------------------------------------------------------------------------------------
def interacao(n: float, n_rd: float, mx: float, mx_rd: float, my: float = 0.0, my_rd: float = math.inf) -> float:
    """5.5.1.2: aproveitamento da seção com força axial e momentos (passa até 1,0)."""
    axial, momentos = abs(n) / n_rd, abs(mx) / mx_rd + abs(my) / my_rd
    return axial + 8 / 9 * momentos if axial >= 0.2 else axial / 2 + momentos


def amplificacao_b1(n: float, ne: float, m1: float = 0.0, m2: float = 0.0, carga_no_vao: bool = True) -> float:
    """C.2.2: efeito local P-δ. `ne` em kN; m1/m2 positivo em curvatura reversa, com |m1| ≤ |m2|."""
    if n <= 0:
        return 1.0
    if n >= ne:
        raise NaoPrevisto("força axial igual ou acima da de flambagem elástica")
    cm = 1.0 if carga_no_vao or not m2 else 0.60 - 0.40 * m1 / m2
    return max(cm / (1 - n / ne), 1.0)
