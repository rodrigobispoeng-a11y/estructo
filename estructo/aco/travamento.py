"""Força e rigidez mínimas do travamento dos perfis de aço (NBR 8800:2024, 4.12; D-3360). Sem Qt; kN, m.

Onde a verificação conta uma peça como segura de lado, a linha que a segura tem de resistir a Fbr = 0,01·N (4.12.2.2) mais 0,02·M·Cd/h0
(4.12.3.3) e de ter a rigidez Sbr. Cada linha (terças ou escoras até as diagonais, ou correntes até as inclinadas) é uma fila de molas EA/L presa pelas
diagonais, EA·cos²/L: sai dela a força em cada peça e o deslocamento em cada ponto. A força não se soma às outras ações (4.12.1.1).
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np

from estructo.aco import barras as ba
from estructo.aco.barra_carregada import Verificacao
from estructo.aco.materiais import E
from estructo.aco.secoes import secao
from estructo.modelo import barras_metalicas as bm

LINHA, CORRENTES, MAOS = "linha", "correntes", "mãos-francesas"
FORCA, RIGIDEZ = "Força de travamento", "Rigidez do travamento"
GAMA_R = 1.35                                # 4.12.2.2 e 4.12.3.3
NA_COMPRESSAO, NA_FLEXAO = 0.01, 0.02        # Fbr / N e Fbr·h0 / (M·Cd)
CD_INFLEXAO = 2.0                            # curvatura reversa junto do ponto
FIXO = 1.0e9                                 # kN/m: a linha de corrente que chega a uma peça que não é terça
DESCE = 0.3                                  # seno: a diagonal que vai do nó do pilar para baixo
TOL = 1e-3                                   # kN


@dataclass
class Contida:
    """Uma peça segura de lado, na direção `eixo`, nas abscissas `presos` (com as pontas). `pontos`: (abscissa, nó, como) dos que pedem força."""
    nome: str
    tipo: str
    barras: list
    x: list[float]                           # abscissas dos nós das barras
    eixo: np.ndarray
    presos: list[float]
    pontos: list[tuple[float, str, str]]
    fletida: bool                            # se o ponto segura também a flambagem lateral
    direcao: np.ndarray


@dataclass
class _No:
    forca: np.ndarray                        # combinação → kN
    rigidez: np.ndarray                      # kN/m


@dataclass
class _Linha:
    retas: list                              # barras do pórtico
    terra: list                              # [(barra, nó)] que seguram a linha
    fixos: list[str]
    direcao: np.ndarray
    correntes: bool
    nos: dict[tuple, _No] = field(default_factory=dict)          # (nó, tipo da peça) → o que ele pede
    nomes: dict[str, None] = field(default_factory=dict)


@dataclass
class _Exigido:
    """O que uma peça tem de resistir: a maior força de cada sinal e o ponto com menos rigidez."""
    forca: dict[int, tuple] = field(default_factory=dict)        # +1 tração, −1 compressão → (kN, combinação, linha)
    rigidez: tuple | None = None             # (razão, Sbr, parte da diagonal no deslocamento por kN, o resto, combinação, linha)


SEM_UMA_MESA = ("T", "2L")                                   # h0 = 2/3 da altura (D-3579)


def solicitacao(n, m, h0: float, reversa, trecho: float, contencoes: int | None):
    """(Fbr, Sbr) de um ponto com a compressão `n` e o momento `m`. `contencoes`: None quando a peça continua por outras."""
    cd = np.where(reversa, CD_INFLEXAO, 1.0)
    flexao = m * cd / h0 if h0 else 0.0 * n
    beta = 2.0 * (4.0 - (2.0 / contencoes if contencoes else 0.0))
    return NA_COMPRESSAO * n + NA_FLEXAO * flexao, GAMA_R * (beta * n + 10.0 * flexao) / trecho


def fila_de_molas(nos: list[str], retas, terra, forca: np.ndarray):
    """(deslocamento por nó, força nas retas, força em cada apoio), um por combinação. `retas`: [(i, j, kN/m)], `terra`: [(nó, kN/m)]."""
    onde = {n: k for k, n in enumerate(nos)}
    K = np.zeros((len(nos), len(nos)))
    for i, j, k in retas:
        i, j = onde[i], onde[j]
        K[i, i] += k
        K[j, j] += k
        K[i, j] -= k
        K[j, i] -= k
    for n, k in terra:
        K[onde[n], onde[n]] += k
    u = np.linalg.solve(K, forca)
    return u, [k * (u[onde[j]] - u[onde[i]]) for i, j, k in retas], [k * u[onde[n]] for n, k in terra]


class Travamento:
    """As linhas de travamento de um `verificacao_edificio.Verificador` e o que cada peça delas tem de resistir."""

    def __init__(self, v):
        self.v, self.j = v, v._juncoes  # noqa: SLF001
        self.exigido: dict[int, _Exigido] = defaultdict(_Exigido)
        self.avisos: list[str] = []
        self._nomes = v._nomes + v._nomes_locais  # noqa: SLF001
        self._onde, self._peca_de, self._esf = {}, {}, {}
        for k, p in enumerate(v.pecas):
            for b in p.barras:
                self._onde[b.id], self._peca_de[p.elemento.id] = k, k
        self._linhas: dict[tuple, list[_Linha]] = defaultdict(list)      # (nó, se é de correntes) → as que passam por ele
        self._sem_apoio: dict[str, None] = {}
        gerais: dict[str, None] = {}
        self._avisar = gerais.setdefault
        for c in self.j.contidas:
            for ponto in c.pontos:
                self._ponto(c, *ponto)
        for linha in {id(x): x for xs in self._linhas.values() for x in xs}.values():
            self._resolver(linha)
        self.avisos += gerais
        if self._sem_apoio:
            nomes = list(self._sem_apoio)
            self.avisos.append(f"Pontos travados que não chegam a um contraventamento, sem a força mínima de travamento conferida (NBR 8800:2024, 4.12): "
                               f"{', '.join(nomes[:8])}{f' e mais {len(nomes) - 8}' if len(nomes) > 8 else ''}.")

    # --- o que cada ponto pede ---
    def _esforcos(self, b) -> np.ndarray:
        """Combinação × estação × 6 da barra, nas combinações do edifício e nas repetidas com a sucção local."""
        k, v = self._onde[b.id], self.v
        if k not in self._esf:
            esf, n = v._esforcos(k), len(v._nomes)  # noqa: SLF001
            if k in v._da_escada:  # noqa: SLF001             # as combinações vêm três vezes; aqui, com a escada comprimindo a peça (D-3810)
                esf = esf[len(esf) // 3:]
            if k in v._acrescimo:  # noqa: SLF001
                esf = esf[:len(self._nomes)]
            else:                                            # no pilar treliçado, a metade de cima é a mais comprimida
                esf = np.concatenate([esf[:n], esf[:n][v._repetidas]])  # noqa: SLF001
            self._esf[k] = esf, np.array([e.barra for e in v._estacoes[k][0]])  # noqa: SLF001
        esf, barra = self._esf[k]
        return esf[:, barra == b.id]

    def _pedido(self, c: Contida, x: float) -> _No:
        i = min(range(len(c.presos)), key=lambda k: abs(c.presos[k] - x))
        vizinhos = [c.presos[k] for k in (i - 1, i + 1) if 0 <= k < len(c.presos)]
        perto = [b for b, x0, x1 in zip(c.barras, c.x, c.x[1:]) if x1 > min(vizinhos + [x]) + 1e-6 and x0 < max(vizinhos + [x]) - 1e-6
                 and b.id in self._onde]
        zeros = np.zeros(len(self._nomes))
        if not perto:
            return _No(zeros, zeros)
        esf = np.concatenate([self._esforcos(b) for b in perto], axis=1)
        n, m, h0, reversa = np.maximum(-esf[..., 0], 0.0).max(axis=1), zeros, 0.0, zeros > 1
        secoes = [secao(self.v.pecas[self._onde[b.id]].perfil) for b in perto]
        if c.fletida and all(s.forma in ("I", "U", "Ue", *SEM_UMA_MESA) for s in secoes):
            h0, mx = min(2 / 3 * s.h if s.forma in SEM_UMA_MESA else s.h - s.tf for s in secoes), esf[..., 4]
            m = np.abs(mx).max(axis=1)
            reversa = np.minimum(mx.max(axis=1), -mx.min(axis=1)) > 0.05 * m + TOL
        pontas = c.x[0] + 1e-6, c.x[-1] - 1e-6
        continua = c.tipo != "Pilar" and any(not pontas[0] < p[0] < pontas[1] for p in c.pontos)
        return _No(*solicitacao(n, m, h0, reversa, min(abs(v - x) for v in vizinhos), None if continua else len(c.pontos)))

    # --- por onde a força vai ---
    def _ponto(self, c: Contida, x: float, no: str, como: str) -> None:
        j = self.j
        pede = self._pedido(c, x)
        if pede.forca.max() <= TOL:
            return
        if como == CORRENTES:
            linha = self._linha(no, c.direcao, True)
        else:
            chegam = [b for b in j.outras(no, *{b.origem[0].elemento_id for b in c.barras}) if abs(float(np.dot(j.direcao(b), c.eixo))) > 0.3]
            retas = [b for b in chegam if j.funcao(b) not in bm.NAO_CRUZAM]
            eixo = j.direcao(max(retas, key=lambda b: abs(float(np.dot(j.direcao(b), c.eixo))))) if retas else c.eixo
            linha = self._linha(no, eixo, False) if como == LINHA else None
            if linha is None:
                maos = [b for b in chegam if j.funcao(b) == bm.MAO and j.mao_segura(b, no)]
                daqui = no
                for b in maos:                               # a mão-francesa leva a força à terça
                    no = j._na_outra_ponta(b, daqui)  # noqa: SLF001
                    terca = next(o for o in j.chegam[no] if j.funcao(o) == "Terça" and j._contraventada(no, j.direcao(o)))  # noqa: SLF001
                    linha = self._linha(no, j.direcao(terca), False)
                    cosseno = abs(float(np.dot(j.direcao(b), c.eixo)))
                    na_mao = pede.forca / (cosseno * len(maos))
                    for sinal in (1, -1):
                        self._exigir(b, sinal, na_mao, c.nome)
        if linha is None:
            if c.tipo != "Pilar" or not any(self._engastada(b, no) for b in retas):      # a viga engastada no pilar é pórtico: a análise já a tem
                self._sem_apoio[c.nome] = None
            return
        cosseno = 1.0 if como == CORRENTES else max(abs(float(np.dot(linha.direcao, c.eixo))), 0.3)
        chave = (j.raiz(no), c.tipo)                         # as duas metades na cumeeira são uma peça só: vale a maior; tipos diferentes somam
        antes = linha.nos.get(chave)
        novo = _No(pede.forca / cosseno, pede.rigidez / cosseno ** 2)
        linha.nos[chave] = novo if antes is None else _No(np.maximum(antes.forca, novo.forca), np.maximum(antes.rigidez, novo.rigidez))
        linha.nomes[c.nome] = None

    def _engastada(self, b, no: str) -> bool:
        ponta = b.liberacoes_i if self.j.raiz(b.no_i) == self.j.raiz(no) else b.liberacoes_j
        return not any(ponta[4:])

    def _linha(self, no: str, eixo, correntes: bool) -> _Linha | None:
        """A linha que passa pelo nó, uma só para todos os nós dela; None se nada a segura."""
        j, raiz = self.j, self.j.raiz(no)
        for x in self._linhas[raiz, correntes]:
            if correntes or abs(float(np.dot(x.direcao, eixo))) > 0.98:
                return x
        if correntes:
            retas, terra, fixos = j.linha_de_correntes(no, eixo)
            direcao = j.direcao(retas[0]) if retas else np.cross(eixo, j.direcao(terra[0][0])) if terra else np.asarray(eixo)
        else:
            (retas, terra), fixos, direcao = j.linha_de_travamento(no, eixo), [], np.asarray(eixo, dtype=float)
        if not terra and not fixos:
            return None
        linha = _Linha(retas, terra, fixos, np.asarray(direcao, dtype=float), correntes)
        for n in {raiz, *(j.raiz(q) for b in retas for q in (b.no_i, b.no_j)), *(n for _b, n in terra)}:
            self._linhas[n, correntes].append(linha)
        return linha

    # --- a linha ---
    def _resolver(self, linha: _Linha) -> None:
        for pilar in (False, True):
            pedidos: dict[str, _No] = {}
            for (n, tipo), q in linha.nos.items():
                if (tipo == "Pilar") == pilar:
                    antes = pedidos.get(n)
                    pedidos[n] = q if antes is None else _No(antes.forca + q.forca, antes.rigidez + q.rigidez)
            if not pedidos:
                continue
            terra = linha.terra
            if pilar:                                        # o pilar é seguro pelas diagonais que descem dele até a base
                terra = [t for t in terra if self._desce(*t)] or terra
            if not terra and not linha.fixos:
                continue
            for sentido in (1, -1):
                self._no_sentido(linha, pedidos, terra, sentido)

    def _longe(self, b, no: str) -> np.ndarray:
        """Da ponta da diagonal inteira em `no` à outra ponta."""
        e = self.v.pecas[self._onde[b.id]].elemento
        aqui, pontas = np.array(self.j.xyz[no]), [np.array(e.inicio), np.array(e.fim)]
        pontas.sort(key=lambda q: float(np.linalg.norm(q - aqui)))
        return pontas[1] - pontas[0]

    def _desce(self, b, no: str) -> bool:
        d = self._longe(b, no)
        return d[2] < -DESCE * float(np.linalg.norm(d))

    def _so_puxa(self, b) -> bool:
        return bool(getattr(self.v.pecas[self._onde[b.id]].elemento, "so_tracao", False))

    def _no_sentido(self, linha: _Linha, pedidos: dict, terra, sentido: int, sem=frozenset()) -> None:
        """`sem`: as peças da linha que só puxam e ficariam comprimidas neste sentido."""
        j, v, u = self.j, self.v, linha.direcao
        texto = _lista(list(linha.nomes))
        molas = []                                           # (nó, kN/m, barra, cosseno com sinal)
        for b, no in terra:
            if b.id not in self._onde:
                continue
            k, d = self._onde[b.id], self._longe(b, no)
            comp = float(np.linalg.norm(d))
            cosseno = float(np.dot(d, u)) / comp
            if (k in v._x or self._so_puxa(b)) and cosseno * sentido > 0:  # noqa: SLF001
                continue                                     # a que ficaria comprimida não conta (D-3077, D-4300)
            if abs(cosseno) > 1e-3:
                molas.append((no, E * 1e3 * secao(v.pecas[k].perfil).area * cosseno ** 2 / comp, b, cosseno))
        apoios = [(n, k) for n, k, _b, _c in molas] + [(n, FIXO) for n in linha.fixos]
        if not apoios:
            self._avisar(f"Linha de travamento sem diagonal que trabalhe num dos sentidos, a que segura {texto}: falta a escora entre os nós do X.")
            return
        ligadas = [b for b in linha.retas if b.id in self._onde and b.id not in sem]
        retas = [(j.raiz(b.no_i), j.raiz(b.no_j), E * 1e3 * secao(v.pecas[self._onde[b.id]].perfil).area / float(np.linalg.norm(
            np.subtract(j.xyz[b.no_j], j.xyz[b.no_i])))) for b in ligadas]
        presos = {n for n, _k in apoios}                     # os nós ligados a um apoio por peças de aço
        while mais := {n for r in retas for n in r[:2] if (r[0] in presos) != (r[1] in presos)} - presos:
            presos |= mais
        nos = list(dict.fromkeys([*pedidos, *(n for r in retas for n in r[:2]), *(n for n, _k in apoios)]))
        forca = np.zeros((len(nos), len(self._nomes)))
        for k, n in enumerate(nos):
            if n in pedidos:
                forca[k] = pedidos[n].forca * sentido
        soltos = [n for n in nos if n not in presos]
        desl, nas_retas, nas_molas = fila_de_molas(nos, retas, [*apoios, *((n, FIXO) for n in soltos)], forca)
        nas_retas = [f * np.sign(float(np.dot(np.subtract(j.xyz[b.no_j], j.xyz[b.no_i]), u))) for b, f in zip(ligadas, nas_retas)]
        if frouxas := [b for b, f in zip(ligadas, nas_retas) if self._so_puxa(b) and f.min() < -TOL]:     # sai uma por vez, a mais à frente: a de trás passa a puxar
            frouxa = max(frouxas, key=lambda b: sentido * float(np.dot(np.add(j.xyz[b.no_i], j.xyz[b.no_j]), u)))
            self._no_sentido(linha, pedidos, terra, sentido, sem | {frouxa.id})
            return
        if soltos:                                           # peça de concreto ou que falta no meio da linha
            self._avisar(f"Linha de travamento interrompida, a que segura {texto}: do lado sem diagonal a força mínima não foi conferida.")
        for b, f in zip(ligadas, nas_retas):
            self._exigir(b, 1, f, texto)
            self._exigir(b, -1, -f, texto)
        for (_n, _k, b, cosseno), f in zip(molas, nas_molas):       # o nó anda para o lado da outra ponta: encurta
            self._exigir(b, -1, f / cosseno, texto)
            self._exigir(b, 1, -f / cosseno, texto)
        if not molas:
            return
        das_molas = np.max([np.abs(desl[nos.index(n)]) for n, *_ in molas], axis=0)
        for n, q in pedidos.items():
            ativo = q.forca > TOL
            if not ativo.any() or n in soltos:
                continue
            por_kn = np.where(ativo, np.abs(desl[nos.index(n)]) / np.where(ativo, q.forca, 1.0), 0.0)
            razao = q.rigidez * por_kn
            c = int(razao.argmax())
            mola = min(float(das_molas[c] / q.forca[c]), float(por_kn[c]))
            for _n, _k, b, _cos in molas:
                x = self.exigido[self._onde[b.id]]
                if x.rigidez is None or razao[c] > x.rigidez[0]:
                    x.rigidez = (float(razao[c]), float(q.rigidez[c]), mola, float(por_kn[c]) - mola, self._nomes[c], texto)

    def _exigir(self, b, sinal: int, forca: np.ndarray, texto: str) -> None:
        c = int(np.argmax(forca))
        if b.id in self._onde and forca[c] > TOL:
            x = self.exigido[self._onde[b.id]].forca
            if sinal not in x or forca[c] > x[sinal][0]:
                x[sinal] = (float(forca[c]), self._nomes[c], texto)

    # --- a peça ---
    def verificar(self, k: int, s, s0, rds: dict) -> tuple[dict[str, Verificacao], list[str]]:
        """As verificações da peça `k` com a seção `s`; `s0` é a que está no pórtico."""
        saida, notas, x = {}, [], self.exigido[k]
        for sinal, (f, combo, texto) in x.forca.items():
            rd = rds["T" if sinal > 0 else "C"]
            if isinstance(rd, str):
                notas.append(f"Força de travamento de {f:.2f} kN sem verificação: {rd}.".replace(".", ",", 1))
                continue
            if FORCA not in saida or f / rd.rd > saida[FORCA].aproveitamento:
                saida[FORCA] = Verificacao(FORCA, f, rd.rd, "kN", f / rd.rd, combo, f"{'Tração' if sinal > 0 else 'Compressão'}, segurando {texto}", None,
                                           "4.12", tuple(rd.passos))
        if x.rigidez is not None:
            _razao, pedida, mola, resto, combo, texto = x.rigidez
            tem = 1.0 / (mola * s0.area / s.area + resto)
            saida[RIGIDEZ] = Verificacao(RIGIDEZ, pedida, tem, "kN/m", pedida / tem, combo, f"Segurando {texto}", None, "4.12", (
                ba.Passo("Sbr", pedida, "kN/m", "4.12.2.2 e 4.12.3.3"), ba.Passo("Rigidez da linha no ponto", tem, "kN/m", "4.12.1.1")))
        return saida, notas


def _lista(nomes: list[str]) -> str:
    return f"{', '.join(nomes[:4])}{f' e mais {len(nomes) - 4}' if len(nomes) > 4 else ''}"
