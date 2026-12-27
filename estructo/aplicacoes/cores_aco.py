"""O lote e a fase de cada elemento de aço do modelo e as cores deles no 3D (AS.8b). Sem Qt.

Lê só o que o modelo guarda, sem montar a fabricação: serve para pintar a cada comando. O elemento soldado noutro e a barra de tesoura têm o
lote da peça que sai da fábrica, como em `listas_aco`.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Iterable

from estructo.aco import fabricacao as fb
from estructo.aplicacoes.listas_aco import ordem
from estructo.mapa_aproveitamento import FASE, LOTE, LOTES, Classe
from estructo.modelo import lotes_aco as la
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
    return saida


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


def contar(do_aco: dict[str, frozenset[str]]) -> Counter:
    return Counter(map(classe, do_aco.values()))


def cores(do_aco: dict[str, frozenset[str]], linhas: Iterable[Classe], desligadas=frozenset()) -> dict[str, str]:
    """{id: #RRGGBB} dos que estão numa classe ligada."""
    por = {c.chave: c.cor for c in linhas if c.chave not in desligadas}
    return {i: por[k] for i, v in do_aco.items() if (k := classe(v)) in por}
