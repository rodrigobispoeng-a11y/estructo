"""MET.9b: terça contínua de perfis formados a frio, com transpasse nos apoios internos (NBR 14762:2010). Sem Qt.

Cada vão tem o seu perfil, que passa do apoio e se sobrepõe ao vizinho. No transpasse a rigidez é a soma dos dois perfis (vezes
`rigidez_transpasse`) e cada um leva a parte dos esforços da sua inércia; fora dele trabalha um perfil só, e a seção do fim do transpasse
costuma mandar, com momento e cortante juntos (9.8.4). É o modelo do guia do AISI (D111-09). Hipóteses na D-3064. A força axial, constante na
linha, entra pela 9.9 com cada vão rotulado nos apoios; os parafusos do transpasse estão em `parafusos_transpasse` (D-3068).

Sinais, unidades e nomes são os de `barra_carregada`, que chama este módulo no esquema «Contínua com transpasse».
"""
from __future__ import annotations

import itertools
import math
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import cached_property, lru_cache

import numpy as np

from estructo.aco import barra_carregada as bc
from estructo.aco import barras as ba
from estructo.aco import dobrados as do
from estructo.aco import parafusos_transpasse as pt
from estructo.aco import perfis_dobrados as pd
from estructo.aco.barra_carregada import (
    TOL,
    DadosBarra,
    Diagrama,
    Esforcos,
    Verificacao,
)
from estructo.aco.materiais import Aco, E
from estructo.aco.secoes import SecaoAco

DIVISOES_POR_VAO = 24
TRANSPASSE_MINIMO = 1.5                     # vezes a altura, de cada lado do apoio (F.1-f)
RELACAO_DE_VAOS = 1.2                       # Tabela F.1, nota a
ESCOAMENTO = "Início de escoamento da seção efetiva"
ALMA_INTERNA = "Alma no apoio interno"


@dataclass(frozen=True)
class Linha:
    """Geometria da linha de terças. `transpasses`: (à esquerda, à direita) de cada apoio interno; `inercias` relativas, uma por vão."""
    vaos: tuple[float, ...]
    transpasses: tuple[tuple[float, float], ...]
    inercias: tuple[float, ...]
    rigidez: float = 1.0
    balancos: tuple[int, ...] = ()          # vãos de uma ponta livre: o primeiro, o último ou os dois

    @cached_property
    def apoios(self) -> tuple[float, ...]:
        return (0.0, *(float(v) for v in np.cumsum(self.vaos)))

    @property
    def comprimento(self) -> float:
        return self.apoios[-1]

    @property
    def presos(self) -> tuple[float, ...]:
        """Os apoios sem as pontas livres."""
        a, n = self.apoios, len(self.vaos)
        return a[1 if 0 in self.balancos else 0:n if n - 1 in self.balancos else n + 1]

    def perfil_do_vao(self, i: int) -> tuple[float, float]:
        """De onde a onde vai o perfil do vão `i`, com os transpasses."""
        a = self.apoios
        return (a[i] - (self.transpasses[i - 1][0] if i else 0.0), a[i + 1] + (self.transpasses[i][1] if i + 1 < len(self.vaos) else 0.0))

    def trecho_simples(self, i: int) -> tuple[float, float]:
        """Parte do vão `i` com um perfil só."""
        a = self.apoios
        return (a[i] + (self.transpasses[i - 1][1] if i else 0.0), a[i + 1] - (self.transpasses[i][0] if i + 1 < len(self.vaos) else 0.0))

    def transpasse(self, k: int) -> tuple[float, float]:
        """Do apoio interno `k` (de 1 a n − 1)."""
        e, d = self.transpasses[k - 1]
        return self.apoios[k] - e, self.apoios[k] + d

    def transpassa(self, k: int) -> bool:
        """Se há dois perfis no apoio `k`."""
        return 0 < k < len(self.vaos) and sum(self.transpasses[k - 1]) > TOL

    def presentes(self, x: np.ndarray) -> np.ndarray:
        """(pontos, vãos): 1 onde o perfil do vão está."""
        return np.array([(x > a) & (x < b) for a, b in map(self.perfil_do_vao, range(len(self.vaos)))], dtype=float).T


def _malha(linha: Linha, marcados: tuple[float, ...]) -> np.ndarray:
    marcas = {0.0, linha.comprimento, *linha.apoios, *marcados}
    for k in range(1, len(linha.vaos)):
        marcas |= set(linha.transpasse(k))
    marcas = sorted({round(m, 9) for m in marcas})
    passo = max(linha.vaos) / DIVISOES_POR_VAO
    nos = [np.linspace(a, b, max(1, math.ceil((b - a) / passo - 1e-6)) + 1)[:-1] for a, b in itertools.pairwise(marcas)]
    return np.concatenate([*nos, [linha.comprimento]])


def resolver_linha(linha: Linha, q: float = 1.0, contidos: tuple[float, ...] = (), pesos: tuple[float, ...] | None = None,
                   marcados: tuple[float, ...] = (), carregados: tuple[int, ...] | None = None) -> Diagrama:
    """Viga elástica contínua com `q` por metro em todos os vãos ou só nos `carregados`; com `pesos`, q vezes a soma dos perfis presentes (peso próprio).
    `contidos` são apoios simples a mais e `marcados` só nós da malha. A flecha sai vezes a rigidez de inércia relativa 1."""
    malha = _malha(linha, (*contidos, *marcados))
    n, h = len(malha), np.diff(malha)
    presentes = linha.presentes((malha[:-1] + malha[1:]) / 2)
    ei = presentes @ np.array(linha.inercias) * np.where(presentes.sum(axis=1) > 1, linha.rigidez, 1.0)
    carga = q * (np.ones(n - 1) if pesos is None else presentes @ np.array(pesos))
    if carregados is not None:
        carga = carga * np.isin(np.searchsorted(linha.apoios, (malha[:-1] + malha[1:]) / 2) - 1, carregados)
    k, f = np.zeros((2 * n, 2 * n)), np.zeros(2 * n)
    elementos = []
    for i in range(n - 1):
        c = h[i]
        ke = ei[i] / c ** 3 * np.array([[12, 6 * c, -12, 6 * c], [6 * c, 4 * c * c, -6 * c, 2 * c * c],
                                        [-12, -6 * c, 12, -6 * c], [6 * c, 2 * c * c, -6 * c, 4 * c * c]])
        fe = carga[i] * c * np.array([1 / 2, c / 12, 1 / 2, -c / 12])
        g = slice(2 * i, 2 * i + 4)
        k[g, g] += ke
        f[g] += fe
        elementos.append((g, ke, fe))
    presos = {2 * int(np.argmin(np.abs(malha - a))) for a in (*linha.presos, *contidos)}
    livres = [i for i in range(2 * n) if i not in presos]
    u = np.zeros(2 * n)
    u[livres] = np.linalg.solve(k[np.ix_(livres, livres)], f[livres])
    x, m, v, w = [], [], [], []
    for i, (g, ke, fe) in enumerate(elementos):
        r = ke @ u[g] - fe
        x += [malha[i], malha[i + 1]]
        v += [-r[0], r[2]]
        m += [r[1], -r[3]]
        w += [u[2 * i], u[2 * i + 2]]
    return Diagrama(*(np.array(a) for a in (x, m, v, w)))


def _salto(x: np.ndarray, v: np.ndarray, onde: float) -> float:
    """Reação para cima no apoio em `onde`: o salto do cortante."""
    i = np.flatnonzero(np.abs(x - onde) < 1e-6)
    antes = 0.0 if i[0] == 0 else float(v[i[0]])
    depois = 0.0 if i[-1] == len(x) - 1 else float(v[i[-1]])
    return depois - antes if len(i) > 1 or i[0] == 0 else -antes


def reacoes(d: Diagrama, linha: Linha) -> tuple[float, ...]:
    return tuple(_salto(d.x, d.v, a) for a in linha.apoios)


def inflexoes(e: Diagrama | Esforcos) -> list[float]:
    """Onde o momento no plano da alma muda de sinal."""
    m = e.m if isinstance(e, Diagrama) else e.mx
    return _zeros(e.x, m)


def _zeros(x: np.ndarray, m: np.ndarray) -> list[float]:
    saida = []
    fica = np.flatnonzero(np.abs(m) > 1e-9 * np.abs(m).max(initial=1e-300))       # sem o resíduo numérico das pontas rotuladas
    for i, j in itertools.pairwise(fica):
        a, b = float(m[i]), float(m[j])
        if a * b < 0:
            saida.append(float(x[i] + (x[j] - x[i]) * a / (a - b)))
    return saida


def cb_do_trecho(e: Esforcos, a: float, b: float) -> float:
    dentro = (e.x >= a - TOL) & (e.x <= b + TOL)
    inicio, ma, mb, mc, fim = np.interp([a, *(a + k * (b - a) / 4 for k in (1, 2, 3)), b], e.x, e.mx).tolist()
    return ba.fator_cb(max(float(np.abs(e.mx[dentro]).max(initial=0.0)), abs(inicio), abs(fim)), ma, mb, mc)


# --- montagem ------------------------------------------------------------------------------------------------------
def linha_da_terca(d: DadosBarra, inercias: tuple[float, ...]) -> Linha:
    n, ext = d.numero_vaos, (d.vao_extremo or d.vao) if d.numero_vaos > 2 else d.vao
    vaos = (ext, *([d.vao] * (n - 2)), ext)
    fora, dentro, demais = d.transpasses
    lados = [(demais, demais)] * (n - 1)
    lados[0], lados[-1] = (fora, dentro), (dentro, fora)
    if n == 2:
        lados = [(fora, fora)]
    return Linha(vaos, tuple(lados), inercias, d.rigidez_transpasse)


def travamentos_da_linha(d: DadosBarra, linha: Linha) -> tuple[float, ...]:
    return tuple(a + v * i / (d.travamentos + 1) for a, v in zip(linha.apoios, linha.vaos, strict=False) for i in range(1, d.travamentos + 1))


def linhas_de_parafusos(d: DadosBarra, linha: Linha) -> list[tuple[float, float]]:
    """Para o croqui: (x, 2 nos transpasses ou 0 nos suportes sem transpasse) de cada linha vertical de parafusos."""
    pontos = []
    for k, a in enumerate(linha.apoios):
        interno = 0 < k < len(linha.vaos) and any(d.transpasses)
        pontos.append((a, 2.0 if interno else 0.0))
        if interno:
            de, ate = linha.transpasse(k)
            pontos += [(de + d.parafuso_borda, 2.0), (ate - d.parafuso_borda, 2.0)]
    return pontos


def _validar(d: DadosBarra, s: SecaoAco, x: SecaoAco) -> None:
    d.validar()
    if not do.e_dobrada(s):
        raise ValueError("a terça contínua é só para perfil dobrado")
    if s.forma in (pd.L, *do.CAIXAS):
        raise ValueError("a terça contínua é para perfil U, Z ou cartola")
    if any(c.p for c in (d.permanente, d.variavel, d.vento)):
        raise ValueError("a terça contínua não aceita carga concentrada: use a barra de um vão")
    corrida = not any(d.transpasses)
    if corrida and x is not s:
        raise ValueError("espessuras diferentes nos vãos pedem transpasse")
    if corrida:
        return
    if s.forma == "Cartola":
        raise ValueError("o transpasse é para perfil U ou Z")
    linha = linha_da_terca(d, (1.0,) * d.numero_vaos)
    minimo = TRANSPASSE_MINIMO * s.h
    if min(min(t) for t in linha.transpasses) < minimo - 1e-3:
        raise ba.NaoPrevisto(f"o transpasse tem de ter pelo menos 1,5 vez a altura do perfil de cada lado do apoio ({minimo * 1000:.0f} mm), ou "
                         "zero nos três campos para um perfil corrido")
    if any(b - a < 0.1 * v for (a, b), v in zip(map(linha.trecho_simples, range(d.numero_vaos)), linha.vaos, strict=True)):
        raise ValueError("os transpasses não cabem no vão")


@lru_cache(maxsize=32)
def _bases(ly: Linha, lx: Linha, contidos: tuple[float, ...], pesos: tuple[float, ...]) -> tuple[bc._Base, bc._Base]:
    """Respostas unitárias a uma carga por metro e ao peso próprio (kN/m do perfil interno), nos planos da alma e das mesas."""
    saida = []
    for p in (None, pesos):
        y, x = resolver_linha(ly, 1.0, (), p, contidos), resolver_linha(lx, 1.0, contidos, p)
        saida.append(bc._Base(y.x, y, y, x, x))                                   # sem carga concentrada, a 2ª parcela é nula
    return saida[0], saida[1]


@lru_cache(maxsize=128)
def _base_dos_vaos(ly: Linha, lx: Linha, contidos: tuple[float, ...], carregados: tuple[int, ...]) -> bc._Base:
    y, x = (resolver_linha(ln, 1.0, c, None, m, carregados) for ln, c, m in ((ly, (), contidos), (lx, contidos, ())))
    return bc._Base(y.x, y, y, x, x)


def alternancias(n: int, simetrica: bool = True) -> dict[str, tuple[int, ...]]:
    """Vãos com carga variável, além de todos juntos: os ímpares, os pares e, para cada apoio interno, os dois vizinhos e os alternados a eles.
    Na linha simétrica basta metade dos apoios."""
    saida = {"Q(ímpares)": tuple(range(0, n, 2)), "Q(pares)": tuple(range(1, n, 2))}
    for k in range(1, (n // 2 if simetrica else n - 1) + 1):
        saida[f"Q(apoio {k + 1})"] = tuple(i for i in range(n) if (k - 1 - i) % 2 == 0 and i < k or (i - k) % 2 == 0 and i >= k)
    return {nome: v for nome, v in saida.items() if len(v) < n}


def _alternar(combinacoes: list[dict[str, float]], nomes: list[str]) -> list[dict[str, float]]:
    return combinacoes + [{nome if a == bc.Q else a: v for a, v in c.items()} for nome in nomes for c in combinacoes if bc.Q in c]


# --- verificação ----------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class _Caso:
    """Resistência que vale nos pontos de `mascara`, para o momento de sinal `sinal` (zero: os dois) e a `parte` do esforço que cabe ao perfil."""
    mascara: np.ndarray
    sinal: int
    parte: float
    r: ba.Resistencia

    def valores(self, y: np.ndarray) -> np.ndarray:
        """Aproveitamento em cada ponto."""
        v = np.abs(y) if not self.sinal else np.maximum(self.sinal * y, 0.0)
        return np.where(self.mascara, v * self.parte / self.r.rd, 0.0)


@dataclass(frozen=True)
class _Terca:
    d: DadosBarra
    perfis: tuple[SecaoAco, ...]            # um por vão
    aco: Aco
    linha: Linha
    travamentos: tuple[float, ...]
    flambagem: tuple[tuple[float, float], ...] = ()              # (KLx, KLy) de cada vão; vazio: os dos dados da barra
    cb_arredondado: bool = False                                 # para baixo, de 0,05 em 0,05: reaproveita a conta entre as combinações

    @property
    def corrida(self) -> bool:
        return not any(any(t) for t in self.linha.transpasses)

    @property
    def lb_maximo(self) -> float:
        return max(kly for _x, kly in self.flambagem) if self.flambagem else max(self.linha.vaos) / (self.d.travamentos + 1)

    def comprimentos(self, i: int) -> tuple[float, float]:
        """KL do vão `i` nos planos da alma e das mesas."""
        return self.flambagem[i] if self.flambagem else replace(self.d, vao=self.linha.vaos[i]).comprimentos_de_flambagem

    def cb(self, e: Esforcos, a: float, b: float, i: int) -> float:
        cb = 1.0 if i in self.linha.balancos else cb_do_trecho(e, a, b)
        return math.floor(cb * 20 + 1e-9) / 20 if self.cb_arredondado else cb

    def trechos(self) -> list[tuple[tuple[float, float], list[tuple[SecaoAco, float, float]]]]:
        """Cada trecho com os perfis que trabalham nele e a parte de cada um, em Ix e em Iy."""
        n = len(self.perfis)
        saida = [(self.linha.trecho_simples(i), [(self.perfis[i], 1.0, 1.0)]) for i in range(n)]
        for k in range(1, n):
            a, b = self.linha.transpasse(k)
            if b - a > TOL:
                dupla = self.perfis[k - 1:k + 1]
                ix, iy = sum(s.ix for s in dupla), sum(s.iy for s in dupla)
                saida.append(((a, b), [(s, s.ix / ix, s.iy / iy) for s in dupla]))
        return saida


def _dentro(e: Esforcos, a: float, b: float) -> np.ndarray:
    return bc._no_trecho(e, a, b)


@lru_cache(maxsize=4096)
def _flexao_x(s: SecaoAco, aco: Aco, lb: float, cb: float, sinal: int) -> ba.Resistencia:
    return do.flexao_x(s, aco, lb, cb, sinal)


def _casos_mx(t: _Terca, e: Esforcos) -> list[_Caso]:
    """Resistência ao momento no plano da alma, trecho a trecho entre travamentos (9.8.2 e Anexo F)."""
    d, aco, linha, saida = t.d, t.aco, t.linha, []
    for (a, b), perfis in t.trechos():
        if len(perfis) > 1:                                                       # transpasse preso pelo apoio e pelos dois perfis
            saida += [_Caso(_dentro(e, a, b), k, parte, _flexao_x(s, aco, 0.0, 1.0, k)) for s, parte, _ in perfis for k in (1, -1)]
    zeros = inflexoes(e)
    for i, s in enumerate(t.perfis):
        a, b = linha.trecho_simples(i)
        cortes = [a, *(x for x in t.travamentos if a + TOL < x < b - TOL), b]
        no_vao = _entre_inflexoes(e, zeros, linha, i)

        def entre(p: float, q: float, sinal: int, a: float = a, b: float = b, i: int = i, s: SecaoAco = s, no_vao: np.ndarray = no_vao) -> list[_Caso]:
            """O fim do transpasse só trava o momento do apoio. No do vão vale também a distância até o próprio apoio, a que der menos."""
            r, mascara = _flexao_x(s, aco, q - p, t.cb(e, p, q, i), sinal), _dentro(e, p, q)
            p2, q2 = linha.apoios[i] if p == a else p, linha.apoios[i + 1] if q == b else q
            longa = _flexao_x(s, aco, q2 - p2, t.cb(e, p2, q2, i), sinal)
            return [_Caso(mascara & ~no_vao, sinal, 1.0, r), _Caso(mascara & no_vao, sinal, 1.0, min(r, longa, key=lambda k: k.rd))]
        for p, q in itertools.pairwise(cortes):
            saida += [_Caso(_dentro(e, p, q), 1, 1.0, _flexao_x(s, aco, 0.0, 1.0, 1))] if d.mesa_contida else entre(p, q, 1)
        # a mesa de baixo comprimida: a inflexão só trava se foi pedido
        if d.inflexao_trava:
            cortes = sorted({*cortes, *(z for z in zeros if a + TOL < z < b - TOL)})
        # mais inflexões que as da continuidade: uma peça apoia a terça no meio do vão, e em volta dela o momento não é o da sucção (F.4)
        no_meio = trocas_de_sinal(e.mx[_dentro(e, linha.apoios[i], linha.apoios[i + 1])]) > (i > 0) + (i < len(t.perfis) - 1)
        telha = None if no_meio else _anexo_f(t, i)
        for p, q in itertools.pairwise(cortes):
            apoio, vao = entre(p, q, -1)
            if telha is not None and telha.rd > vao.r.rd:                         # F.4: não vale da inflexão até o apoio
                vao = replace(vao, r=telha)
            saida += [apoio, vao]
    return saida


def trocas_de_sinal(m: np.ndarray) -> int:
    """Quantas vezes o momento muda de sinal, sem os trechos abaixo de 1 % do maior, como o resíduo das pontas rotuladas."""
    s = np.sign(m[np.abs(m) > 0.01 * np.abs(m).max(initial=0.0)])
    return int(np.count_nonzero(s[1:] != s[:-1]))


def _entre_inflexoes(e: Esforcos, zeros: list[float], linha: Linha, i: int) -> np.ndarray:
    """Pontos do vão `i` entre inflexões, ou entre uma inflexão e o apoio de extremidade: fora da região dos apoios internos."""
    a, b = linha.apoios[i], linha.apoios[i + 1]
    no_vao = [z for z in zeros if a < z < b]
    esquerda = a if i == 0 else (no_vao[0] if no_vao else b)
    direita = b if i == len(linha.vaos) - 1 else (no_vao[-1] if no_vao else a)
    return _dentro(e, esquerda, direita)


def _anexo_f(t: _Terca, i: int) -> ba.Resistencia | None:
    try:
        return _sob_telha(t, i) if t.d.succao_na_telha else None
    except ba.NaoPrevisto:
        return None


def _sob_telha(t: _Terca, i: int) -> ba.Resistencia:
    """Anexo F no vão `i`, com o R das contínuas quando os vãos vizinhos não passam da relação 1,2."""
    if i in t.linha.balancos:
        raise ba.NaoPrevisto("o Anexo F não vale no balanço (F.4)")
    if t.corrida:
        raise ba.NaoPrevisto("o Anexo F trata da continuidade por transpasse, não do perfil corrido")
    v = t.linha.vaos
    vizinhos = [max(v[i], v[j]) / min(v[i], v[j]) for j in (i - 1, i + 1) if 0 <= j < len(v) and j not in t.linha.balancos]
    continua, um_vao = (do.flexao_sob_telha(t.perfis[i], t.aco, v[i], c) for c in (True, False))
    return continua if max(vizinhos) <= RELACAO_DE_VAOS + 1e-9 else um_vao


def _casos(t: _Terca, e: Esforcos, resistencia: Callable[[SecaoAco], ba.Resistencia], eixo_x: bool = True, sinal: int = 0) -> list[_Caso]:
    """A mesma resistência em todos os trechos, com a parte de cada perfil no transpasse."""
    return [_Caso(_dentro(e, a, b), sinal, px if eixo_x else py, resistencia(s)) for (a, b), perfis in t.trechos() for s, px, py in perfis]


@lru_cache(maxsize=256)
def _na_alma(s: SecaoAco, aco: Aco, sinal: int) -> tuple[float, ba.Resistencia]:
    """M0,rd e a resistência ao cortante, para a 9.8.4."""
    return _so_escoamento(do.flexao_x(s, aco, 0.0, sinal=sinal)).rd, do.cortante_y(s, aco)


def _so_escoamento(r: ba.Resistencia) -> ba.Resistencia:
    return replace(r, rd=dict(r.modos)[ESCOAMENTO], modo=ESCOAMENTO)


def _envoltoria(casos: list[_Caso], y: np.ndarray) -> np.ndarray:
    if isinstance(casos, _Fixos):
        return casos.envoltoria(y)
    return np.max([c.valores(y) for c in casos], axis=0)


class _Fixos(list):
    """Casos que valem para todas as combinações, com o maior aproveitamento por unidade de esforço em cada ponto, para cada sinal dele."""

    def __init__(self, casos: list[_Caso]):
        super().__init__(casos)
        n = len(casos[0].mascara)
        self.mais, self.menos = (_envoltoria(casos, np.full(n, k)) for k in (1.0, -1.0))

    def envoltoria(self, y: np.ndarray) -> np.ndarray:
        return np.where(y > 0, self.mais * y, -self.menos * y)


def _iguais_nas_combinacoes(t: _Terca, e: Esforcos) -> dict[str, _Fixos]:
    """Resistências que não dependem do diagrama; de `e` só interessa a malha."""
    return {k: _Fixos(casos) for k, casos in _casos_iguais(t, e).items()}


def _casos_iguais(t: _Terca, e: Esforcos) -> dict[str, list[_Caso]]:
    aco = t.aco
    return {"vy": _casos(t, e, lambda s: do.cortante_y(s, aco)),
            "m0": [c for k in (1, -1) for c in _casos(t, e, lambda s, k=k: _so_escoamento(do.flexao_x(s, aco, 0.0, sinal=k)), sinal=k)],
            "my": _casos(t, e, lambda s: do.flexao_y(s, aco, t.lb_maximo), eixo_x=False),
            "vx": _casos(t, e, lambda s: do.cortante_x(s, aco), eixo_x=False)}


def aproveitamentos(r: bc.ResultadoBarra, combinacao: int) -> dict[str, np.ndarray]:
    """Aproveitamento ponto a ponto de cada esforço numa combinação última: mx, my, vy, vx e m0 (escoamento, para a 9.8.4)."""
    e = r.ultimas[combinacao][1]
    onde = {"mx": e.mx, "m0": e.mx, "my": e.my, "vy": e.vy, "vx": e.vx}
    t = _terca(r.dados, r.secao, r.aco)
    return {k: _envoltoria(c, onde[k]) for k, c in ({"mx": _casos_mx(t, e)} | _iguais_nas_combinacoes(t, e)).items()}


def _anotar(pior: bc._Pior, nome: str, casos: list[_Caso], e: Esforcos, y: np.ndarray, unidade: str, combo: str, item: str) -> np.ndarray:
    """Guarda o pior caso e devolve o aproveitamento em cada ponto."""
    todos = _envoltoria(casos, y)
    if (atual := pior.itens.get(nome)) and todos.max() <= atual.aproveitamento:   # nenhum caso passa do que já está guardado
        return todos
    for c in casos:
        razao = c.valores(y)
        i = int(razao.argmax())
        if razao[i] > 1e-6:
            passos = c.r.passos if c.parte > 1 - TOL else (*c.r.passos, ba.Passo("Parte do perfil no transpasse", c.parte), ba.Passo("Rd de um perfil", c.r.rd, unidade))
            pior(Verificacao(nome, abs(float(y[i])), c.r.rd / c.parte, unidade, float(razao[i]), combo, c.r.modo, float(e.x[i]), item, passos))
    return todos


def _forcas_no_transpasse(t: _Terca, e: Esforcos, k: int, b1x: float) -> tuple[pt.ForcasNoApoio, tuple[float, float], float, tuple[float, float]]:
    """No apoio interno `k`: forças, parte da inércia de cada perfil, momento da linha e braço até os parafusos da ponta de cada um. A ponta do
    perfil que vem da esquerda fica à direita do apoio."""
    a, dupla, borda = t.linha.apoios[k], t.perfis[k - 1:k + 1], t.d.parafuso_borda
    i = np.flatnonzero(np.abs(e.x - a) < 1e-6)
    ix, (esquerda, direita) = sum(s.ix for s in dupla), t.linha.transpasses[k - 1]
    m, bracos = b1x * max((float(e.mx[i[0]]), float(e.mx[i[-1]])), key=abs), (direita - borda, esquerda - borda)
    if min(bracos) <= 0:
        raise ValueError("os parafusos da ponta do transpasse estão além do apoio: diminua a distância até a ponta do perfil")
    partes = tuple(s.ix / ix for s in dupla)
    return pt.forcas_no_apoio(m, float(e.vy[i[0]]), float(e.vy[i[-1]]), partes, bracos), partes, m, bracos


def _alma_no_transpasse(pior: bc._Pior, t: _Terca, e: Esforcos, b1x: float, combo: str) -> None:
    """9.8.4 em cada perfil junto do apoio interno. A ponta que passa do apoio leva até os parafusos dela a força que equilibra o momento do
    perfil, em geral maior que a sua parte do cortante da linha."""
    for k in filter(t.linha.transpassa, range(1, len(t.perfis))):
        f, partes, m, _ = _forcas_no_transpasse(t, e, k, b1x)
        # cortante de cada perfil dos dois lados do apoio: na ponta, a força dela; no outro lado, o que falta para o suporte
        for j, s in enumerate(t.perfis[k - 1:k + 1]):
            cortante = max(abs(f.pontas[j]), abs(f.perfis[j] - f.pontas[j]))
            m0, v = _na_alma(s, t.aco, 1 if m > 0 else -1)
            total = do.momento_e_cortante(partes[j] * m, m0, cortante, v.rd)
            pior(Verificacao(bc.ALMA_TRANSPASSE, total, 1.0, "", total, combo, "", t.linha.apoios[k], "9.8.4",
                             (ba.Passo("Momento do perfil no apoio", abs(partes[j] * m), "kN·m"), ba.Passo("M0,rd", m0, "kN·m"),
                              ba.Passo("Força na ponta do perfil", abs(f.pontas[j]), "kN"), ba.Passo("Cortante do perfil", cortante, "kN"),
                              ba.Passo("Vrd", v.rd, "kN"))))


def _alma_nos_apoios(pior: bc._Pior, t: _Terca, e: Esforcos, b1x: float, combo: str) -> None:
    """Esmagamento da alma com a mesa apoiada (Anexo D). No apoio interno, cada perfil leva a sua parte da reação, pela inércia ou pelo equilíbrio
    das pontas do transpasse, a maior."""
    if not t.d.apoio:
        return
    for k, a in enumerate(t.linha.apoios):
        f = _salto(e.x, e.vy, a)
        interno = 0 < k < len(t.perfis)
        if t.linha.transpassa(k):
            dupla = t.perfis[k - 1:k + 1]
            entregue, inercia = _forcas_no_transpasse(t, e, k, b1x)[:2]
            partes = [(s, max(p, r / f if f > 1e-6 else p)) for s, p, r in zip(dupla, inercia, entregue.perfis, strict=True)]
        else:
            partes = [(t.perfis[min(k, len(t.perfis) - 1)], 1.0)]
        for s, parte in partes:
            if f > 1e-6:
                r = do.forca_concentrada(s, t.aco, t.d.apoio, interno)
                pior(Verificacao(ALMA_INTERNA if interno else "Alma no apoio", f, r.rd / parte, "kN", f * parte / r.rd, combo, r.modo, a, "Anexo D",
                                 r.passos))


def _casos_n(t: _Terca, e: Esforcos, comprimida: bool) -> list[_Caso]:
    """Resistência à força axial de cada vão, com os apoios como rótulas. No transpasse os dois perfis a repartem pela área."""
    d, rs = t.d, []
    for i, (s, vao) in enumerate(zip(t.perfis, t.linha.vaos, strict=True)):
        igual = next((r for r, o, v in zip(rs, t.perfis, t.linha.vaos, strict=False) if o is s and v == vao), None)
        if igual is None:
            klx, kly = t.comprimentos(i)
            igual = do.compressao(s, t.aco, klx, kly) if comprimida else do.tracao(s, t.aco, d.area_liquida * s.area)
        rs.append(igual)
    casos = [_Caso(_dentro(e, *t.linha.trecho_simples(i)), 0, 1.0, r) for i, r in enumerate(rs)]
    for k in range(1, len(rs)):
        a, b = t.linha.transpasse(k)
        if b - a > TOL:
            area = t.perfis[k - 1].area + t.perfis[k].area
            casos += [_Caso(_dentro(e, a, b), 0, t.perfis[i].area / area, rs[i]) for i in (k - 1, k)]
    return casos


def _esbeltez(pior: bc._Pior, t: _Terca, comprimida: bool) -> None:
    limite = bc.ESBELTEZ_COMPRESSAO if comprimida else bc.ESBELTEZ_TRACAO
    for i, (s, vao) in enumerate(zip(t.perfis, t.linha.vaos, strict=True)):
        cx, cy = t.comprimentos(i) if comprimida or t.flambagem else (vao, replace(t.d, vao=vao).lb)
        eixos = {"eixo x": cx / s.rx, "eixo y": cy / s.ry, "eixo de menor inércia": min(cx, cy) / s.rmin}
        eixo = max(eixos, key=lambda k: eixos[k] + 1e-9 * (k != "eixo de menor inércia"))
        pior(Verificacao("Esbeltez", eixos[eixo], limite, "", eixos[eixo] / limite, "—", f"{eixo}, vão {i + 1}", None, "9.7.4" if comprimida else "9.6.3",
                         tuple(ba.Passo(nome, v) for nome, v in zip(("λx", "λy", "λmín"), eixos.values(), strict=True))))


def _flambagem_elastica(t: _Terca) -> tuple[float, float]:
    """Menor força de Euler (kN) dos vãos nos dois planos, rotulados nos apoios e nos travamentos: a da linha não é menor (8800, C.2.2)."""
    if t.flambagem:
        return tuple(min(math.pi ** 2 * E * i(s) / kl[q] ** 2 * 1e3 for s, kl in zip(t.perfis, t.flambagem, strict=True))
                     for q, i in enumerate((lambda s: s.ix, lambda s: min(s.iy, s.i2))))
    return tuple(min(math.pi ** 2 * E * i(s) / (v / n) ** 2 * 1e3 for s, v in zip(t.perfis, t.linha.vaos, strict=True))
                 for i, n in ((lambda s: s.ix, 1), (lambda s: min(s.iy, s.i2), t.d.travamentos + 1)))


def _parafusos(pior: bc._Pior, t: _Terca, e: Esforcos, b1x: float, combo: str, axiais: np.ndarray) -> None:
    """Parafusos na alma: nas pontas do transpasse e nos suportes. Força e resistência de um parafuso. `axiais`: força axial em cada ponto."""
    d, linha, aco = t.d, t.linha, t.aco
    diam = d.parafuso_diametro
    if not diam or t.perfis[0].forma == pd.CARTOLA:                                  # a cartola é presa pelas abas
        return
    r_corte, furo = pt.corte(diam, d.parafuso_classe), lru_cache(pt.furo)

    def grupo(nome: str, quantos: int, corte: float, nos_furos: list[tuple[SecaoAco, float]], x: float, passos: tuple[ba.Passo, ...], axial: float = 0.0) -> None:
        na_ponta, alma = nome == "transpasse", min(do.alma_plana(s) for s, _ in nos_furos)
        centros = d.parafuso_entre or pt.distancia_automatica(diam, quantos, alma)
        entre = centros - pt.furo_padrao(diam) / 2                                   # do centro à borda do furo vizinho
        try:
            pt.conferir_furos(diam, quantos, centros, d.parafuso_borda, alma)
        except ba.NaoPrevisto as motivo:                                             # reprova os furos, não a conta toda
            pior(Verificacao(f"Furos do {nome}", corte / quantos, 0.0, "kN", math.inf, combo, str(motivo), x, "10.3.3"))
            return
        distancias = ([entre] if quantos > 1 else []) + ([d.parafuso_borda] if na_ponta and (axial or quantos == 1) else [])
        # um parafuso só no suporte: na vertical não há borda perto, e a mesa segura a alma
        e_min = min(distancias, default=alma / 2)
        passos = (*passos, ba.Passo("Parafusos", quantos), *([ba.Passo("Entre centros", centros * 1000, "mm")] if quantos > 1 else []),
                  ba.Passo("Força na linha de parafusos", corte, "kN"), ba.Passo("Força em cada parafuso", corte / quantos, "kN"))
        if corte > 1e-6:
            pior(Verificacao(f"Parafusos do {nome}", corte / quantos, r_corte.rd, "kN", corte / quantos / r_corte.rd, combo, r_corte.modo, x, "10.3.7",
                             (*passos, *r_corte.passos)))
        for s, f in nos_furos:
            if f > 1e-6:
                r = furo(diam, s.tw, aco.fu, e_min, min(o.tw for o, _ in nos_furos))
                pior(Verificacao(f"Furos do {nome}", f / quantos, r.rd, "kN", f / quantos / r.rd, combo, r.modo, x, "10.3.4 e 10.3.5",
                                 (*passos, *r.passos)))

    for k, a in enumerate(linha.apoios):
        i = np.flatnonzero(np.abs(e.x - a) < 1e-6)
        antes, depois = (0.0 if k == 0 else float(e.vy[i[0]])), (0.0 if k == len(t.perfis) else float(e.vy[i[-1]]))
        reacao = depois - antes
        pela_mesa = bool(d.apoio) and reacao > 0                                     # a mesa apoiada leva a carga para baixo
        if not linha.transpassa(k):
            if not pela_mesa:
                grupo("suporte", d.parafusos_suporte, abs(reacao), [(t.perfis[min(k, len(t.perfis) - 1)], abs(reacao))], a,
                      (ba.Passo("Reação", abs(reacao), "kN"),))
            continue
        dupla = t.perfis[k - 1:k + 1]
        area = sum(s.area for s in dupla)
        na_linha = float(np.abs(axiais[_dentro(e, *linha.transpasse(k))]).max())
        f, partes, m, bracos = _forcas_no_transpasse(t, e, k, b1x)
        for s, parte, vertical, braco, x in zip(dupla, partes, f.pontas, bracos, (a + bracos[0], a - bracos[1]), strict=True):
            axial = na_linha * s.area / area
            total = math.hypot(vertical, axial)
            passos = [ba.Passo("Momento do perfil no apoio", abs(m) * parte, "kN·m"), ba.Passo("Braço até o apoio", braco, "m"),
                      ba.Passo("Força na ponta", abs(vertical), "kN")]
            if axial > 1e-6:
                passos.append(ba.Passo("Parte da força axial", axial, "kN"))
            grupo("transpasse", d.parafusos_ponta, total, [(o, total) for o in dupla], x, tuple(passos), axial)
        if pela_mesa:                                                                # com lados bem diferentes, um dos perfis levanta
            levanta = [(s, -v) for s, v in zip(dupla, f.perfis, strict=True) if v < -1e-6]
            if levanta:
                grupo("suporte", d.parafusos_suporte, levanta[0][1], levanta, a, (ba.Passo("Perfil que levanta", levanta[0][1], "kN"),))
        else:
            grupo("suporte", d.parafusos_suporte, max(abs(reacao), *map(abs, f.perfis)),
                  [(s, abs(v)) for s, v in zip(dupla, f.perfis, strict=True)], a, (ba.Passo("Reação", abs(reacao), "kN"),))


def _flechas(pior: bc._Pior, t: _Terca, e: Esforcos, permanentes: Esforcos, combo: str) -> None:
    d, ref = t.d, t.perfis[1] if len(t.perfis) > 2 else t.perfis[0]      # o interno, de inércia relativa 1
    pontos = np.repeat((e.x[0::2] + e.x[1::2]) / 2, 2)
    for i, (a, b) in enumerate(itertools.pairwise(t.linha.apoios)):
        dentro = (pontos > a) & (pontos < b)
        # 9.8.5, no maior momento de serviço do vão, com um perfil só; aplicada à linha inteira
        a1, b1 = t.linha.trecho_simples(i)
        m = np.where((pontos > a1) & (pontos < b1), e.mx, 0.0)
        s = t.perfis[i]
        razao = min(do.inercia_efetiva(s, float(np.maximum(k * m, 0).max()), k) for k in (1.0, -1.0)) / s.ix
        for nome, w, w0, inercia, vao in (("Flecha", e.wy, permanentes.wy, ref.ix * razao, b - a),
                                          ("Flecha lateral", e.wx, permanentes.wx, ref.iy, (b - a) / (d.travamentos + 1))):
            w = np.where(dentro, w, 0.0)
            j = int(np.abs(w).argmax())
            flecha = float(w[j]) / (E * inercia * 1e3)
            if nome == "Flecha" and flecha > 0 and d.contraflecha:
                flecha -= min(d.contraflecha, max(float(w0[j]) / (E * inercia * 1e3), 0.0))
            if abs(flecha) > 1e-7:
                limite = vao / d.limite_flecha
                pior(Verificacao(nome, abs(flecha) * 1e3, limite * 1e3, "mm", abs(flecha) / limite, combo,
                                 f"vão/{vao / abs(flecha):.0f}, limite vão/{d.limite_flecha:.0f}", float(e.x[j]), "Tabela B.1"))


def _terca(d: DadosBarra, s: SecaoAco, aco: Aco) -> _Terca:
    n, extremo = d.numero_vaos, s
    if n > 2 and d.espessura_extremo and abs(d.espessura_extremo - s.tw) > 1e-6 and do.e_dobrada(s):
        try:
            extremo = bc.secao_da_barra(do.designacao(s.forma, *(1000 * v for v in (s.h, s.b, s.enrijecedor, d.espessura_extremo))))
        except ValueError as motivo:
            raise ba.NaoPrevisto(f"vãos extremos: {motivo}") from None
    _validar(d, s, extremo)
    perfis = tuple(extremo if i in (0, n - 1) else s for i in range(n))
    linha = linha_da_terca(d, tuple(p.ix / s.ix for p in perfis))
    return _Terca(d, perfis, aco, linha, travamentos_da_linha(d, linha))


def _verificar_combinacao(pior: bc._Pior, t: _Terca, e: Esforcos, axiais: np.ndarray, combo: str, fixos: dict[str, list[_Caso]],
                          casos_n: dict[bool, list[_Caso]], ne: tuple[float, float], tem_my: bool) -> None:
    """Uma combinação última. `axiais`: a força em cada ponto (compressão positiva); `casos_n`: resistência à compressão (True) e à tração."""
    n = float(axiais.max()) if axiais.max() > 1e-6 else 0.0
    axial = np.zeros(len(e.x))
    for comprimida, nome, item in ((True, "Compressão", "9.7"), (False, "Tração", "9.6")):
        parte = np.maximum(axiais if comprimida else -axiais, 0.0)
        if comprimida in casos_n and parte.max() > 1e-6:
            axial = np.maximum(axial, _anotar(pior, nome, casos_n[comprimida], e, parte, "kN", combo, item))
    if n >= min(ne):
        pior(Verificacao(bc.AXIAL, n, min(ne), "kN", math.inf, combo, "Flambagem elástica da barra", None, "8800, C.2.2"))
        return
    b1x, b1y = (ba.amplificacao_b1(n, k) for k in ne)
    casos = {"mx": _casos_mx(t, e)} | fixos
    mx = _anotar(pior, bc.MX, casos["mx"], e, b1x * e.mx, "kN·m", combo, "9.8.2")
    v = _anotar(pior, bc.VY, casos["vy"], e, e.vy, "kN", combo, "9.8.3")
    m0, my = _envoltoria(casos["m0"], b1x * e.mx), np.zeros(len(e.x))
    i = int((m0 ** 2 + v ** 2).argmax())
    total = float(do.momento_e_cortante(m0[i], 1.0, v[i], 1.0))
    pior(Verificacao("Flexão com cortante", total, 1.0, "", total, combo, "", float(e.x[i]), "9.8.4",
                     (ba.Passo("Msd/M0,rd", float(m0[i])), ba.Passo("Vsd/Vrd", float(v[i])))))
    if tem_my:
        my = _anotar(pior, bc.MY, casos["my"], e, b1y * e.my, "kN·m", combo, "9.8.2")
        _anotar(pior, bc.VX, casos["vx"], e, e.vx, "kN", combo, "9.8.3")
    tem_n = axial.max() > 0.0
    if tem_my or tem_n:
        i = int((axial + mx + my).argmax())
        total = float(axial[i] + mx[i] + my[i])
        passos = [ba.Passo("Mx,sd/Mx,rd", float(mx[i])), ba.Passo("My,sd/My,rd", float(my[i]))]
        if tem_n:
            passos = [ba.Passo("Nsd/Nrd", float(axial[i]), "", "9.9"), *passos, ba.Passo("B1x", b1x, "", "8800, C.2.2"), ba.Passo("B1y", b1y, "", "8800, C.2.2")]
        pior(Verificacao(bc.AXIAL if tem_n else "Flexão nos dois planos", total, 1.0, "", total, combo, "", float(e.x[i]), "9.9", tuple(passos)))
    _alma_nos_apoios(pior, t, e, b1x, combo)
    _alma_no_transpasse(pior, t, e, b1x, combo)
    _parafusos(pior, t, e, b1x, combo, axiais)


def calcular(d: DadosBarra, s: SecaoAco, aco: Aco, axiais: dict[str, float] | None = None) -> bc.ResultadoBarra:
    """`axiais`: força axial (kN) a mais em cada combinação última, pelo texto dela."""
    t = _terca(d, s, aco)
    linha = t.linha
    massas = [bc.massa(p) for p in t.perfis]
    corrida = not any(d.transpasses)
    pesos = tuple(m / bc.massa(s) for m in massas)
    nas_mesas = replace(linha, inercias=tuple(p.iy / s.iy for p in t.perfis))
    base, base_pp = _bases(linha, nas_mesas, t.travamentos, pesos)
    acoes = {bc.PP: bc._esforcos(base_pp, bc.Carga(q=1.0), d.inclinacao), bc.G: bc._esforcos(base, d.permanente, d.inclinacao),
             bc.Q: bc._esforcos(base, d.variavel, d.inclinacao), bc.V: bc._esforcos(base, d.vento, 0.0)}
    alternadas = alternancias(d.numero_vaos) if d.alternar and not d.variavel.nula else {}
    for nome, vaos in alternadas.items():
        acoes[nome] = bc._esforcos(_base_dos_vaos(linha, nas_mesas, t.travamentos, vaos), d.variavel, d.inclinacao)
    m = bc._Montagem(base, acoes, *(_alternar(c, list(alternadas)) for c in (bc.combinacoes_ultimas(d), bc.combinacoes_de_servico(d))))
    if not m.ultimas:
        raise ValueError("informe pelo menos uma carga")
    pp = bc.massa(s) * bc.GRAVIDADE
    ultimas, servico = ([(bc.texto_da_combinacao(c), bc._somar(m, c, pp)) for c in lista] for lista in (m.ultimas, m.servico))
    ultimas = bc.com_axiais(ultimas, axiais)
    pior = bc._Pior()
    comprime, traciona = any(e.n > 1e-6 for _, e in ultimas), any(e.n < -1e-6 for _, e in ultimas)
    casos_n = {k: _casos_n(t, ultimas[0][1], k) for k, tem in ((True, comprime), (False, traciona)) if tem}
    ne = _flambagem_elastica(t)
    por_terca: dict[str, float] = {}
    tem_my = any(np.abs(e.my).max() > 1e-6 for _, e in ultimas)
    fixos = _iguais_nas_combinacoes(t, ultimas[0][1])
    for combo, e in ultimas:
        por_terca[combo] = max((abs(_salto(e.x, e.vx, x)) for x in t.travamentos), default=0.0)
        bc.verificar_corrente(pior, d, por_terca[combo], combo)
        _verificar_combinacao(pior, t, e, np.full(len(e.x), e.n), combo, fixos, casos_n, ne, tem_my)
    if comprime or traciona:
        _esbeltez(pior, t, comprime)
    bc.verificar_tercas_do_topo(pior, d, por_terca, lambda outra, n: calcular(outra, s, aco, n))
    permanentes = {a: v for a, v in m.servico[0].items() if a in (bc.PP, bc.G)}
    w0 = bc._somar(m, permanentes, pp) if permanentes else servico[0][1] * 0.0
    for combo, e in servico:
        _flechas(pior, t, e, w0, combo)
    por_acao = tuple((nome, tuple(_salto(e.x, e.vy, a) for a in linha.apoios)) for nome, tem, e in (
        ("Peso próprio", d.peso_proprio, acoes[bc.PP] * pp), ("Permanente", not d.permanente.nula, acoes[bc.G]),
        ("Variável", not d.variavel.nula, acoes[bc.Q]), ("Vento", not d.vento.nula, acoes[bc.V])) if tem)
    peso = sum(k * (b - a) for k, (a, b) in zip(massas, map(linha.perfil_do_vao, range(len(massas))), strict=True))
    return bc.ResultadoBarra(d, s, aco, tuple(sorted(pior.itens.values(), key=lambda v: -v.aproveitamento)), tuple(ultimas), tuple(servico), por_acao,
                             tuple(_avisos(t, tem_my, corrida, comprime or traciona, bc.CUMEEIRA in pior.itens)), None, peso)


def _avisos(t: _Terca, tem_my: bool, corrida: bool, tem_n: bool, cumeeira: bool) -> list[str]:
    d, a = t.d, []
    if d.succao_na_telha:
        try:
            for i in range(len(t.perfis)):
                _sob_telha(t, i)
            a.append("Anexo F: confira a telha, os parafusos e o travamento das duas mesas nos apoios (F.1, f e h a l).")
        except ba.NaoPrevisto as motivo:
            a.append(f"Sucção sem o Anexo F: {motivo}. Vale a flambagem lateral entre travamentos.")
    if not d.parafuso_diametro or t.perfis[0].forma == pd.CARTOLA:
        a.append(f"Os parafusos {'do suporte' if corrida else 'do transpasse e do suporte'} não estão verificados.")
    else:
        a.append("Parafusos: a chapa do suporte e a força lateral que ela recebe da terça inclinada não estão verificadas.")
    if tem_n:
        a.append("A força axial foi considerada no centroide do perfil e constante em toda a linha"
                 + ("." if corrida else ", e passa de um vão ao outro pelos parafusos do transpasse."))
    if not d.alternar and not d.variavel.nula:
        a.append("A carga variável foi posta em todos os vãos ao mesmo tempo, sem alternar.")
    if d.apoio:
        a.append("Mesa apoiada nos apoios internos: o momento junto com o esmagamento da alma não está verificado (a NBR 14762 não traz a "
                 "interação). O suporte preso na alma evita esse estado-limite.")
    return [*a, *bc._avisos(d, t.perfis[0], tem_my, cumeeira=cumeeira)]
