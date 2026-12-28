"""O lote e a fase de cada elemento de aço do modelo e as cores deles no 3D (AS.8b). Sem Qt.

Lê só o que o modelo guarda, sem montar a fabricação: serve para pintar a cada comando. O elemento soldado noutro e a barra de tesoura têm o
lote da peça que sai da fábrica, como em `listas_aco`. AS.8c: a viga e o pilar com trechos em lotes diferentes se dividem pelos sólidos que o 3D
já desenha, um por vão ou por lance.
"""
from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from itertools import pairwise

from estructo.aco import fabricacao as fb
from estructo.aplicacoes.listas_aco import ordem
from estructo.mapa_aproveitamento import FASE, LOTE, LOTES, Classe
from estructo.modelo import lotes_aco as la
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.marcas_fixas import SEPARADOR

NOMES = {LOTE: "Lote", FASE: "Fase"}
SEM, VARIOS = "sem", "varios"                      # as chaves das duas classes que não são um lote; a de um lote é «=nome»
CORES = ("#2F7FC1", "#E0862B", "#3E9F52", "#B5478F", "#7A5CC9", "#1FA3A3", "#B8A21F", "#C4473A", "#8A5A33", "#5E8FD9", "#86B83B", "#D47FB0")
COR_SEM, COR_VARIOS = "#A3ACB5", "#E6007E"


def elementos(edificio) -> list[str]:
    """Os ids do que é de aço e pode ir num lote: pilares, vigas, barras e chapas. O parafuso segue a peça que ele prende."""
    return [*(p.id for p in edificio.pilares if any(x.perfil for x in p.lances)), *(v.id for pav in edificio.pavimentos for v in pav.vigas if v.perfil),
            *(b.id for b in edificio.barras_metalicas), *(c.id for c in edificio.chapas_metalicas)]


def valores(edificio, campo: str, ids: Iterable[str] | None = None) -> dict[str, frozenset[str]]:
    """{id: os lotes ou fases dele}; "" é sem lote. Mais de um: a viga com trechos em lotes diferentes. `ids`: só estes, se forem de aço."""
    o = la.da(edificio)
    quais = elementos(edificio)
    if ids is not None:
        ids = set(ids)
        quais = [i for i in quais if i in ids]
    if o is None or not quais:
        return dict.fromkeys(quais, frozenset({""}))
    guardados = getattr(o, campo + "s")
    por_id: dict[str, set[str]] = {}
    quantos: Counter = Counter()
    for chave, v in guardados.items():
        ident, separador, _n = chave.partition(SEPARADOR)
        if separador:
            por_id.setdefault(ident, set()).add(v)
        quantos[ident] += 1
    for ident, vs in por_id.items():                          # o trecho sem lote ao lado de outro com lote
        if quantos[ident] < len(o.lugares.get(ident, ())):
            vs.add("")
    dono = _donos(edificio)

    def do(ident: str) -> frozenset[str]:
        onde = dono.get(ident, ident)
        base = onde.partition(SEPARADOR)[0]
        if onde != base:                                     # uma repetição da tesoura
            return frozenset({guardados.get(onde) or guardados.get(base, "")})
        return frozenset(por_id.get(base) or {guardados.get(base, "")})
    return {i: do(i) for i in quais}


def _donos(edificio) -> dict[str, str]:
    """{elemento: a chave da peça que o leva}, dos que vão noutra."""
    das_trelicas = {b.id: onde for _n, _t, barras, onde in fb.das_trelicas(edificio) for _k, b in barras}
    saida = dict(das_trelicas)
    for c in ps.conjuntos(edificio):
        for i in c.ids:
            if i not in das_trelicas:
                saida[i] = next((das_trelicas[j] for j in c.ids if j in das_trelicas), c.principal)
    for d in edificio.detalhamentos_metalicos:               # a peça que o arquivo traz inteira e tem várias barras (AS.2i e AS.2m)
        varias = [x for p in d.pecas for x in p.lugares if x.outros and x.elemento_id]
        vencidos = pd.vencidos(edificio, d) if varias else ()
        for x in varias:
            if vencidos.isdisjoint(x.elementos):
                saida |= dict.fromkeys(x.outros, saida.get(x.elemento_id, x.elemento_id))
    return saida


@dataclass(frozen=True)
class Trecho:
    """O vão da viga ou o lance do pilar, com o lote ou a fase da peça de fábrica dele."""
    solido: str                                              # o id do sólido dele no 3D
    caixa: tuple[float, ...]                                 # m: (x0, y0, z0, x1, y1, z1)
    valor: str

    def longe(self, ponto) -> float:
        return math.hypot(*(max(self.caixa[k] - v, v - self.caixa[k + 3], 0.0) for k, v in enumerate(ponto)))


@dataclass(frozen=True)
class Pintura:
    """O que pintar: o valor de cada elemento e os trechos dos que mudam de lote no meio."""
    valores: dict[str, frozenset[str]]
    trechos: dict[str, tuple[Trecho, ...]]

    @property
    def por_solido(self) -> dict[str, frozenset[str]]:
        """{elemento ou sólido do trecho: o valor}, para `classes` e `cores`."""
        return {i: v for i, v in self.valores.items() if i not in self.trechos} | {
            t.solido: frozenset({t.valor}) for ts in self.trechos.values() for t in ts}

    def contar(self, ids=None) -> Counter:
        """Os elementos de cada classe; o dividido conta uma vez em cada lote dele."""
        return Counter(c for i, v in self.valores.items() if ids is None or i in ids
                       for c in ({classe(frozenset({t.valor})) for t in self.trechos[i]} if i in self.trechos else (classe(v),)))


def pintura(edificio, campo: str, prontos: dict[str, list] | None = None, criterios=()) -> Pintura:
    """O lote de cada elemento e, no que tem trechos em lotes diferentes, o de cada trecho. Fica inteiro, em «lotes diferentes», o elemento em que
    os sólidos do 3D não mostram todos os trechos, como o lance único de pilar com emenda no meio. `prontos`: os sólidos que o 3D já tem, para não
    montar de novo os das vigas a cada comando."""
    do_aco = valores(edificio, campo)
    varios = {i for i, v in do_aco.items() if len(v) > 1}
    if not varios:
        return Pintura(do_aco, {})
    o, dono = la.da(edificio), _donos(edificio)
    principais = {dono.get(i, i).partition(SEPARADOR)[0] for i in varios}
    trechos: dict[str, tuple[Trecho, ...]] = {}
    regioes: dict[str, tuple[Trecho, ...]] = {}              # onde vai cada peça de fábrica, para achar a do que está soldado nela
    for i, solidos in _das_vigas(edificio, principais, prontos or {}).items():
        regioes[i] = trechos[i] = _dos_vaos(o, campo, i, solidos)
    pilares = [p for p in edificio.pilares if p.id in principais and p.id in o.lugares]
    if pilares:
        from estructo.geometria.solidos import solidos_do_pilar
        from estructo.modelo.ligacoes_modelo import dos_perfis
        regras, ligadas = fb.regras(edificio, criterios), dos_perfis(edificio)
        for p in pilares:
            if (solidos := solidos_do_pilar(edificio, p)) and all(getattr(s, "perfil", "") for s in solidos):
                z = 1000 * solidos[0].z0 + regras.grout
                cortes = fb.emendas_do_pilar([(1000 * s.z0, 1000 * s.z1, s.perfil) for s in solidos], z, regras, ligadas.get(p.id))[0]
                regioes[p.id], trechos[p.id] = _dos_lances(o, campo, p.id, solidos, [(z + c[0]) / 1000 for c in cortes])
    novos = dict(do_aco)
    for i in varios:
        onde = dono.get(i, i).partition(SEPARADOR)[0]
        if onde != i and (perto := regioes.get(onde)) and (c := _centro(edificio, i)) is not None:
            novos[i] = frozenset({min(perto, key=lambda t, c=c: t.longe(c)).valor})
    return Pintura(novos, {i: ts for i, ts in trechos.items() if i in varios and dono.get(i, i) == i and {t.valor for t in ts} >= do_aco[i]})


def _das_vigas(edificio, quais: set[str], prontos: dict[str, list]) -> dict[str, list]:
    das_vigas = {v.id for pav in edificio.pavimentos for v in pav.vigas if v.id in quais}
    saida = {i: prontos[i] for i in das_vigas if prontos.get(i)}
    if faltam := das_vigas - saida.keys():
        from estructo.geometria.solidos_metalicos import das_vigas as montar
        saida |= montar(edificio, faltam)
    return saida


def _das_pecas(o, campo: str, ident: str, meios) -> list[str]:
    """O lote ou a fase das peças do elemento, pelo lugar de cada uma, na mesma regra da lista."""
    lidos = la.valores(o, {f"{ident}{SEPARADOR}{n}": m for n, m in enumerate(meios, 1)})
    k = ("lote", "fase").index(campo)
    return [lidos[f"{ident}{SEPARADOR}{n}"][k] for n in range(1, len(meios) + 1)]


def _dos_vaos(o, campo: str, ident: str, solidos) -> tuple[Trecho, ...]:
    """Os sólidos da viga vão de apoio a apoio, como as peças dela."""
    caixas = [tuple(map(float, s.caixa)) for s in solidos]
    return tuple(Trecho(s.id, c, v) for s, c, v in zip(solidos, caixas, _das_pecas(o, campo, ident, [_meio(c) for c in caixas])))


def _dos_lances(o, campo: str, ident: str, solidos, emendas) -> tuple[tuple[Trecho, ...], tuple[Trecho, ...]]:
    """(as peças do pilar, os lances dele). A peça vai de emenda a emenda (cotas em m), um pouco acima dos níveis, e o lance fica com a peça em que está
    o meio dele."""
    caixas = [tuple(map(float, s.caixa)) for s in solidos]
    x0, y0, z0, x1, y1, z1 = (f(c[k] for c in caixas) for k, f in enumerate((min, min, min, max, max, max)))
    das_pecas = [(x0, y0, a, x1, y1, b) for a, b in pairwise([z0, *emendas, z1])]
    pecas = tuple(Trecho("", c, v) for c, v in zip(das_pecas, _das_pecas(o, campo, ident, [_meio(c) for c in das_pecas])))
    return pecas, tuple(Trecho(s.id, c, min(pecas, key=lambda t, c=c: t.longe(_meio(c))).valor) for s, c in zip(solidos, caixas))


def _meio(c) -> tuple[float, float, float]:
    return (c[0] + c[3]) / 2, (c[1] + c[4]) / 2, (c[2] + c[5]) / 2


def _centro(edificio, ident: str) -> tuple[float, ...] | None:
    """O meio da chapa ou da barra soldada noutra peça."""
    for b in edificio.barras_metalicas:
        if b.id == ident:
            return tuple((p + q) / 2 for p, q in zip(b.inicio, b.fim))
    for c in edificio.chapas_metalicas:
        if c.id == ident:
            from estructo.geometria.pecas_de_aco import da_chapa
            pontos = [p for f in da_chapa(c).faces for p in f]
            return tuple(float(min(p[k] for p in pontos) + max(p[k] for p in pontos)) / 2 for k in range(3))
    return None


def ha(edificio, campo: str) -> bool:
    """Se alguma peça tem lote ou fase."""
    o = la.da(edificio)
    return o is not None and bool(getattr(o, campo + "s"))


def nomes(edificio, campo: str) -> list[str]:
    """Os lotes ou fases da obra, na ordem dos nomes."""
    o = la.da(edificio)
    return sorted(set(getattr(o, campo + "s").values()), key=ordem) if o is not None else []


def criterios(edificio) -> tuple[tuple[str, str], ...]:
    """(chave, nome) do que há para colorir no edifício."""
    return tuple((c, NOMES[c]) for c in LOTES if edificio is not None and ha(edificio, c))


def classe(vs: frozenset[str]) -> str:
    if len(vs) > 1:
        return VARIOS
    v = next(iter(vs), "")
    return f"={v}" if v else SEM


def classes(edificio, campo: str, do_aco: dict[str, frozenset[str]]) -> tuple[Classe, ...]:
    """As linhas da legenda. A cor vem da ordem dos nomes de toda a obra: ocultar ou filtrar peças não muda a cor de um lote."""
    presentes = {classe(v) for v in do_aco.values()}
    saida = [Classe(f"={n}", n, CORES[k % len(CORES)]) for k, n in enumerate(nomes(edificio, campo))]
    saida = [c for c in saida if c.chave in presentes or any(c.rotulo in v for v in do_aco.values())]
    if VARIOS in presentes:
        saida.append(Classe(VARIOS, f"Trechos em {'lotes' if campo == LOTE else 'fases'} diferentes", COR_VARIOS))
    return (*saida, Classe(SEM, f"Sem {campo}", COR_SEM))


def na_planta(p: Pintura, cores: dict[str, str], pavimento_id: str) -> dict[str, tuple[tuple[tuple, str], ...]]:
    """{elemento dividido: ((caixa, cor ou "" na classe desligada) de cada trecho)} do pavimento, na primeira repetição dele. O pilar que nasce no
    pavimento não tem lance que chegue nele: fica com o de baixo."""
    saida = {}
    for i, ts in p.trechos.items():
        daqui = [t for t in ts if t.solido.startswith(f"{i}:{pavimento_id}:")] or ts[:1]
        primeira = daqui[0].solido.split(":")[:3]              # elemento, pavimento e repetição
        saida[i] = tuple((t.caixa, cores.get(t.solido, "")) for t in daqui if t.solido.split(":")[:3] == primeira)
    return saida


def cores(do_aco: dict[str, frozenset[str]], linhas: Iterable[Classe], desligadas=frozenset()) -> dict[str, str]:
    """{id: #RRGGBB} dos que estão numa classe ligada."""
    por = {c.chave: c.cor for c in linhas if c.chave not in desligadas}
    return {i: por[k] for i, v in do_aco.items() if (k := classe(v)) in por}
