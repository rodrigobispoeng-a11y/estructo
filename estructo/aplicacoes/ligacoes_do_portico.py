"""MET.29: os lugares da estrutura que recebem ligação, os esforços do pórtico em cada um e a sugestão de grupos com o mesmo detalhe. Sem Qt.

Os esforços são os da verificação dos perfis (`aco.verificacao_edificio.Verificador`), combinação por combinação, na face do apoio e nos eixos da
calculadora «Ligação metálica»: a ação do resto da viga na ligação, com X saindo do apoio, Z para cima e Y completando (D-3260).
Os grupos juntam os lugares de mesmos perfis cujos esforços ficam perto da envoltória do grupo, que é com que ele se dimensiona (D-3261).
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from functools import lru_cache

import numpy as np

from estructo import criterios as cr
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lmef
from estructo.aco import ligacao_tipos as lt
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import aco as buscar_aco
from estructo.aco.secoes import secao
from estructo.aplicacoes import concreto_da_base as cb
from estructo.aplicacoes import nos_na_base as nb
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import ligacoes_projeto as lgp
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.conjuntos_metalicos import banzos_na_fundacao, prumos_da_fundacao
from estructo.modelo.elementos import APOIOS_PILAR

GAMA = 1.10                      # γa1 da NBR 8800, só para medir o esforço em relação ao perfil
TORTA = 0.02                     # tangente: a viga mais inclinada que isto não é a da calculadora
NO_PE = 0.02                     # m, da ponta da barra ao pé do pilar
PERTO = 0.02                     # m, entre os eixos das duas vigas opostas, ao longo da viga que as apoia
MESMO_NIVEL = 0.005              # m, entre as vigas dos dois lados do pilar que recebem o mesmo detalhe e a mesma conta
MESMO_PAINEL = 0.75              # m, entre as que dividem o painel da alma dele, em qualquer altura
SEMELHANTES = 0.30               # um lugar entra no grupo se os esforços dele não ficam mais que isto abaixo da envoltória
MIUDO = 0.05                     # diferença, em relação à resistência do perfil, que não separa ninguém
SEM_MOMENTO = 1e-3               # kN·m na ponta da barra: abaixo disto ela é rotulada
SO_FORMA = "ASTM A572 Gr. 50"    # o aço não conta para saber se as peças cabem
COMPONENTES = ("N", "Vy", "Vz", "Mx", "My", "Mz")
TIPOS_DO_NO = {lgp.MESA: (lt.TOPO, lt.SOLDADA, lt.CHAPA_SIMPLES), lgp.ALMA: (lt.TOPO, lt.SOLDADA, lt.CHAPA_SIMPLES), lgp.VIGA: (lt.CHAPA_SIMPLES,),
               lgp.BASE: (lt.BASE,), lgp.EMENDA: (lt.EMENDA_TOPO, lt.EMENDA_TALAS)}


@dataclass(frozen=True)
class Ponta:
    """Uma ocorrência da ligação: onde fica e os eixos de N, Vy e Vz na calculadora, com X do apoio para dentro da peça. `peca` é a que traz o
    esforço. `outras`: as barras que chegam ao mesmo pé, como a diagonal do pilar treliçado e o contraventamento, cuja força também passa pela base."""
    peca: str
    o: tuple
    X: tuple
    Y: tuple
    Z: tuple
    outras: tuple[str, ...] = ()


@dataclass(frozen=True)
class Lugar:
    pecas: tuple[str, ...]
    no: str                                          # onde se liga; vazio quando a calculadora ainda não trata este encontro
    ponto: tuple                                     # m
    perfis: tuple[str, str] = ("", "")               # viga e pilar ou viga de apoio
    pontas: tuple[Ponta, ...] = ()
    motivo: str = ""                                 # por que a calculadora não trata
    desnivel: float = 0.0                            # mm, do topo da viga ao da que a apoia, para cima
    concreto: cb.Concreto | None = None              # a fundação lançada sob a base (MET.20k)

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
    prumos = {q.id for q in prumos_da_fundacao(edificio)} | set(banzos_na_fundacao(edificio))         # a barra «Pilar», o montante e o banzo também têm base
    with gl.muitas(edificio, gl.MUITAS + 1):
        lidas = gl._LIDAS.por_id  # noqa: SLF001
        ids = [i for i in todas if lidas.get(i)]
        caixas = {i: (np.min([q.caixa[0] for q in lidas[i]], axis=0), np.max([q.caixa[1] for q in lidas[i]], axis=0)) for i in ids}
        baixo, alto = (np.array([caixas[i][k] for i in ids]).reshape(-1, 3) for k in (0, 1))
        for i in ids:
            if todas[i][0] == ps.PILAR or i in prumos:
                saida.append(_pe(edificio, i, todas))
        apoiados: list[tuple[str, np.ndarray]] = []
        no_pilar: list[Ponta] = []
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
                    no_pilar += x.pontas if todas[j][0] == ps.PILAR else ()
                if a < b and ps.PILAR not in (todas[i][0], todas[j][0]):
                    pares.append((i, j))
        for i, j in pares:
            x = _emenda(edificio, i, j)
            if x is not None and not any(k in (i, j) and math.dist(o, x.ponto) < 0.6 for k, o in apoiados):
                saida.append(x)
    # a ponta que está num pilar não se liga também à viga que passa por ele
    saida = [x for x in saida if not (len(x.pecas) == 2 and x.pontas and todas[x.pecas[1]][0] != ps.PILAR and x.no != lgp.EMENDA and all(
        any(p.peca == q.peca and math.dist(p.o, q.o) < 0.6 and np.dot(p.X, q.X) > 0.9 for q in no_pilar) for p in x.pontas))]
    return sorted(saida, key=lambda x: (round(x.ponto[2], 2), round(x.ponto[1], 2), round(x.ponto[0], 2), x.pecas))


def _obra(edificio, tipo: str, pecas):
    return gl._Obra(edificio, lgm.LigacaoMetalica(tipo=tipo, pecas=list(pecas)))  # noqa: SLF001


def _t(v) -> tuple:
    return tuple(round(float(c), 9) + 0.0 for c in v)


def _ponta(peca: str, o, X, Z) -> Ponta:
    return Ponta(peca, _t(o), _t(X), _t(np.cross(Z, X)), _t(Z))


def _de_i(nome: str) -> bool:
    return pf.perfil(nome).forma == "I"


def _chegam_ao_pe(edificio, i: str, pe) -> tuple[str, ...]:
    """As barras de aço que terminam no pé da peça `i` ou passam por ele."""
    barras = [b for b in edificio.barras_metalicas if b.id != i]
    if not barras:
        return ()
    p = np.array([(b.inicio, b.fim) for b in barras], float) - np.asarray(pe, float)
    d = p[:, 1] - p[:, 0]
    t = np.clip(-(p[:, 0] * d).sum(axis=1) / np.maximum((d * d).sum(axis=1), 1e-12), 0.0, 1.0)
    return tuple(barras[k].id for k in np.flatnonzero(np.linalg.norm(p[:, 0] + t[:, None] * d, axis=1) < NO_PE))


def _pe(edificio, i: str, todas) -> Lugar:
    q, pe, fora = min(((q, p, n) for q in _obra(edificio, lgm.BASE, [i]).de[i] for p, n in gl._pontas(q)), key=lambda t: t[1][2])  # noqa: SLF001
    forma, invertida = pf.perfil(q.nome).forma, q.R[2, 0] < 0                        # lançada de cima para baixo
    motivo = "" if forma in lt.FORMAS_NA_BASE and fora[2] < -0.9999 else f"base de {q.nome}: a calculadora só tem perfil I, H, U ou cantoneira a prumo"
    if not motivo and forma == "L" and invertida:
        motivo = "a cantoneira está lançada de cima para baixo: inverta a barra para calcular a base"
    motivo = _sem_bloco(todas[i][1], pe, todas) or motivo
    alma = -q.R[:, 2] if forma == "U" and invertida else q.R[:, 2]                   # a alma do U fica do mesmo lado também na barra invertida
    ponta = _ponta(i, pe, np.array([0.0, 0.0, 1.0]), alma)                           # N, Vy e Vz da base: para cima, nas mesas e na alma
    ponta = replace(ponta, outras=_chegam_ao_pe(edificio, i, pe) if not motivo else ())
    concreto, falta = cb.sob_o_pe(edificio, i, pe, alma) if not motivo else (None, "")
    motivo = motivo or falta
    return Lugar((i,), "" if motivo else lgp.BASE, _t(pe), ("", q.nome), (ponta,), motivo, concreto=concreto)


def _sem_bloco(pilar, pe, todas) -> str:
    """Por que o pé não é placa de base sobre concreto no solo; vazio quando é."""
    nasce = getattr(pilar, "nasce_em", "")            # a barra que chega à fundação não tem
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
    na_mesa = {bool(gl._extensao(x.w, x, x.X)[1] <= 1.0) for x in es}  # noqa: SLF001
    em_pe = {x.em_pe for x in es}
    no = lgp.VIGA if True not in em_pe else lgp.MESA if na_mesa == {True} else lgp.ALMA
    niveis = [gl._extensao(x.w, x, x.Z)[1] - 1000 * secao(viga).h / 2 for x in es] if no == lgp.VIGA and _de_i(viga) else [0.0]  # noqa: SLF001
    if not _de_i(viga):
        motivo = f"{viga}: a calculadora só tem viga de perfil I ou H"
    elif not _de_i(apoio):
        motivo = f"{'viga de apoio' if no == lgp.VIGA else 'pilar'} {apoio}: a calculadora só tem apoio de perfil I ou H"
    elif len(em_pe) > 1 or len(na_mesa) > 1 or max(niveis) - min(niveis) > 1000 * MESMO_NIVEL:
        motivo = "chega a lugares diferentes do mesmo apoio"
    elif no == lgp.VIGA and na_mesa == {True}:
        motivo = "não chega à alma da viga de apoio"
    elif any(abs(x.tan) > TORTA for x in es):
        motivo = f"chega inclinada {'à viga de apoio' if no == lgp.VIGA else 'ao pilar'}"
    elif no != lgp.MESA and any(abs(float(x.w.R[:, 0] @ (x.Z if x.em_pe else x.Y))) < math.cos(TORTA) for x in es):
        motivo = "o apoio é inclinado"
    else:
        motivo = "" if (cabe := cabem(no, viga, apoio, float(round(niveis[0]))))[0] else cabe[1]
    pontas = tuple(_ponta(i, x.o, x.X, x.Z) for x in es)
    return Lugar((i, j), "" if motivo else no, _t(e.o), (viga, apoio), pontas, motivo, float(round(niveis[0])))


@lru_cache(maxsize=4096)
def cabem(no: str, viga: str, apoio: str, desnivel: float) -> tuple[tuple[str, ...], str]:
    """(os tipos de ligação que se montam com as medidas usuais, o motivo quando nenhum serve). Na mesa do pilar todos começam."""
    if no == lgp.MESA:
        return TIPOS_DO_NO[no], ""
    servem, motivo = [], ""
    for tipo in TIPOS_DO_NO[no]:
        try:
            p = lt.sugerir(tipo, *(gd.barra(n, x, SO_FORMA) for n, x in (("Viga", viga), ("Pilar", apoio))), apoio=no, desnivel=desnivel)
            lt.montar(replace(p, casos={"": (0.0,) * 6}))
            servem.append(tipo)
        except lmef.LigacaoInvalida as erro:
            motivo = str(erro)
    return tuple(servem), motivo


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
    """Os pares de ocorrências (lugar, qual ponta) que chegam ao mesmo apoio de lados opostos, com os eixos a menos de `desnivel` um do outro (D-3262). Cada ponta
    faz par uma vez só, a começar pelas mais próximas; com `todas`, com cada uma das que estão perto."""
    no_apoio: dict[str, list] = defaultdict(list)
    for x in dos:
        if x.no in lgp.NO_APOIO:
            no_apoio[x.pecas[1]] += [(x, k) for k in range(len(x.pontas))]
    pares = []
    for pontas in no_apoio.values():
        perto = []
        for i, (x, k) in enumerate(pontas):
            p = x.pontas[k]
            for j in range(i + 1, len(pontas)):
                y, m = pontas[j]
                q = y.pontas[m]
                if x.no != y.no or sum(c * d for c, d in zip(p.X, q.X)) > -0.9 or \
                        x.no == lgp.VIGA and abs(sum((c - d) * e for c, d, e in zip(p.o, q.o, p.Y))) > PERTO:
                    continue
                if (dz := abs(p.o[2] - q.o[2])) < desnivel:
                    perto.append((dz, i, j))
        usadas: set[int] = set()
        for _dz, i, j in perto if todas else sorted(perto):
            if todas or not usadas & {i, j}:
                usadas |= {i, j}
                pares.append((pontas[i], pontas[j]))
    return pares


# --- vigas opostas de perfis ou níveis diferentes (MET.29d, D-3266) -------------------------------------------------------
def iguais(a: tuple[Lugar, int], b: tuple[Lugar, int]) -> bool:
    """Se um detalhe só serve às duas: mesmo perfil e mesmo nível."""
    return a[0].perfis == b[0].perfis and abs(a[0].pontas[a[1]].o[2] - b[0].pontas[b[1]].o[2]) < MESMO_NIVEL


def _topo(a: tuple[Lugar, int]) -> float:
    return 1000 * a[0].pontas[a[1]].o[2] + 500 * secao(a[0].perfis[0]).h


@dataclass(frozen=True)
class DoisLados:
    """O que as duas vigas opostas têm de diferente: perfil e desnível, este como a calculadora o conta (`Parametros.desnivel`)."""
    perfis: tuple[str, str]
    desniveis: tuple[float, float]

    def combina(self, outro: DoisLados) -> bool:
        return self.perfis == outro.perfis and all(abs(a - b) <= 1000 * MESMO_NIVEL for a, b in zip(self.desniveis, outro.desniveis))


def _dois_lados(a: tuple[Lugar, int], b: tuple[Lugar, int]) -> DoisLados:
    na_viga = a[0].no == lgp.VIGA
    return DoisLados((a[0].perfis[0], b[0].perfis[0]), (a[0].desnivel, b[0].desnivel) if na_viga else (0.0, float(round(_topo(a) - _topo(b)))))


def lados(dos: list[Lugar], ja: dict[tuple, int] | None = None) -> tuple[dict[tuple, int], DoisLados | None]:
    """(o lado de cada lugar, o que os lados têm de diferente). Com um detalhe só, tudo é lado 0. Senão, todo lugar tem de ter a viga oposta em `dos`, e todos os
    pares têm de ser iguais entre si. O lado 0 é o da viga mais alta, ou o que `ja` disser."""
    um_so = len({(x.no, x.perfis) for x in dos}) == 1 and max(x.desnivel for x in dos) - min(x.desnivel for x in dos) <= 1000 * MESMO_NIVEL
    pares = opostas(dos, MESMO_PAINEL)
    try:
        if um_so and all(iguais(a, b) for a, b in pares):
            return {x.pecas: 0 for x in dos}, None
        return _dividir(dos, pares, ja or {})
    except lmef.LigacaoInvalida:
        if um_so:                                    # mesmos perfis: o detalhe serve a todos, e a conta das duas juntas fica com o aviso
            return {x.pecas: 0 for x in dos}, None
        raise


def _dividir(dos, pares, ja) -> tuple[dict[tuple, int], DoisLados]:
    lado: dict[tuple, int] = {}
    achados: list[DoisLados] = []
    alto = lambda q: (secao(q[0].perfis[0]).h, q[0].perfis[0], round(_topo(q)))  # noqa: E731
    vira = None
    for a, b in pares:
        a, b = sorted((a, b), key=alto, reverse=True)
        if vira is None and (a[0].pecas in ja or b[0].pecas in ja):
            vira = ja.get(a[0].pecas, 1 - ja.get(b[0].pecas, 1)) == 1
        achados.append((a, b))
    for a, b in achados:
        for x, k in ((a[0], int(bool(vira))), (b[0], 1 - int(bool(vira)))):
            if lado.setdefault(x.pecas, k) != k:
                raise lmef.LigacaoInvalida("a mesma viga está nos dois lados, com vigas opostas diferentes")
    if len(lado) != len(dos):
        raise lmef.LigacaoInvalida("só nós do mesmo tipo e com os mesmos perfis recebem o mesmo detalhe, a não ser as duas vigas opostas de um apoio")
    tipos = [_dois_lados(b, a) if vira else _dois_lados(a, b) for a, b in achados]
    if not all(tipos[0].combina(q) for q in tipos) or len({(x.no, x.perfis[1]) for x in dos}) != 1:
        raise lmef.LigacaoInvalida("os pares de vigas opostas não têm todos os mesmos perfis e desníveis")
    return lado, tipos[0]


@lru_cache(maxsize=4096)
def juntas_montam(no: str, tipo: str, apoio: str, d: DoisLados) -> bool:
    """Se as duas vigas cabem na mesma conta, com as medidas usuais."""
    a, b, q = (gd.barra(n, x, SO_FORMA) for n, x in (("Viga", d.perfis[0]), ("Viga", d.perfis[1]), ("Pilar", apoio)))
    try:
        p = replace(lt.sugerir(tipo, a, q, apoio=no, desnivel=d.desniveis[0]), casos={"": (0.0,) * 6})
        g = lt.montar(lt.sugerir_outra(p, b, d.desniveis[1]))
        for x in g.parafusos:
            lmef.pontas_do_parafuso(g, x)            # a porca não pode bater na outra ligação
    except lmef.LigacaoInvalida:
        return False
    return True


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
        lidos = [self._com_as_outras(p) for p in x.pontas]
        if not lidos or any(q is None for q in lidos):
            return None
        valores, rotulada = np.concatenate([q[1] for q in lidos]), x.no in lgp.NO_APOIO and all(q[2] for q in lidos)
        if rotulada:                                 # a rótula do pórtico está no eixo do apoio; a da ligação, na face dele (D-3260)
            valores[:, 3:] = 0.0
        return Demanda([n for q in lidos for n in q[0]], valores, rotulada, np.repeat(np.arange(len(lidos)), [len(q[0]) for q in lidos]))

    def nas_barras(self, x: Lugar, ids) -> np.ndarray | None:
        """kN, a normal de cada barra de `ids` no pé `x` (colunas), nas combinações de `no_lugar` (linhas); tração positiva. None quando o pórtico não tem uma delas."""
        p, colunas = x.pontas[0], []
        do_pe = self._na_ponta(p)
        for i in ids:
            trechos = [q for k in self.da_peca.get(i, ()) for b in self.v.pecas[k].barras for q in ((b.no_i, b.no_j), (b.no_j, b.no_i))]
            if do_pe is None or not trechos:
                return None
            a, c = min(trechos, key=lambda q: math.dist(self.xyz[q[0]], p.o))
            d = (self.xyz[c] - self.xyz[a]) / np.linalg.norm(self.xyz[c] - self.xyz[a])
            lido = self._na_ponta(p, i, d)
            if lido is None or (linhas := _mesmas_combinacoes(do_pe[0], lido[0])) is None:
                return None
            colunas.append(lido[1][linhas, :3] @ (np.array([p.X, p.Y, p.Z]) @ d))
        return np.column_stack(colunas)

    def _com_as_outras(self, p: Ponta) -> tuple[list[str], np.ndarray, bool] | None:
        """O que chega ao pé pela peça e pelas outras barras dele, combinação por combinação: juntas são a reação da base."""
        r = self._na_ponta(p)
        if r is None:
            return None
        for i, perto, longe in self._no_pe(p):
            nomes, valores, _rotulada = self._na_ponta(p, i, (longe - perto) / np.linalg.norm(longe - perto))
            if (linhas := _mesmas_combinacoes(r[0], nomes)) is None:
                return None
            r = r[0], r[1] + valores[linhas], False
        return r

    def _no_pe(self, p: Ponta) -> list[tuple[str, np.ndarray, np.ndarray]]:
        """(peça, nó do pé, outro nó) de cada trecho das outras barras que sai do nó do pé: a que passa por ele chega dos dois lados. O nó de cada barra é um só, o
        mais perto; a que não tem nó ali no pórtico não descarrega nele."""
        saem = []
        for i in p.outras:
            trechos = [q for k in self.da_peca.get(i, ()) for b in self.v.pecas[k].barras for q in ((b.no_i, b.no_j), (b.no_j, b.no_i))]
            if trechos and math.dist(self.xyz[no := min(trechos, key=lambda q: math.dist(self.xyz[q[0]], p.o))[0]], p.o) < 5 * NO_PE:
                saem += [(i, self.xyz[a], self.xyz[c]) for a, c in trechos if a == no]
        return saem

    def _na_ponta(self, p: Ponta, peca: str = "", para_dentro=None) -> tuple[list[str], np.ndarray, bool] | None:
        """(combinações, esforços nos eixos de `p`, se a ponta é rotulada). `peca` e `para_dentro`: outra barra na mesma ponta e a direção dela."""
        o, X = np.array(p.o), np.array(p.X if para_dentro is None else para_dentro)
        melhor = None
        for k in self.da_peca.get(peca or p.peca, ()):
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


def _mesmas_combinacoes(de: list[str], em: list[str]) -> list[int] | None:
    """A linha de `em` de cada combinação de `de`. A que se repete, como no banzo com a curvatura inicial para os dois lados, casa com a de mesma ordem ou, se a
    outra barra só a tem uma vez, com essa."""
    onde, vez, saida = defaultdict(list), Counter(), []
    for k, n in enumerate(em):
        onde[n].append(k)
    for n in de:
        if not onde[n]:
            return None
        saida.append(onde[n][min(vez[n], len(onde[n]) - 1)])
        vez[n] += 1
    return saida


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


def casos_de_calculo(demandas: dict[str, Demanda], rd: np.ndarray, minimo: float = 0.005, das_barras: dict[str, np.ndarray] | None = None):
    """Os casos que governam, entre todas as combinações e lugares: os extremos de cada esforço e das somas que carregam as mesas e os parafusos.
    Sai o caso que outro cobre em todos os esforços, com o mesmo sinal; na compressão, só o de mesma compressão, porque ela alivia parafusos e
    chumbadores. `das_barras`: lugar → kN de cada barra presa na chapa de nó da base, por linha da demanda; com elas entram também os extremos de cada uma, e a saída
    é (os casos, caso → as forças nas barras)."""
    quem = [(lugar, nome) for lugar, d in demandas.items() for nome in d.nomes]
    if not quem:
        return {} if das_barras is None else ({}, {})
    v = np.concatenate([d.valores for d in demandas.values()])
    u = _relativos(v, rd)
    alvos, f = _alvos(v, u, rd, minimo), None
    if das_barras is not None:
        f = np.concatenate([das_barras[lugar] for lugar in demandas])
        alvos += [sinal * c / rd[2] for c in f.T for sinal in (1, -1)]
    achados = _governam(alvos, u, minimo)
    if f is not None:
        achados.sort(key=lambda k: -float(np.abs(u[k]).sum() + np.abs(f[k]).sum() / rd[2]))
    ficam: list[int] = []
    for k in achados:
        if not any(_cobre(u[q], u[k], minimo) and (f is None or _cobrem(f[q] / rd[2], f[k] / rd[2], minimo)) for q in ficam):
            ficam.append(k)
    nomes = titulos([quem[k][1] if len(demandas) == 1 else f"{quem[k][1]}, {quem[k][0]}" for k in ficam])
    casos = dict(zip(nomes, map(_caso, v[ficam])))
    return casos if f is None else (casos, dict(zip(nomes, map(_caso, f[ficam]))))


def casos_dos_dois_lados(demandas: dict[str, Demanda], pares, rd: np.ndarray, minimo: float = 0.005, rd_da_outra: np.ndarray | None = None,
                         do_outro_lado=(), na_alma: bool = False) -> tuple[dict[str, tuple], dict[str, tuple]]:
    """Os casos que governam quando há viga dos dois lados do pilar: (os da viga, os da oposta na mesma combinação). `pares`: ((lugar, ponta), (lugar,
    ponta)) opostas. Além do que carrega cada lado, entra o que carrega o painel da alma do pilar: a diferença entre os momentos, porque X de cada
    viga sai do nó e momentos iguais se equilibram (D-3262). A ponta sem par vai com a oposta descarregada.
    Com detalhes diferentes, `rd_da_outra` é a do perfil do lado 1 e `do_outro_lado`, os lugares dele, que vêm em segundo nos pares. `na_alma`: os parafusos podem
    atravessar a alma do apoio e levar os cortantes das duas."""
    trocam, rd_b = rd_da_outra is None, rd if rd_da_outra is None else rd_da_outra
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
    linhas += [(nome, a[0], *((np.zeros(6), v) if a[0] in do_outro_lado else (v, np.zeros(6)))) for a, dela in por_ponta.items() if a not in com_par
               for (nome, _vez), v in dela.items()]
    if not linhas:
        return {}, {}
    va, vb = (np.array([x[k] for x in linhas]) for k in (2, 3))
    ua, ub = _relativos(va, rd), _relativos(vb, rd_b)
    # o painel corta com M/z de cada viga: com alturas diferentes, valem a diferença dos momentos e a das forças nas mesas
    paineis, total = ((va[:, 4] - vb[:, 4]) / max(rd[4], rd_b[4]), ua[:, 4] - ub[:, 4]), np.hstack([ua, ub])
    juntos = [s * (va[:, 2] + vb[:, 2]) / max(rd[2], rd_b[2]) for s in (1, -1)] if na_alma else []
    achados = _governam([*_alvos(va, ua, rd, minimo), *_alvos(vb, ub, rd_b, minimo), *(s * q for q in paineis for s in (1, -1)), *juntos], total, minimo)

    def cobre(q: int, k: int) -> bool:
        """Também com os lados trocados, quando o detalhe é o mesmo nos dois."""
        return any(_cobre(x[q], ua[k], minimo) and _cobre(y[q], ub[k], minimo) and all(abs(e[k]) <= minimo or s * e[q] * e[k] > 0 and abs(e[k]) <= abs(e[q]) + minimo
                                                                                      for e in paineis)
                   for x, y, s in (((ua, ub, 1), (ub, ua, -1)) if trocam else ((ua, ub, 1),)))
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
    return _cobrem(maior, menor, folga)


def _cobrem(maior: np.ndarray, menor: np.ndarray, folga: float) -> bool:
    return bool(np.all((np.abs(menor) <= folga) | (np.sign(menor) == np.sign(maior)) & (np.abs(menor) <= np.abs(maior) + folga)))


# --- os grupos ----------------------------------------------------------------------------------------------------------
@dataclass
class Grupo:
    no: str
    tipo: str                                        # o da calculadora, de partida
    perfis: tuple[str, str]
    lugares: list[Lugar]
    demandas: list[Demanda] = field(default_factory=list)
    lados: dict[tuple, int] = field(default_factory=dict)            # peças → lado, com `diferentes`
    diferentes: DoisLados | None = None


def envoltoria(d: Demanda, rd: np.ndarray) -> np.ndarray:
    """Os doze máximos de um lugar, de cada esforço nos dois sentidos, em relação à resistência do perfil."""
    u = d.valores / rd
    return np.concatenate([np.maximum(u.max(axis=0), 0.0), np.maximum(-u.min(axis=0), 0.0)])


def agrupar(edificio, projeto, dos: list[Lugar], esforcos: Esforcos | None, tolerancia: float = SEMELHANTES) -> list[Grupo]:
    """Os lugares de mesmo tipo e mesmos perfis, juntos enquanto nenhum fica mais que `tolerancia` abaixo da envoltória do grupo. Sem pórtico, só pelos
    perfis. As vigas dos dois lados do apoio ficam sempre juntas, na mesma conta (D-3262), também com perfis ou níveis diferentes (D-3266)."""
    itens = {}
    for x in dos:
        if x.calculavel:
            d = esforcos.no_lugar(x) if esforcos is not None else None
            perfil = x.perfis[x.no == lgp.BASE]
            rd = resistencias(perfil, buscar_aco(aco_do_perfil(projeto, edificio, perfil)).fy)
            itens[x.pecas] = x, d, envoltoria(d, rd) if d is not None and len(d) else np.zeros(12)
    familias: dict[tuple, list] = defaultdict(list)
    for bloco, lado, dif in _blocos([x for x, _d, _e in itens.values()], lambda x: tipo_de_partida(x, itens[x.pecas][1])):
        deles = [itens[x.pecas] for x in bloco]
        tipos = [tipo_de_partida(x, d) for x, d, _e in deles]
        tipo = tipo_do_par(bloco[0].no, tipos, bloco[0].perfis[1], dif) if dif else mais_rigido(bloco[0].no, tipos)
        env = [np.max([e for x, _d, e in deles if lado[x.pecas] == k], axis=0) for k in ((0, 1) if dif else (0,))]
        um = next(x for x in bloco if not lado[x.pecas])
        familias[(um.no, tipo, um.perfis, um.desnivel, dif, um.concreto and (um.concreto.altura, um.concreto.fck), nb.arrumacao(edificio, um), any(d is None for _x, d, _e in deles))].append((bloco, lado, np.concatenate(env)))
    saida = []
    for (no, tipo, perfis, _nivel, dif, _concreto, _nos, _sem), blocos in familias.items():
        for juntos in _juntar([e for _b, _l, e in blocos], tolerancia):
            meus = {x.pecas: lado[x.pecas] for k in juntos for bloco, lado, _e in (blocos[k],) for x in bloco}
            deles = [q for pecas, q in itens.items() if pecas in meus]
            saida.append(Grupo(no, tipo, perfis, [x for x, _d, _e in deles], [d for _x, d, _e in deles if d is not None], meus, dif))
    return sorted(saida, key=lambda g: (lgp.NOS.index(g.no) if g.no != lgp.BASE else -1, g.perfis, min(tuple(reversed(x.ponto)) for x in g.lugares)))


def mais_rigido(no: str, tipos) -> str:
    """O tipo que serve às duas vigas opostas: basta uma com momento para a ligação das duas começar pelo que o leva."""
    return min(tipos, key=TIPOS_DO_NO[no].index)


def tipo_do_par(no: str, tipos, apoio: str, dif: DoisLados) -> str:
    """O primeiro tipo, a partir do mais rígido deles, em que as duas vigas diferentes cabem juntas; vazio quando em nenhum."""
    todos = TIPOS_DO_NO[no]
    return next((t for t in todos[todos.index(mais_rigido(no, tipos)):] if juntas_montam(no, t, apoio, dif)), "")


def _blocos(dos: list[Lugar], tipo) -> list[tuple[list[Lugar], dict[tuple, int], DoisLados | None]]:
    """Os lugares que não se separam, pelas vigas opostas: (lugares, lado de cada um, o que os lados têm de diferente)."""
    pares, onde = opostas(dos, MESMO_PAINEL), {x.pecas: k for k, x in enumerate(dos)}
    ligados = lambda quais: _ligados(len(dos), [(onde[a[0].pecas], onde[b[0].pecas]) for a, b in quais])  # noqa: E731
    mesmos = [(a, b) for a, b in pares if iguais(a, b)]
    presos, saida, feitos = {x.pecas for par in mesmos for x, _k in par}, [], set()
    for ks in ligados([par for par in pares if not iguais(*par) and not presos & {x.pecas for x, _k in par}]):
        bloco = [dos[k] for k in ks]
        if len(bloco) == 1:
            continue
        try:
            lado, dif = lados(bloco)
        except lmef.LigacaoInvalida:
            continue
        if dif is not None and tipo_do_par(bloco[0].no, map(tipo, bloco), bloco[0].perfis[1], dif):
            saida.append((bloco, lado, dif))
            feitos |= set(ks)
    for ks in ligados(mesmos):
        if not feitos & set(ks):
            saida.append(([dos[k] for k in ks], {dos[k].pecas: 0 for k in ks}, None))
    return sorted(saida, key=lambda b: onde[b[0][0].pecas])


def _ligados(n: int, pares) -> list[list[int]]:
    bloco = list(range(n))
    for a, b in pares:
        velho, novo = bloco[b], bloco[a]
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
    if d is not None and d.rotulada:
        return lt.CHAPA_SIMPLES
    return cabem(x.no, *x.perfis, x.desnivel)[0][0] if x.no in lgp.NO_APOIO else TIPOS_DO_NO[x.no][0]


def aco_do_perfil(projeto, edificio, perfil: str) -> str:
    chave = ve.CRITERIO_DO_ACO[pf.perfil(perfil).familia]
    return cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor
