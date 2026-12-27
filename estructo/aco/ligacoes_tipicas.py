"""A ligação típica dos critérios onde a montagem de `aco.fabricacao` não a desenha: na viga de pavimento inclinada e no pilar de perfil U (MET.28d).

Quem a monta é a macro de ligação (`geometria.ligacoes_metalicas`), com as medidas dos critérios, numa cópia do edifício que só a fabricação e as
pranchas veem: o modelo não ganha ligação nenhuma. Sem Qt.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field

import numpy as np

from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf

FORMAS = ("U", "Ue")
VIZINHA = 0.60                   # m: a viga que chega ao mesmo nó divide com esta os parafusos e os enrijecedores, e vai pela macro também
MESMA_PONTA = 0.40               # m: a ponta que chega ao pilar não se apoia também na viga que segue do outro lado dele


@dataclass
class Tipicas:
    edificio: object                                         # a cópia com as ligações; o próprio edifício quando não há nenhuma
    sem_topo: list[str] = field(default_factory=list)        # vigas engastadas que saíram com chapa simples
    sem_lugar: dict[tuple, str] = field(default_factory=dict)        # (viga, apoio) → por que nenhuma coube
    porque: dict[str, list[str]] = field(default_factory=dict)      # e pelo nome da viga, para o aviso

@dataclass
class _Par:
    viga: object
    apoio: object
    pontas: list                                             # [(encontro, "inicio" ou "fim")]
    especial: bool


def montar(edificio, r, cobertos=frozenset()) -> Tipicas:
    """`r`: as regras dos critérios (`fabricacao.Regras`). `cobertos`: as peças já detalhadas por um arquivo."""
    saida = Tipicas(edificio)
    pares = _pares(edificio, cobertos)
    if not pares:
        return saida
    from estructo.aco import fabricacao as fb
    faltam = []
    for p in pares:
        tipo = r.ligacao
        if tipo == fb.PELA_VINCULACAO:
            solta = all(fb._articulada(p.viga, tuple(1000 * e.o), lado) for e, lado in p.pontas)  # noqa: SLF001
            tipo = fb.SIMPLES if solta else fb.TOPO
        faltam.append((p, tipo == fb.TOPO and p.pontas[0][0].em_pe))
    com = edificio
    # as de topo primeiro: a que não cabe volta como chapa simples, já com as outras no lugar
    for de_topo in (True, False):
        vez = [p for p, topo in faltam if topo is de_topo]
        com, fora = _lancar(com, vez, _parametros(r, de_topo), lm.TOPO if de_topo else lm.SIMPLES, r.aco_chapas)
        if de_topo:
            saida.sem_topo = [p.viga.nome for p, _motivo in fora]
            faltam += [(p, False) for p, _motivo in fora]
        else:
            saida.sem_lugar = {(p.viga.id, p.apoio.id): motivo for p, motivo in fora}
            for p, motivo in fora:
                texto = motivo.removeprefix(f"{p.viga.nome} com {p.apoio.nome}: ").rstrip(".")
                if texto not in (lista := saida.porque.setdefault(p.viga.nome, [])):
                    lista.append(texto)
            sem = {p.viga.nome for p, _motivo in fora}
            saida.sem_topo = [n for n in saida.sem_topo if n not in sem]
    saida.edificio = com
    return saida


def _parametros(r, de_topo: bool) -> dict:
    v = {"espessura": r.t_topo if de_topo else r.t_simples, "diametro": r.parafuso, "classe": r.classe}
    return v if de_topo else {**v, "folga": r.folga, "passos": f"{r.passo:g}".replace(".", ",")}


def _lancar(edificio, pares: list[_Par], valores: dict, tipo: str, aco: str) -> tuple[object, list]:
    """(o edifício com as ligações que couberam, [(par, motivo)] das outras)."""
    if not pares:
        return edificio, []
    novas = [lm.LigacaoMetalica(f"{p.viga.nome} com {p.apoio.nome}", tipo, [p.viga.id, p.apoio.id], {**lm.padroes(tipo), **valores},
                                id=f"tipica:{p.viga.id}:{p.apoio.id}") for p in pares]
    puladas: list[lm.Pulada] = []
    try:
        dif = lm.lancar(edificio, novas, puladas=puladas)
    except cm.ComandoRecusado as erro:                       # nenhuma coube
        dif = None
        puladas = puladas or [lm.Pulada(str(erro), x.id) for x in novas]
    motivos = {q.id: str(q) for q in puladas}
    fora = [(p, motivos[x.id]) for p, x in zip(pares, novas) if x.id in motivos]
    if dif is None:
        return edificio, fora
    for e in dif.criados:                                    # o critério tem mais aços que a lista das macros
        if e.tipo == "ChapaMetalica":
            e.objeto.aco = aco
    _ids_fixos([e.objeto for e in dif.criados])
    novo = copy.copy(edificio)
    listas = {"ChapaMetalica": "chapas_metalicas", "ParafusosMetalicos": "parafusos_metalicos", "SoldaMetalica": "soldas_metalicas",
              "LigacaoMetalica": "ligacoes_metalicas"}
    for t, campo in listas.items():
        setattr(novo, campo, [*getattr(edificio, campo), *(e.objeto for e in dif.criados if e.tipo == t)])
    return novo, fora


def _ids_fixos(objetos) -> None:
    """Os mesmos ids a cada vez que se detalha, tirados da ligação."""
    mapa = {i: f"{x.id}:{chave}" for x in objetos if isinstance(x, lm.LigacaoMetalica) for chave, i in x.criadas.items()}
    for x in objetos:
        if isinstance(x, lm.LigacaoMetalica):
            x.criadas = {c: mapa[i] for c, i in x.criadas.items()}
            continue
        x.id = mapa[x.id]
        if isinstance(x, ps.SoldaMetalica):
            x.principal, x.secundarias = mapa.get(x.principal, x.principal), [mapa.get(i, i) for i in x.secundarias]


# --- que pontas são estas -----------------------------------------------------------------------------------------------
def inclinada(viga) -> bool:
    """Nela mesma ou numa repetição do pavimento."""
    from types import SimpleNamespace
    casos = [viga, *(SimpleNamespace(dfs=x.get("dfs", viga.dfs), dfs_fim=x.get("dfs_fim", viga.dfs_fim)) for x in (viga.excecoes or {}).values())]
    return any(x.dfs_fim is not None and abs(x.dfs_fim - x.dfs) > 1e-6 for x in casos)


def _em_u(pilar) -> bool:
    return any(lc.perfil in pf.catalogo() and pf.perfil(lc.perfil).forma in FORMAS for lc in pilar.lances)


def _pares(edificio, cobertos) -> list[_Par]:
    """As vigas inclinadas nos apoios delas, as que chegam a pilar U ou a viga inclinada, e as vizinhas do mesmo nó."""
    from estructo.geometria import ligacoes_metalicas as gl
    vigas = [v for pav in edificio.pavimentos for v in pav.vigas]
    if not any(map(inclinada, vigas)) and not any(map(_em_u, edificio.pilares)):
        return []
    todas = {i: o for i, (t, o) in ps.pecas(edificio).items() if t in (ps.PILAR, ps.VIGA) and i not in cobertos}
    pilares = [p for p in edificio.pilares if p.id in todas]
    vigas = [v for v in vigas if v.id in todas]
    ja = {tuple(x.pecas[:2]) for x in edificio.ligacoes_metalicas if x.tipo in lm.DE_PONTA}
    soldadas = {frozenset((s.principal, i)) for s in edificio.soldas_metalicas if s.uniao != ps.OBRA for i in s.secundarias}
    pares: list[_Par] = []
    with gl.muitas(edificio, gl.MUITAS + 1):
        for v in vigas:
            nos_pilares: list = []
            for apoio in (*pilares, *vigas):
                em_pilar = isinstance(apoio, type(pilares[0])) if pilares else False
                if apoio is v or not gl._perto((ps.VIGA, v), (ps.PILAR if em_pilar else ps.VIGA, apoio)):  # noqa: SLF001
                    continue
                try:
                    achados = gl._encontros(gl._Obra(edificio, lm.LigacaoMetalica(tipo=lm.SIMPLES, pecas=[v.id, apoio.id])), v.id, apoio.id)  # noqa: SLF001
                except lm.LigacaoInvalida:
                    continue
                if em_pilar:
                    nos_pilares += [e.fim for e in achados]
                else:                                        # apoia-se na alma da outra, não na ponta dela
                    achados = [e for e in achados if abs(float(e.w.R[:, 0] @ e.X)) < 0.1 and pf.perfil(e.w.nome).forma == "I"
                               and not any(np.linalg.norm(e.fim - p) < MESMA_PONTA for p in nos_pilares)]
                if not achados or (v.id, apoio.id) in ja or frozenset((v.id, apoio.id)) in soldadas:
                    continue
                eixo = np.array([*np.subtract(v.pontos[-1][:2], v.pontos[0][:2]), 0.0])
                pontas = [(e, "inicio" if float(e.X @ eixo) > 0 else "fim") for e in achados]
                pares.append(_Par(v, apoio, pontas, inclinada(v) or (_em_u(apoio) if em_pilar else inclinada(apoio))))
    quais = [p.especial for p in pares]
    especiais = [(p.apoio.id, e.o) for p in pares if p.especial for e, _lado in p.pontas]
    for k, p in enumerate(pares):
        quais[k] = quais[k] or any(i == p.apoio.id and np.linalg.norm(e.o - o) < VIZINHA for e, _lado in p.pontas for i, o in especiais)
    return [p for p, quer in zip(pares, quais) if quer]
