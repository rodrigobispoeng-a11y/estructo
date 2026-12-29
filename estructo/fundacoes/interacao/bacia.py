"""SE.8b e SE.10: a bacia de recalques do edifício inteiro (blocos sobre estacas, sapatas, tubulões e radier) com os esforços do modelo conjunto. Sem Qt.

Terreno: em cada ponto de uma malha sobre o retângulo que envolve as fundações (31 × 31, até 61 × 61 nas plantas grandes), a soma do recalque que cada estaca causa com a carga
da combinação, pela equação de Mindlin com o artifício de Steinbrenner (`Fonte.recalques_ao_longe`), primeiro pelo atrito e o resto pela ponta,
como nas molas (D-2796). O plano é o da cota média das pontas. A estaca tracionada não levanta as vizinhas, como nas molas (D-2795).

Pilares: o recalque do bloco rígido no eixo do pilar, com as molas do modelo; ele soma ao do terreno o encurtamento do fuste e o efeito dos fatores
das molas. A distorção angular entre vizinhos é a dessa mesma combinação e do mesmo modelo, contra o critério `fundacoes_distorcao_limite`.

Sapatas (SE.10, D-2860): somam no terreno o que cada base causa no fundo dela (`bases.bacia`). Entre os tipos, o bloco recebe o recalque que as
bases causam na cota das pontas dele, e a base, o que as estacas causam na cota dela. O radier entra com o recalque dos nós dele no modelo mais o que as
outras fundações causam nele, e recalca as outras (SE.10c, `radier_vizinhas`, D-2862). Os fatores das molas dividem o recalque das bases. A distorção e a diferença são entre os pilares vizinhos do edifício todo, de
qualquer tipo de fundação, sem descontar a inclinação do conjunto.

Tubulões (SE.10b, D-2864): entram como as sapatas, com a carga do modelo conjunto no fundo da base. No pilar soma-se o que o fuste encurta e o giro
do topo dele. A base recebe das outras o recalque na cota dela.

O programa de referência ajusta uma superfície do 3º grau em x e y, que não reproduz os recalques dele próprio (D-2799): aqui é a soma física.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass

import numpy as np

from estructo.fundacoes.blocos.campo import MapaPlanta, isolinhas
from estructo.fundacoes.interacao import bases, capacidade, fundacoes_rasas
from estructo.fundacoes.recalques import Distorcao, RecalquePilar, distorcoes, plano_rigido
from estructo.geometria import poligonos as pg
from estructo.unidades import formatar_numero

DIVISOES = 30                             # da malha, em cada direção, como a referência
DIVISOES_MAX, CELULA = 60, 0.75           # nas plantas grandes, até a célula (m) que mostra uma sapata
MARGEM = 1.0                              # m além das fundações
LONGE = (2.0, 3.0, 4.5, 7.0, 10.0, 14.0, 20.0, 30.0)     # m além das fundações, as linhas a mais do mapa de `preparar`
BLOCO = "bloco"
PREPARADOS, TERRENO = "preparados", "terreno"      # as chaves de `preparar`


@dataclass(frozen=True)
class PilarDaBacia:
    ponto: RecalquePilar                  # `w`: o maior
    combinacao: str
    modelo: str
    limite: float | None = None           # m; None: o radier, que não se compara com o de fundação isolada

    @property
    def ok(self) -> bool:
        return self.limite is None or self.ponto.w <= self.limite + 1e-9


@dataclass(frozen=True)
class PiorDistorcao:
    a: str                                # nomes dos pilares
    b: str
    distorcao: Distorcao
    combinacao: str
    modelo: str
    diferencial_limite: float             # m

    @property
    def ok_diferencial(self) -> bool:
        return self.distorcao.dw <= self.diferencial_limite + 1e-9

    @property
    def ok(self) -> bool:
        return self.distorcao.ok and self.ok_diferencial

    @property
    def situacao(self) -> str:
        faltas = [t for ok, t in ((self.distorcao.ok, "distorção"), (self.ok_diferencial, "diferença")) if not ok]
        return f"Não atende: {' e '.join(faltas)}" if faltas else "Atende"


@dataclass(frozen=True)
class Conjunto:
    """O edifício como um todo; cada valor no caso em que é o maior."""
    diferenca: float                      # m, entre o pilar que mais recalca e o que menos recalca
    extremos: tuple[str, str]             # os nomes: o de mais e o de menos
    combinacao_da_diferenca: str
    inclinacao: float                     # m/m, do plano que melhor ajusta os pilares; zero com eles alinhados na outra direção
    combinacao_da_inclinacao: str


@dataclass(frozen=True)
class Bacia:
    xs: np.ndarray                        # m, no edifício
    ys: np.ndarray
    w: np.ndarray                         # m, [linha de `ys`, coluna de `xs`]: o maior recalque do terreno em cada ponto
    cota: float | None                    # m, do plano das pontas; None sem estacas
    pilares: tuple[PilarDaBacia, ...]
    distorcoes: tuple[PiorDistorcao, ...]                           # da maior para a menor
    limite: float                         # da distorção angular
    combinacao: str | None                # None: a envoltória das características
    conjunto: Conjunto | None             # None: menos de dois pilares
    diferencial_limite: float             # m
    recalque_limite: float                # m, das sapatas e tubulões
    servico: bool = True                  # False: combinação de ELU, que não se compara com o limite da distorção

    @property
    def maximo(self) -> float:
        return float(self.w.max())


def cargas(modelo, casos) -> np.ndarray:
    """kN na cabeça, [caso, estaca], compressão positiva, com as estacas na ordem dos `elementos`. `casos`: [(combinação, modelo de molas)]."""
    return np.array([[float(v.n[0] + modelo.fuste(e.id, i, m).nos[0].kz * v.recalque[0]) for e in modelo.elementos
                      for i, v in enumerate(modelo.esforcos(e.id, c, m))] for c, m in casos])


def do_terreno(modelo, pontos, cargas_: np.ndarray, cota: float) -> np.ndarray:
    """Recalque (m) do terreno na `cota`, [caso, ponto], com as cargas de `cargas`. A menos de meio diâmetro do eixo vale o da borda do fuste."""
    pontos = np.asarray(pontos, dtype=float)
    saida, j = np.zeros((len(cargas_), len(pontos))), 0
    for e in modelo.elementos:
        fonte = modelo.lugares[e.id].fonte
        for s in e.estacas:
            saida += fonte.no_terreno((s.x, s.y), e.diametro, cargas_[:, j], pontos, cota)
            j += 1
    return saida


def cota_das_pontas(modelo) -> float:
    cotas = [e.cota - e.comprimento for e in modelo.elementos for _s in e.estacas]
    return sum(cotas) / len(cotas)


def contornos(modelo) -> list[tuple]:
    """O contorno de cada fundação (m, no edifício)."""
    return [*(modelo.lugares[e.id].contorno for e in modelo.elementos), *dict.fromkeys(a.contorno for a in modelo.rasas.apoios),
            *(r.contornos[0] for r in modelo.rasas.radiers)]


def pilares_das_fundacoes(modelo) -> list[tuple]:
    """[(id, nome, x, y, seção, contorno da fundação)] de todos os tipos."""
    lugares = [*(modelo.lugares[e.id] for e in modelo.elementos), *modelo.rasas.apoios]
    return [(*p, s, lugar.contorno) for lugar in lugares for p, s in zip(lugar.pilares, lugar.secoes)] + [
        (*p, s, r.contornos[0]) for r in modelo.rasas.radiers for p, s in zip(r.pilares, r.secoes)]


def _limites(modelo, margem: float) -> tuple[float, float, float, float]:
    """(x0, x1, y0, y1) do mapa."""
    pts = np.array([p for c in contornos(modelo) for p in c])
    (x0, y0), (x1, y1) = pts.min(axis=0) - margem, pts.max(axis=0) + margem
    return float(x0), float(x1), float(y0), float(y1)


def _malha(modelo, margem: float = MARGEM) -> tuple[np.ndarray, np.ndarray]:
    x0, x1, y0, y1 = _limites(modelo, margem)
    n = min(max(DIVISOES, math.ceil(max(x1 - x0, y1 - y0) / CELULA)), DIVISOES_MAX)
    return np.linspace(x0, x1, n + 1), np.linspace(y0, y1, n + 1)


def radier_com_vizinhas(modelo) -> bool:
    """Se há radier e outra fundação no edifício: um recalca com o outro (D-2862)."""
    return bool(modelo.rasas.radiers) and len(modelo.elementos) + len(modelo.rasas.apoios) + len(modelo.rasas.radiers) > 1


def avisos_das_bases(modelo) -> list[tuple[str, str]]:
    """[(nome da fundação, aviso)] das bases no solo; os do radier, só quando ele recalca outra fundação."""
    return [(a.nome, t) for a in (*modelo.rasas.apoios, *(modelo.rasas.radiers if radier_com_vizinhas(modelo) else ())) for t in a.avisos]


def radiers_sem_interacao(modelo) -> list[tuple[str, str]]:
    """[(id do radier, aviso)] dos que, com outra fundação no edifício, ficam com parte do efeito mútuo fora da conta (D-2862)."""
    if not radier_com_vizinhas(modelo):
        return []
    try:
        sem_rigidez = _recalques(modelo, None, None).sem_rigidez
    except ValueError:                                              # sem combinação característica
        sem_rigidez = []
    return [(r.id, f"{r.nome}: a bacia não conta o recalque que o radier causa nas outras fundações ({r.motivo}). O recalque e a distorção junto dele "
             "podem ser maiores que os calculados") for r in modelo.rasas.radiers if r.fonte is None] + [
        (r.id, f"{r.nome}: o recalque que as outras fundações causam no radier entra sem a rigidez dele ({erro})")
        for r, erro in sem_rigidez]


def _nos_radiers(modelo, pontos, recalques, w) -> None:
    """Troca em `w`, [caso, ponto], os pontos dentro dos radiers pelo recalque deles; `recalques`: de cada radier, [caso, nó]."""
    from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator
    for r, dos_nos in zip(modelo.rasas.radiers, recalques):
        dentro = np.array([pg.ponto_no_poligono(p, r.contornos[0]) != pg.FORA and all(pg.ponto_no_poligono(p, f) != pg.DENTRO for f in r.contornos[1:])
                           for p in pontos])
        if dentro.any():
            alvo = np.asarray(pontos)[dentro]
            v = LinearNDInterpolator(r.nos, dos_nos.T)(alvo) if len(r.nos) > 3 else np.full((len(alvo), len(w)), np.nan)
            v = np.where(np.isnan(v), NearestNDInterpolator(r.nos, dos_nos.T)(alvo), v)
            w[:, dentro] = v.T


class _Recalques:
    """Os recalques dos pilares de todos os `casos`, com o efeito de um tipo de fundação no outro."""

    def __init__(self, modelo, casos):
        self.modelo, self.casos = modelo, casos
        self.linhas: list[int] | None = None                        # em `preparar`, as destes casos; None: todos os calculados
        apoios = modelo.rasas.apoios
        self.bases, self.solos = [a.base for a in apoios], [a.solo for a in apoios]
        self.das_estacas = cargas(modelo, casos)
        self.das_bases = np.array([[modelo.no_fundo(a.id, c, m)[0] if a.tipo == fundacoes_rasas.TUBULAO else a.cargas[c][0] for a in apoios] for c, m in casos])
        self.fatores = np.array([modelo.fator_vertical.get(m, 1.0) for _c, m in casos])[:, None]
        self.nas_bases = self.nos_blocos = None
        self.sem_rigidez: list = []                                 # [(radier, motivo)]: a laje solta do edifício não fecha
        self.nos_radiers = [np.array([r.recalques[c] for c, _m in casos]) for r in modelo.rasas.radiers]
        if apoios:
            self.nas_bases = bases.recalques(self.bases, self.solos, self.das_bases) / self.fatores
            if modelo.elementos:
                self.nas_bases += np.array([do_terreno(modelo, b.malha(), self.das_estacas, b.cota).mean(axis=1) for b in self.bases]).T
                self.nos_blocos = {e.id: self.causado_pelas_bases([(s.x, s.y) for s in e.estacas], e.cota - e.comprimento) for e in modelo.elementos}
        if radier_com_vizinhas(modelo):
            self._com_os_radiers()

    def _com_os_radiers(self) -> None:
        """SE.10c (D-2862): o que cada radier causa nas outras fundações e o que recebe delas."""
        modelo = self.modelo
        if self.bases:
            self.nas_bases = self.nas_bases + np.array([self.causado_pelos_radiers(b.malha(), b.cota).mean(axis=1) for b in self.bases]).T
        nos_blocos = self.nos_blocos or {}
        self.nos_blocos = {e.id: nos_blocos.get(e.id, 0.0) + self.causado_pelos_radiers([(s.x, s.y) for s in e.estacas], e.cota - e.comprimento)
                           for e in modelo.elementos} or None
        for i, r in enumerate(modelo.rasas.radiers):
            w = self._no_solo_do_radier(r, r.nos, r.cota)
            if r.placa is not None:
                pontas = np.zeros((len(self.casos), len(r.estacas)))
                for cota in {e.ponta for e in r.estacas}:
                    daqui = [j for j, e in enumerate(r.estacas) if e.ponta == cota]
                    pontas[:, daqui] = self._no_solo_do_radier(r, np.array([(r.estacas[j].x, r.estacas[j].y) for j in daqui]), cota)
                try:
                    w = r.placa.acomodar(w, pontas)
                except ValueError as erro:
                    self.sem_rigidez.append((r, str(erro)))
            self.nos_radiers[i] = self.nos_radiers[i] + w

    def _no_solo_do_radier(self, radier, pontos, cota: float) -> np.ndarray:
        """O que as outras fundações causam nos `pontos` debaixo do `radier`."""
        w = self.causado_pelos_radiers(pontos, cota, menos=radier)
        if self.modelo.elementos:
            w += do_terreno(self.modelo, pontos, self.das_estacas, cota)
        return w + self.causado_pelas_bases(pontos, cota) if self.bases else w

    def causado_pelos_radiers(self, pontos, cota: float | None = None, menos=None) -> np.ndarray:
        saida = np.zeros((len(self.casos), len(pontos)))
        for r in self.modelo.rasas.radiers:
            if r is not menos and r.fonte is not None:
                saida += r.fonte.causado([c for c, _m in self.casos], pontos, cota)
        return saida

    def causado_pelas_bases(self, pontos, cota: float | None = None) -> np.ndarray:
        return bases.bacia(self.bases, self.solos, self.das_bases, pontos, cota) / self.fatores

    def so(self, linhas: list[int]) -> _Recalques:
        """Só os casos destas `linhas`, sem refazer a conta."""
        r = copy.copy(self)
        r.linhas, r.casos = linhas, [self.casos[k] for k in linhas]
        r.das_estacas, r.das_bases, r.fatores = self.das_estacas[linhas], self.das_bases[linhas], self.fatores[linhas]
        r.nas_bases = None if self.nas_bases is None else self.nas_bases[linhas]
        r.nos_blocos = None if self.nos_blocos is None else {i: w[linhas] for i, w in self.nos_blocos.items()}
        r.nos_radiers = [w[linhas] for w in self.nos_radiers]
        return r

    def pilares(self, k: int) -> list[RecalquePilar]:
        """No caso `k`."""
        modelo, (c, m) = self.modelo, self.casos[k]
        saida = []
        for e in modelo.elementos:
            extra = (0.0, 0.0, 0.0)
            if self.nos_blocos is not None:                         # o bloco rígido segue o plano do que chega às pontas das estacas
                extra = plano_rigido([(s.x, s.y, w) for s, w in zip(e.estacas, self.nos_blocos[e.id][k])])
            saida += [RecalquePilar(i, nome, x, y, e.cota, modelo.recalque_em(e.id, (x, y), c, m) + extra[0] + extra[1] * x + extra[2] * y,
                                    e.id, e.nome, BLOCO) for i, nome, x, y in modelo.lugares[e.id].pilares]
        for j, a in enumerate(modelo.rasas.apoios):
            for i, nome, x, y in a.pilares:
                if a.tipo == fundacoes_rasas.TUBULAO:               # do fundo ao pilar: o fuste encurta e gira
                    [fuste] = modelo.esforcos(a.id, c, m)
                    no_pilar = modelo.recalque_em(a.id, (x, y), c, m) - float(fuste.recalque[-1])
                else:
                    no_pilar = a.pelo_giro(c, *a.base.locais([(x, y)])[0]) / self.fatores[k, 0]
                saida.append(RecalquePilar(i, nome, x, y, a.base.cota, float(self.nas_bases[k, j] + no_pilar), a.id, a.nome, a.tipo))
        return saida + [RecalquePilar(i, nome, x, y, r.cota, float(w[k, r.mais_perto((x, y))]), r.id, r.nome, fundacoes_rasas.RADIER)
                        for r, w in zip(modelo.rasas.radiers, self.nos_radiers) for i, nome, x, y in r.pilares]


def _conjunto(por_caso) -> Conjunto | None:
    """`por_caso`: [(combinação, pilares)]."""
    if len(por_caso[0][1]) < 2:
        return None
    dif, inc = (-1.0, ("", ""), ""), (-1.0, "")
    for c, pilares in por_caso:
        mais, menos = max(pilares, key=lambda p: p.w), min(pilares, key=lambda p: p.w)
        dif = max(dif, (mais.w - menos.w, (mais.nome, menos.nome), c), key=lambda t: t[0])
        _a, b, d = plano_rigido([(p.x, p.y, p.w) for p in pilares])
        inc = max(inc, (math.hypot(b, d), c), key=lambda t: t[0])
    return Conjunto(*dif, *inc)


@dataclass(frozen=True)
class DosPilares:
    pilares: tuple[PilarDaBacia, ...]     # cada um na combinação em que mais recalca
    distorcoes: tuple[PiorDistorcao, ...]
    conjunto: Conjunto | None


def _casos(modelo, combinacao: str | None, molas: str | None) -> list[tuple[str, str]]:
    from estructo.fundacoes.blocos.cargas import CARACTERISTICA
    if not modelo.elementos and not modelo.rasas:
        raise ValueError("Nenhuma fundação ficou com as molas do solo: não há bacia de recalques.")
    if combinacao is not None and modelo.na_etapa("", combinacao) != (modelo, combinacao):      # D-3616, 5
        raise ValueError("A bacia de recalques é a da estrutura acabada, sem as etapas de montagem: escolha uma combinação dela ou uma envoltória.")
    nomes = [combinacao] if combinacao is not None else [c.nome for c in (*modelo.combinacoes, *modelo.da_bacia) if c.finalidade == CARACTERISTICA]
    if not nomes:
        raise ValueError("O edifício não tem combinações características.")
    return [(c, m) for m in (modelo.modelos if molas is None else (molas,)) for c in nomes]


def _guardado(modelo, chave, conta):
    if chave not in modelo._guardados:
        modelo._guardados[chave] = conta()
    return modelo._guardados[chave]


def _recalques(modelo, combinacao, molas) -> _Recalques:
    def conta():
        casos, todos = _casos(modelo, combinacao, molas), modelo._guardados.get(PREPARADOS)
        if todos is not None and set(casos) <= set(todos.casos):
            return todos.so([todos.casos.index(c) for c in casos])
        return _Recalques(modelo, casos)
    return _guardado(modelo, ("recalques", combinacao, molas), conta)


def recalques_das_bases(modelo) -> dict[tuple[str, str, str], float]:
    """{(id, combinação característica, modelo de molas): recalque médio (m) da base}, com o efeito de todas as outras fundações."""
    r = _recalques(modelo, None, None)
    return {(a.id, c, m): float(r.nas_bases[k, j]) for k, (c, m) in enumerate(r.casos) for j, a in enumerate(modelo.rasas.apoios)}


def de_servico(modelo) -> list:
    """As combinações de serviço, as que se comparam com os limites."""
    from estructo.fundacoes.blocos.cargas import ELU
    return [c for c in modelo.combinacoes if c.finalidade != ELU]


def preparar(modelo) -> None:
    """SE.10d: a conta de todas as combinações de serviço de uma vez, com o mapa até a última linha de `LONGE`; depois, `calcular` só escolhe os
    casos e apara o mapa na `margem`. Perto das fundações a malha é a de sempre, mais as linhas do retângulo delas."""
    _casos(modelo, None, None)                                      # os erros de sempre
    todos = _guardado(modelo, PREPARADOS, lambda: _Recalques(modelo, [(c.nome, m) for m in modelo.modelos for c in (*de_servico(modelo), *modelo.da_bacia)]))
    for chave, r in list(modelo._guardados.items()):                # os de quem perguntou antes (avisos, recalque das sapatas em malha): sem as
        if chave[0] == "recalques" and r.linhas is None and set(r.casos) <= set(todos.casos):   # `linhas`, cada folga refaria o mapa
            modelo._guardados[chave] = todos.so([todos.casos.index(c) for c in r.casos])

    def terreno():
        fora = np.array(LONGE) - MARGEM
        rente = _limites(modelo, 0.0)                                # na borda do radier o recalque salta: a folga zero não pode interpolar
        return _no_terreno(modelo, todos, *(np.unique(np.concatenate([e[0] - fora, e, borda, e[-1] + fora]))
                                            for e, borda in zip(_malha(modelo), (rente[:2], rente[2:]))))
    _guardado(modelo, TERRENO, terreno)


def _aparar(xs, ys, w, limites) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """O mapa só dentro dos `limites` (x0, x1, y0, y1), interpolado na borda."""
    x0, x1, y0, y1 = limites
    novo_x, novo_y = (np.concatenate([[a], e[(e > a + 1e-9) & (e < b - 1e-9)], [b]]) for e, a, b in ((xs, x0, x1), (ys, y0, y1)))
    em_x = np.array([np.interp(novo_x, xs, linha) for linha in w])
    return novo_x, novo_y, np.array([np.interp(novo_y, ys, coluna) for coluna in em_x.T]).T


def _no_terreno(modelo, r: _Recalques, xs, ys) -> tuple[np.ndarray, np.ndarray, float | None, np.ndarray]:
    """(xs, ys, cota das pontas, recalque [caso, ponto])."""
    pontos = [(x, y) for y in ys for x in xs]
    cota, w = None, np.zeros((len(r.casos), len(pontos)))
    if modelo.elementos:
        cota = cota_das_pontas(modelo)
        w += do_terreno(modelo, pontos, r.das_estacas, cota)
    if r.bases:
        w += r.causado_pelas_bases(pontos)
    if modelo.rasas.radiers:
        if radier_com_vizinhas(modelo):
            w += r.causado_pelos_radiers(pontos)
        _nos_radiers(modelo, pontos, r.nos_radiers, w)
    return xs, ys, cota, w


def dos_pilares(modelo, combinacao: str | None = None, molas: str | None = None) -> DosPilares:
    """Os recalques e as distorções, sem o mapa do terreno. Os argumentos são os de `calcular`."""
    def conta():
        r = _recalques(modelo, combinacao, molas)
        limites = {BLOCO: capacidade.RECALQUE_LIMITE, fundacoes_rasas.RADIER: None}
        maiores: dict[str, PilarDaBacia] = {}
        piores: dict[tuple, PiorDistorcao] = {}
        por_caso = []
        for k, (c, m) in enumerate(r.casos):
            pilares = r.pilares(k)
            por_caso.append((c, pilares))
            nome = {p.pilar_id: p.nome for p in pilares}
            for p in pilares:
                if p.pilar_id not in maiores or p.w > maiores[p.pilar_id].ponto.w:
                    maiores[p.pilar_id] = PilarDaBacia(p, c, m, limites.get(p.tipo, modelo.recalque_limite))
            for d in distorcoes(pilares, modelo.distorcao_limite):
                if (d.a, d.b) not in piores or d.beta > piores[(d.a, d.b)].distorcao.beta:
                    piores[(d.a, d.b)] = PiorDistorcao(nome[d.a], nome[d.b], d, c, m, modelo.diferencial_limite)
        return DosPilares(tuple(maiores.values()), tuple(sorted(piores.values(), key=lambda p: -p.distorcao.beta)), _conjunto(por_caso))
    return _guardado(modelo, ("dos_pilares", combinacao, molas), conta)


def calcular(modelo, combinacao: str | None = None, molas: str | None = None, margem: float = MARGEM) -> Bacia:
    """Do `ModeloConjunto`, numa combinação (pelo nome) ou na envoltória das características; `molas` None: os dois modelos. `margem`: m do
    mapa além das fundações."""
    from estructo.fundacoes.blocos.cargas import ELU

    def conta():
        p, r = dos_pilares(modelo, combinacao, molas), _recalques(modelo, combinacao, molas)
        preparado = modelo._guardados.get(TERRENO)
        if r.linhas is not None and preparado is not None and margem <= LONGE[-1]:
            xs, ys, cota, w = preparado
            xs, ys, w = _aparar(xs, ys, w[r.linhas].max(axis=0).reshape(len(ys), len(xs)), _limites(modelo, margem))
        else:
            xs, ys, cota, w = _no_terreno(modelo, r, *_malha(modelo, margem))
            w = w.max(axis=0).reshape(len(ys), len(xs))
        return Bacia(xs, ys, w, cota, p.pilares, p.distorcoes, modelo.distorcao_limite, combinacao,
                     p.conjunto, modelo.diferencial_limite, modelo.recalque_limite,
                     all(c.finalidade != ELU for c in modelo.combinacoes if c.nome == combinacao))
    return _guardado(modelo, ("bacia", combinacao, molas, margem), conta)


def passo_das_curvas(faixa: float, n: int = 6) -> float:
    """O passo redondo (1, 2 ou 5 vezes uma potência de 10) que dá no máximo `n` curvas na `faixa`."""
    if faixa <= 0.0:
        return 1.0
    base = 10.0 ** math.floor(math.log10(faixa / n))
    return next(k * base for k in (1, 2, 5, 10) if faixa / (k * base) <= n)


def curvas(b: Bacia) -> tuple[dict, int]:
    """({recalque em mm: segmentos da curva, em m}, casas decimais do passo) das curvas de igual recalque do terreno."""
    w = 1000.0 * b.w
    menor, maior = float(w.min()), float(w.max())
    passo = passo_das_curvas(maior - menor)
    niveis = [k * passo for k in range(math.floor(menor / passo) + 1, math.ceil(maior / passo))]
    return isolinhas(MapaPlanta("w", b.cota or 0.0, b.xs, b.ys, w), niveis), max(0, -math.floor(math.log10(passo) + 1e-9))


def resumo(b) -> str:
    """Uma linha com o edifício como um todo."""
    c, n = b.conjunto, formatar_numero
    return (f"Maior diferença no edifício: {n(1000.0 * c.diferenca, 1)} mm, entre {c.extremos[0]} e {c.extremos[1]}. Inclinação do conjunto: "
            + (f"1/{n(1.0 / c.inclinacao, 0)}." if c.inclinacao > 1e-6 else "zero."))


def explicacao(modelo, b) -> str:
    partes, n = [], formatar_numero
    if modelo.elementos:
        partes.append(f"das estacas (na cota {n(b.cota, 2)} m, a média das pontas)")
    tipos = {a.tipo for a in modelo.rasas.apoios}
    for tipo, texto in ((fundacoes_rasas.SAPATA, "das sapatas (no fundo de cada uma)"), (fundacoes_rasas.TUBULAO, "dos tubulões (no fundo de cada um)")):
        if tipo in tipos:
            partes.append(texto)
    if modelo.rasas.radiers:
        partes.append("do radier (debaixo dele, o da laje)")
    fustes = [n for n, tem in (("da estaca", modelo.elementos), ("do fuste do tubulão", modelo.tubuloes)) if tem]
    encurta = f" e o encurtamento {' ou '.join(fustes)}." if fustes else "."
    return ("o mapa é o recalque do terreno, em mm: " + (", ".join(partes[:-1]) + " e " if len(partes) > 1 else "") + partes[-1]
            + ". No pilar, o recalque da fundação dele, com o efeito das vizinhas" + encurta)


__all__ = ["Bacia", "avisos_das_bases", "Conjunto", "DosPilares", "PilarDaBacia", "PiorDistorcao", "calcular", "cargas", "contornos", "cota_das_pontas", "curvas", "de_servico", "do_terreno",
           "dos_pilares", "explicacao", "passo_das_curvas", "pilares_das_fundacoes", "preparar",
           "radier_com_vizinhas", "radiers_sem_interacao", "recalques_das_bases", "resumo"]
