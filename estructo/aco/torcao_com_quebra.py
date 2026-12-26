"""AS.9u8: torção da viga com quebra em planta, trecho a trecho e junto com a flexão no plano vertical (D-4046). Sem Qt; kN e m.

Na quebra, o giro de um trecho em torno do eixo dele vira, no outro, parte giro e parte inclinação: a torção de um é flexão do outro. Cada nó tem a descida w, a inclinação
w′, o giro φ e φ′. O vetor das rotações Ω = φ·t − w′·n (t ao longo do trecho, n à esquerda dele) é o mesmo dos dois lados da quebra. O que não se sabe entra nos dois
extremos, livre e preso, como em `torcao_barras.empenamento`."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from estructo.aco import torcao_barras as tb
from estructo.aco.barras import NaoPrevisto
from estructo.aco.quadro_da_escada import _hermite, _saint_venant
from estructo.aco.secoes import SecaoAco

DA_QUEBRA = "da quebra em planta"
RESOLVE = "A viga com quebra em planta torce com as cargas dela, e este perfil não aguenta. Use um tubo, ou apoie a viga na quebra."
FORA_DA_RETA = 0.05                      # m, em planta: até aqui a viga é reta
RETA = 1e-3                              # rad: abaixo disto não há quebra
NA_TORCAO, NA_FLEXAO = [2, 3, 6, 7], [0, 1, 4, 5]                  # em (w, w′, φ, φ′) das duas pontas do trecho


def no_mesmo_lugar(z, p) -> int:
    return int(np.abs(np.asarray(z) - p).argmin())


def esforcos(s: SecaoAco, comprimento: float, quebras, torques, nos, x) -> np.ndarray:
    """(bimomento, T de Saint-Venant, T do empenamento, giro, Mx) × `x`, em módulo e sempre o pior dos vínculos. `quebras`: [(posição, ângulo em rad, positivo para a esquerda)];
    `torques` e `nos`: como em `empenamento`, na abscissa ao longo do eixo. No tubo, a torção inteira sai na de Saint-Venant.
    Quem segura o giro numa quebra segura os dois trechos: um não passa momento ao outro. O empenamento talvez passe, e por isso a barra também se resolve como se ali fosse reta."""
    x = np.asarray(x, float)
    presos = [p for p, q in nos if q == tb.PRESO]
    quebras = [(p, a) for p, a in quebras if abs(a) > RETA]
    livres = [(p, a) for p, a in quebras if all(abs(p - q) > tb.JUNTO for q in presos)]
    cortes = [0.0, *sorted(p for p, a in quebras if (p, a) not in livres), comprimento]
    saida = _de_uma(s, comprimento, livres, torques, nos, x)
    if len(cortes) > 2:
        for a, b in zip(cortes, cortes[1:]):
            dele, aqui = [(p - a, t) for p, t in torques if a <= p <= b], (x >= a - tb.JUNTO) & (x <= b + tb.JUNTO)
            if b - a > tb.JUNTO and dele and aqui.any():
                saida[:, aqui] = np.maximum(saida[:, aqui], _de_uma(s, b - a, [(p - a, g) for p, g in livres if a < p < b], dele,
                                                                    [(p - a, q) for p, q in nos if a - tb.JUNTO <= p <= b + tb.JUNTO], x[aqui] - a))
    return saida


def _de_uma(s: SecaoAco, comprimento: float, quebras, torques, nos, x) -> np.ndarray:
    # no tubo quase não há empenamento: a distância em que ele se apaga fica em 1/200 da peça
    com = replace(s, cw=tb.G * s.j / tb.E * (comprimento / 200) ** 2) if s.forma in tb.TUBOS else s
    ei, ej, gj = 1e3 * tb.E * s.ix, 1e3 * tb.E * com.cw, 1e3 * tb.G * s.j
    z: list[float] = []
    passo = max(min(math.sqrt(ej / gj) / 3, comprimento / 12), comprimento / 120)
    for p in (0.0, comprimento, *(p for p, *_ in (*quebras, *nos, *torques)), *x, *np.linspace(0.0, comprimento, math.ceil(comprimento / passo) + 1)):
        p = min(max(float(p), 0.0), comprimento)
        if all(abs(p - q) > tb.JUNTO for q in z):
            z.append(p)
    z = np.sort(z)
    n, onde = len(z), lambda p: no_mesmo_lugar(z, p)
    angulo = {onde(p): a for p, a in quebras}
    # (w, w′, φ, φ′) do lado de lá de cada nó, dos deslocamentos: na quebra as rotações giram, e o φ′ de lá é o de cá mais um salto, o do empenamento que não passa
    salto = {no: 4 * n + i for i, no in enumerate(sorted(angulo))}
    total = 4 * n + len(salto)

    def de_la(no: int) -> np.ndarray:
        m = np.zeros((4, total))
        m[range(4), range(4 * no, 4 * no + 4)] = 1.0
        if no in angulo:
            c, d = math.cos(angulo[no]), math.sin(angulo[no])
            m[1:3, 4 * no + 1:4 * no + 3] = [[c, d], [-d, c]]
            m[3, salto[no]] = 1.0
        return m

    k, f, saidas = np.zeros((total, total)), np.zeros(total), np.zeros((2 * (n - 1), 5, total))
    for i, c in enumerate(np.diff(z)):
        m = np.zeros((8, 8))
        m[np.ix_(NA_TORCAO, NA_TORCAO)] = _hermite(ej, c) + _saint_venant(gj, c)
        m[np.ix_(NA_FLEXAO, NA_FLEXAO)] = _hermite(ei, c)
        de_ca = np.zeros((4, total))
        de_ca[range(4), range(4 * i + 4, 4 * i + 8)] = 1.0
        a = np.vstack([de_la(i), de_ca])
        forca = m @ a
        k += a.T @ forca
        for lado, sinal, j in ((0, -1.0, 0), (1, 1.0, 4)):
            livre, resto = gj * a[j + 3], sinal * forca[j + 2]
            tubo = s.forma in tb.TUBOS
            saidas[2 * i + lado] = [forca[j + 3] * (not tubo), resto if tubo else livre, (resto - livre) * (not tubo), a[j + 2], forca[j + 1]]
    for p, t in torques:
        f[4 * onde(p) + 2] += t
    firmes, chaves, algum = _vinculos(n, {onde(p): q for p, q in sorted(nos, key=lambda v: v[1] == tb.PRESO)}, salto)
    marca = lambda quais: np.array([c in quais for c in chaves])  # noqa: E731
    giros = {c for c in chaves if c < 4 * n and c % 4 == 2}
    no_do_salto = {c: no for no, c in salto.items()}
    onde_x = [onde(p) for p in x]
    return tb.pior_dos_vinculos(k, f, saidas, np.repeat(np.arange(n), 2)[1:-1], firmes, chaves, np.array([no_do_salto.get(c, c // 4) for c in chaves]),
                                marca(algum) if algum else None, marca(giros), onde_x)[:, onde_x]


def _vinculos(n: int, nos: dict[int, str], salto: dict[int, int]) -> tuple[set[int], list[int], set[int]]:
    """(os deslocamentos presos, os incertos ao longo da barra, os incertos de que um pelo menos segura)."""
    presos = {no for no, q in nos.items() if q == tb.PRESO}
    descem = presos or {min(nos), max(nos)} if nos else set()
    if len(nos) < 2 and not presos:
        raise NaoPrevisto("nada segura o giro da viga com quebra")
    firmes = {4 * no for no in descem} | {4 * no + 2 for no in presos}
    incertos = {4 * no + g for no in nos for g in range(4)} | {3, 4 * n - 1} | {4 * no + 3 for no in salto}
    algum: set[int] = set()
    if len(presos) == 1:                                     # sozinho, ele também tem de segurar a inclinação, ou outra peça segura a descida
        algum = {4 * next(iter(presos)) + 1, *(4 * no for no in nos if no not in presos)}
    elif not presos:
        algum = {4 * no + 2 for no in nos}
    no_do_salto = {c: no for no, c in salto.items()}
    chaves = sorted((incertos | set(salto.values())) - firmes, key=lambda c: (no_do_salto.get(c, c // 4), c))
    return firmes, chaves, algum


class Eixo:
    """O eixo da viga com quebra em planta: os vértices e a abscissa ao longo dele. `trechos`: [(no_i, no_j, ponto de cada um, comprimento)] em ordem; `perto(a, b)`: se dois nós
    são o mesmo."""

    def __init__(self, trechos, perto) -> None:
        pontos, self.s = [], [0.0]
        for no_i, no_j, de, ate, comprimento in trechos:
            de, ate = (np.array(p[:2], float) for p in (de, ate))
            if pontos:
                if not perto(fim, no_i):
                    raise NaoPrevisto("a viga volta sobre si mesma: divida-a em duas")
                if (falta := float(np.linalg.norm(de - pontos[-1]))) > tb.JUNTO:                     # o elo rígido de um pilar largo
                    pontos.append(de)
                    self.s.append(self.s[-1] + falta)
            else:
                pontos.append(de)
            pontos.append(ate)
            self.s.append(self.s[-1] + comprimento)
            fim = no_j
        self.pontos = pontos
        lados = [b - a for a, b in zip(pontos, pontos[1:])]
        self.rumos = [np.array([*(v / np.linalg.norm(v)), 0.0]) for v in lados]
        self.comprimento = float(self.s[-1])
        giram = [(float(p), math.atan2(float(np.cross(a, b)[2]), float(a @ b))) for p, a, b in zip(self.s[1:], self.rumos, self.rumos[1:])]
        self.quebras = [(p, g) for p, g in giram if abs(g) > RETA]

    def posicao(self, ponto) -> float:
        """A abscissa do ponto do eixo mais perto dele, em planta."""
        ponto, melhor = np.asarray(ponto, float)[:2], (math.inf, 0.0)
        for a, b, s, ate in zip(self.pontos, self.pontos[1:], self.s, self.s[1:]):
            reta = b - a
            r = min(max(float((ponto - a) @ reta / (reta @ reta)), 0.0), 1.0)
            melhor = min(melhor, (float(np.linalg.norm(a + r * reta - ponto)), s + r * (ate - s)))
        return melhor[1]

    def rumos_em(self, p: float) -> list[np.ndarray]:
        """As direções dos trechos que se encontram na abscissa `p`."""
        return [r for a, b, r in zip(self.s, self.s[1:], self.rumos) if a - tb.JUNTO <= p <= b + tb.JUNTO]

    def de_lado(self, u: np.ndarray, x, solta: str = "") -> np.ndarray:
        """m: dos deslocamentos `u` (ponto × 3) nas abscissas `x`, o quanto cada ponto sai de lado do trecho dele, sem o que a viga anda e gira com as pontas. `solta`: a ponta do
        balanço, "i" ou "j", que não conta. Na quebra, o maior dos dois trechos."""
        x, u = np.asarray(x, float), np.asarray(u, float)[:, :2]
        onde = np.array([[np.interp(v, self.s, [p[i] for p in self.pontos]) for i in (0, 1)] for v in x])
        ua, ub, corda = u[0], u[-1], onde[-1] - onde[0]
        if solta:
            u = u - (ub if solta == "i" else ua)
        else:
            normal = np.array([-corda[1], corda[0]]) / float(corda @ corda)
            ao_longo, giro = float((ub - ua) @ corda) / float(corda @ corda), float((ub - ua) @ normal)
            daqui = onde - onde[0]
            u = u - ua - giro * np.column_stack([-daqui[:, 1], daqui[:, 0]]) - ao_longo * np.outer(daqui @ corda / float(corda @ corda), corda)
        return np.array([max((float(d @ (-r[1], r[0])) for r in self.rumos_em(v)), key=abs) for d, v in zip(u, x)])


def da_viga(v, ks: list[int]) -> Eixo | None:
    """O eixo das peças `ks` do `Verificador`, de uma viga só, que não é reto em planta; None no reto."""
    from estructo.analitico import combinacoes as cm
    j, barras = v._juncoes, [b for k in ks for b in v.pecas[k].barras]  # noqa: SLF001
    rumo = np.asarray(j.direcao(barras[0]), float)
    pontos = np.array([j.xyz[n] for b in barras for n in (b.no_i, b.no_j)], float)
    if (np.abs(np.cross(pontos - pontos[0], rumo)[:, 2]) <= FORA_DA_RETA).all():
        return None
    trechos = [(b.no_i, b.no_j, j.xyz[b.no_i], j.xyz[b.no_j], cm._comprimento(v.snap, b)) for b in barras]  # noqa: SLF001
    return Eixo(trechos, lambda a, b: j.raiz(a) == j.raiz(b))


def das_cargas(s: SecaoAco, t: np.ndarray) -> np.ndarray:
    """(bimomento, T de Saint-Venant, T do empenamento) × combinação × estação, em módulo, da torção `t` (combinação × estação) que o pórtico dá. Na aberta, o limite de
    `torcao_barras`: com o maior |T| da peça, T*, o bimomento não passa de a·T*, a parte livre de T* e a do empenamento de 2·T*."""
    maior = np.broadcast_to(np.abs(t).max(axis=1, keepdims=True), t.shape)
    if s.forma in tb.TUBOS:
        return np.array([np.zeros_like(maior), np.abs(t), np.zeros_like(maior)])
    return np.array([tb.na_aberta(s).a * maior, maior, 2.0 * maior])
