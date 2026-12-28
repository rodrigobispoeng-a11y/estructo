"""O momento que a calha do beiral, presa fora da alma da terça, entrega ao suporte dela na viga ou na tesoura (MET.9u, D-3778). Sem Qt; kN e m.

O momento gira em torno do eixo da terça e por isso dobra a chapa do suporte para fora do plano dela. A força da calha já vem do pórtico no peso que a terça descarrega; aqui
entra só o binário, da calha ao meio da alma, onde a conta do suporte põe essa força. As cargas são as de `cargas_da_calha`."""
from __future__ import annotations

import math
from itertools import product

import numpy as np

from estructo.aco import torcao_barras as tb
from estructo.aco import torcao_da_calha as tdc
from estructo.aco.barras import NaoPrevisto
from estructo.aco.materiais import E, G
from estructo.aco.quadro_da_escada import _hermite, _saint_venant
from estructo.aco.secoes import SecaoAco
from estructo.modelo import barras_metalicas as bm

PERTO = 9                                  # vínculos incertos em todas as combinações, os mais perto de cada apoio


def momento(carga, s: SecaoAco) -> tuple[float, float]:
    """kN·m característicos (permanente, variável) de um suporte da calha. O braço vai ao meio da alma ou ao centro de torção, o que for maior: a parte que o empenamento
    passa de um apoio ao outro mede-se do centro de torção. No tubo, entre duas chapas, e no I, que tem a alma no meio, vai ao eixo."""
    _x, largura, _altura = bm.eixos_locais(*bm.eixo_montado(carga.barra), carga.barra.angulo)
    lado = float(np.dot(largura, carga.fora))
    # com a calha apoiada também na parede (AS.9q), a terça recebe um empuxo na altura em que a barra do suporte se prende a ela
    braco = max((carga.braco - q * lado + carga.empuxo * (carga.altura - q * float(largura[2])) for q in ((tb.centro_de_torcao(s), (s.tw - s.b) / 2) if s.forma in ("U", "Ue") else (0.0,))), key=abs)
    return carga.permanente * braco, carga.variavel * braco


def nos_apoios(s: SecaoAco, comprimento: float, torques, nos) -> dict[float, np.ndarray]:
    """{posição do apoio: o maior momento (kN·m, em módulo) que chega a ele, para cada caso}. `torques`: [(posição, um por caso)]; `nos`: [(posição, PRESO ou TALVEZ)], como em
    `torcao_barras.empenamento`. A barra contínua resolve-se com o empenamento livre e preso em cada apoio e a corrente segurando ou não; vale o pior dos que ficam perto."""
    if s.forma in tb.TUBOS:                                                                 # não empena, e a corrente que segura só alivia o apoio
        return _nos_apoios_do_tubo(torques, [p for p, q in nos if q == tb.PRESO])
    ej, gj = 1e3 * E * s.cw, 1e3 * G * s.j
    passo = max(min(math.sqrt(ej / gj) / 3, comprimento / 12), comprimento / 120)
    z: list[float] = []
    for p in (0.0, comprimento, *(p for p, _q in nos), *(p for p, _t in torques), *np.linspace(0.0, comprimento, math.ceil(comprimento / passo) + 1)):
        p = min(max(float(p), 0.0), comprimento)
        if all(abs(p - q) > tb.JUNTO for q in z):
            z.append(p)
    z = np.sort(z)
    n, onde = len(z), lambda p: int(np.abs(z - p).argmin())
    k, f = np.zeros((2 * n, 2 * n)), np.zeros((2 * n, len(torques[0][1])))
    for i, c in enumerate(np.diff(z)):
        k[2 * i:2 * i + 4, 2 * i:2 * i + 4] += _hermite(ej, c) + _saint_venant(gj, c)
    for p, t in torques:
        f[2 * onde(p)] += t
    firmes = {onde(p): p for p, q in nos if q == tb.PRESO}
    talvez = sorted({onde(p) for p, q in nos if q == tb.TALVEZ} - set(firmes))
    giros, chaves = [2 * i for i in firmes], [*(2 * i + 1 for i in firmes), *(2 * i for i in talvez)]
    dentro = np.setdiff1d(np.arange(2 * n), [*giros, *chaves])
    x = np.linalg.solve(k[np.ix_(dentro, dentro)], np.column_stack([k[np.ix_(dentro, chaves)], f[dentro]]))
    m = len(chaves)
    K, F = k[np.ix_(chaves, chaves)] - k[np.ix_(chaves, dentro)] @ x[:, :m], f[chaves] - k[np.ix_(chaves, dentro)] @ x[:, m:]
    por_chave, fixo = k[np.ix_(giros, chaves)] - k[np.ix_(giros, dentro)] @ x[:, :m], k[np.ix_(giros, dentro)] @ x[:, m:] - f[giros]
    saida = {}
    for a, (i, p) in enumerate(firmes.items()):
        perto = np.argsort([abs(z[c // 2] - z[i]) for c in chaves], kind="stable")[:PERTO]
        livre = np.ones((2 ** len(perto), m))
        livre[:, perto] = np.array(list(product((0.0, 1.0), repeat=len(perto))))
        u = np.linalg.solve(K * livre[:, :, None] * livre[:, None, :] + np.eye(m) * (1.0 - livre)[:, None, :], F * livre[:, :, None])          # preso: zero
        saida[p] = np.abs(np.einsum("j,cjq->cq", por_chave[a], u) + fixo[a]).max(axis=0)
    return saida


def _nos_apoios_do_tubo(torques, firmes) -> dict[float, np.ndarray]:
    """O torque entre dois apoios divide-se como a força na viga biapoiada; o do balanço vai todo ao apoio dele."""
    saida = {p: np.zeros(len(torques[0][1])) for p in firmes}
    for x, t in torques:
        antes, depois = max((p for p in firmes if p <= x), default=None), min((p for p in firmes if p >= x), default=None)
        if antes is None or depois is None or antes == depois:
            saida[depois if antes is None else antes] += np.abs(t)
            continue
        for p, longe in ((antes, depois), (depois, antes)):
            saida[p] += np.abs(t) * abs(longe - x) / (depois - antes)
    return saida


class Calha:
    """Os momentos da calha nos suportes das terças de um `Verificador`. Falso sem calha."""

    def __init__(self, v):
        self.v, self.j, self.calha = v, v._juncoes, v._calha
        self._lidas: dict[str, tuple] = {}

    def __bool__(self) -> bool:
        return bool(self.calha)

    def _ler(self, ident: str, s: SecaoAco) -> tuple:
        """(o começo da terça, a direção dela, {posição do apoio: kN·m característicos por caso})."""
        if ident not in self._lidas:
            barras = [b for k in self.calha._do_elemento[ident] for b in self.v.pecas[k].barras]
            pontos = [self.j.xyz[n] for b in barras for n in (b.no_i, b.no_j)]
            rumo = np.asarray(self.j.direcao(barras[0]), float)
            comeco = np.array(min(pontos, key=lambda p: float(np.dot(p, rumo))), float)
            comprimento = max(float((np.array(p) - comeco) @ rumo) for p in pontos)
            torques = [(float(np.subtract(c.ponto, comeco) @ rumo), momento(c, s)) for c in self.calha._cargas[ident]]
            self._lidas[ident] = comeco, rumo, nos_apoios(s, comprimento, torques, self.calha._vinculos(ident, comeco, rumo))
        return self._lidas[ident]

    def no_suporte(self, ident: str, s: SecaoAco, no: str) -> np.ndarray:
        """kN·m por combinação, as da sucção local no fim, do suporte da terça `ident` no nó."""
        v = self.v
        fatores = v._fatores
        if len(v._repetidas):
            fatores = np.concatenate([fatores, fatores[v._repetidas]])
        if ident not in self.calha._cargas:
            return np.zeros(len(fatores))
        comeco, rumo, por_apoio = self._ler(ident, s)
        aqui = float(np.subtract(self.j.xyz[no], comeco) @ rumo)
        x = min(por_apoio, key=lambda p: abs(p - aqui))
        if abs(x - aqui) > tb.JUNTO:
            raise NaoPrevisto("a peça sob a terça do beiral não segura o giro dela com a calha: dê a ela a função «Viga de cobertura»")
        casos = list(v.resultados)
        return np.abs(fatores[:, [casos.index(c) for c in tdc.CASOS]] @ por_apoio[x])
