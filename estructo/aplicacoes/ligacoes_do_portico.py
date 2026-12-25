"""MET.29: os lugares da estrutura que recebem ligação, os esforços do pórtico em cada um e a sugestão de grupos com o mesmo detalhe. Sem Qt.

Os esforços são os da verificação dos perfis (`aco.verificacao_edificio.Verificador`), combinação por combinação, na face do apoio e nos eixos da
calculadora «Ligação metálica»: a ação do resto da viga na ligação, com X saindo do apoio, Z para cima e Y completando (D-3260).
Os grupos juntam os lugares de mesmos perfis cujos esforços ficam perto da envoltória do grupo, que é com que ele se dimensiona (D-3261).
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field

import numpy as np

from estructo import criterios as cr
from estructo.aco import ligacao_tipos as lt
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import secao
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.elementos import APOIOS_PILAR

GAMA = 1.10                      # γa1 da NBR 8800, só para medir o esforço em relação ao perfil
TORTA = 0.02                     # tangente: a viga mais inclinada que isto não é a da calculadora
PERTO = 0.02                     # m
MESMO_NIVEL = 0.005              # m, entre as vigas dos dois lados do pilar que recebem o mesmo detalhe e a mesma conta
MESMO_PAINEL = 0.75              # m, entre as que dividem o painel da alma dele, em qualquer altura
SEMELHANTES = 0.30               # um lugar entra no grupo se os esforços dele não ficam mais que isto abaixo da envoltória
MIUDO = 0.05                     # diferença, em relação à resistência do perfil, que não separa ninguém
SEM_MOMENTO = 1e-3               # kN·m na ponta da barra: abaixo disto ela é rotulada
COMPONENTES = ("N", "Vy", "Vz", "Mx", "My", "Mz")
TIPOS_DO_NO = {lgp.MESA: (lt.TOPO, lt.SOLDADA, lt.CHAPA_SIMPLES), lgp.BASE: (lt.BASE,), lgp.EMENDA: (lt.EMENDA_TOPO, lt.EMENDA_TALAS)}


@dataclass(frozen=True)
class Ponta:
    """Uma ocorrência da ligação: onde fica e os eixos de N, Vy e Vz na calculadora, com X do apoio para dentro da peça. `peca` é a que traz o
    esforço."""
    peca: str
    o: tuple
    X: tuple
    Y: tuple
    Z: tuple


@dataclass(frozen=True)
class Lugar:
    pecas: tuple[str, ...]
    no: str                                          # onde se liga; vazio quando a calculadora ainda não trata este encontro
    ponto: tuple                                     # m
    perfis: tuple[str, str] = ("", "")               # viga e pilar
    pontas: tuple[Ponta, ...] = ()
    motivo: str = ""                                 # por que a calculadora não trata

    @property
    def calculavel(self) -> bool:
        return not self.motivo


# --- os lugares ---------------------------------------------------------------------------------------------------------
def lugares(edificio) -> list[Lugar]:
    """Os pés de pilar, as pontas de viga e barra em cada apoio e as emendas de peças alinhadas, de baixo para cima."""
    todas = {i: q for i, q in ps.pecas(edificio).items() if q[0] != ps.CHAPA}
    saida: list[Lugar] = []
    if not todas:
        return saida
    with gl.muitas(edificio, gl.MUITAS + 1):
        lidas = gl._LIDAS.por_id  # noqa: SLF001
        ids = [i for i in todas if lidas.get(i)]
        caixas = {i: (np.min([q.caixa[0] for q in lidas[i]], axis=0), np.max([q.caixa[1] for q in lidas[i]], axis=0)) for i in ids}
        baixo, alto = (np.array([caixas[i][k] for i in ids]).reshape(-1, 3) for k in (0, 1))
        for i in ids:
            if todas[i][0] == ps.PILAR:
                saida.append(_pe(edificio, i, todas))
        apoiados: list[tuple[str, np.ndarray]] = []
        pares = []
        for a, i in enumerate(ids):
            perto = np.nonzero(np.all((baixo[a] - gl.ALEM <= alto) & (baixo <= alto[a] + gl.ALEM), axis=1))[0]
            for b in perto:
                j = ids[b]
                if a == b:
                    continue
                if todas[i][0] != ps.PILAR and (x := _na_face(edificio, todas, i, j)) is not None:
                    saida.append(x)
                    apoiados += [(i, np.array(p.o)) for p in x.pontas] or [(i, np.array(x.ponto))]
                if a < b and ps.PILAR not in (todas[i][0], todas[j][0]):
                    pares.append((i, j))
        for i, j in pares:
            x = _emenda(edificio, i, j)
            if x is not None and not any(k in (i, j) and math.dist(o, x.ponto) < 0.6 for k, o in apoiados):
                saida.append(x)
    return sorted(saida, key=lambda x: (round(x.ponto[2], 2), round(x.ponto[1], 2), round(x.ponto[0], 2), x.pecas))


def _obra(edificio, tipo: str, pecas):
    return gl._Obra(edificio, lgm.LigacaoMetalica(tipo=tipo, pecas=list(pecas)))  # noqa: SLF001


def _t(v) -> tuple:
    return tuple(round(float(c), 9) + 0.0 for c in v)


def _ponta(peca: str, o, X, Z) -> Ponta:
    return Ponta(peca, _t(o), _t(X), _t(np.cross(Z, X)), _t(Z))


def _de_i(nome: str) -> bool:
    return pf.perfil(nome).forma == "I"


def _pe(edificio, i: str, todas) -> Lugar:
    q, pe, fora = min(((q, p, n) for q in _obra(edificio, lgm.BASE, [i]).de[i] for p, n in gl._pontas(q)), key=lambda t: t[1][2])  # noqa: SLF001
    motivo = "" if _de_i(q.nome) and fora[2] < -0.9999 else f"base de {q.nome}: a calculadora só tem perfil I ou H a prumo"
    motivo = _sem_bloco(todas[i][1], pe, todas) or motivo
    ponta = _ponta(i, pe, np.array([0.0, 0.0, 1.0]), q.R[:, 2])                      # N, Vy e Vz da base: para cima, nas mesas e na alma
    return Lugar((i,), "" if motivo else lgp.BASE, _t(pe), ("", q.nome), (ponta,), motivo)


def _sem_bloco(pilar, pe, todas) -> str:
    """Por que o pé não é placa de base sobre concreto no solo; vazio quando é."""
    nasce = pilar.nasce_em
    if nasce in ("Viga", "Laje"):
        return f"nasce em {nasce.lower()}: a calculadora só tem base sobre bloco de concreto"
    if nasce == APOIOS_PILAR[3] and any(t == ps.PILAR and p is not pilar and _termina_em(gl._LIDAS.por_id.get(i) or (), pe)  # noqa: SLF001
                                        for i, (t, p) in todas.items()):
        return "nasce em outro pilar: a calculadora só tem base sobre bloco de concreto"
    return ""


def _termina_em(lidas, pe) -> bool:
    return any(math.dist(p, pe) < 0.5 and n[2] > 0.9 for q in lidas for p, n in gl._pontas(q))  # noqa: SLF001


def _na_face(edificio, todas, i: str, j: str) -> Lugar | None:
    try:
        es = gl._encontros(_obra(edificio, lgm.TOPO, (i, j)), i, j)  # noqa: SLF001
    except lgm.LigacaoInvalida:
        return None
    e = es[0]
    viga, apoio = e.q.nome, e.w.nome
    na_mesa = all(gl._extensao(x.w, x, x.X)[1] <= 1.0 for x in es)  # noqa: SLF001
    if not all(x.em_pe for x in es):
        motivo = "apoio em outra viga ou barra"
    elif not _de_i(viga):
        motivo = f"{viga}: a calculadora só tem viga de perfil I ou H"
    elif not _de_i(apoio):
        motivo = f"pilar {apoio}: a calculadora só tem pilar I ou H"
    elif not na_mesa:
        motivo = "chega à alma do pilar"
    elif any(abs(x.tan) > TORTA for x in es):
        motivo = "chega inclinada ao pilar"
    else:
        motivo = ""
    pontas = tuple(_ponta(i, x.o, x.X, x.Z) for x in es)
    return Lugar((i, j), "" if motivo else lgp.MESA, _t(e.o), (viga, apoio), pontas, motivo)


def _emenda(edificio, i: str, j: str) -> Lugar | None:
    obra = _obra(edificio, lgm.EMENDA_TOPO, (i, j))
    pontas = {k: np.array([p for q in obra.de[k] for p, _n in gl._pontas(q)]) for k in (i, j)}  # noqa: SLF001
    if np.min(np.linalg.norm(pontas[i][:, None] - pontas[j][None], axis=2)) > 0.10:
        return None
    try:
        ms = gl._emendas(obra, {"posicao": None}, gl.Feito())  # noqa: SLF001
    except lgm.LigacaoInvalida:
        return None
    a, b = ms[0].a.nome, ms[0].b.nome
    motivo = "" if a == b and _de_i(a) and abs(ms[0].X[2]) < TORTA else \
        "emenda de perfis diferentes" if a != b else f"emenda de {a}: a calculadora só tem perfil I ou H na horizontal"
    return Lugar((i, j), "" if motivo else lgp.EMENDA, _t(ms[0].o), (a, ""), tuple(_ponta(j, m.o, m.X, m.Z) for m in ms), motivo)


def opostas(dos: list[Lugar], desnivel: float = MESMO_NIVEL, todas: bool = False) -> list[tuple[tuple[Lugar, int], tuple[Lugar, int]]]:
    """Os pares de ocorrências (lugar, qual ponta) que chegam ao mesmo pilar em mesas opostas, com os eixos a menos de `desnivel` um do outro (D-3262). Cada ponta
    faz par com a mais próxima e uma vez só; com `todas`, com cada uma das que estão perto."""
    no_pilar: dict[str, list] = defaultdict(list)
    for x in dos:
        if x.no == lgp.MESA:
            no_pilar[x.pecas[1]] += [(x, k) for k in range(len(x.pontas))]
    pares = []
    for pontas in no_pilar.values():
        livres = list(pontas)
        while livres:
            x, k = livres.pop(0)
            p = x.pontas[k]
            perto = [(abs(p.o[2] - y.pontas[j].o[2]), i) for i, (y, j) in enumerate(livres) if sum(c * d for c, d in zip(p.X, y.pontas[j].X)) < -0.9]
            if todas:
                pares += [((x, k), livres[i]) for dz, i in perto if dz < desnivel]
            elif perto and min(perto)[0] < desnivel:
                pares.append(((x, k), livres.pop(min(perto)[1])))
    return pares


# --- os esforços --------------------------------------------------------------------------------------------------------
@dataclass
class Demanda:
    """Os esforços de um lugar: uma linha por combinação e ocorrência, em kN e kN·m."""
    nomes: list[str]
    valores: np.ndarray                              # n × (N, Vy, Vz, Mx, My, Mz)
    rotulada: bool = False                           # a barra do pórtico não leva momento à ponta
    ponta: np.ndarray | None = None                  # de qual ocorrência do lugar é cada linha; nada = só há uma

    def __len__(self) -> int:
        return len(self.nomes)


class Esforcos:
    """Lê do pórtico resolvido os esforços na ponta de cada peça."""

    def __init__(self, projeto, edificio, portico, checar=None) -> None:
        self.v = ve.Verificador(projeto, edificio, portico, checar)
        self.xyz = {n.id: np.array((n.x, n.y, n.z)) for n in portico[0].nos}
        self.eixos = next(iter(portico[1].values())).eixos
        self.da_peca = defaultdict(list)
        for k, p in enumerate(self.v.pecas):
            self.da_peca[p.elemento.id].append(k)
        self._prontos: dict[int, np.ndarray] = {}

    def no_lugar(self, x: Lugar) -> Demanda | None:
        """None quando o pórtico não tem a peça."""
        lidos = [self._na_ponta(p) for p in x.pontas]
        if not lidos or any(q is None for q in lidos):
            return None
        valores, rotulada = np.concatenate([q[1] for q in lidos]), x.no == lgp.MESA and all(q[2] for q in lidos)
        if rotulada:                                 # a rótula do pórtico está no eixo do pilar; a da ligação, na face dele (D-3260)
            valores[:, 3:] = 0.0
        return Demanda([n for q in lidos for n in q[0]], valores, rotulada, np.repeat(np.arange(len(lidos)), [len(q[0]) for q in lidos]))

    def _na_ponta(self, p: Ponta) -> tuple[list[str], np.ndarray, bool] | None:
        """(combinações, esforços, se a ponta é rotulada)."""
        o, X = np.array(p.o), np.array(p.X)
        melhor = None
        for k in self.da_peca.get(p.peca, ()):
            for b in self.v.pecas[k].barras:
                a, c = self.xyz[b.no_i], self.xyz[b.no_j]
                L = float(np.linalg.norm(c - a))
                e = (c - a) / L
                t = float((o - a) @ e)
                meio = min(max(t + 0.01 * float(np.sign(e @ X)), 0.0), L)             # o trecho para dentro da peça, na emenda de duas barras
                longe = float(np.linalg.norm(o + 0.01 * X - a - meio * e))
                if melhor is None or longe < melhor[0] - 1e-6:
                    melhor = (longe, k, b, min(max(t, 0.0), L), e)
        if melhor is None or melhor[0] > 1.0:
            return None
        _longe, k, b, t, e = melhor
        if k not in self._prontos:
            self._prontos[k] = self.v._esforcos(k)  # noqa: SLF001
        ests, sentido = self.v._estacoes[k][0], float(e @ X)  # noqa: SLF001
        s = na_secao(self._prontos[k], ests, b.id, t, sentido)
        no = na_secao(self._prontos[k], ests, b.id, 0.0 if sentido > 0 else float(np.linalg.norm(self.xyz[b.no_j] - self.xyz[b.no_i])), sentido)
        rotulada = bool(np.abs(no[:, 3:]).max() < SEM_MOMENTO)
        s = s if sentido > 0 else -s
        ex, ey, ez = (np.array(v) for v in self.eixos[b.id])
        F = s[:, 0:1] * ex + s[:, 1:2] * ey + s[:, 2:3] * ez
        M = s[:, 3:4] * ex + s[:, 4:5] * ey + s[:, 5:6] * ez
        return list(self.v._nomes_da(k)), np.column_stack([F, M]) @ np.kron(np.eye(2), np.array([p.X, p.Y, p.Z]).T), rotulada  # noqa: SLF001


def na_secao(esforcos: np.ndarray, estacoes, barra: str, t: float, para_dentro: float) -> np.ndarray:
    """(N, Vy, Vz, T, My, Mz) de cada combinação em `t` (m) da barra, entre as estações. Normal, cortante e torção variam em linha reta; o momento
    ganha a parábola que a carga distribuída pede (dMy/dx = Vz, dMz/dx = −Vy). Em cima de uma carga concentrada, vale o lado para dentro da
    peça."""
    meus = [k for k, e in enumerate(estacoes) if e.barra == barra]
    xs = np.array([estacoes[k].x for k in meus])
    trechos = [(a, b) for a, b in zip(range(len(xs)), range(1, len(xs))) if xs[b] - xs[a] > 1e-9 and xs[a] - 1e-7 <= t <= xs[b] + 1e-7]
    a, b = (trechos[-1] if para_dentro > 0 else trechos[0]) if trechos else (0, 0)
    if a == b:
        return esforcos[:, meus[a]].copy()
    d = xs[b] - xs[a]
    r = min(max((t - xs[a]) / d, 0.0), 1.0)
    ea, eb = esforcos[:, meus[a]], esforcos[:, meus[b]]
    s = ea + r * (eb - ea)
    curva = d / 2 * r * (1.0 - r)
    s[:, 4] -= curva * (eb[:, 2] - ea[:, 2])
    s[:, 5] += curva * (eb[:, 1] - ea[:, 1])
    return s


# --- os casos de cálculo ------------------------------------------------------------------------------------------------
def resistencias(perfil: str, fy: float) -> np.ndarray:
    """kN e kN·m, por componente: a plastificação do perfil, só para comparar esforços. A torção usa a da flexão nas mesas."""
    s = secao(perfil)
    k = 1000 * fy / GAMA
    n, mx, mz = s.area * k, s.zx * k, s.zy * k
    return np.array([n, 0.6 * 2 * s.b * s.tf * k, 0.6 * s.h * s.tw * k, mz, mx, mz])


def casos_de_calculo(demandas: dict[str, Demanda], rd: np.ndarray, minimo: float = 0.005) -> dict[str, tuple[float, ...]]:
    """Os casos que governam, entre todas as combinações e lugares: os extremos de cada esforço e das somas que carregam as mesas e os parafusos.
    Sai o caso que outro cobre em todos os esforços, com o mesmo sinal; na compressão, só o de mesma compressão, porque ela alivia parafusos e
    chumbadores."""
    quem = [(lugar, nome) for lugar, d in demandas.items() for nome in d.nomes]
    if not quem:
        return {}
    v = np.concatenate([d.valores for d in demandas.values()])
    u = _relativos(v, rd)
    achados = _governam(_alvos(v, u, rd, minimo), u, minimo)
    ficam: list[int] = []
    for k in achados:
        if not any(_cobre(u[q], u[k], minimo) for q in ficam):
            ficam.append(k)
    return dict(zip(titulos([quem[k][1] if len(demandas) == 1 else f"{quem[k][1]}, {quem[k][0]}" for k in ficam]), map(_caso, v[ficam])))


def casos_dos_dois_lados(demandas: dict[str, Demanda], pares, rd: np.ndarray, minimo: float = 0.005) -> tuple[dict[str, tuple], dict[str, tuple]]:
    """Os casos que governam quando há viga dos dois lados do pilar: (os da viga, os da oposta na mesma combinação). `pares`: ((lugar, ponta), (lugar,
    ponta)) opostas. Além do que carrega cada lado, entra o que carrega o painel da alma do pilar: a diferença entre os momentos, porque X de cada
    viga sai do nó e momentos iguais se equilibram (D-3262). A ponta sem par vai com a oposta descarregada."""
    linhas: list[tuple[str, str, np.ndarray, np.ndarray]] = []
    por_ponta: dict[tuple, dict[tuple[str, int], np.ndarray]] = {}
    for lugar, d in demandas.items():
        vezes = Counter()
        for nome, v, k in zip(d.nomes, d.valores, d.ponta if d.ponta is not None else [0] * len(d)):
            por_ponta.setdefault((lugar, int(k)), {})[nome, vezes[nome, int(k)]] = v         # a peça de pilar treliçado repete as combinações
            vezes[nome, int(k)] += 1
    com_par = set()
    for a, b in pares:
        um, outro = por_ponta.get(a, {}), por_ponta.get(b, {})
        com_par |= {a, b}
        linhas += [(q[0], a[0] if a[0] == b[0] else f"{a[0]} e {b[0]}", _na_combinacao(um, *q), _na_combinacao(outro, *q)) for q in {**um, **outro}]
    linhas += [(nome, a[0], v, np.zeros(6)) for a, dela in por_ponta.items() if a not in com_par for (nome, _vez), v in dela.items()]
    if not linhas:
        return {}, {}
    va, vb = (np.array([x[k] for x in linhas]) for k in (2, 3))
    ua, ub = _relativos(va, rd), _relativos(vb, rd)
    painel, total = ua[:, 4] - ub[:, 4], np.hstack([ua, ub])
    achados = _governam([*_alvos(va, ua, rd, minimo), *_alvos(vb, ub, rd, minimo), painel, -painel], total, minimo)

    def cobre(q: int, k: int) -> bool:
        """Também com os lados trocados: o detalhe é o mesmo nos dois."""
        return any(_cobre(x[q], ua[k], minimo) and _cobre(y[q], ub[k], minimo) and (abs(painel[k]) <= minimo or s * painel[q] * painel[k] > 0
                   and abs(painel[k]) <= abs(painel[q]) + minimo) for x, y, s in ((ua, ub, 1), (ub, ua, -1)))
    ficam: list[int] = []
    for k in achados:
        if not any(cobre(q, k) for q in ficam):
            ficam.append(k)
    nomes = titulos([linhas[k][0] if len(demandas) == 1 else f"{linhas[k][0]}, {linhas[k][1]}" for k in ficam])
    return dict(zip(nomes, map(_caso, va[ficam]))), dict(zip(nomes, map(_caso, vb[ficam])))


def _na_combinacao(dela: dict, nome: str, vez: int) -> np.ndarray:
    """Os esforços na combinação `nome`; a peça que não recebe a sucção local fica com os da mesma combinação sem ela."""
    base = nome.removesuffix(ve.LOCAL)
    return next(dela[q] for q in ((nome, vez), (nome, 0), (base, vez), (base, 0)) if q in dela)


def _relativos(v: np.ndarray, rd: np.ndarray) -> np.ndarray:
    return np.where(np.abs(v / rd) < 1e-6, 0.0, v / rd)


def _caso(v) -> tuple[float, ...]:
    return tuple(round(float(x), 3) + 0.0 for x in v)


def titulos(bases: list[str]) -> list[str]:
    """Os nomes, com (2), (3)… nos repetidos."""
    feitos: list[str] = []
    for base in bases:
        titulo, j = base, 2
        while titulo in feitos:
            titulo, j = f"{base} ({j})", j + 1
        feitos.append(titulo)
    return feitos


def _alvos(v: np.ndarray, u: np.ndarray, rd: np.ndarray, minimo: float) -> list[np.ndarray]:
    """O que cada caso carrega em uma viga: governa o maior de cada linha."""
    n, vy, vz, mx, my, mz = u.T
    alvos = [sinal * c for c in (n, vy, vz, mx, my, mz) for sinal in (1, -1)]
    alvos += [sn * n + sm * my for sn in (1, -1) for sm in (1, -1)]                                        # as mesas
    alvos += [np.abs(u).sum(axis=1), np.abs(vz) + np.maximum(my, 0), np.abs(vz) + np.maximum(-my, 0), np.abs(vz) + np.maximum(n, 0),
              np.abs(n) + np.abs(my) + np.abs(mz), n + np.abs(mz), n + np.abs(my) + np.abs(mz)]
    # os chumbadores, |M|/z + N/2: com z perto de quatro vezes Mpl/Npl, em relação ao perfil fica |m| + 2n
    alvos += [2 * n + np.abs(my), 2 * n + np.abs(mz), 2 * n + np.abs(my) + np.abs(mz)]
    corte = np.hypot(v[:, 1], v[:, 2])               # kN: com pouca compressão falta atrito na base, e o parafuso não se alivia
    alvos += [corte / rd[2] + n, (corte + 0.3 * v[:, 0]) / rd[2], np.where(corte > minimo * rd[2], corte / np.maximum(-v[:, 0], 1.0), 0.0)]
    return alvos


def _governam(alvos: list[np.ndarray], u: np.ndarray, minimo: float) -> list[int]:
    achados = list(dict.fromkeys(int(a.argmax()) for a in alvos if a.max() > minimo))
    if not achados:
        achados = [int(np.abs(u).sum(axis=1).argmax())]
    return sorted(achados, key=lambda k: -float(np.abs(u[k]).sum()))


def _cobre(maior: np.ndarray, menor: np.ndarray, folga: float) -> bool:
    if maior[0] < 0 and menor[0] > maior[0] + folga:
        return False
    return bool(np.all((np.abs(menor) <= folga) | (np.sign(menor) == np.sign(maior)) & (np.abs(menor) <= np.abs(maior) + folga)))


# --- os grupos ----------------------------------------------------------------------------------------------------------
@dataclass
class Grupo:
    no: str
    tipo: str                                        # o da calculadora, de partida
    perfis: tuple[str, str]
    lugares: list[Lugar]
    demandas: list[Demanda] = field(default_factory=list)


def envoltoria(d: Demanda, rd: np.ndarray) -> np.ndarray:
    """Os doze máximos de um lugar, de cada esforço nos dois sentidos, em relação à resistência do perfil."""
    u = d.valores / rd
    return np.concatenate([np.maximum(u.max(axis=0), 0.0), np.maximum(-u.min(axis=0), 0.0)])


def agrupar(edificio, projeto, dos: list[Lugar], esforcos: Esforcos | None, tolerancia: float = SEMELHANTES) -> list[Grupo]:
    """Os lugares de mesmo tipo e mesmos perfis, juntos enquanto nenhum fica mais que `tolerancia` abaixo da envoltória do grupo. Sem pórtico, só pelos
    perfis. As vigas dos dois lados do pilar ficam sempre juntas, para terem o mesmo detalhe e a mesma conta (D-3262)."""
    familias: dict[tuple, list] = defaultdict(list)
    for x in dos:
        if not x.calculavel:
            continue
        d = esforcos.no_lugar(x) if esforcos is not None else None
        rd = resistencias(x.perfis[x.no == lgp.BASE], buscar_aco(aco_do_perfil(projeto, edificio, x.perfis[x.no == lgp.BASE])).fy)
        env = envoltoria(d, rd) if d is not None and len(d) else np.zeros(12)
        familias[(x.no, tipo_de_partida(x, d), x.perfis, d is None)].append((x, d, env))
    saida = []
    for (no, tipo, perfis, _sem), itens in familias.items():
        blocos = _com_a_oposta([x for x, _d, _e in itens])
        for juntos in _juntar([np.max([itens[k][2] for k in b], axis=0) for b in blocos], tolerancia):
            deles = [itens[k] for k in sorted(k for b in juntos for k in blocos[b])]
            saida.append(Grupo(no, tipo, perfis, [x for x, _d, _e in deles], [d for _x, d, _e in deles if d is not None]))
    return sorted(saida, key=lambda g: (lgp.NOS.index(g.no) if g.no != lgp.BASE else -1, g.perfis, min(tuple(reversed(x.ponto)) for x in g.lugares)))


def _com_a_oposta(dos: list[Lugar]) -> list[list[int]]:
    """Os índices de `dos`, com os lugares opostos no mesmo pilar no mesmo bloco."""
    bloco, onde = list(range(len(dos))), {x.pecas: k for k, x in enumerate(dos)}
    for (a, _i), (b, _j) in opostas(dos):
        velho, novo = bloco[onde[b.pecas]], bloco[onde[a.pecas]]
        bloco = [novo if q == velho else q for q in bloco]
    return [[k for k, q in enumerate(bloco) if q == b] for b in dict.fromkeys(bloco)]


def _juntar(envs: list[np.ndarray], tolerancia: float) -> list[list[int]]:
    """Do mais carregado para o menos: cada um entra no primeiro grupo em que todos continuam perto da envoltória."""
    grupos: list[tuple[list[int], np.ndarray, np.ndarray]] = []           # quem, o maior e o menor de cada esforço
    for k in sorted(range(len(envs)), key=lambda k: (-float(envs[k].sum()), k)):
        for g, (quem, maior, menor) in enumerate(grupos):
            alto, baixo = np.maximum(maior, envs[k]), np.minimum(menor, envs[k])
            if np.all(baixo >= (1.0 - tolerancia) * alto - MIUDO):
                grupos[g] = ([*quem, k], alto, baixo)
                break
        else:
            grupos.append(([k], envs[k], envs[k]))
    return [sorted(quem) for quem, _a, _b in grupos]


def tipo_de_partida(x: Lugar, d: Demanda | None) -> str:
    """A ponta rotulada no pórtico começa pela chapa simples na alma; a que tem momento, pela chapa de topo."""
    return lt.CHAPA_SIMPLES if d is not None and d.rotulada else TIPOS_DO_NO[x.no][0]


def aco_do_perfil(projeto, edificio, perfil: str) -> str:
    chave = ve.CRITERIO_DO_ACO[pf.perfil(perfil).familia]
    return cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor
