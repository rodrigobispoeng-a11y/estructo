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
PASSA = math.radians(15.5)               # na quebra até aqui, como a do arco em 12 trechos por meia volta, o empenamento passa de um trecho ao outro
SEGURA = 0.2                             # o menos que os vínculos seguram do movimento de corpo rígido, em seno: 0 é um mecanismo
RETA = 1e-3                              # rad: abaixo disto não há quebra
NA_TORCAO, NA_FLEXAO = [2, 3, 6, 7], [0, 1, 4, 5]                  # em (w, w′, φ, φ′) das duas pontas do trecho


def esforcos(s: SecaoAco, comprimento: float, quebras, torques, nos, x, inteira: bool = False) -> np.ndarray:
    """(bimomento, T de Saint-Venant, T do empenamento, giro, Mx) × `x`, em módulo e sempre o pior dos vínculos. `quebras`: [(posição, ângulo em rad, positivo para a esquerda)];
    `torques` e `nos`: como em `empenamento`, na abscissa ao longo do eixo. No tubo, a torção inteira sai na de Saint-Venant.
    `inteira`: sai também, no fim, a torção inteira.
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
    return saida if inteira else saida[:5]


class _Malha:
    """Os trechos entre as abscissas `z`, com a rigidez e as saídas de cada lado de nó. A chave do deslocamento é 4·nó + (w, w′, φ, φ′), do lado de cá; no fim vêm os saltos."""

    def __init__(self, z, quebras, ei: float, ej: float, gj: float, tubo: bool = False) -> None:
        self.z = np.asarray(z, float)
        self.n = n = len(self.z)
        self.angulo = {self.onde(p): a for p, a in quebras}
        # na quebra as rotações giram, e o φ′ de lá é o de cá mais um salto, o do empenamento que não passa; na pequena ele passa
        self.salto = {no: 4 * n + i for i, no in enumerate(sorted(no for no, a in self.angulo.items() if abs(a) > PASSA))}
        self.total = 4 * n + len(self.salto)
        self.k, self.saidas, self.trechos = np.zeros((self.total, self.total)), np.zeros((2 * (n - 1), 6, self.total)), []
        for i, c in enumerate(np.diff(self.z)):
            m = np.zeros((8, 8))
            m[np.ix_(NA_TORCAO, NA_TORCAO)] = _hermite(ej, c) + _saint_venant(gj, c)
            m[np.ix_(NA_FLEXAO, NA_FLEXAO)] = _hermite(ei, c)
            de_ca = np.zeros((4, self.total))
            de_ca[range(4), range(4 * i + 4, 4 * i + 8)] = 1.0
            a = np.vstack([self._de_la(i), de_ca])
            forca = m @ a
            self.k += a.T @ forca
            self.trechos.append(a)
            for lado, sinal, j in ((0, -1.0, 0), (1, 1.0, 4)):
                livre, resto = gj * a[j + 3], sinal * forca[j + 2]
                self.saidas[2 * i + lado] = [forca[j + 3] * (not tubo), resto if tubo else livre, (resto - livre) * (not tubo), a[j + 2], sinal * forca[j + 1], resto]
        self.no_da_saida = np.repeat(np.arange(n), 2)[1:-1]

    def onde(self, p: float) -> int:
        return int(np.abs(self.z - p).argmin())

    def _de_la(self, no: int) -> np.ndarray:
        m = np.zeros((4, self.total))
        m[range(4), range(4 * no, 4 * no + 4)] = 1.0
        if no in self.angulo:
            c, d = math.cos(self.angulo[no]), math.sin(self.angulo[no])
            m[1:3, 4 * no + 1:4 * no + 3] = [[c, d], [-d, c]]
            if no in self.salto:
                m[3, self.salto[no]] = 1.0
        return m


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
    malha = _Malha(np.sort(z), quebras, ei, ej, gj, s.forma in tb.TUBOS)
    f = np.zeros(malha.total)
    for p, t in torques:
        f[4 * malha.onde(p) + 2] += t
    firmes, chaves, serve = _vinculos(malha, {malha.onde(p): q for p, q in sorted(nos, key=lambda v: v[1] == tb.PRESO)})
    no_da = _no_da_chave(malha)
    onde_x = [malha.onde(p) for p in x]
    return tb.pior_dos_vinculos(malha.k, f, malha.saidas, malha.no_da_saida, firmes, chaves, np.array([no_da(c) for c in chaves]), serve,
                                np.array([c < 4 * malha.n and c % 4 == 2 for c in chaves]), onde_x)[:, onde_x]


def _no_da_chave(malha: _Malha):
    no_do_salto = {c: no for no, c in malha.salto.items()}
    return lambda c: no_do_salto.get(c, c // 4)


def _vinculos(malha: _Malha, nos: dict[int, str]) -> tuple[set[int], list[int], object]:
    """(os deslocamentos presos, os incertos ao longo da barra, o `serve` de `pior_dos_vinculos`)."""
    n, no_da = malha.n, _no_da_chave(malha)
    presos = {no for no, q in nos.items() if q == tb.PRESO}
    descem = presos or {min(nos), max(nos)} if nos else set()
    firmes = {4 * no for no in descem} | {4 * no + 2 for no in presos}
    incertos = {4 * no + g for no in nos for g in range(4)} | {3, 4 * n - 1} | {4 * no + 3 for no in malha.salto}
    chaves = sorted((incertos | set(malha.salto.values())) - firmes, key=lambda c: (no_da(c), c))
    onde = {c: i for i, c in enumerate(chaves)}
    # o que cada vínculo segura do movimento de corpo rígido: a descida do meio da viga e o giro em torno de dois eixos em planta
    pontos, rumos = _planta(malha)
    centro = (pontos.max(axis=0) + pontos.min(axis=0)) / 2
    raio = float(np.linalg.norm(pontos - centro, axis=1).max())

    def segura(c: int) -> np.ndarray:
        if c >= 4 * n:                                       # o salto do empenamento não segura nada
            return np.zeros(3)
        (px, py), (tx, ty) = (pontos[c // 4] - centro) / raio, rumos[c // 4]
        return np.array({0: (1.0, py, -px), 1: (0.0, ty, -tx), 2: (0.0, tx, ty)}.get(c % 4, (0.0, 0.0, 0.0)))
    base = sum((np.outer(segura(c), segura(c)) for c in firmes), np.zeros((3, 3)))
    cada = np.array([np.outer(segura(c), segura(c)) for c in chaves])
    # na quebra, o empenamento preso fica preso dos dois lados, e a peça que chega segura as duas rotações ou nenhuma: senão a conta mudaria com o sentido da viga
    dos_dois = [(onde[4 * no + 3], onde[c]) for no, c in malha.salto.items()]
    juntas = [(onde[4 * no + 1], onde[4 * no + 2]) for no in malha.angulo if 4 * no + 1 in onde and 4 * no + 2 in onde]

    def serve(livre: np.ndarray) -> np.ndarray:
        presa = 1.0 - livre
        bom = np.linalg.eigvalsh(base + np.einsum("...c,cij->...ij", presa, cada))[..., 0] >= SEGURA ** 2
        for passa, salto in dos_dois:
            bom &= (livre[..., passa] == 1.0) | (livre[..., salto] == 0.0)
        for a, b in juntas:
            bom &= livre[..., a] == livre[..., b]
        return bom
    if not nos or not serve(np.zeros((1, len(chaves))))[0]:
        raise NaoPrevisto("nada segura o giro da viga com quebra")
    return firmes, chaves, serve


def _planta(malha: _Malha) -> tuple[np.ndarray, np.ndarray]:
    """Dos nós, a posição e a direção do trecho de cá, em planta, com o primeiro trecho ao longo de x."""
    rumo, ponto, pontos, rumos = 0.0, np.zeros(2), [np.zeros(2)], [np.array([1.0, 0.0])]
    for i, c in enumerate(np.diff(malha.z)):
        rumo += malha.angulo.get(i, 0.0)
        t = np.array([math.cos(rumo), math.sin(rumo)])
        ponto = ponto + c * t
        pontos.append(ponto)
        rumos.append(t)
    return np.array(pontos), np.array(rumos)


def no_limite(s: SecaoAco, t: np.ndarray) -> np.ndarray:
    """(bimomento, T de Saint-Venant, T do empenamento) × combinação × estação, em módulo, da torção `t` que a estática dá. Na aberta vale o limite de `torcao_barras`: com o
    maior |T| da peça, T*, o bimomento não passa de a·T*, a parte livre de T* e a do empenamento de 2·T*."""
    maior = np.broadcast_to(np.abs(t).max(axis=1, keepdims=True), t.shape)
    if s.forma in tb.TUBOS:
        return np.array([np.zeros_like(maior), np.abs(t), np.zeros_like(maior)])
    return np.array([tb.na_aberta(s).a * maior, maior, 2.0 * maior])


def das_cargas(s: SecaoAco, eixo: Eixo, x, t: np.ndarray, m: np.ndarray, balanco: bool = False) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """((bimomento, T de Saint-Venant, T do empenamento) × combinação × estação, em módulo; o que o Mx cresce, por combinação;
    (T inteira, Mx) × (menor, maior) × combinação × estação, com o sinal deles) da torção `t` e do momento `m` (combinação × estação,
    positivo com tração embaixo) que o pórtico, só com a rigidez de Saint-Venant, dá na peça com quebra.
    O empenamento enrijece os trechos e muda a divisão. Se as pontas cedem à vontade, a torção fica a do pórtico e vale `no_limite`. Senão, a peça é resolvida de novo com as mesmas cargas e as pontas onde ele as deixou ou sem ceder nada. Fica a maior delas."""
    limite, inteiros = no_limite(s, t), np.array([[t, t], [m, m]])
    if balanco or s.forma in tb.TUBOS:                       # no balanço a estática dá a torção; no tubo não há empenamento
        return limite, np.zeros(len(t)), inteiros
    x = np.asarray(x, float)
    z, primeiro = [x[0]], [0]
    for i, p in enumerate(x):
        if p - z[-1] > tb.JUNTO:
            z.append(p)
            primeiro.append(i)
    ultimo = [i - 1 for i in primeiro[1:]] + [len(x) - 1]    # num nó há uma estação de cada lado
    ei, ej, gj = 1e3 * tb.E * s.ix, 1e3 * tb.E * s.cw, 1e3 * tb.G * s.j
    malha = _Malha(z, [(p, a) for p, a in eixo.quebras if z[0] + tb.JUNTO < p < z[-1] - tb.JUNTO], ei, ej, gj)
    n, casos = malha.n, len(t)
    f, u = np.zeros((malha.total, casos)), np.zeros((4, casos))             # u: (w, w′, φ, φ′) do pórtico, a partir da primeira ponta
    for i, c in enumerate(np.diff(malha.z)):
        (ma, mb), torce = (m[:, ultimo[i]], m[:, primeiro[i + 1]]), (t[:, ultimo[i]] + t[:, primeiro[i + 1]]) / 2
        v, zero = (mb - ma) / c, np.zeros(casos)
        f += malha.trechos[i].T @ np.array([v, -ma, -torce, zero, -v, mb, torce, zero])
        gira = math.cos(malha.angulo.get(i, 0.0)), math.sin(malha.angulo.get(i, 0.0))
        w, inclina, phi = u[0], gira[0] * u[1] + gira[1] * u[2], gira[0] * u[2] - gira[1] * u[1]
        u = np.array([w + inclina * c + (2 * ma + mb) * c * c / 6 / ei, inclina + (ma + mb) * c / 2 / ei, phi + torce * c / gj, zero])
    ponta = np.hstack([np.concatenate([np.zeros((3, casos)), u[:3]]), np.zeros((6, casos))])             # onde o pórtico as deixou e, no outro extremo, sem ceder nada
    f = np.hstack([f, f])
    nas_pontas, saltos, nas_quebras = [0, 1, 2, 4 * n - 4, 4 * n - 3, 4 * n - 2], list(malha.salto.values()), [4 * no + 3 for no in malha.salto]
    direta, momento = limite, np.abs(m).max(axis=1)
    fletida = np.zeros(casos)
    for presa in (False, True):                              # o empenamento nas pontas e, nas quebras, passando, livre ou preso
        for na_quebra in (saltos, [], [*saltos, *nas_quebras]) if saltos else ([],):
            firmes = [*nas_pontas, *([3, 4 * n - 1] if presa else []), *na_quebra]
            solto = np.setdiff1d(np.arange(malha.total), firmes)
            d = np.zeros((malha.total, 2 * casos))
            d[nas_pontas] = ponta
            d[solto] = np.linalg.solve(malha.k[np.ix_(solto, solto)], f[solto] - malha.k[np.ix_(solto, nas_pontas)] @ ponta)
            com_sinal = np.einsum("lqd,dc->qcl", malha.saidas, d).reshape(6, 2, casos, -1)
            valor, por_no = np.abs(com_sinal).max(axis=1), np.zeros((6, casos, n))
            for lado, no in enumerate(malha.no_da_saida):
                por_no[:, :, no] = np.maximum(por_no[:, :, no], valor[:, :, lado])
            direta = np.maximum(direta, por_no[:3][..., [malha.onde(p) for p in x]])
            for lado, no in enumerate(malha.no_da_saida):
                aqui, dele = np.array([malha.onde(p) == no for p in x]), com_sinal[[5, 4], ..., lado]
                inteiros[:, 0, :, aqui] = np.minimum(inteiros[:, 0, :, aqui], dele.min(axis=1))
                inteiros[:, 1, :, aqui] = np.maximum(inteiros[:, 1, :, aqui], dele.max(axis=1))
            fletida = np.maximum(fletida, por_no[4].max(axis=1))
    return direta, np.maximum(fletida - momento, 0.0), inteiros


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

    def no_eixo(b, no: str, offset: str | None) -> np.ndarray:
        """O pilar encostado no lado da viga põe o nó no eixo dele (D-4165): vale o ponto do eixo da barra, e não o do nó."""
        fora, direcao = np.zeros(3) if offset is None else np.asarray(v.snap.offset(offset).vetor, float), np.asarray(j.direcao(b), float)
        return np.asarray(j.xyz[no], float) + fora - (fora @ direcao) * direcao

    pontas = [[no_eixo(b, b.no_i, b.offset_i), no_eixo(b, b.no_j, b.offset_j)] for b in barras]
    for antes, depois, a, b in zip(pontas, pontas[1:], barras, barras[1:]):                    # no canto, o encontro dos dois eixos
        u, w, falta = np.asarray(j.direcao(a), float)[:2], np.asarray(j.direcao(b), float)[:2], (depois[0] - antes[1])[:2]
        if np.linalg.norm(falta) > 1e-6 and j.raiz(a.no_j) == j.raiz(b.no_i) and abs(giro := u[0] * w[1] - u[1] * w[0]) > RETA:
            antes[1] = depois[0] = antes[1] + (falta[0] * w[1] - falta[1] * w[0]) / giro * np.asarray(j.direcao(a), float)
    pontos = np.array([q for par in pontas for q in par])
    if (np.abs(np.cross(pontos - pontos[0], rumo)[:, 2]) <= FORA_DA_RETA).all():
        return None
    trechos = [(b.no_i, b.no_j, *par, cm._comprimento(v.snap, b)) for b, par in zip(barras, pontas)]  # noqa: SLF001
    return Eixo(trechos, lambda a, b: j.raiz(a) == j.raiz(b))
