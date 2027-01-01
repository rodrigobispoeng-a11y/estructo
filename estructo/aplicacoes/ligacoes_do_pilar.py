"""O que chega ao pilar pré-moldado pelas vigas, para a armadura dele (PRE.13b, D-2977 e D-2978): o tirante de cada consolo e a reação das vigas que
assentam no topo. Sem Qt."""
from __future__ import annotations

import math
from dataclasses import replace

from estructo.aplicacoes import consolos_do_modelo as cdm
from estructo.geometria.solidos import faixa_viga, solidos_do_pilar
from estructo.modelo import apoios_pre_moldados as ap
from estructo.modelo import bainhas_da_capa as bc
from estructo.modelo import ligacoes_pre_moldadas as lig
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.modelo.elementos import ponto_na_viga
from estructo.modelo.pre_moldado import e_pre_moldado
from estructo.pilares.peca_ligacoes import LigacoesDoPilar, TiranteNaFace, VigaNoTopo
from estructo.vigas.entrada import PILAR

SEM_GRELHA = ("a face do consolo, o cintamento do topo e o lugar da alça junto das bainhas da capa não foram verificados aqui: faltam as vigas calculadas; "
              "rode o processamento global")


def _eixo(angulo: float) -> str:
    return "x" if abs(math.cos(angulo)) >= abs(math.sin(angulo)) else "y"


def _no_topo(edificio, pav, criterios) -> list[tuple]:
    """[(viga, entrada, apoio, lados, contato em m, s do encontro)] das peças que assentam no topo de um pilar que termina na planta; a repetição que
    dá o mesmo encontro entra uma vez."""
    saida = {}
    for inst in edificio.instancias_de(pav.id):
        for x in lig.pecas_apoiadas(edificio, pav.id, inst.indice, criterios):
            apoios = [(p.apoio, (lado,)) for p, lado in ((x.p, "depois"), (x.q, "antes")) if p.apoio is not None and not p.na_face and not p.na_aba]
            apoios += [(a, ("antes", "depois")) for a in x.meio]
            for a, lados in apoios:
                s0, s1 = max(x.x0, a.s0), min(x.x1, a.s1)
                if a.tipo == PILAR and s1 > s0:
                    saida.setdefault((x.viga.id, a.nome, round(a.centro, 4), lados), (x.viga, x.entrada, a, lados, s1 - s0, (s0 + s1) / 2.0))
    return list(saida.values())


def _de_traves(edificio, viga, entrada, apoio, pilar, s: float) -> float:
    """m, a largura em que a alma da viga assenta no topo do pilar, com a excentricidade dela e o lugar dele."""
    (x0, y0), (ux, uy), _dobra = bc.no_eixo(entrada, apoio)

    def lado(q):
        return (q[0] - x0) * -uy + (q[1] - y0) * ux
    faixa = [lado(q) for q in faixa_viga((x0, y0), (x0 + ux, y0 + uy), float(viga.b), viga.alinhamento, float(viga.excentricidade))]
    alma, meio = entrada.alma(entrada.secao(s)[0]), (min(faixa) + max(faixa)) / 2.0
    do_pilar = [lado(q) for q in max(solidos_do_pilar(edificio, pilar), key=lambda p: p.z1).contorno]
    return max(min(meio + alma / 2.0, max(do_pilar)) - max(meio - alma / 2.0, min(do_pilar)), 0.0)


def do_modelo(projeto, edificio, grelhas=None, processar: bool = True, diafragmas=None) -> dict[str, LigacoesDoPilar]:
    """{id do pilar: ligações} dos pilares que recebem viga pré-moldada no consolo ou no topo. `grelhas`: as do global; a que falta é
    processada aqui e guardada nele; sem `processar` (o memorial), os pilares saem só com o aviso da falta."""
    if not e_pre_moldado(edificio):
        return {}
    grelhas, criterios = {} if grelhas is None else grelhas, projeto.criterios
    por_nome = {q.nome: q for q in edificio.pilares}
    no_topo = [(pav, lista) for pav in edificio.pavimentos if (lista := _no_topo(edificio, pav, criterios))]
    if not processar and any(not getattr(grelhas.get(p.id), "vigas", None)
                             for p in (*(x for x in edificio.pavimentos if x.consolos), *(pav for pav, _l in no_topo))):
        deles = {q.id for q in edificio.pilares} & {c.hospedeiro_id for p in edificio.pavimentos for c in p.consolos}
        deles |= {por_nome[a.nome].id for _pav, lista in no_topo for _v, _e, a, *_resto in lista if a.nome in por_nome}
        return {k: LigacoesDoPilar(avisos=(SEM_GRELHA,)) for k in deles}
    tirantes: dict[str, list] = {}
    armados: dict[str, list] = {}                           # PRE.13f: os que o pilar mostra em 3D
    for x in cdm.calcular(projeto, edificio, grelhas):
        if x.resultado is not None:
            tirantes.setdefault(x.consolo.hospedeiro_id, []).append(TiranteNaFace(x.consolo.nome, _eixo(x.consolo.direcao), x.resultado.as_tir * 1e-4))
            if not x.motivo:
                armados.setdefault(x.consolo.hospedeiro_id, []).append((x.consolo.id, x.consolo.nome, x.resultado))
    falhas = cdm.completar_grelhas(projeto, edificio, grelhas, [*(pav for pav, _l in no_topo), *(_com_capa(edificio, criterios) if processar else ())])
    reacao = cdm.leitor_de_reacoes(projeto, edificio, ap.assentos(edificio, criterios) if no_topo else [])
    topo: dict[str, list] = {}
    avisos: dict[str, list] = {}
    for pav, lista in no_topo:
        proc = grelhas.get(pav.id)
        for viga, entrada, a, lados, contato, s in lista:
            pilar = por_nome.get(a.nome)
            if pilar is None:
                continue
            try:
                if not getattr(proc, "vigas", None):
                    raise ValueError(next((f for f in falhas if f.startswith(pav.nome)), "o pavimento não tem vigas processadas"))
                fd = sum(max(reacao(pav, proc, viga.id, pilar.id, a.centro, lado), 0.0) for lado in lados)
            except cdm.SEM_REACAO as erro:
                avisos.setdefault(pilar.id, []).append(f"cintamento do topo não calculado: sem a reação da {viga.nome} ({erro})")
                continue
            comprimento = sum(math.dist(p, q) for p, q in zip(viga.pontos, viga.pontos[1:]))
            _ponto, (ux, uy) = ponto_na_viga(viga, min(max(s, 0.0), comprimento))
            eixo = _eixo(math.atan2(uy, ux) - pilar.angulo)
            topo.setdefault(pilar.id, []).append(VigaNoTopo(viga.nome, fd, eixo, contato, _de_traves(edificio, viga, entrada, a, pilar, s)))
    if diafragmas is None and not processar:
        from estructo.lajes import diafragma_pre as dgp
        diafragmas = dgp.guardado(projeto, edificio)
    bainhas, esperas = do_piso(projeto, edificio, grelhas, diafragmas)
    if processar:                                       # no memorial, a bainha só desvia a alça de içamento
        for k, dele in bainhas.items():
            avisos.setdefault(k, []).extend(bc.conferir(dele))
    return {k: LigacoesDoPilar(tuple(tirantes.get(k, ())), tuple(topo.get(k, ())), tuple(dict.fromkeys(avisos.get(k, ()))), tuple(bainhas.get(k, ())),
                               tuple(armados.get(k, ())), esperas.get(k, ()))
            for k in {**tirantes, **topo, **avisos, **bainhas, **esperas}}


def bainhas_dos_pilares(projeto, edificio, grelhas, diafragmas=None) -> dict[str, list]:
    """{id do pilar: [`BainhaDaCapa`]} pelas vigas já calculadas em `grelhas` e, com os `diafragmas` do global, as da ligação do piso (PRE.23j)."""
    return do_piso(projeto, edificio, grelhas, diafragmas)[0]


def do_piso(projeto, edificio, grelhas, diafragmas=None) -> tuple[dict[str, list], dict[str, tuple]]:
    """(`bainhas_dos_pilares`, {id do pilar que termina no piso: as `EsperaDoTopo` dele} (PRE.23o))."""
    from estructo.aplicacoes.viga_pre_moldada_armadura import bainhas_da_capa
    processadas = {k: (proc, vp) for proc in grelhas.values() for k, vp in (getattr(proc, "vigas", None) or {}).items()}
    saida: dict[str, list] = {}
    for b in bainhas_da_capa(projeto, edificio, processadas):
        saida.setdefault(b.pilar_id, []).append(b)
    saida = {k: bc.juntar(v) for k, v in saida.items()}
    if not diafragmas:
        return saida, {}
    from estructo.lajes import diafragma_armadura as da
    pisos = da.do_edificio(projeto, edificio, diafragmas, saida)
    for k, v in da.bainhas(pisos).items():
        saida[k] = [*saida.get(k, ()), *v]
    return saida, da.esperas(pisos)


def _com_capa(edificio, criterios) -> list:
    """As plantas com viga pré-moldada de capa, em que pode haver armadura dela no pilar."""
    com = {p.pavimento_id for p in pc.pecas(edificio, criterios) if p.elemento == pc.VIGA and p.com_capa}
    return [pav for pav in edificio.pavimentos if pav.id in com]


def das_formas(projeto, edificio, lista, grelhas=None, diafragmas=None) -> tuple[list, dict]:
    """(as peças como saem nas pranchas de fôrma, as bainhas): a marca de cada grupo, na prancha e no relatório, conta com as bainhas e as barras
    do topo dos pilares."""
    bainhas, esperas = do_piso(projeto, edificio, grelhas or {}, diafragmas)
    return nas_pecas(lista, bainhas, esperas), bainhas


def nas_pecas(pecas, bainhas, esperas=None) -> list:
    """As peças com as bainhas da armadura da capa e as barras que saem do topo (PRE.23o) na fôrma dos pilares."""
    saida = []
    for p in pecas:
        dele = [b for b in bainhas.get(p.elemento_id, ()) if b.cabe] if p.cota_base is not None else ()
        p = replace(p, esperas=tuple(do_topo)) if (do_topo := (esperas or {}).get(p.elemento_id)) and p.cota_base is not None else p
        saida.append(replace(p, bainhas=tuple((round(b.cota - p.cota_base, 4), b.eixo, b.posicao, b.diametro) for b in dele)) if dele else p)
    return saida
