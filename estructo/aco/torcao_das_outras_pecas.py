"""A torção do pórtico, com o empenamento, nas peças que `torcao_do_portico` não atende: pilares, treliças, terças, e as vigas de altura variável, em caixão, T ou
cantoneira (NBR 8800:2024, 5.5.2.3; D-4240). Sem Qt; kN e m.

O pórtico só tem a rigidez de Saint-Venant. Aqui a barra inteira, contínua, é resolvida de novo pela teoria de Vlasov com os torques que ele põe nela, que são os
degraus de T, e com o giro dele onde a barra se apoia. O empenamento sai das ligações: livre na ponta rotulada ou solta; nas outras, os dois extremos, livre e preso.
A resposta é linear em T: `_resposta` monta uma vez as matrizes, e cada combinação só as multiplica.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from itertools import product

import numpy as np

from estructo.aco import barras as ba
from estructo.aco import torcao_barras as tb
from estructo.aco.materiais import E, G, GAMA_A1
from estructo.aco.secoes import na_altura, secao
from estructo.modelo import perfis_metalicos as pf

RETA = 0.9999                            # cosseno entre dois trechos da mesma barra
JUNTOS = 6                               # vínculos incertos em todas as combinações; com mais, em janelas de quatro vizinhos
DESPREZIVEL = 0.01                       # da resistência: a torção que gasta menos que isto não entra
RUIDO = 1e-5                             # kN·m
UM_MPA = 1.0                             # abaixo disto, com qualquer fixação das pontas, dispensa a conta da barra inteira
FATIAS = 64                              # do perfil de altura variável: entre elas as propriedades são interpoladas
PEQUENA = 0.05                           # até aqui a flexão fica com a resistência dela; acima, com a tensão elástica de 5.5.2.3
SO_LIVRE = ("L", "2L", "T")              # as paredes se encontram num ponto: o empenamento não conta
_GAUSS = np.polynomial.legendre.leggauss(3)


@dataclass
class _Linha:
    """A barra, ou o trecho dela entre rótulas. `pecas`: [(peça, começo, desce)]; `giros`: onde o giro é o do pórtico; `incertos`: onde o empenamento pode estar preso."""
    pecas: list
    comprimento: float
    giros: list[float]
    incertos: list[float]
    limite: str = ""                     # por que só vale o limite da D-3813


def _padroes(n: int) -> list[tuple[bool, ...]]:
    """Os vínculos incertos, livres ou presos."""
    if n <= JUNTOS:
        return list(product((False, True), repeat=n))
    return sorted({(resto,) * de + meio + (resto,) * (n - de - 4) for resto in (False, True) for de in range(n - 3) for meio in product((False, True), repeat=4)})


def _trecho(ecw, gj, afina, c: float) -> np.ndarray:
    """Rigidez de (φ, φ′) nas duas pontas do trecho de `c` metros: ∫ E·Cw·(φ″ + 2·(h′/h)·φ′)² + G·J·φ′². O termo com h′ é o das mesas inclinadas do I de altura
    variável, em que cada uma se desloca φ·h/2. `ecw`, `gj` e `afina` (h′/h) nos três pontos de Gauss."""
    r = (_GAUSS[0] + 1) / 2
    d1 = np.array([(6 * r * r - 6 * r) / c, 1 - 4 * r + 3 * r * r, (6 * r - 6 * r * r) / c, 3 * r * r - 2 * r])
    d2 = np.array([(12 * r - 6) / c ** 2, (6 * r - 4) / c, (6 - 12 * r) / c ** 2, (6 * r - 2) / c])
    curva, w = d2 + 2 * afina * d1, _GAUSS[1] / 2 * c
    return (curva * ecw * w) @ curva.T + (d1 * gj * w) @ d1.T


def _resposta(x: np.ndarray, propriedades, giros, incertos) -> list[tuple[np.ndarray, np.ndarray, np.ndarray]]:
    """De cada padrão de vínculos, as matrizes (lado × estação) × estação que levam o T do pórtico nas estações `x` ao bimomento (kN·m²), ao T de Saint-Venant e ao do
    empenamento. `x` crescente, com a posição repetida onde T dá um degrau; `propriedades(s)`: (E·Cw, G·J, h′/h), em um ponto ou em vários."""
    fim, ns = float(x[-1]), len(x)
    ecw, gj, _a = propriedades(fim / 2)
    passo = max(min(math.sqrt(ecw / gj) / 3, fim / 12), fim / 240)
    z: list[float] = []
    for p in (0.0, fim, *giros, *incertos, *x, *np.linspace(0.0, fim, math.ceil(fim / passo) + 1)):
        if all(abs(p - q) > tb.JUNTO for q in z):
            z.append(float(p))
    z = np.sort(z)
    n, onde = len(z), lambda p: int(np.abs(z - p).argmin())
    das_estacoes = [onde(p) for p in x]
    # T do pórtico: linear entre as estações, e o torque aplicado é o degrau ou a inclinação dele
    k, f, rigidas, repartido = np.zeros((2 * n, 2 * n)), np.zeros((2 * n, ns)), [], np.zeros((n - 1, ns))
    f[0, 0], f[2 * n - 2, -1] = -1.0, 1.0
    for i, (a, b) in enumerate(zip(das_estacoes, das_estacoes[1:])):
        if a == b:
            f[2 * a, i] += 1.0
            f[2 * a, i + 1] -= 1.0
        else:
            repartido[a:b, i], repartido[a:b, i + 1] = 1 / (z[b] - z[a]), -1 / (z[b] - z[a])
    giro = np.zeros((n, ns))                                 # o do pórtico, ∫ T/(G·J)
    fixos = np.zeros((n - 1, 4, ns))
    def nos_pontos(s):
        return np.array([np.broadcast_to(q, s.shape) for q in propriedades(s)])
    de_gauss, nos_nos = nos_pontos(z[:-1, None] + (_GAUSS[0] + 1) / 2 * np.diff(z)[:, None]), nos_pontos(z)
    for i, c in enumerate(np.diff(z)):
        props = de_gauss[:, i]
        m = _trecho(*props, c)
        rigidas.append(m)
        k[2 * i:2 * i + 4, 2 * i:2 * i + 4] += m
        fixos[i] = np.outer((c / 2, c * c / 12, c / 2, -c * c / 12), repartido[i])
        f[2 * i:2 * i + 4] += fixos[i]
        meio = np.array([np.interp(z[i] + c / 2, x, linha) for linha in np.eye(ns)])
        giro[i + 1] = giro[i] + c * meio * float((_GAUSS[1] / 2 / props[1]).sum())
    presos = sorted({2 * onde(p) for p in giros})
    livres = np.setdiff1d(np.arange(2 * n), presos)
    dado = giro[[p // 2 for p in presos]]
    chaves = [2 * onde(p) + 1 for p in incertos]
    lado = np.column_stack([f[livres] - k[np.ix_(livres, presos)] @ dado, np.eye(2 * n)[livres][:, chaves]])
    resolvido = np.zeros((2 * n, lado.shape[1]))
    resolvido[livres] = np.linalg.solve(k[np.ix_(livres, livres)], lado)
    resolvido[presos, :ns] = dado
    base, por_forca = resolvido[:, :ns], resolvido[:, ns:]
    saida = []
    for padrao in _padroes(len(chaves)):
        quais = [q for q, preso in enumerate(padrao) if preso]
        d = base
        if quais:
            linhas = [chaves[q] for q in quais]
            d = base - por_forca[:, quais] @ np.linalg.solve(por_forca[np.ix_(linhas, quais)], base[linhas])
        bim, livre, empena = (np.zeros((2, ns, ns)) for _ in range(3))
        for s, no in enumerate(das_estacoes):
            for dele, i in ((0, no - 1), (1, no)):
                if not 0 <= i < n - 1:
                    continue
                q = rigidas[i] @ d[2 * i:2 * i + 4] - fixos[i]
                ponta = 2 if dele == 0 else 0
                sinal = 1.0 if dele == 0 else -1.0
                _ecw, gj, afina = nos_nos[:, no]
                bim[dele, s] = sinal * q[ponta + 1]
                livre[dele, s] = gj * d[2 * no + 1]
                # na mesa inclinada o bimomento também tem um cortante
                empena[dele, s] = sinal * q[ponta] - livre[dele, s] - afina * bim[dele, s]
        saida.append((bim, livre, empena))
    return saida


class DasOutras:
    """A torção das combinações do pórtico em cada peça de seção aberta. `torcoes(k)`: combinação × estação, de cada peça; `estacoes(k)`: as abscissas dela;
    `fracoes(peça)`: as das pontas dela no perfil de altura variável."""

    def __init__(self, juncoes, pecas, estacoes, torcoes, fracoes):
        self._j, self._pecas, self._x, self._t, self._fracoes = juncoes, pecas, estacoes, torcoes, fracoes
        self._grupos: dict[tuple, list[int]] = defaultdict(list)
        for k, p in enumerate(pecas):
            self._grupos[self._dono(p)].append(k)
        self._linhas: dict[int, _Linha] = {}
        self._feitas: dict = {}

    def _dono(self, p) -> tuple:
        """O pilar é um só da base ao topo; a viga do pavimento repetido é uma em cada andar."""
        return (self._j.linhas.get(p.elemento.id, p.elemento.id),) if p.tipo == "Pilar" else (p.elemento.id, p.barras[0].origem[0].ocorrencia)

    # --- a barra inteira ------------------------------------------------------------------------------------------------
    def _linha(self, k: int) -> _Linha:
        if k not in self._linhas:
            self._montar(self._grupos[self._dono(self._pecas[k])])
        return self._linhas[k]

    def _montar(self, ks: list[int]) -> None:
        j, pecas = self._j, self._pecas
        rumo = np.asarray(j.direcao(pecas[ks[0]].barras[0]), float)
        if pecas[ks[0]].tipo == "Pilar" and rumo[2] < 0:
            rumo = -rumo

        def onde(no):
            return float(np.array(j.xyz[no]) @ rumo)
        ks = sorted(ks, key=lambda k: onde(pecas[k].barras[0].no_i) + onde(pecas[k].barras[-1].no_j))
        barras, comeco = [], {}                              # (barra, peça, posição, no de trás, no da frente)
        s = 0.0
        for k in ks:
            p, desce = pecas[k], onde(pecas[k].barras[0].no_i) > onde(pecas[k].barras[-1].no_j)
            comeco[k] = s, desce
            for q in reversed(range(len(p.barras))) if desce else range(len(p.barras)):
                b, c = p.barras[q], p.x[q + 1] - p.x[q]
                barras.append((b, k, s, *((b.no_j, b.no_i) if onde(b.no_i) > onde(b.no_j) else (b.no_i, b.no_j)), c))
                s += c
        limite = ""
        if any(abs(float(np.dot(j.direcao(b), rumo))) < RETA for b, *_ in barras):
            limite = "a barra muda de direção"
        elif len({pecas[k].perfil for k in ks}) > 1:
            limite = "a barra muda de perfil"
        elif any(pecas[k].elemento.nome in j.emendadas for k in ks):
            limite = "a barra está emendada noutra"
        if limite:
            for k in ks:
                self._linhas[k] = _Linha([(q, *comeco[q]) for q in ks], s, [], [], limite)
            return
        # a rótula no meio corta a barra em duas; a peça que vai dos dois lados dela fica com o limite
        partes = [[barras[0]]]
        for a, b in zip(barras, barras[1:]):
            if j._gira(a[0], a[4]) or j._gira(b[0], b[3]):  # noqa: SLF001
                partes.append([])
            partes[-1].append(b)
        for parte in partes:
            self._uma_parte(parte, comeco, partes)

    def _uma_parte(self, parte, comeco, partes) -> None:
        j, dela = self._j, list(dict.fromkeys(q[1] for q in parte))
        if any(q[1] in dela for outra in partes if outra is not parte for q in outra):
            for k in dela:
                self._linhas[k] = _Linha([(q, *comeco[q]) for q in dela], sum(self._pecas[q].L for q in dela), [], [], "há uma rótula no meio do vão")
            return
        zero, fim = parte[0][2], parte[-1][2] + parte[-1][5]
        ident, pilar = self._pecas[dela[0]].elemento.id, self._pecas[dela[0]].tipo == "Pilar"
        ids = {q[0].id for q in parte}
        giros, incertos, pontas = [], [], []
        for s, no, b in ((0.0, parte[0][3], parte[0][0]), (fim - zero, parte[-1][4], parte[-1][0])):
            solta = j.raiz(no) not in j.apoiados and all(o.id in ids for o in j.chegam[j.raiz(no)])
            if not solta and not j._gira(b, no):  # noqa: SLF001
                incertos.append(s)
            # a ponta que só recebe carga, como o topo do pilar e a do balanço, leva o torque do pórtico; a que se apoia, o giro
            if not pilar and not solta and (j.raiz(no) in j.em_pe or j._sustenta(no, ident)):  # noqa: SLF001
                pontas.append(s)
        for q in parte[1:]:
            if not pilar and j.raiz(q[3]) in j.em_pe:
                giros.append(q[2] - zero)
                incertos.append(q[2] - zero)
        linha = _Linha([(k, comeco[k][0] - zero, comeco[k][1]) for k in dela], fim - zero, sorted({*giros, *pontas}) or [0.0], sorted(incertos))
        for k in dela:
            self._linhas[k] = linha

    # --- a conta --------------------------------------------------------------------------------------------------------
    def esforcos(self, k: int, peca) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
        """(bimomento kN·m², T de Saint-Venant, T do empenamento), em módulo, combinação × estação da peça `k`; None quando a torção é desprezível. `peca`: com o perfil
        que se verifica."""
        if (k, peca.perfil) not in self._feitas:
            self._feitas[k, peca.perfil] = self._calcular(k, peca)
        return self._feitas[k, peca.perfil]

    def limite(self, k: int) -> str:
        return self._linha(k).limite

    def _calcular(self, k: int, peca):
        linha = self._linha(k)
        if max(float(np.abs(self._t(q)).max()) for q, _s, _d in linha.pecas) < RUIDO:             # o bimomento passa ao vão vizinho, mesmo sem T nele
            return None
        ts, xs, partes, pontas = [], [], {}, []
        i = 0
        for q, s0, desce in linha.pecas:
            x, t = self._x(q), self._t(q)
            x, t = (s0 + self._pecas[q].L - x[::-1], t[:, ::-1]) if desce else (s0 + x, t)
            partes[q] = slice(i, i + len(x)), desce
            ts.append(t)
            xs.append(x)
            pontas += [i, i + len(x) - 1]
            i += len(x)
        aqui, desce = partes[k]
        t = np.concatenate(ts, axis=1)
        limite = self._no_limite(k, peca, t, pontas)
        if linha.limite:
            return limite
        q = [tb.na_aberta(s) for s in _secoes(peca)]
        maior = max(max(s.por_bimomento for s in q) * limite[0].max(), max(s.livre for s in q) * limite[1].max() + max(s.empenada for s in q) * limite[2].max())
        # o giro imposto torce mais a barra com o empenamento preso: 1/(1 − tanh(u)/u), com u = L/2a do menor vão; os torques aplicados não passam de 2·T*
        u = min(np.diff(linha.giros), default=math.inf) / 2 / max(s.a for s in q)
        if maior * (2 + (1 / (1 - math.tanh(u) / u) if math.isfinite(u) else 1.0)) < UM_MPA:
            return None
        x = np.maximum.accumulate(np.clip(np.concatenate(xs), 0.0, linha.comprimento))
        saida = [np.zeros((len(t), aqui.stop - aqui.start)) for _ in range(3)]
        for matrizes in _resposta(x, self._propriedades(linha, peca), linha.giros, linha.incertos):
            for guardado, m in zip(saida, matrizes):
                np.maximum(guardado, np.abs(m[:, aqui] @ t.T).max(axis=0).T, out=guardado)
        return tuple(q[:, ::-1] if desce else q for q in saida)

    def _no_limite(self, k, peca, t, pontas):
        """D-3813: |B| ≤ a·T*, o T de Saint-Venant ≤ T* e o do empenamento ≤ 2·T*, com quaisquer pontas."""
        por_comb = np.array([tb.maior_torcao(linha[None], pontas) for linha in t])
        a = max(tb.na_aberta(s).a for s in _secoes(peca))
        um = np.outer(por_comb, np.ones(len(self._x(k))))
        return a * um, um, 2 * um

    def _propriedades(self, linha: _Linha, peca):
        """s → (E·Cw em kN·m⁴, G·J em kN·m², h′/h em 1/m)."""
        if not pf.perfil(peca.perfil).alturas:
            s = secao(peca.perfil)
            fixas = 1e3 * E * s.cw, 1e3 * G * s.j, 0.0
            return lambda _s: fixas
        pontos = sorted((s0 + (self._pecas[k].L if (n == 1) != desce else 0.0), t) for k, s0, desce in linha.pecas for n, t in enumerate(self._fracoes(self._pecas[k])))
        ss, ts = zip(*pontos)

        s = np.linspace(0.0, linha.comprimento, FATIAS + 1)
        qs = [na_altura(peca.perfil, float(u)) for u in np.interp(s, ss, ts)]
        h = np.array([q.h - q.tf for q in qs])
        tabela = np.array([[1e3 * E * q.cw for q in qs], [1e3 * G * q.j for q in qs], np.gradient(h, s) / h])

        def em(onde):
            return tuple(np.interp(onde, s, linha) for linha in tabela)
        return em


def _secoes(peca) -> list:
    return [na_altura(peca.perfil, t) for t in (0.0, 1.0)] if pf.perfil(peca.perfil).alturas else [secao(peca.perfil)]


# --- na verificação da peça -----------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Tensoes:
    """MPa por kN·m² de bimomento e por kN·m de cada parte da torção: um valor, ou um por estação no perfil de altura variável."""
    bimomento: float | np.ndarray
    livre: float | np.ndarray
    empenada: float | np.ndarray

    @classmethod
    def de(cls, secoes) -> "Tensoes":
        """Uma seção, ou uma por estação."""
        qs = [tb.na_aberta(s) for s in secoes]
        return cls(*(np.array([getattr(q, nome) for q in qs]) if len(qs) > 1 else getattr(qs[0], nome) for nome in ("por_bimomento", "livre", "empenada")))

    @classmethod
    def so_livre(cls, s) -> "Tensoes":
        """As de `SO_LIVRE`: só o cisalhamento de Saint-Venant."""
        return cls(0.0, max(s.tw, s.tf) / s.j / 1e3, 0.0)


def somar(q: Tensoes, bimomento, livre, empenada, sigma, tau: float, total, elasticas, corte) -> np.ndarray:
    """A soma de 5.5.2.3 em cada combinação e estação, ou zero onde a torção é desprezível. `sigma` e `tau`: as tensões resistentes (MPa); `total`: a interação sem
    torção; `elasticas`: a das tensões normais em regime elástico; `corte`: Σ VSd/VRd. O empenamento cresce com o giro de 2ª ordem."""
    normal, cisalha = q.bimomento * bimomento / sigma, (q.livre * livre + q.empenada * empenada) / tau
    maior = np.maximum(normal, cisalha)
    outras = np.where(maior > PEQUENA, np.maximum(total, elasticas), total)
    return np.where(maior > DESPREZIVEL, np.maximum(outras + normal / (1.0 - np.minimum(outras, tb.MAIOR)), corte + cisalha), 0.0)


def verificar(pior, titulo: str, q: Tensoes, aco, sigma, esforcos, nomes, x, t, total, elasticas, corte) -> None:
    """A linha da torção em `pior`. `esforcos`: os de `DasOutras.esforcos`, das primeiras combinações; as outras matrizes têm todas."""
    n = len(esforcos[0])
    tau = 0.60 * aco.fy / GAMA_A1
    soma = somar(q, *esforcos, sigma, tau, total[:n], elasticas[:n], corte[:n])
    c, k = np.unravel_index(soma.argmax(), soma.shape)
    if soma[c, k] <= 0.0:
        return
    bim, livre, empena = (float(e[c, k]) for e in esforcos)

    def aqui(v) -> float:
        return float(v[k]) if np.ndim(v) else float(v)
    s_bim, s_tau = aqui(q.bimomento) * bim, aqui(q.livre) * livre + aqui(q.empenada) * empena
    pior.por(titulo, soma[c, k], 1.0, "", nomes[c], "", float(x[k]), "5.5.2.3", (
        ba.Passo("TSd", abs(float(t[c, k])), "kN·m"), ba.Passo("bimomento", bim, "kN·m²", "D-4240"), ba.Passo("T de Saint-Venant", livre, "kN·m"),
        ba.Passo("T do empenamento", empena, "kN·m"), ba.Passo("σ do bimomento", s_bim, "MPa"), ba.Passo("τ da torção", s_tau, "MPa"),
        ba.Passo("σ resistente", aqui(sigma), "MPa", "5.5.2.3"), ba.Passo("τ resistente", tau, "MPa", "5.5.2.3"),
        ba.Passo("Σ das outras tensões normais", float((elasticas if max(s_bim / aqui(sigma), s_tau / tau) > PEQUENA else total)[c, k]), ""),
        ba.Passo("ΣVsd/Vrd", float(corte[c, k]), "")))
