"""Esforços das lajes pelo pórtico espacial, no Modelo VI (VI.11l2, D-3944). Sem Qt; kN, m.

No Modelo VI as barras de laje de todas as plantas estão no pórtico (`analitico.modelo_vi`), e é dele que o TQS tira os
esforços do dimensionamento das lajes: as faixas FAP/FAN repetem os momentos do .WOD dos superelementos (FOR####MSEE), que
são os do pórtico, em todas as ocorrências do pavimento e com o vento. A grelha isolada do pavimento, com o pilar apoiado em
molas, dá menos momento sobre o pilar e não tem vento, contra a segurança.

`com_o_portico` devolve a grelha resolvida do pavimento com os esforços das barras de laje trocados pelos do pórtico e as
combinações de ELU dele; quem dimensiona (`esforcos`, `lisa`, `nervurada`, `trelicada`...) lê como lia a grelha. As
combinações de serviço continuam com os resultados da grelha (flechas).

As combinações seguem as da punção e das vigas (`puncao.do_portico.modelos_do_elu`): pórtico principal, ou o das transições
enrijecidas, e o VTN; os casos horizontais × 0,95·γz (15.7.2); todas as ocorrências do pavimento repetido.

As barras do pórtico têm outros ids: casam com as da grelha pelas pontas em planta. A que só existe no pórtico (a laje
dividida na seção do pilar que nasce nela, a rampa inclinada) entra no lugar da barra da grelha.

O pórtico da obra grande não vai aos processos de trabalho: os esforços das lajes ficam no objeto do projeto (fora dos
campos gravados), com a chave do conteúdo do modelo, como os da punção."""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from estructo import criterios as cr
from estructo.analitico.combinacoes import CombinacaoAnalise
from estructo.fundacoes.blocos import cargas as cb

CRITERIO = "lajes_esforcos_do_portico"
ATRIBUTO = "_lajes_do_portico"           # no Projeto: {id do edifício: (chave do modelo, {planta: dados})}
TOL = 5e-3                               # m: pontas da mesma barra na grelha e no pórtico (que junta nós a até 1 mm)
SEM_PORTICO = ("lajes dimensionadas pela grelha do pavimento, sem os esforços do pórtico espacial; no Modelo VI os momentos "
               "sobre os pilares costumam ser menores que os do pórtico (D-3944)")


def vale(projeto, edificio, pavimento_id: str | None = None) -> bool:
    """Modelo VI com o critério ligado. No Modelo IV as lajes não estão no pórtico: fica a grelha."""
    return (getattr(edificio, "modelo_estrutural", "IV") == "VI"
            and bool(cr.valor_efetivo(CRITERIO, getattr(projeto, "criterios", ()) or (), edificio.norma,
                                      edificio=edificio.id, pavimento=pavimento_id).valor))


def vale_no_edificio(projeto, edificio) -> bool:
    return any(p.lajes and vale(projeto, edificio, p.id) for p in edificio.pavimentos)


def _pontas(snap, barras, indice: dict) -> np.ndarray:
    """n × 6: (x, y) das pontas i e j, o desnível entre elas e a laje (× 1000, para só casar barras da mesma laje)."""
    linhas = []
    for b in barras:
        a, c = snap.no(b.no_i), snap.no(b.no_j)
        linhas.append((a.x, a.y, c.x, c.y, c.z - a.z, 1000.0 * indice[b.origem[0].elemento_id]))
    return np.array(linhas, dtype=float).reshape(-1, 6)


def _casar(de: np.ndarray, para: np.ndarray) -> np.ndarray:
    """Para cada linha de `para`, a linha de `de` com as mesmas pontas (−1 sem nenhuma)."""
    from scipy.spatial import cKDTree
    if not len(de) or not len(para):
        return np.full(len(para), -1, dtype=int)
    d, k = cKDTree(de).query(para, distance_upper_bound=TOL)
    return np.where(np.isfinite(d), k, -1).astype(int)


def _guardar_barras(edificio, pav, pontas: np.ndarray) -> bool:
    """A planta com barras de laje que a grelha não tem: pilar que nasce na laje (D-1412) ou rampa inclinada (D-2910)."""
    return bool(np.any(np.abs(pontas[:, 4]) > TOL)) or any(
        getattr(p, "nasce_em", "") == "Laje" and p.nasce_pavimento_id == pav.id for p in edificio.pilares)


def calcular(projeto, edificio, portico) -> dict:
    """{planta: dados} das lajes no pórtico resolvido (`pilares_do_modelo.portico_resolvido`). `dados`: as `lajes` (ids), as
    `pontas` das barras (as da 1ª ocorrência), as forças na ponta i por caso, as combinações de ELU e, na planta com barras
    que a grelha não tem, os objetos delas (`proprias`)."""
    from estructo.puncao import do_portico as dp
    pavs = {p.id: p for p in edificio.pavimentos if p.lajes and vale(projeto, edificio, p.id)}
    planta_da = {laje.id: pid for pid, p in pavs.items() for laje in p.lajes}
    if not planta_da:
        return {}
    saida: dict = {}
    grupos: dict = {}                                   # snapshot → {(planta, ocorrência): (barras, linhas da 1ª ocorrência)}
    for sufixo, snap, resultados, combs in dp.modelos_do_elu(projeto, edificio, portico):
        por = grupos.get(id(snap))
        if por is None:
            por = grupos[id(snap)] = {}
            for b in snap.barras:
                if b.tipo == "grelha_laje" and b.origem and b.origem[0].elemento_id in planta_da:
                    por.setdefault((planta_da[b.origem[0].elemento_id], b.origem[0].ocorrencia), []).append(b)
        varias = {pid: sum(1 for p, _k in por if p == pid) > 1 for pid, _k in por}
        for (pid, k), barras in sorted(por.items()):
            dados = saida.get(pid)
            indice = {laje.id: i for i, laje in enumerate(pavs[pid].lajes)}
            pontas = _pontas(snap, barras, indice)
            if dados is None:
                dados = saida[pid] = {"lajes": tuple(indice), "pontas": pontas, "casos": [], "forcas": [], "combinacoes": [],
                                      "proprias": _proprias(snap, barras, next(iter(resultados.values())).eixos) if _guardar_barras(edificio, pavs[pid], pontas) else None}
            linha = _casar(pontas, dados["pontas"])
            nome = sufixo + (f" (ocorrência {k})" if varias[pid] else "")
            usados = {n for c in combs for n, _f in c.parcelas if n in resultados}
            ids = [barras[i].id for i in linha if i >= 0]
            for n in sorted(usados):
                f = np.full((len(linha), 6), np.nan, dtype=np.float32)
                esf = resultados[n].esforcos
                f[linha >= 0] = [esf[i][:6] for i in ids]
                if len(ids) < len(linha) and dados["forcas"]:      # a barra que falta nesta ocorrência fica com a da 1ª
                    igual = next((j for j, c in enumerate(dados["casos"]) if c[1] == n), 0)
                    f[linha < 0] = dados["forcas"][igual][linha < 0]
                dados["casos"].append((f"{n}{nome}|pórtico", n, resultados[n].conjunto))
                dados["forcas"].append(f)
            dados["combinacoes"] += [CombinacaoAnalise(f"{c.nome}{nome}", c.finalidade,
                                                       tuple((f"{n}{nome}|pórtico", f) for n, f in c.parcelas), c.regra)
                                     for c in combs if all(n in usados for n, _f in c.parcelas)]
    for dados in saida.values():
        dados["forcas"] = np.stack(dados["forcas"])
    return saida


def _proprias(snap, barras, eixos) -> dict:
    """As barras de laje da planta no pórtico, com os nós, os eixos e as cargas delas."""
    ids, nos = {b.id for b in barras}, {n for b in barras for n in (b.no_i, b.no_j)}
    return {"barras": tuple(barras), "eixos": [eixos[b.id] for b in barras], "nos": tuple(n for n in snap.nos if n.id in nos),
            "cargas": tuple(c for c in snap.cargas if c.barra_id in ids),
            "concentradas": tuple(c for c in snap.cargas_concentradas if c.barra_id in ids)}


def _com_as_proprias(snap, dados, barras, linha):
    """(snapshot, ids das barras do pórtico, linhas delas): a grelha com as barras que só o pórtico tem no lugar das que
    não casaram; None quando a planta não tem nenhuma. Os nós comuns ficam com o id da grelha."""
    if dados["proprias"] is None or not np.any(linha < 0):
        return None
    p = dados["proprias"]
    sobram = sorted(set(range(len(p["barras"]))) - set(linha[linha >= 0].tolist()))
    if not sobram:
        return None
    no_da_grelha: dict = {}
    for b, k in zip(barras, linha):
        if k >= 0:
            no_da_grelha.update({p["barras"][k].no_i: b.no_i, p["barras"][k].no_j: b.no_j})
    na_grelha = {(round(n.x, 3), round(n.y, 3)): n.id for b, k in zip(barras, linha) if k < 0 for n in (snap.no(b.no_i), snap.no(b.no_j))}
    do_portico = {n.id: n for n in p["nos"]}

    def no(ident):
        n = do_portico[ident]
        return no_da_grelha.get(ident) or na_grelha.get((round(n.x, 3), round(n.y, 3)), ident)
    novas = [replace(p["barras"][k], no_i=no(p["barras"][k].no_i), no_j=no(p["barras"][k].no_j)) for k in sobram]
    ids = {b.id for b in novas}
    fora = {b.id for b, k in zip(barras, linha) if k < 0}
    ja = {n.id for n in snap.nos}
    # a cota da ponta da barra inclinada é a do pórtico
    cotas = {no(i): do_portico[i].z for k in sobram for i in (p["barras"][k].no_i, p["barras"][k].no_j)}
    nos = [replace(n, z=cotas[n.id]) if n.id in cotas else n for n in snap.nos]
    nos += [n for n in p["nos"] if n.id not in ja and any(n.id in (b.no_i, b.no_j) for b in novas)]
    novo = replace(snap, nos=tuple(nos), barras=(*(b for b in snap.barras if b.id not in fora), *novas),
                   cargas=(*(c for c in snap.cargas if c.barra_id not in fora), *(c for c in p["cargas"] if c.barra_id in ids)),
                   cargas_concentradas=(*(c for c in snap.cargas_concentradas if c.barra_id not in fora),
                                        *(c for c in p["concentradas"] if c.barra_id in ids)),
                   hash=f"{snap.hash}+pórtico")
    return novo, [b.id for b in novas], sobram


def com_o_portico(projeto, edificio, pavimento_id: str, proc) -> tuple:
    """(grelha resolvida para dimensionar as lajes, avisos): `proc` com os esforços do pórtico nas barras de laje e só com as
    combinações de ELU dele; o próprio `proc` no Modelo IV, com o critério desligado e, com aviso, sem o pórtico."""
    if not vale(projeto, edificio, pavimento_id):
        return proc, []
    guardados = garantir(projeto, edificio)
    dados = None if guardados is None else guardados.get(pavimento_id)
    barras = [b for b in proc.snapshot.barras if b.tipo == "grelha_laje"]
    if not barras:
        return proc, []
    if not dados or not dados["combinacoes"]:
        return proc, [SEM_PORTICO]
    novo = _juntar(proc, dados, barras)
    return (proc, [SEM_PORTICO]) if novo is None else (novo, [])


def _doze(da_ponta_i: np.ndarray) -> np.ndarray:
    """As 12 colunas do resultado com só as forças da ponta i, de onde se leem os esforços ao longo da barra; as da ponta j
    ficam sem número, para quem as pedir não tomar zero por esforço."""
    return np.hstack([da_ponta_i, np.full_like(da_ponta_i, np.nan)])


def _juntar(proc, dados, barras):
    from estructo.analitico.solver import tabela
    from estructo.analitico.solver.snapshot import ResultadoSnapshot
    indice = {ident: i for i, ident in enumerate(dados["lajes"])}
    if any(b.origem[0].elemento_id not in indice for b in barras):
        return None
    snap = proc.snapshot
    linha = _casar(dados["pontas"], _pontas(snap, barras, indice))
    if not np.any(linha >= 0):
        return None
    eixos_g = next(iter(proc.resultados.values())).eixos
    ids = [b.id for b, k in zip(barras, linha) if k >= 0]
    eixos = {i: eixos_g[i] for i in ids}
    linhas = [k for k in linha if k >= 0]
    trocadas = _com_as_proprias(snap, dados, barras, linha)
    if trocadas is not None:
        snap, novas, sobram = trocadas
        ids, linhas = ids + novas, linhas + sobram
        eixos.update({i: dados["proprias"]["eixos"][k] for i, k in zip(novas, sobram)})
    else:                                    # a barra que o pórtico não tem (de um nó só nele) fica sem esforço
        soltas = [b.id for b, k in zip(barras, linha) if k < 0]
        eixos.update({i: eixos_g[i] for i in soltas})
    zeros = np.zeros((0 if trocadas is not None else len(soltas), 6))
    ids = ids if trocadas is not None else ids + soltas
    resultados = {nome: ResultadoSnapshot(snap.hash, caso, conjunto, "pórtico (Modelo VI)", {}, {}, {},
                                          tabela.de_matriz(ids, _doze(np.vstack([np.nan_to_num(f[linhas].astype(float)), zeros]))), eixos, ())
                  for (nome, caso, conjunto), f in zip(dados["casos"], dados["forcas"])}
    return type(proc)(proc.pavimento_id, snap, resultados, list(dados["combinacoes"]), avisos=list(proc.avisos))


# --- guardados no projeto ----------------------------------------------------------------------------------------------
def guardar(projeto, edificio, portico) -> dict | None:
    """Calcula e guarda com a chave do modelo; `portico` None (não resolvido) também fica guardado, para não se tentar
    resolvê-lo de novo em cada planta."""
    if not vale_no_edificio(projeto, edificio):
        return None
    from estructo import execucao_global as eg
    try:
        dados = calcular(projeto, edificio, portico) if portico is not None else None
    except Exception:                    # noqa: BLE001 (as lajes ficam na grelha, avisadas)
        dados = None
    todos = dict(projeto.__dict__.get(ATRIBUTO) or {})
    todos[edificio.id] = (eg.chave_do_portico(projeto, edificio), dados)
    projeto.__dict__[ATRIBUTO] = todos
    return dados


def em_dia(projeto, edificio) -> bool:
    """Há esforços guardados para o modelo como está agora."""
    from estructo import execucao_global as eg
    chave, _dados = (projeto.__dict__.get(ATRIBUTO) or {}).get(edificio.id, (None, None))
    return chave is not None and chave == eg.chave_do_portico(projeto, edificio)


def garantir(projeto, edificio) -> dict | None:
    """Os esforços do modelo como está agora: os guardados; senão os do pórtico guardado pelo último global ou, sem ele, do
    pórtico resolvido aqui. None quando o pórtico não resolve."""
    if not vale_no_edificio(projeto, edificio):
        return None
    from estructo import execucao_global as eg
    if em_dia(projeto, edificio):
        return projeto.__dict__[ATRIBUTO][edificio.id][1]
    try:
        portico = eg.portico_completo(projeto, edificio, "lajes")
    except Exception:                    # noqa: BLE001 (o pórtico que não resolve: a grelha, com aviso)
        portico = None
    return guardar(projeto, edificio, portico)
