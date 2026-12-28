"""Visualizador de esforços e deslocamentos em 3D, pórtico e grelha (dado puro, sem Qt). kN, m, rad internos.

Pedido do Eng. Rodrigo (27/11/2026, thread «TQS vs ESTRUCTO»): o visualizador do pórtico espacial e da grelha com a
aparência e a fluidez do TQS. Referência: docs.tqs.com.br, «Visualizador de Esforços e Deslocamentos» (id 396712721,
reformulado na V24), consultado em 27/11/2026 e parafraseado: uma janela só para pórtico e grelha; barra de seleção
com caso ou combinação, pavimento inicial e final e o resultado (esforço, deslocamento, reação); diagramas sobre as
barras com gradiente de cores e legenda, zoom e discretização; por padrão só máximos, mínimos e pontos especiais com
valor, e «mostrar todos» liga o resto.

Daqui saem, para uma combinação (ou um caso como combinação de fator 1, ou uma envoltória do `visualizador_grelha`):
- o diagrama de uma grandeza em cada barra, em 3D: a estação sobre o eixo da barra (`combinacoes.ponto_da_estacao`), o
  valor e a direção em que o diagrama se desenha (um eixo local da barra);
- a deformada: o ponto deslocado de cada estação, com o deslocamento global (translações) do S.4b;
- os extremos e a escala de cores (azul no mínimo, vermelho no máximo, como a legenda do TQS).

Grandezas nos eixos locais da barra (convenção do solver, `ResultadoSnapshot.eixos`): esforços na estação
(N, Vy, Vz, T, My, Mz) de `combinacoes.esforcos_na_estacao`. O diagrama de My e de Vz se desenha na direção do eixo
local z e o de Mz e de Vy na do eixo local y, ou seja, no plano em que o esforço flete a barra; N e T, que não têm
plano próprio, na direção de z. Esta convenção de desenho é hipótese do Estructo (o docs.tqs não fixa a direção):
registrada na D-695. Nenhum valor aqui foi comparado com o TQS: a tela mostra o aviso até o caso comparativo (K.7).
"""
from __future__ import annotations

import math
from collections.abc import Mapping

import numpy as np
from dataclasses import dataclass, field

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import visualizador_grelha as vg

# chave → (rótulo como no TQS, índice em (N, Vy, Vz, T, My, Mz), eixo local do desenho 1 = y, 2 = z, grandeza física)
GRANDEZAS: dict[str, tuple[str, int, int, str]] = {
    "N": ("Força normal (Fx)", 0, 2, "forca"),
    "Vy": ("Força cortante (Fy)", 1, 1, "forca"),
    "Vz": ("Força cortante (Fz)", 2, 2, "forca"),
    "T": ("Momento torçor (Mx)", 3, 2, "momento"),
    "My": ("Momento fletor (My)", 4, 2, "momento"),
    "Mz": ("Momento fletor (Mz)", 5, 1, "momento"),
    "D": ("Deslocamentos", -1, 0, "comprimento"),
}
AVISO = "Resultados do solver do Estructo: ainda não comparados com o TQS (K.7, CT-D4)."


@dataclass(frozen=True)
class PontoDiagrama:
    t: float                                  # m, do início do trecho deformável
    base: tuple[float, float, float]          # ponto da estação sobre o eixo da barra (global)
    valor: float                              # kN, kN·m ou m (no deslocamento, o módulo da translação)
    direcao: tuple[float, float, float]       # unitário: para onde o diagrama cresce (no deslocamento, a translação/|u|)
    # deslocamento: a translação global (m) com que a deformada se desenha; None = valor·direção. Na envoltória é a da
    # combinação que governa a cena (`Cena3D.deformada_de`), para a forma ser contínua (correção de 05/12/2026)
    deslocado: tuple[float, float, float] | None = None


@dataclass(frozen=True)
class Diagrama3D:
    barra_id: str
    tipo: str                                 # "pilar", "viga", "laje" (o tipo da barra no visualizador)
    elemento_id: str
    pontos: tuple[PontoDiagrama, ...]

    def desenho(self, escala: float) -> list[tuple[float, float, float]]:
        """A linha do diagrama: base + valor·escala·direção em cada estação (no deslocamento, a deformada)."""
        return [tuple(p.base[k] + escala * p.deslocado[k] for k in range(3)) if p.deslocado is not None
                else tuple(p.base[k] + p.valor * escala * p.direcao[k] for k in range(3)) for p in self.pontos]


def _diagrama(barra_id: str, tipo: str, elemento_id: str, pontos) -> Diagrama3D:
    """VE.12: `Diagrama3D(...)` sem o `__init__` da dataclass congelada (um `object.__setattr__` por campo: dezenas de
    milhares por troca de combinação na grelha de um pavimento). O mesmo objeto: mesmos campos, igualdade e hash."""
    d = object.__new__(Diagrama3D)
    d.__dict__.update(barra_id=barra_id, tipo=tipo, elemento_id=elemento_id, pontos=pontos)
    return d


class _PontosEmVetor:
    """VE.9 (16/12/2026): os pontos de um diagrama feitos só quando alguém os lê (a tabela, o clique, a seleção); a
    tela desenha pelos vetores da cena (`Cena3D.vetores`). Por dentro, a mesma tupla de `PontoDiagrama` de antes, feita
    com os mesmos números (`fazer`); por fora, uma sequência que se compara e se espalha como ela."""
    __slots__ = ("_n", "_fazer", "_tupla")

    def __init__(self, n: int, fazer) -> None:
        self._n, self._fazer, self._tupla = n, fazer, None

    def _t(self) -> tuple:
        if self._tupla is None:
            self._tupla, self._fazer = tuple(self._fazer()), None
        return self._tupla

    def __len__(self) -> int:
        return self._n

    def __bool__(self) -> bool:
        return self._n > 0

    def __getitem__(self, i):
        return self._t()[i]

    def __iter__(self):
        return iter(self._t())

    def __eq__(self, outro) -> bool:
        if isinstance(outro, _PontosEmVetor):
            outro = outro._t()
        return self._t() == outro if isinstance(outro, tuple) else NotImplemented

    def __hash__(self) -> int:
        return hash(self._t())

    def __repr__(self) -> str:
        return repr(self._t())


class _DiagramasEmVetor(Mapping):
    """VE.16 (20/12/2026): os `Diagrama3D` de uma cena feitos só quando alguém os lê (a tabela, o clique, a seleção,
    as isocurvas); a tela desenha pelos vetores da cena. Antes, cada troca de combinação na 06-LAZER da OBRA-7 criava
    16,5 mil objetos que a tela não lia. Por fora, um dicionário só de leitura com as mesmas chaves, na mesma ordem, e
    os mesmos objetos (`fazer(i)` = o `_diagrama` de antes da barra i; o feito fica guardado: duas leituras dão o mesmo
    objeto)."""
    __slots__ = ("_ids", "_indice", "_fazer", "_feitos", "_elementos")

    def __init__(self, ids: tuple, indice: dict, fazer, elementos: list) -> None:
        self._ids, self._indice, self._fazer, self._feitos = ids, indice, fazer, {}
        self._elementos = elementos         # o `elemento_id` de cada diagrama, na ordem

    def barras_do_elemento(self, elemento_id: str) -> frozenset:
        if elemento_id not in self._elementos:      # VE.26: nada escolhido (o comum), sem percorrer barra a barra
            return frozenset()
        return frozenset(b for b, e in zip(self._ids, self._elementos) if e == elemento_id)

    def __getitem__(self, chave):
        i = self._indice[chave]
        d = self._feitos.get(i)
        if d is None:
            d = self._feitos[i] = self._fazer(i)
        return d

    def __iter__(self):
        return iter(self._ids)

    def __len__(self) -> int:
        return len(self._ids)

    def na_ordem(self, chaves) -> list:
        """VE.18: as `chaves` que estão na cena, na ordem dela (a de percorrer o dicionário), sem percorrer as barras."""
        return sorted((c for c in chaves if c in self._indice), key=self._indice.__getitem__)

    def __contains__(self, chave) -> bool:
        return chave in self._indice

    def __repr__(self) -> str:
        return repr(dict(self.items()))


@dataclass
class Cena3D:
    combinacao: str
    grandeza: str
    diagramas: dict[str, Diagrama3D] = field(default_factory=dict)
    maximo: float = 0.0
    minimo: float = 0.0
    deformada_de: str = ""                    # envoltória de deslocamentos: a combinação que dá a forma desenhada
    # VE.9: os pontos de todos os diagramas em vetores, na ordem de `diagramas` (feitos pela `cena`): "diagramas" (os
    # objetos, para conferir que ninguém trocou), "m" (pontos por diagrama), "base" e "direcao" (n × 3), "valor" (n) e
    # "deslocado" (n × 3 ou None). None: só os pontos (cena montada à mão)
    vetores: dict | None = field(default=None, compare=False, repr=False)

    def barras_do_elemento(self, elemento_id: str) -> frozenset:
        """As barras dos diagramas do elemento (VE.16: sem fazer os diagramas que a cena guarda em vetores)."""
        if isinstance(self.diagramas, _DiagramasEmVetor):
            return self.diagramas.barras_do_elemento(elemento_id)
        return frozenset(b for b, d in self.diagramas.items() if d.elemento_id == elemento_id)

    def extremos(self) -> tuple[tuple[str, PontoDiagrama] | None, tuple[str, PontoDiagrama] | None]:
        todos = [(b, p) for b, d in self.diagramas.items() for p in d.pontos]
        if not todos:
            return None, None
        return max(todos, key=lambda x: x[1].valor), min(todos, key=lambda x: x[1].valor)

    def escala_automatica(self, diagonal: float, fracao: float = 0.06) -> float:
        """Escala em que o maior valor absoluto vira `fracao` da diagonal do modelo (o «zoom dos diagramas» 1×)."""
        m = max(abs(self.maximo), abs(self.minimo))
        return 0.0 if m <= 0.0 else fracao * diagonal / m


def _pontas(b: ct.BarraAnalitica, nos: dict[str, ct.NoAnalitico], offsets: dict | None = None):
    """As duas pontas (x, y, z) da barra; com os `offsets` do snapshot, as do trecho deformável (D-4282: a viga ligada à base do pilar)."""
    saida = []
    for no, off in ((nos[b.no_i], b.offset_i), (nos[b.no_j], b.offset_j)):
        v = offsets[off].vetor if offsets and off else (0.0, 0.0, 0.0)
        saida.append((no.x + v[0], no.y + v[1], no.z + v[2]))
    return saida


def tipo_da_barra(b: ct.BarraAnalitica, nos: dict[str, ct.NoAnalitico], offsets: dict | None = None) -> str:
    """Grelha: o tipo do snapshot; pórtico: pilar se a barra for vertical (mais de 45° com o plano), senão viga."""
    if b.tipo in vg.TIPO_DA_BARRA:
        return vg.TIPO_DA_BARRA[b.tipo]
    if b.tipo in ("estaca", "malha_do_bloco"):         # SE.7c e SE.3c: o pórtico com a fundação
        return "estaca"
    (xi, yi, zi), (xj, yj, zj) = _pontas(b, nos, offsets)
    dz = abs(zj - zi)
    dh = math.hypot(xj - xi, yj - yi)
    return "pilar" if dz > dh else "viga"


class _Avaliador(vg._Avaliador):
    """O do visualizador de grelha, com as seis componentes locais e as três translações globais."""

    def __init__(self, snap, resultados) -> None:
        super().__init__(snap, resultados)
        self._na_estacao: dict = {}
        self._translacoes: dict = {}

    def componente(self, c, est, k: int) -> float:
        if isinstance(c, vg.Envoltoria):
            vals = [self.componente(x, est, k) for x in c.combinacoes]
            return (max if c.modo == vg.MAXIMOS else min)(vals) if vals else 0.0
        self._valida(c)
        # IU.F7 (05/12/2026): os esforços dos casos na estação num dicionário só (sem refazer a chave (caso, estação)
        # para cada parcela de cada combinação); mesma soma, na mesma ordem
        casos = self._na_estacao.get(est)
        if casos is None:
            casos = self._na_estacao[est] = {}
        termos = []
        for caso, f in c.parcelas:
            e = casos.get(caso)
            if e is None:
                e = casos[caso] = self._caso(caso, est, False)
            termos.append(f * float(e[k]))
        return sum(termos)             # sum() e não «+=»: desde o Python 3.12 o sum() de floats é compensado

    def _esforcos_da_barra(self, caso: str, barra_id: str, ests) -> list:
        """VE.6: `_caso(caso, est, False)` nas estações de uma barra de uma vez (`cm.esforcos_nas_estacoes`, as mesmas
        contas na mesma ordem); barra que o cálculo recusa vai pelo caminho de antes, estação a estação (o mesmo erro)."""
        try:
            return cm.esforcos_nas_estacoes(self.snap, self.resultados[caso], barra_id, ests)
        except ValueError:
            return [self._caso(caso, est, False) for est in ests]

    def _encher_translacoes(self, caso: str, trechos) -> dict:
        """VE.6: as translações globais do caso em todas as estações dos `trechos` de uma vez, as mesmas de `_global`:
        os deslocamentos locais por `cm.deslocamentos_em_vetores` (as mesmas contas) e a rotação aos eixos globais com
        as três parcelas de cada eixo somadas pelo `sum()` do Python em vetor (0 + 1º termo, Neumaier nos seguintes, a
        correção no fim só se não nula e finita); barra que o cálculo na estação recusa, pela interpolação dos nós
        (`_interpolados`). Devolve {barra: (matriz k × 3, numpy)} na ordem das estações, `numpy` verdadeiro onde a
        translação de antes sairia com números do numpy (VE.11: em vetores, sem uma tupla por estação); barra com eixos
        fora de float do Python (lá o `sum()` não compensa) fica de fora, para `_global` estação a estação. Nada vai
        para a memória de `_global`, que é chaveada por estação (o hash de cada estação custava mais que a conta): quem
        chama guarda os vetores."""
        guardados = self.__dict__.setdefault("_grupos_desl", {})
        g = guardados.get(id(trechos))
        if g is None or g[0] is not trechos:     # VE.11: a mesma tupla para todos os casos (preparo guardado por ela)
            g = guardados[id(trechos)] = (trechos, tuple((b.id, ests) for b, _t, _e, _x, ests, _p in trechos if ests))
        grupos = g[1]
        if not grupos:
            return {}
        r = self.resultados[caso]
        try:
            ids, contagens, ul_todos = cm.deslocamentos_em_vetores(self.snap, r, grupos)
        except ValueError:
            return {}
        aceitos = dict(zip(ids, range(len(ids))))
        inicio = np.zeros(len(ids) + 1, dtype=np.int64)
        np.cumsum(contagens, out=inicio[1:])
        recusados = [(bid, ests) for bid, ests in grupos if bid not in aceitos]
        saida = self._interpolados_em_bloco(caso, recusados)
        eixos, linhas, contagem = [], [], []
        for bid in ids:
            eix = r.eixos[bid]
            if any(type(x) is not float for linha in eix for x in linha):
                continue
            g = aceitos[bid]
            eixos.append(eix)
            linhas.append(g)
            contagem.append((bid, contagens[g]))
        if not linhas:
            return saida
        g_np = np.array(linhas, dtype=np.intp)
        n_g = np.array(contagens, dtype=np.int64)[g_np]
        sel = np.repeat(inicio[g_np] - np.concatenate(([0], np.cumsum(n_g)[:-1])), n_g) + np.arange(int(n_g.sum()))
        ul = ul_todos[sel]
        E = np.repeat(np.array(eixos, dtype=np.float64).reshape(-1, 3, 3), n_g, axis=0)
        colunas = []
        for k in range(3):
            f_res = c_res = None
            for i in range(3):
                x = ul[:, i] * E[:, i, k]
                if f_res is None:
                    f_res, c_res = 0.0 + x, np.zeros_like(x)
                    continue
                t = f_res + x
                c_res = c_res + np.where(np.abs(f_res) >= np.abs(x), (f_res - t) + x, (x - t) + f_res)
                f_res = t
            colunas.append(np.where((c_res != 0.0) & np.isfinite(c_res), f_res + c_res, f_res))
        gs = np.stack(colunas, axis=1)
        i = 0
        for bid, n_ in contagem:
            saida[bid] = (gs[i:i + n_], False)
            i += n_
        return saida

    def _interpolados_em_bloco(self, caso: str, grupos) -> dict:
        """`_interpolados` de muitas barras de uma vez (VE.11: os núcleos e os trechos P1 da grelha da 06-LAZER eram
        milhares de contas pequenas): {barra: (matriz k × 3, numpy)}, as mesmas contas por estação; barra com
        deslocamentos dos nós de tipos misturados, pelo `_interpolados` dela."""
        saida = {}
        if not grupos:
            return saida
        r = self.resultados[caso]
        zero = (0.0,) * 6
        blocos = {True: [], False: []}            # numpy? → [(bid, ests, ui, uj, L)]
        for bid, ests in grupos:
            b = cm._barra(self.snap, bid)
            ui = r.deslocamentos.get(b.no_i, zero)
            uj = r.deslocamentos.get(b.no_j, zero)
            tres = (*ui[:3], *uj[:3])
            if all(type(x) is float for x in tres):
                blocos[False].append((bid, ests, ui, uj, cm._comprimento(self.snap, b) or 1.0))
            elif all(type(x) is np.float64 for x in tres):
                blocos[True].append((bid, ests, ui, uj, cm._comprimento(self.snap, b) or 1.0))
            # mistura de tipos (raro): fica de fora, para `_global` estação a estação (a mesma interpolação)
        for numpy_, lista in blocos.items():
            if not lista:
                continue
            n_b = np.array([len(e) for _b, e, _i, _j, _L in lista], dtype=np.int64)
            v = (np.fromiter((est.x for _b, ests, _i, _j, _L in lista for est in ests), dtype=np.float64,
                             count=int(n_b.sum()))
                 / np.repeat(np.array([L for *_r, L in lista], dtype=np.float64), n_b))
            s_ = np.where(v > 0.0, v, 0.0)
            s_ = np.where(s_ < 1.0, s_, 1.0)
            a = np.repeat(np.array([ui[:3] for _b, _e, ui, _j, _L in lista], dtype=np.float64), n_b, axis=0)
            c = np.repeat(np.array([uj[:3] for _b, _e, _i, uj, _L in lista], dtype=np.float64), n_b, axis=0)
            G = a + s_[:, None] * (c - a)
            i = 0
            for (bid, _e, _i, _j, _L), n_ in zip(lista, n_b.tolist()):
                saida[bid] = (G[i:i + n_], numpy_)
                i += n_
        return saida

    def _interpolados(self, caso: str, barra_id: str, ests) -> list:
        """O que `_global` faz na barra que o cálculo na estação recusa (a interpolação linear dos nós), nas estações
        dela de uma vez: a mesma conta (s = min(1, max(0, x/L)) e ui + s·(uj − ui)) em vetor, sem refazer em cada
        estação a tentativa recusada, a barra e o comprimento (VE.6: os núcleos do pórtico da OBRA-7 levavam 9 s na 1ª
        troca para D). Os números saem do mesmo tipo de antes (numpy quando os deslocamentos dos nós são do numpy):
        a soma dos quadrados depois depende disso."""
        r = self.resultados[caso]
        b = cm._barra(self.snap, barra_id)
        ui = r.deslocamentos.get(b.no_i, (0.0,) * 6)
        uj = r.deslocamentos.get(b.no_j, (0.0,) * 6)
        L = cm._comprimento(self.snap, b) or 1.0
        v = np.array([est.x for est in ests], dtype=np.float64) / L
        s_ = np.where(v > 0.0, v, 0.0)
        s_ = np.where(s_ < 1.0, s_, 1.0)
        a, c = np.array(ui[:3], dtype=np.float64), np.array(uj[:3], dtype=np.float64)
        G = a + s_[:, None] * (c - a)
        if all(type(x) is float for x in (*ui[:3], *uj[:3])):
            saida = [tuple(g) for g in G.tolist()]
        elif all(type(x) is np.float64 for x in (*ui[:3], *uj[:3])):
            saida = [tuple(g) for g in G]
        else:                                   # mistura (raro): a conta de antes, estação a estação
            saida = [tuple(ui[k] + s * (uj[k] - ui[k]) for k in range(3)) for s in s_.tolist()]
        return saida

    def geometria(self, chave, estrutura, eixo: int | None) -> dict:
        """VE.9: o que a cena desenha e não depende da combinação, guardado com a `estrutura`: pontos por barra ("m"),
        bases das estações (n × 3), a direção do desenho de cada barra (`_direcao_do_desenho` do eixo local `eixo`,
        "direcoes") e a de cada estação (n × 3)."""
        guardadas = self.__dict__.setdefault("_geometrias", {})
        g = guardadas.get(chave)
        if g is None or g["estrutura"] is not estrutura:
            m = np.fromiter((len(ests) for _b, _t, _e, _x, ests, _p in estrutura), dtype=np.int64, count=len(estrutura))
            base = np.array([p for *_r, pontos in estrutura for p in pontos], dtype=np.float64).reshape(-1, 3)
            laje = np.fromiter((t == "laje" for _b, t, _e, _x, _s, _p in estrutura), dtype=bool, count=len(estrutura))
            g = guardadas[chave] = {"estrutura": estrutura, "m": m, "base": base, "laje": laje}
        if eixo is None:                       # deslocamentos: a direção é a de cada translação
            return {"m": g["m"], "base": g["base"], "laje": g["laje"]}
        if ("direcoes", eixo) not in g:
            direcoes = [_direcao_do_desenho(tipo, eixos[eixo]) for _b, tipo, _e, eixos, _s, _p in estrutura]
            g[("direcoes", eixo)] = direcoes
            g[("direcao", eixo)] = np.repeat(np.array(direcoes, dtype=np.float64).reshape(-1, 3), g["m"], axis=0)
        return {"m": g["m"], "base": g["base"], "laje": g["laje"], "direcoes": g[("direcoes", eixo)],
                "direcao": g[("direcao", eixo)]}

    def fila(self, chave, estrutura):
        """VE.16: as barras da `estrutura` em listas paralelas, guardadas com ela: (ids, {id: i}, tipos, elementos,
        estações, bases, 1ª estação na fila, nº de estações). None com id repetido (o dicionário de antes ficava com a
        última: quem chama vai pelo caminho de antes)."""
        guardadas = self.__dict__.setdefault("_filas", {})
        f = guardadas.get(chave)
        if f is not None and f[0] is estrutura:
            return f[1]
        ids = tuple(b.id for b, *_r in estrutura)
        indice = {b: i for i, b in enumerate(ids)}
        fila = None
        if len(indice) == len(ids):
            m = [len(ests) for *_r, ests, _p in estrutura]
            inicio, i = [], 0
            for n in m:
                inicio.append(i)
                i += n
            fila = (ids, indice, [t for _b, t, *_r in estrutura], [e for _b, _t, e, *_r in estrutura],
                    [ests for *_r, ests, _p in estrutura], [p for *_r, p in estrutura], inicio, m)
        guardadas[chave] = (estrutura, fila)
        return fila

    # --- VE.3 (16/12/2026): a combinação em todas as estações de uma vez -------------------------------------------
    def estrutura(self, snap, divisoes, tipos, barras, direcoes, nos):
        """As barras mostradas (id, tipo, elemento, eixos, estações), as estações em fila e os pontos de cada uma:
        só geometria, guardados para as próximas cenas com o mesmo filtro (antes refeitos a cada troca de combinação:
        ~40 % da `cena` na grelha de um pavimento)."""
        chave = (divisoes, tuple(tipos), None if barras is None else frozenset(barras),
                 None if direcoes is None else frozenset(direcoes))
        guardadas = self.__dict__.setdefault("_estruturas", {})
        if chave in guardadas:
            return chave, guardadas[chave]
        algum = next(iter(self.resultados.values()), None)
        trechos = []
        offsets = {o.id: o for o in snap.offsets}
        for b in snap.barras:
            if b.tipo == "elo_rigido" or (barras is not None and b.id not in barras):
                continue
            tipo = tipo_da_barra(b, nos, offsets)
            if tipo not in tipos:
                continue
            if direcoes is not None:
                if direcao(*_pontas(b, nos, offsets)) not in direcoes:
                    continue
            eixos = algum.eixos.get(b.id) if algum is not None else None
            if eixos is None:
                continue
            el = next((o.elemento_id for o in b.origem if o.papel == "barra"),
                      b.origem[0].elemento_id if b.origem else "")
            ests = cm.estacoes(snap, b.id, divisoes)
            bases = tuple(cm.pontos_das_estacoes(snap, b.id, ests))          # VE.6: os mesmos pontos, em bloco
            trechos.append((b, tipo, el, eixos, ests, bases))
        if len(guardadas) > 16:
            guardadas.pop(next(iter(guardadas)))
        guardadas[chave] = trechos
        return chave, trechos

    def componentes(self, c, chave, trechos, k: int):
        """`componente(c, est, k)` em todas as estações dos `trechos`, na ordem deles (vetor numpy). Mesmas contas,
        valor a valor: a soma dos casos pela mesma soma compensada do `sum()` do Python (Neumaier, CPython 3.12+) e a
        envoltória pelo mesmo `max`/`min` (fica o primeiro no empate). None quando a combinação não tem parcelas (o
        `sum([])` devolve o inteiro 0: quem chama vai pelo caminho de antes)."""
        import numpy as np
        if isinstance(c, vg.Envoltoria):
            if not c.combinacoes:
                return None
            melhor = None
            for x in c.combinacoes:
                v = self.componentes(x, chave, trechos, k)
                if v is None:
                    return None
                if melhor is None:
                    melhor = v.copy()
                elif c.modo == vg.MAXIMOS:
                    melhor = np.where(v > melhor, v, melhor)
                else:
                    melhor = np.where(v < melhor, v, melhor)
            return melhor
        self._valida(c)
        if not c.parcelas:
            return None
        vetores = self.__dict__.setdefault("_vetores", {})
        rs = _nucleo_soma()
        if rs is not None:                     # VE.23: a mesma soma, numa passada, pelo núcleo compilado
            cols = [self._coluna(vetores, chave, trechos, caso, k) for caso, _f in c.parcelas]
            fatores = [f for _caso, f in c.parcelas]
            if all(type(f) is float or type(f) is int for f in fatores):
                saida = np.empty(cols[0].shape, dtype=np.float64)
                rs(cols, [float(f) for f in fatores], saida)
                return saida
        f_res = c_res = None
        for caso, f in c.parcelas:
            vc = self._coluna(vetores, chave, trechos, caso, k)
            x = f * vc
            if f_res is None:                  # o 1º termo entra como 0 + x (o `sum()` começa no inteiro 0)
                f_res, c_res = 0.0 + x, np.zeros_like(x)
                continue
            t = f_res + x
            c_res = c_res + np.where(np.abs(f_res) >= np.abs(x), (f_res - t) + x, (x - t) + f_res)
            f_res = t
        return np.where((c_res != 0.0) & np.isfinite(c_res), f_res + c_res, f_res)

    def adiantar_casos(self, snap, divisoes, tipos, barras, direcoes, k: int) -> None:
        """VE.27 (22/12/2026): os esforços (`k` ≥ 0) ou deslocamentos (k < 0) de todos os casos nas barras mostradas, na 1ª
        cena da família; `cena` só faz os das parcelas da combinação dela. Os casos fora das combinações visitadas (os de protensão) ficavam para a
        troca de combinação, que parava 60 a 70 ms neles (190 a 230 ms no notebook)."""
        g_nos = self.__dict__.get("_nos_por_id")
        nos = g_nos[1] if g_nos is not None and g_nos[0] is snap else {n.id: n for n in snap.nos}
        chave, trechos = self.estrutura(snap, divisoes, tipos, barras, direcoes, nos)
        if trechos:
            vetores = self.__dict__.setdefault("_vetores", {})
            for caso in self.resultados:
                if k < 0:
                    self.translacoes(vg.combinacao_do_caso(caso), chave, trechos)
                else:
                    self._coluna(vetores, chave, trechos, caso, k)

    def _coluna(self, vetores, chave, trechos, caso, k: int):
        """A componente `k` do `caso` em todas as estações dos `trechos` (vetor float64 contíguo), guardada."""
        import numpy as np
        vc = vetores.get((chave, caso, k))
        if vc is None:
            # VE.6: as seis componentes do caso em todas as estações numa matriz, feita uma vez por caso (as outras
            # grandezas só tiram a coluna); os esforços por barra (`_esforcos_da_barra`), sem passar estação a
            # estação pela memória chaveada por estação (o hash de cada estação custava mais que a conta)
            m = vetores.get((chave, caso, "e"))
            if m is None:
                try:                       # todas as barras do caso em vetores (`cm.esforcos_em_bloco`)
                    # VE.27: o que só depende das barras fica guardado para os outros casos
                    preparos = self.__dict__.setdefault("_preparos", {})
                    g_pr = preparos.get(chave)
                    if g_pr is None or g_pr[0] is not trechos:
                        g_pr = preparos[chave] = (trechos, [(b.id, ests) for b, _t, _e, _x, ests, _p in trechos], {})
                    m = cm.esforcos_em_bloco(self.snap, self.resultados[caso], g_pr[1], g_pr[2])
                except ValueError:         # o caminho de antes, barra a barra (o mesmo erro, se houver)
                    lista = []
                    for b, _t, _e, _x, ests, _p in trechos:
                        lista += self._esforcos_da_barra(caso, b.id, ests)
                    m = np.array([[float(x) for x in e[:6]] for e in lista], dtype=np.float64).reshape(-1, 6)
                vetores[(chave, caso, "e")] = m
            vc = vetores[(chave, caso, k)] = np.ascontiguousarray(m[:, k])
        return vc

    def translacoes(self, c, chave, trechos):
        """VE.6: `translacao(c, est)` em todas as estações dos `trechos`: (matriz n × 3, numpy) com a soma das parcelas
        na mesma ordem (sem compensação, como o «+=» de `translacao`) e, na envoltória, a de maior (menor) `math.hypot`
        em cada estação, a primeira no empate, como o `max`/`min` com `key`; e um vetor de bools, verdadeiro onde a
        translação de antes sairia com números do numpy (não float do Python): lá o `sum()` dos quadrados não compensa
        (`modulos_e_direcoes`). None sem combinações na envoltória."""
        import numpy as np
        if isinstance(c, vg.Envoltoria):
            if not c.combinacoes:
                return None
            r = self._translacoes_no_nucleo(c, chave, trechos)
            if r is not None:
                return r
            melhor = tipo = chaves = None
            for x in c.combinacoes:
                r = self.translacoes(x, chave, trechos)
                if r is None:
                    return None
                v, t = r
                k = self.modulos(x, chave, trechos)
                if melhor is None:
                    melhor, tipo, chaves = v.copy(), t.copy(), k.copy()
                    continue
                troca = k > chaves if c.modo == vg.MAXIMOS else k < chaves
                melhor[troca], tipo[troca], chaves[troca] = v[troca], t[troca], k[troca]
            return melhor, tipo
        self._valida(c)
        r = self._translacoes_no_nucleo(c, chave, trechos)
        if r is not None:
            return r
        n = self._n_estacoes(chave, trechos)
        tot = np.zeros((n, 3), dtype=np.float64)
        tipo = np.zeros(n, dtype=bool)
        for caso, f in c.parcelas:
            u, numpy_ = self._translacoes_do_caso(chave, trechos, caso)
            tot = tot + f * u
            tipo = tipo | numpy_ | (type(f) not in (float, int))
        return tot, tipo

    def _n_estacoes(self, chave, trechos) -> int:
        """VE.30: as estações dos trechos, contadas uma vez."""
        vetores = self.__dict__.setdefault("_vetores", {})
        n = vetores.get((chave, "n"))
        if n is None:
            n = vetores[(chave, "n")] = sum(len(t[4]) for t in trechos)
        return n

    def _translacoes_do_caso(self, chave, trechos, caso):
        """As translações globais do caso em todas as estações (n × 3) e onde eram números do numpy, guardadas."""
        import numpy as np
        vetores = self.__dict__.setdefault("_vetores", {})
        u = vetores.get((chave, caso, "g"))
        if u is None:
            casos_est = self._translacoes
            pedacos, tipos_ = [], []
            novos = self._encher_translacoes(caso, trechos)
            for b, _t, _e, _x, ests, _p in trechos:
                gs = novos.get(b.id)
                if gs is not None and len(gs[0]) == len(ests):
                    pedacos.append(gs[0])
                    tipos_.append(np.full(len(ests), gs[1], dtype=bool))
                    continue
                lista = []
                for est in ests:
                    casos = casos_est.get(est)
                    if casos is None:
                        casos = casos_est[est] = {}
                    g = casos.get(caso)
                    if g is None:
                        g = casos[caso] = self._global(caso, est)
                    lista.append(g)
                pedacos.append(np.asarray(lista, dtype=np.float64).reshape(-1, 3))
                tipos_.append(np.fromiter((type(g[0]) is not float for g in lista), dtype=bool, count=len(lista)))
            u = vetores[(chave, caso, "g")] = (np.concatenate(pedacos) if pedacos else np.zeros((0, 3)))
            vetores[(chave, caso, "g-numpy")] = (np.concatenate(tipos_) if tipos_ else np.zeros(0, dtype=bool))
        return u, vetores[(chave, caso, "g-numpy")]

    def _translacoes_no_nucleo(self, c, chave, trechos):
        """VE.31 (22/12/2026): `translacoes` pelo núcleo compilado, com as mesmas contas. Na envoltória, a combinação que
        vale em cada estação (a de maior ou menor módulo, que não muda) fica guardada, e só as parcelas dela são
        somadas. None: pelo numpy (sem o núcleo, envoltória de envoltórias, ou fator que não é float nem inteiro do Python)."""
        import numpy as np
        rs = _nucleo_deslocamentos()[0]
        combs = c.combinacoes if isinstance(c, vg.Envoltoria) else (c,)
        if rs is None or len(combs) > 255 or any(isinstance(x, vg.Envoltoria) for x in combs):
            return None
        if not all(type(f) in (float, int) for x in combs for _caso, f in x.parcelas):
            return None
        n = self._n_estacoes(chave, trechos)
        casos, vetores_u, tipos = {}, [], []
        for x in combs:
            self._valida(x)
            tipo = np.zeros(n, dtype=bool)
            for caso, _f in x.parcelas:
                u, numpy_ = self._translacoes_do_caso(chave, trechos, caso)
                if caso not in casos:
                    casos[caso] = len(vetores_u)
                    vetores_u.append(np.ascontiguousarray(u, dtype=np.float64))
                tipo |= numpy_
            tipos.append(tipo)
        escolha, tipo = None, tipos[0]
        if isinstance(c, vg.Envoltoria):
            guardadas = self.__dict__.setdefault("_escolhas", {})
            k = (chave, c.modo, tuple(id(x) for x in combs))
            g = guardadas.get(k)
            if g is None:
                escolha, tipo = np.zeros(n, dtype=np.uint8), tipos[0].copy()
                melhor = self.modulos(combs[0], chave, trechos).copy()
                for i, x in enumerate(combs[1:], 1):
                    m = self.modulos(x, chave, trechos)
                    troca = m > melhor if c.modo == vg.MAXIMOS else m < melhor
                    escolha[troca], tipo[troca], melhor[troca] = i, tipos[i][troca], m[troca]
                g = guardadas[k] = (combs, escolha, tipo)          # (as combinações vivas: os `id` valem)
            _c, escolha, tipo = g
        saida = np.empty((n, 3), dtype=np.float64)
        rs(vetores_u, [[(casos[caso], float(f)) for caso, f in x.parcelas] for x in combs], escolha, saida)
        return saida, tipo

    def modulos(self, c, chave, trechos):
        """`math.hypot` da translação da combinação `c` em cada estação (vetor), guardado: a chave do `max` da
        envoltória e do pico da forma da deformada."""
        import numpy as np
        guardados = self.__dict__.setdefault("_modulos", {})
        k = (chave, id(c), getattr(c, "nome", ""))
        if k not in guardados:
            t, _tipo = self.translacoes(c, chave, trechos)
            # o mesmo math.hypot por estação, pelas colunas (sem desempacotar cada linha)
            guardados[k] = (c, np.fromiter(map(math.hypot, t[:, 0].tolist(), t[:, 1].tolist(), t[:, 2].tolist()),
                                           dtype=np.float64, count=len(t)))
        return guardados[k][1]

    def translacao(self, c, est) -> tuple[float, float, float]:
        """Translação global (m). Na envoltória, a da combinação de maior módulo na estação."""
        if isinstance(c, vg.Envoltoria):
            vs = [self.translacao(x, est) for x in c.combinacoes] or [(0.0, 0.0, 0.0)]
            return (max if c.modo == vg.MAXIMOS else min)(vs, key=lambda u: math.hypot(*u))
        self._valida(c)
        tot = [0.0, 0.0, 0.0]
        casos = self._translacoes.get(est)              # IU.F7: as dos casos na estação num dicionário só
        if casos is None:
            casos = self._translacoes[est] = {}
        for caso, f in c.parcelas:
            u = casos.get(caso)
            if u is None:
                u = casos[caso] = self._global(caso, est)
            for k in range(3):
                tot[k] += f * u[k]
        return tuple(tot)

    def _global(self, caso: str, est) -> tuple[float, float, float]:
        """A translação do caso na estação, dos eixos locais (`deslocamento_na_estacao`) para os globais. Barra que o
        cálculo na estação recusa (trecho P1, girada aos eixos principais) ou sem inércia numa direção (E·I nulo: a
        grandeza D do pórtico da OBRA-7 parava com ZeroDivisionError, VE.6): interpolação linear dos nós."""
        chave = ("g", caso, est)
        if chave not in self._desl:
            r = self.resultados[caso]
            try:
                ul = self._caso(caso, est, True)
                e = r.eixos[est.barra]
                self._desl[chave] = tuple(sum(float(ul[i]) * e[i][k] for i in range(3)) for k in range(3))
            except (ValueError, ZeroDivisionError):     # VE.6: barra sem inércia numa direção (núcleo do pórtico)
                b = cm._barra(self.snap, est.barra)          # VE.6: pelo índice (o 1º com o id, como a busca)
                ui = r.deslocamentos.get(b.no_i, (0.0,) * 6)
                uj = r.deslocamentos.get(b.no_j, (0.0,) * 6)
                L = cm._comprimento(self.snap, b) or 1.0
                s = min(1.0, max(0.0, est.x / L))
                self._desl[chave] = tuple(ui[k] + s * (uj[k] - ui[k]) for k in range(3))
        return self._desl[chave]


# filtro «barras numa direção» (pedido de 27/11/2026 18h58): X, Y global, vertical (Z) ou as outras. Uma barra é da
# direção se o ângulo entre ela e o eixo global for de até TOLERANCIA_DIRECAO graus (hipótese do Estructo, D-695 item 6).
DIRECOES: dict[str, str] = {"X": "Direção X", "Y": "Direção Y", "Z": "Verticais", "outras": "Inclinadas e outras"}
TOLERANCIA_DIRECAO = 5.0


def direcao(a, b, tolerancia: float = TOLERANCIA_DIRECAO) -> str:
    """A direção da barra de `a` a `b` (pontos globais): "X", "Y", "Z" ou "outras" (o cosseno diretor com o eixo
    global, em módulo, de pelo menos cos(tolerância))."""
    d = [float(b[k]) - float(a[k]) for k in range(3)]
    n = math.sqrt(sum(x * x for x in d))
    if n == 0.0:
        return "outras"
    limite = math.cos(math.radians(tolerancia))
    for k, nome in ((2, "Z"), (0, "X"), (1, "Y")):
        if abs(d[k]) / n >= limite:
            return nome
    return "outras"


def _unitario(v) -> tuple[float, float, float]:
    n = math.sqrt(sum(x * x for x in v))
    return (0.0, 0.0, 1.0) if n == 0.0 else tuple(x / n for x in v)


def _direcao_do_desenho(tipo: str, eixo_local) -> tuple[float, float, float]:
    """Para onde o diagrama cresce. Como no TQS V26 (pedido do Eng. Rodrigo, 28/11/2026 10h30: «as linhas no diagrama
    são sempre verticais»): em viga e laje o diagrama fica no plano vertical da barra, crescendo em ±Z global (o
    sinal do eixo local do esforço; eixo local horizontal, +Z); no pilar, no eixo local (horizontal)."""
    u = _unitario(eixo_local)
    if tipo in ("pilar", "estaca"):
        return u
    return (0.0, 0.0, -1.0 if u[2] < -1e-9 else 1.0)


def avaliador(snap: ct.AnalysisSnapshot, resultados) -> _Avaliador:
    """O avaliador que guarda os esforços dos casos nas estações, para reusar entre cenas dos mesmos resultados."""
    return _Avaliador(snap, resultados)


def cena(snap: ct.AnalysisSnapshot, resultados, c, grandeza: str, divisoes: int = 4,
         tipos=("pilar", "viga", "laje"), barras: set[str] | None = None, direcoes=None,
         avaliador: "_Avaliador | None" = None) -> Cena3D:
    """Os diagramas 3D de `grandeza` nas barras dos `tipos` pedidos (e, se dado, só nas `barras`: o filtro do
    pavimento inicial e final e a cerca) e, se dadas, só nas `direcoes` (chaves de DIRECOES). `c`: combinação, caso
    (`vg.combinacao_do_caso`) ou `vg.Envoltoria`."""
    if grandeza not in GRANDEZAS:
        raise ValueError(f"grandeza desconhecida: {grandeza} (use {', '.join(GRANDEZAS)})")
    _rot, k, eixo, _fis = GRANDEZAS[grandeza]
    sc = Cena3D(c.nome, grandeza)
    # IU.F7: a tela passa o mesmo `avaliador` (de `avaliador(snap, resultados)`) a cada troca de combinação ou de
    # grandeza: os esforços dos casos nas estações já calculados não se refazem
    av = avaliador if avaliador is not None else _Avaliador(snap, resultados)
    # VE.12: os nós por id, os trechos e as bases de cada barra guardados com a estrutura (antes, refeitos a cada troca)
    g_nos = av.__dict__.get("_nos_por_id")
    if g_nos is None or g_nos[0] is not snap:
        g_nos = av.__dict__["_nos_por_id"] = (snap, {n.id: n for n in snap.nos})
    nos = g_nos[1]
    # VE.3: barras, estações e pontos guardados no avaliador (só geometria)
    chave, estrutura = av.estrutura(snap, divisoes, tipos, barras, direcoes, nos)
    guardados = av.__dict__.setdefault("_trechos", {})
    g_tr = guardados.get(chave)
    if g_tr is None or g_tr[0] is not estrutura:
        g_tr = guardados[chave] = (estrutura, [(b, tipo, el, eixos, ests) for b, tipo, el, eixos, ests, _p in estrutura],
                                   {b.id: pontos for b, _t, _e, _x, _s, pontos in estrutura})
    trechos, bases_de = list(g_tr[1]), g_tr[2]
    forma = None
    if k < 0 and isinstance(c, vg.Envoltoria) and c.combinacoes:
        # Correção de 05/12/2026 (barras tortas na deformada, captura do Eng. Rodrigo): a envoltória toma, estação a
        # estação, a combinação de maior (ou menor) |u|; desenhar essas translações juntava formas de combinações
        # diferentes na mesma barra e entre barras vizinhas (degraus, zigue-zagues, pilares tortos). Os valores e as
        # cores continuam os da envoltória; a FORMA desenhada é a deformada de uma combinação só, a que governa a cena
        # (a de maior |u| em algum ponto nos máximos; a de menor |u| máximo nos mínimos). Hipótese de apresentação do
        # Estructo (D-695: o docs.tqs não diz como o TQS desenha a envoltória de deslocamentos).
        def pico(x):
            if estrutura and isinstance(x, cm.CombinacaoAnalise):      # VE.6: os módulos guardados por combinação
                m = av.modulos(x, chave, estrutura)
                return float(m.max()) if m.size and not np.isnan(m).any() else max(m.tolist(), default=0.0)
            return max((math.hypot(*av.translacao(x, est)) for _b, _t, _e, _x, ests in trechos for est in ests),
                       default=0.0)
        forma = (max if c.modo == vg.MAXIMOS else min)(c.combinacoes, key=pico)
        sc.deformada_de = forma.nome
    r_todos = av.translacoes(c, chave, estrutura) if k < 0 and estrutura else None
    if r_todos is not None:
        # VE.6: os deslocamentos de todas as estações de uma vez, com as contas de antes: |u| = raiz da soma dos três
        # quadrados pelo `sum()` do Python (compensada, Neumaier, quando os números são float do Python; soma simples
        # quando são do numpy, que o `sum()` não compensa) e a direção u/|u| (0, 0, 1 no nulo)
        u_todos, numpy_ = r_todos
        rs = _nucleo_deslocamentos()[1]
        if rs is not None:                     # VE.31: as mesmas contas, numa passada, pelo núcleo compilado
            modulo, direcao_ = np.empty(len(u_todos), dtype=np.float64), np.empty((len(u_todos), 3), dtype=np.float64)
            rs(u_todos, numpy_.view(np.uint8), modulo, direcao_)
        else:
            q = u_todos * u_todos
            f_res, c_res = 0.0 + q[:, 0], np.zeros(len(q))
            for j in (1, 2):
                x = q[:, j]
                t = f_res + x
                c_res = c_res + np.where(np.abs(f_res) >= np.abs(x), (f_res - t) + x, (x - t) + f_res)
                f_res = t
            soma = np.where((c_res != 0.0) & np.isfinite(c_res) & ~numpy_, f_res + c_res, f_res)
            modulo = np.sqrt(soma)
            nulo = modulo == 0.0
            direcao_ = np.where(nulo[:, None], np.array([[0.0, 0.0, 1.0]]), u_todos / np.where(nulo, 1.0, modulo)[:, None])
        desl_todos = av.translacoes(forma, chave, estrutura)[0] if forma is not None else None
        geo = av.geometria(chave, estrutura, None)
        fila = av.fila(chave, estrutura)
        if fila is not None:
            ids, indice, tipos_, els, ests_, bases_, inicio, m = fila

            def fazer(j):
                return _diagrama(ids[j], tipos_[j], els[j], _PontosEmVetor(m[j], _pontos_de_deslocamentos(
                    ests_[j], bases_[j], modulo, direcao_, desl_todos, inicio[j], m[j])))
            sc.diagramas = _DiagramasEmVetor(ids, indice, fazer, els)
        else:
            i = 0
            for b, tipo, el, eixos, ests in trechos:
                n = len(ests)
                sc.diagramas[b.id] = _diagrama(b.id, tipo, el, _PontosEmVetor(n, _pontos_de_deslocamentos(
                    ests, bases_de[b.id], modulo, direcao_, desl_todos, i, n)))
                i += n
        sc.vetores = {"diagramas": sc.diagramas, "m": geo["m"], "base": geo["base"], "laje": geo["laje"],
                      "direcao": direcao_, "valor": modulo, "deslocado": desl_todos}
        trechos = []
    valores = av.componentes(c, chave, estrutura, k) if k >= 0 and estrutura else None
    if valores is not None:
        # VE.3: os valores de todas as estações de uma vez (idênticos aos de `componente`, estação a estação). VE.9: os
        # pontos ficam por fazer (`_PontosEmVetor`, com os mesmos números) e a tela desenha pelos vetores
        geo = av.geometria(chave, estrutura, eixo)
        fila = av.fila(chave, estrutura)
        if fila is not None:
            # VE.16: os diagramas só quando lidos (`_DiagramasEmVetor`), com os mesmos números
            ids, indice, tipos_, els, ests_, bases_, inicio, m = fila
            direcoes_ = geo["direcoes"]

            def fazer(j):
                return _diagrama(ids[j], tipos_[j], els[j], _PontosEmVetor(m[j], _pontos_de_valores(
                    ests_[j], bases_[j], valores, inicio[j], m[j], direcoes_[j])))
            sc.diagramas = _DiagramasEmVetor(ids, indice, fazer, els)
        else:
            i = 0
            diagramas = sc.diagramas
            for (b, tipo, el, eixos, ests), d in zip(trechos, geo["direcoes"]):
                n = len(ests)
                diagramas[b.id] = _diagrama(b.id, tipo, el, _PontosEmVetor(n, _pontos_de_valores(
                    ests, bases_de[b.id], valores, i, n, d)))
                i += n
        sc.vetores = {"diagramas": sc.diagramas, "m": geo["m"], "base": geo["base"], "laje": geo["laje"],
                      "direcao": geo["direcao"], "valor": valores, "deslocado": None}
        trechos = []
    for b, tipo, el, eixos, ests in trechos:
        pts = []
        for est, base in zip(ests, bases_de[b.id]):
            if k < 0:
                u = av.translacao(c, est)
                desl = tuple(av.translacao(forma, est)) if forma is not None else None
                pts.append(PontoDiagrama(est.x, base, math.sqrt(sum(x * x for x in u)), _unitario(u), desl))
            else:
                pts.append(PontoDiagrama(est.x, base, av.componente(c, est, k), _direcao_do_desenho(tipo, eixos[eixo])))
        sc.diagramas[b.id] = Diagrama3D(b.id, tipo, el, tuple(pts))
    v = sc.vetores["valor"] if sc.vetores is not None else None
    if v is not None and not np.isnan(v).any():
        # VE.9: o `max`/`min` do Python é o primeiro maior (menor) valor, como o argmax/argmin sem NaN
        sc.maximo, sc.minimo = (float(v[int(np.argmax(v))]), float(v[int(np.argmin(v))])) if v.size else (0.0, 0.0)
        return sc
    vals = [p.valor for d in sc.diagramas.values() for p in d.pontos]
    sc.maximo, sc.minimo = (max(vals), min(vals)) if vals else (0.0, 0.0)
    return sc


def _pontos_de_valores(ests, bases, valores, i: int, n: int, d):
    """Os pontos de um diagrama de esforço, quando pedidos: os mesmos de antes (VE.3), valores do vetor da cena."""
    def fazer():
        return (PontoDiagrama(est.x, base, v, d) for est, base, v in zip(ests, bases, valores[i:i + n].tolist()))
    return fazer


def _pontos_de_deslocamentos(ests, bases, modulo, direcao_, desl, i: int, n: int):
    """Os pontos de um diagrama de deslocamento, quando pedidos: os mesmos de antes (VE.6)."""
    def fazer():
        dl = [tuple(x) for x in desl[i:i + n].tolist()] if desl is not None else None
        return (PontoDiagrama(est.x, base, m, tuple(dd), dl[j] if dl else None)
                for j, (est, base, m, dd) in enumerate(zip(ests, bases, modulo[i:i + n].tolist(),
                                                           direcao_[i:i + n].tolist())))
    return fazer


def barras_entre_pavimentos(snap: ct.AnalysisSnapshot, z_inicial: float, z_final: float,
                            tolerancia: float = 0.01) -> set[str]:
    """As barras com as duas pontas entre as cotas (m) do pavimento inicial e do final, inclusive: o filtro «Piso
    inicial / Piso final» do TQS. Um lance de pilar entra se estiver entre os dois pisos."""
    z0, z1 = min(z_inicial, z_final) - tolerancia, max(z_inicial, z_final) + tolerancia
    nos = {n.id: n for n in snap.nos}
    return {b.id for b in snap.barras if z0 <= nos[b.no_i].z <= z1 and z0 <= nos[b.no_j].z <= z1}


# Paleta do visualizador de esforços do TQS V26, medida na legenda da captura «43-portico-elu2-myz-gradiente»
# (Mod-Padrão, 28/11/2026). A cor depende do valor normalizado POR SINAL: positivo ÷ máximo, negativo ÷ |mínimo|
# (o zero fica sempre entre o verde e o azul-petróleo, seja qual for a assimetria). (limite inferior, RGB 0–255)
PALETA_TQS = ((0.85, (143, 17, 41)), (0.70, (143, 19, 19)), (0.55, (142, 54, 18)), (0.42, (141, 106, 16)),
              (0.27, (142, 129, 17)), (0.12, (54, 142, 19)), (0.0, (15, 144, 44)), (-0.20, (16, 120, 143)),
              (-0.45, (16, 73, 142)), (-0.60, (14, 25, 141)), (-0.75, (16, 23, 140)), (-0.90, (15, 20, 140)),
              (float("-inf"), (16, 18, 139)))
N_FAIXAS = 14                 # faixas da legenda do TQS (15 rótulos nas divisas)
BRILHO_CENA = 240             # na cena o TQS acende a cor da faixa: o maior canal vai a 240
# Barra de laje sem esforço (malha da grelha): azul-ardósia escuro (pedidos de 28/11 10h32 e 11h00). Ajustado lado a
# lado com a captura 01 do TQS V26 (grelha My) e a do Eng. Rodrigo: linhas da malha com cor dominante
# ~(48–64, 96, 144) e média ~(50, 117, 147); no Estructo, malha a 1,5 px, (66, 100, 138) dá dominante
# (48, 96–112, 144) e média (52, 112, 161).
COR_ZERO_LAJE = (66 / 255, 100 / 255, 138 / 255)


def normalizado_por_sinal(valor: float, minimo: float, maximo: float) -> float:
    """Valor em −1…1: positivo dividido pelo máximo, negativo pelo |mínimo| (0 quando o lado não existe)."""
    if valor >= 0.0:
        return min(1.0, valor / maximo) if maximo > 0.0 else 0.0
    return max(-1.0, valor / -minimo) if minimo < 0.0 else 0.0


def cor_da_paleta(s: float) -> tuple[float, float, float]:
    """Cor (0–1) da legenda do TQS para o valor normalizado por sinal `s`."""
    for limite, rgb in PALETA_TQS:
        if s >= limite:
            return tuple(c / 255.0 for c in rgb)
    return tuple(c / 255.0 for c in PALETA_TQS[-1][1])


@dataclass(frozen=True)
class LegendaTQS:
    """Legenda em faixas como a do TQS: `rotulos` do máximo ao mínimo (N_FAIXAS + 1, nas divisas) e a cor de cada
    faixa, na ordem dos rótulos (a de cima é a do máximo)."""
    rotulos: tuple[float, ...]
    cores: tuple[tuple[float, float, float], ...]
    minimo: float
    maximo: float

    def faixa(self, valor: float) -> int:
        """Índice da faixa (0 = a do máximo) que contém o valor."""
        if self.maximo <= self.minimo:
            return N_FAIXAS - 1
        passo = (self.maximo - self.minimo) / N_FAIXAS
        return min(N_FAIXAS - 1, max(0, int((self.maximo - valor) / passo)))


def legenda_tqs(minimo: float, maximo: float) -> LegendaTQS:
    """As 14 faixas lineares entre o máximo e o mínimo; cada faixa tem a cor do seu valor médio na paleta do TQS.
    Faixa nula (máximo = mínimo): todas na cor do zero."""
    if maximo <= minimo:
        return LegendaTQS((maximo,) * (N_FAIXAS + 1), (cor_da_paleta(0.0),) * N_FAIXAS, minimo, maximo)
    passo = (maximo - minimo) / N_FAIXAS
    rotulos = tuple(maximo - k * passo for k in range(N_FAIXAS + 1))
    cores = tuple(cor_da_paleta(normalizado_por_sinal(maximo - (k + 0.5) * passo, minimo, maximo))
                  for k in range(N_FAIXAS))
    return LegendaTQS(rotulos, cores, minimo, maximo)


def acender(rgb: tuple[float, float, float]) -> tuple[float, float, float]:
    """A cor da faixa como o TQS a pinta na cena: mesma matiz, o maior canal em BRILHO_CENA."""
    m = max(rgb)
    k = (BRILHO_CENA / 255.0) / m if m > 0 else 1.0
    return tuple(min(1.0, c * k) for c in rgb)


def cor_tqs(valor: float, minimo: float, maximo: float, legenda: LegendaTQS | None = None,
            laje: bool = False) -> tuple[float, float, float]:
    """Cor do valor no diagrama 3D. A legenda do TQS é em degraus, mas na cena a cor corre contínua: barras quase
    nulas de viga e pilar saem verde-água (0, 240, 176 na captura 43), entre o verde e o azul-petróleo das faixas
    vizinhas, e os diagramas das vigas na captura 01 passam do amarelo ao verde sem degrau. Interpolação linear entre
    os centros das faixas, com as cores acesas; fora dos centros extremos vale a cor da faixa da ponta.
    `laje`: barras de laje da grelha. No TQS a malha sem esforço é azul-ardósia escuro, enquanto as vigas quase nulas
    da mesma tela são verde-água vivo (captura 01 e a do Eng. Rodrigo de 28/11 10h32): o zero vai ancorado em
    COR_ZERO_LAJE e a cor corre dele até os centros das faixas vizinhas."""
    leg = legenda or legenda_tqs(minimo, maximo)
    if leg.maximo <= leg.minimo:
        return COR_ZERO_LAJE if laje else acender(leg.cores[0])
    passo = (leg.maximo - leg.minimo) / N_FAIXAS
    ancoras = [(float(k), acender(c)) for k, c in enumerate(leg.cores)]    # x = 0 no centro da faixa do máximo
    if laje and leg.minimo < 0.0 < leg.maximo:
        ancoras.append((leg.maximo / passo - 0.5, COR_ZERO_LAJE))
        ancoras.sort(key=lambda a: a[0])
    x = (leg.maximo - valor) / passo - 0.5
    if x <= ancoras[0][0]:
        return ancoras[0][1]
    for (xa, a), (xb, b) in zip(ancoras, ancoras[1:]):
        if x <= xb:
            f = (x - xa) / (xb - xa) if xb > xa else 1.0
            return tuple(ca + f * (cb - ca) for ca, cb in zip(a, b))
    return ancoras[-1][1]


def cores_tqs(valores, minimo: float, maximo: float, legenda: LegendaTQS | None = None, laje=False,
              fator: float | None = None, repetir: int = 1, em_bytes: bool = False, saida_rgba=None):
    """VE.1 (16/12/2026): `cor_tqs` de muitos valores de uma vez (matriz n × 3, numpy), com as mesmas contas na mesma
    ordem, valor a valor: o resultado é IDÊNTICO ao de `cor_tqs` (teste `test_cores_tqs_igual_a_cor_tqs`). `laje`:
    um bool para todos ou um vetor de bools, um por valor. No visualizador, a grelha de um pavimento tem dezenas de
    milhares de pontos; ponto a ponto, a cor levava 70 % da troca de combinação (acender as 14 âncoras a cada ponto).

    VE.12 (16/12/2026, 280 mil hachuras na 06-LAZER da OBRA-7): uma passada só para barras e lajes. O segmento é o do
    laço de `cor_tqs` (o 1º (a, b) com x <= xb: b = nº de âncoras < x, que na escala da laje é o das barras mais 1 se
    a âncora do zero < x); as grandezas de cada segmento (xa, xb − xa, ca, cb − ca) numa tabela pequena lida pelo
    índice (`take`); abaixo da 1ª âncora e acima da última (ou NaN), linhas com a cor da ponta e f = 0 (ca + 0·0 = ca).
    As mesmas contas de antes em cada valor (dx > 0 ⇔ xb > xa em float, sem estouro).

    VE.19 (21/12/2026): `fator` multiplica as cores no fim (a hachura escurecida: `cor * fator`) e `repetir` repete
    cada linha (as duas pontas da hachura, `np.repeat(..., axis=0)`); com o núcleo compilado (`estructo_nucleo.
    cores_tqs`) tudo numa passada só, com as mesmas contas em cada valor (igual bit a bit,
    tests/test_cores_tqs_nucleo_ve19.py); sem ele, as contas em numpy abaixo.

    VE.21 (22/12/2026): `em_bytes` devolve as cores já nos bytes (uint8) que o VTK faria delas ao desenhar
    (`bytes_do_vtk`); o núcleo grava os bytes direto, na mesma passada (tests/test_cores_bytes_ve21.py).

    VE.28 (22/12/2026): `saida_rgba` (n·repetir × 4, uint8, contíguo) recebe os mesmos bytes com a opacidade 255 na 4ª
    coluna, o formato em que o VTK usa o vetor como está, e é devolvido (tests/test_ve28_dados_na_placa.py)."""
    if saida_rgba is not None:
        em_bytes = True
    import numpy as np
    v = np.asarray(valores, dtype=np.float64).reshape(-1)
    lajes = np.broadcast_to(np.asarray(laje, dtype=bool), v.shape)
    leg = legenda or legenda_tqs(minimo, maximo)
    if leg.maximo <= leg.minimo:
        saida = np.empty((v.size, 3), dtype=np.float64)
        saida[:] = acender(leg.cores[0])
        saida[lajes] = COR_ZERO_LAJE
        saida = _fator_repetir(saida, fator, repetir)
        return _em_rgba(bytes_do_vtk(saida) if em_bytes else saida, saida_rgba)
    passo = (leg.maximo - leg.minimo) / N_FAIXAS
    base = [(float(k), acender(c)) for k, c in enumerate(leg.cores)]
    escalas = [base]
    com_zero = leg.minimo < 0.0 < leg.maximo and bool(lajes.any())
    if com_zero:
        z = leg.maximo / passo - 0.5
        escalas.append(sorted([*base, (z, COR_ZERO_LAJE)], key=lambda a: a[0]))
    xa_t, dx_t, ca_t, dc_t, pontas = [], [], [], [], []
    for ancoras in escalas:
        xs = np.array([a[0] for a in ancoras], dtype=np.float64)
        cs = np.array([a[1] for a in ancoras], dtype=np.float64)
        desl = sum(len(t) for t in xa_t)
        pontas.append((desl, desl + len(xs), xs[0], xs[-1]))
        xa_t.append(np.concatenate([[0.0], xs[:-1], [0.0]]))
        dx_t.append(np.concatenate([[0.0], xs[1:] - xs[:-1], [0.0]]))
        ca_t.append(np.concatenate([cs[:1], cs[:-1], cs[-1:]]))
        dc_t.append(np.concatenate([np.zeros((1, 3)), cs[1:] - cs[:-1], np.zeros((1, 3))]))
    xa_t, dx_t, ca_t, dc_t = (np.concatenate(t) for t in (xa_t, dx_t, ca_t, dc_t))
    rs = _nucleo_cores()
    if rs is not None:
        pos_t = (dx_t > 0.0).view(np.uint8)
        div_t = np.where(dx_t != 0.0, dx_t, 1.0)
        um = np.ndim(laje) == 0
        lj = np.zeros(0, dtype=np.uint8) if um else np.ascontiguousarray(lajes).view(np.uint8)
        e = pontas[1] if com_zero else pontas[0]
        args = (np.ascontiguousarray(v), lj, bool(laje) if um else False, float(leg.maximo), float(passo), len(base),
                com_zero, float(z) if com_zero else 0.0, pontas[0], e, xa_t, div_t, pos_t, np.ascontiguousarray(ca_t),
                np.ascontiguousarray(dc_t), None if fator is None else float(fator), repetir)
        if saida_rgba is not None:
            try:
                rs(*args, saida_rgba)
                return saida_rgba
            except (BufferError, TypeError, ValueError):     # núcleo anterior ao VE.28: só RGB
                pass
        if em_bytes:
            saida = np.empty((v.size * repetir, 3), dtype=np.uint8)
            try:
                rs(*args, saida)
                return _em_rgba(saida, saida_rgba)
            except (BufferError, TypeError, ValueError):     # núcleo anterior ao VE.21: só float64
                pass
        saida = np.empty((v.size * repetir, 3), dtype=np.float64)
        rs(*args, saida)
        return _em_rgba(bytes_do_vtk(saida) if em_bytes else saida, saida_rgba)
    x = (leg.maximo - v) / passo - 0.5
    # nº de âncoras das barras < x. VE.18 (21/12/2026): as âncoras das barras são os inteiros 0..N−1, então a
    # contagem é ceil(x) limitado a [0, N] (o searchsorted de antes, sem a busca); NaN vai para N, como lá
    seg = np.ceil(x)
    np.clip(seg, 0.0, float(len(base)), out=seg)
    seg[np.isnan(seg)] = len(base)
    seg = seg.astype(np.int64)
    d0, d1, p0, p1 = pontas[0]
    if com_zero:
        laje_ = np.asarray(lajes)
        seg += laje_ & (z < x)                               # a âncora do zero, na escala da laje
        e0, e1, q0, q1 = pontas[1]
        n_seg = np.where(laje_, e1 - e0 - 1, d1 - d0 - 1)
        np.clip(seg, 1, n_seg, out=seg)
        baixo = x <= np.where(laje_, q0, p0)
        alto = (x > np.where(laje_, q1, p1)) | np.isnan(x)
        seg[baixo] = 0
        seg[alto] = n_seg[alto] + 1
        seg += np.where(laje_, e0, d0)
    else:
        n_seg = d1 - d0 - 1
        np.clip(seg, 1, n_seg, out=seg)
        baixo = x <= p0
        alto = (x > p1) | np.isnan(x)
        seg[baixo] = 0
        seg[alto] = n_seg + 1
    pos_t = dx_t > 0.0
    div_t = np.where(dx_t != 0.0, dx_t, 1.0)
    # f nas pontas = 0 (a cor da ponta); nos segmentos de largura nula (âncora repetida) = 1, como antes
    f = np.where(pos_t.take(seg), (x - xa_t.take(seg)) / div_t.take(seg), 1.0)
    f[baixo | alto] = 0.0
    # `take` pelas linhas: a mesma leitura da tabela que o índice com vetor, ~2× mais rápida em n × 3
    # VE.18: ca + f·dc no lugar (a soma e o produto comutam bit a bit)
    saida = np.take(dc_t, seg, axis=0)
    saida *= f[:, None]
    saida += np.take(ca_t, seg, axis=0)
    saida = _fator_repetir(saida, fator, repetir)
    return _em_rgba(bytes_do_vtk(saida) if em_bytes else saida, saida_rgba)


def bytes_do_vtk(cores):
    """VE.21 (22/12/2026): os bytes (uint8) que o VTK faz de cores em ponto flutuante de 0 a 1 ao desenhar com
    `SetColorModeToDirectScalars` (VTK 9.5, `vtkScalarsToColors::ColorToUChar(double)`: (t·255 + 0,5) truncado):
    entregues já em bytes, a placa recebe as mesmas cores. Vale para t em [0, 1], onde ficam as cores da legenda."""
    import numpy as np
    c = np.multiply(cores, 255.0, dtype=np.float64)
    c += 0.5
    return c.astype(np.uint8)


def _em_rgba(cores, rgba):
    """VE.28: as cores (n × 3, bytes) em `rgba` (n × 4, opacas), ou como estão sem ele."""
    if rgba is None:
        return cores
    rgba[:, :3] = cores
    rgba[:, 3] = 255
    return rgba


def _fator_repetir(saida, fator, repetir):
    """VE.19: `saida * fator` (no lugar: `saida` é nova) e cada linha `repetir` vezes, como na hachura antes."""
    import numpy as np
    if fator is not None:
        saida *= fator
    return np.repeat(saida, repetir, axis=0) if repetir != 1 else saida


_NUCLEO_CORES: list = []
_NUCLEO_SOMA: list = []
_NUCLEO_DESLOCAMENTOS: list = []


def _nucleo_deslocamentos() -> tuple:
    """VE.31: (`soma_deslocamentos`, `modulo_direcao`) do núcleo compilado; None no lugar da que faltar."""
    if not _NUCLEO_DESLOCAMENTOS:
        from estructo.geometria import nucleo
        m = nucleo.modulo()
        _NUCLEO_DESLOCAMENTOS.append((getattr(m, "soma_deslocamentos", None), getattr(m, "modulo_direcao", None)))
    return _NUCLEO_DESLOCAMENTOS[0]


def _nucleo_soma():
    """VE.23: `estructo_nucleo.soma_combinacao`, ou None (sem o núcleo, núcleo antigo sem ela, ou `ESTRUCTO_NUCLEO=python`)."""
    if not _NUCLEO_SOMA:
        from estructo.geometria import nucleo
        _NUCLEO_SOMA.append(getattr(nucleo.modulo(), "soma_combinacao", None))
    return _NUCLEO_SOMA[0]


def _nucleo_cores():
    """VE.19: `estructo_nucleo.cores_tqs`, ou None (sem o núcleo, núcleo antigo sem ela, ou `ESTRUCTO_NUCLEO=python`)."""
    if not _NUCLEO_CORES:
        from estructo.geometria import nucleo
        _NUCLEO_CORES.append(getattr(nucleo.modulo(), "cores_tqs", None))
    return _NUCLEO_CORES[0]


def cores_escala(nome: str, valores, minimo: float, maximo: float, legenda: LegendaTQS | None = None, laje=False):
    """`cor_escala` de muitos valores (n × 3): a «TQS» pela `cores_tqs` (com `laje`), as outras valor a valor (são
    poucas contas). Idêntico a `cor_escala`/`cor_tqs` valor a valor."""
    import numpy as np
    if nome == "tqs" or nome not in ESCALAS:
        return cores_tqs(valores, minimo, maximo, legenda, laje)
    v = np.asarray(valores, dtype=np.float64).reshape(-1)
    return np.array([cor_na_escala(nome, posicao_na_escala(nome, float(x), minimo, maximo)) for x in v],
                    dtype=np.float64).reshape(-1, 3)


# --- outras escalas de cores (pedido do Eng. Rodrigo, 28/11/2026: «Adicione outros estilos de visualização das curvas
# (escalas de cores)»). A «TQS» continua a padrão (legenda em 14 faixas, cor contínua na cena, `cor_tqs`); as demais
# correm contínuas entre as paradas abaixo, do mínimo (t = 0) ao máximo (t = 1), com a mesma legenda em 14 faixas e as
# mesmas isolinhas. Paradas em RGB 0–255: viridis e inferno são as escalas perceptualmente uniformes do matplotlib
# (domínio público, CC0), em 5 paradas; a divergente é azul–branco–vermelho com o branco no zero (normalizada por sinal,
# como a do TQS), para ler subida e descida.
ESCALAS: dict[str, tuple[str, tuple[tuple[int, int, int], ...] | None]] = {
    "tqs": ("TQS", None),
    "arco_iris": ("Arco-íris", ((0, 0, 255), (0, 255, 255), (0, 255, 0), (255, 255, 0), (255, 0, 0))),
    "viridis": ("Viridis", ((68, 1, 84), (59, 82, 139), (33, 145, 140), (94, 201, 98), (253, 231, 37))),
    "termica": ("Térmica", ((0, 0, 4), (87, 16, 110), (188, 55, 84), (249, 142, 9), (252, 255, 164))),
    "divergente": ("Divergente", ((33, 102, 172), (103, 169, 207), (247, 247, 247), (239, 138, 98), (178, 24, 43))),
    "cinza": ("Cinza", ((30, 30, 30), (235, 235, 235))),
}
ESCALA_PADRAO = "tqs"
# isolinhas: escuras nas escalas claras; claras nas que começam no escuro (viridis, térmica, cinza), para não sumirem
COR_ISOLINHA = {"viridis": (0.85, 0.85, 0.85), "termica": (0.85, 0.85, 0.85), "cinza": (0.95, 0.75, 0.2)}
COR_ISOLINHA_PADRAO = (0.08, 0.08, 0.08)


def posicao_na_escala(nome: str, valor: float, minimo: float, maximo: float) -> float:
    """t em 0…1: linear do mínimo ao máximo; na divergente, o zero no meio (normalizado por sinal)."""
    if nome == "divergente":
        return (normalizado_por_sinal(valor, minimo, maximo) + 1.0) / 2.0
    if maximo <= minimo:
        return 0.5
    return min(1.0, max(0.0, (valor - minimo) / (maximo - minimo)))


def cor_na_escala(nome: str, t: float) -> tuple[float, float, float]:
    """Cor (0–1) em t, interpolada linearmente entre as paradas igualmente espaçadas da escala."""
    paradas = ESCALAS[nome][1]
    if not paradas:
        raise ValueError(f"a escala {nome} não tem paradas (use `cor_tqs`)")
    t = min(1.0, max(0.0, t)) * (len(paradas) - 1)
    k = min(int(t), len(paradas) - 2)
    f = t - k
    return tuple((a + f * (b - a)) / 255.0 for a, b in zip(paradas[k], paradas[k + 1]))


def cor_escala(nome: str, valor: float, minimo: float, maximo: float,
               legenda: LegendaTQS | None = None) -> tuple[float, float, float]:
    """A cor do valor na cena, na escala escolhida (a «TQS» é a `cor_tqs`)."""
    if nome == "tqs" or nome not in ESCALAS:
        return cor_tqs(valor, minimo, maximo, legenda)
    return cor_na_escala(nome, posicao_na_escala(nome, valor, minimo, maximo))


def legenda_escala(nome: str, minimo: float, maximo: float) -> LegendaTQS:
    """As 14 faixas da legenda (mesmos rótulos da do TQS); cada faixa com a cor do seu valor médio na escala."""
    if nome == "tqs" or nome not in ESCALAS:
        return legenda_tqs(minimo, maximo)
    base = legenda_tqs(minimo, maximo)
    if maximo <= minimo:
        return LegendaTQS(base.rotulos, (cor_escala(nome, maximo, minimo, maximo),) * N_FAIXAS, minimo, maximo)
    passo = (maximo - minimo) / N_FAIXAS
    cores = tuple(cor_escala(nome, maximo - (k + 0.5) * passo, minimo, maximo) for k in range(N_FAIXAS))
    return LegendaTQS(base.rotulos, cores, minimo, maximo)


# --- isocurvas nas lajes (TQS V26, captura 04: «Mostrar isocurvas» no visualizador da grelha) ---------------------------
def campo_das_lajes(c: Cena3D, casas: int = 4) -> tuple[list[tuple[float, float, float, float]], list[tuple[int, int, int]]]:
    """O campo do resultado nas lajes para as isocurvas: (nós (x, y, z, valor), triângulos).

    HIPÓTESE (D-728): o valor no nó da grelha é a média dos valores das pontas das barras de laje da cena que chegam a
    ele (com o filtro de direção do visualizador, só as de X ou só as de Y). Os triângulos são os de Delaunay em planta
    dos nós de cada cota, guardados os de três arestas sobre barras de laje e os de duas cuja terceira aresta é a
    diagonal de um quadrilátero da malha (o canto oposto existe, ligado por barras): cada quadrado vira dois triângulos e
    as aberturas, as reentrâncias e o lado de fora da laje ficam de fora. Interpolação linear no triângulo: a isocurva de um campo linear sai reta, no lugar exato."""
    def chave(p):
        return tuple(round(float(q), casas) for q in p)
    soma: dict[tuple, list[float]] = {}
    arestas: set[frozenset] = set()
    for d in c.diagramas.values():
        if d.tipo != "laje" or len(d.pontos) < 2:
            continue
        a, b = d.pontos[0], d.pontos[-1]
        ka, kb = chave(a.base), chave(b.base)
        for k, p in ((ka, a), (kb, b)):
            s = soma.setdefault(k, [0.0, 0])
            s[0] += p.valor
            s[1] += 1
        if ka != kb:
            arestas.add(frozenset((ka, kb)))
    vizinhos: dict[tuple, set] = {}
    for e in arestas:
        a, b = tuple(e)
        vizinhos.setdefault(a, set()).add(b)
        vizinhos.setdefault(b, set()).add(a)
    chaves = sorted(soma)
    nos = [(k[0], k[1], k[2], soma[k][0] / soma[k][1]) for k in chaves]
    indice = {k: i for i, k in enumerate(chaves)}
    tri: list[tuple[int, int, int]] = []
    por_cota: dict[float, list[tuple]] = {}
    for k in chaves:
        por_cota.setdefault(k[2], []).append(k)
    from scipy.spatial import Delaunay
    for ks in por_cota.values():
        if len(ks) < 3:
            continue
        try:
            dl = Delaunay([(k[0], k[1]) for k in ks])
        except Exception:                      # pontos colineares: sem área, sem isocurva
            continue
        for s in dl.simplices:
            v = [ks[int(i)] for i in s]
            livres = [i for i in range(3) if frozenset((v[i], v[(i + 1) % 3])) not in arestas]
            if len(livres) == 1:
                # a aresta livre tem de ser a diagonal de um quadrilátero da malha: o canto oposto ao terceiro
                # vértice existe (ligado por barras às duas pontas); na reentrância ele falta
                p, q = v[livres[0]], v[(livres[0] + 1) % 3]
                r = v[(livres[0] + 2) % 3]
                if not (vizinhos.get(p, set()) & vizinhos.get(q, set())) - {r}:
                    continue
            elif livres:
                continue
            tri.append(tuple(indice[q] for q in v))
    return nos, tri
