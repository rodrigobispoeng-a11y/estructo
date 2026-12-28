"""As etapas de montagem do pré-moldado no cálculo (PRE.10, ADR-0022, 4; D-3615). Sem Qt.

Cada etapa é o edifício parcial de `modelo.etapas_montagem.do_edificio`, com o pórtico, as grelhas, as combinações e a 2ª ordem dele. As
vigas, os pilares, as sapatas e os blocos do modelo são dimensionados pela envoltória da estrutura acabada com as etapas; o esforço de uma
etapa não se soma ao de outra. O nome da combinação leva o da etapa, e é por ele que a memória mostra qual governou.

O pórtico da etapa não fica na memória: dele só saem os esforços, já com os ids e as repetições do modelo.
"""
from __future__ import annotations

import copy
import os
import pickle
import time
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field, fields, replace

from estructo.fundacoes.blocos import cargas as cb
from estructo.modelo import etapas_montagem as em

CRITERIO_GAMA = "pre_moldados_etapas_gama_f"
SEM_A_ETAPA = "sem a etapa de montagem"         # o começo do aviso de etapa que não fecha (`relatorio_global`)
FINALIDADES = (cb.ELU, cb.CARACTERISTICA, cb.FREQUENTE)
MOMENTO_NA_LIGACAO = 1.0                         # kN·m: abaixo disso a ligação da viga ainda sem a capa não tem momento a conferir
LISTAS_DE_CARGA = ("cargas", "cargas_concentradas", "cargas_nodais", "cargas_de_superficie", "engastamentos", "deformacoes_impostas")
VALORES_DA_CARGA = ("q", "forca", "momento", "momento_j", "pressao", "eps", "curvatura")


@dataclass
class CalculoDaEtapa:
    nome: str
    vigas: dict                       # (pavimento, viga) → diagramas de ELU, com o nome da etapa
    pilares: list                     # `EsforcoPilar` de ELU, com os lances do modelo
    combinacoes: list                 # as das fundações
    acoes: dict                       # {combinação: {pilar: Esforcos}} na base
    gama_z: tuple = ()                # ((combinação, γz ou None), ...) das que têm horizontal
    avisos: tuple = ()
    # PRE.10b (D-3616)
    radiers: dict = field(default_factory=dict)          # laje → `radier.Leitura`
    puncao: dict = field(default_factory=dict)           # (pavimento, pilar) → [`EsforcoPilar` de ELU da punção]
    planta: object = None                                # `planta_cargas.DaEtapa`


def marcada(nome: str, etapa: str) -> str:
    return f"{nome} ({etapa})"


# --- cargas -------------------------------------------------------------------------------------------------------------------------
def fracao_do_caso(caso: str, tipo: str, etapa) -> float:
    """O que do caso age na etapa: o peso próprio inteiro e a fração informada das outras. A ação excepcional não entra."""
    from estructo.analitico import combinacoes as cm
    from estructo.analitico.temperatura import TIPO_RETRACAO, TIPO_TEMPERATURA
    if caso == "PP" or tipo == cm.PROTENSAO:
        return 1.0
    return {cb.PERMANENTE: etapa.permanente, cb.VARIAVEL: etapa.variavel, TIPO_TEMPERATURA: etapa.temperatura,
            TIPO_RETRACAO: etapa.temperatura}.get(tipo, 0.0)


def com_as_fracoes(snap, etapa):
    """O pórtico com as cargas verticais e as indiretas na fração da etapa, antes do vento e do desaprumo, que é calculado com elas."""
    from estructo.analitico import combinacoes as cm
    fracao = {c.id: fracao_do_caso(c.id, c.tipo or cm.TIPO_DO_CASO.get(c.id, ""), etapa) for c in snap.casos}

    def escala(v, f):
        return v if v is None else v * f if isinstance(v, (int, float)) else tuple(x * f for x in v)

    def da_etapa(carga):
        f = fracao[carga.caso]
        return carga if f == 1.0 else replace(carga, **{c: escala(getattr(carga, c), f) for c in VALORES_DA_CARGA if hasattr(carga, c)})
    listas = {n: tuple(da_etapa(c) for c in getattr(snap, n) if fracao[c.caso] > 0.0) for n in LISTAS_DE_CARGA}
    return replace(snap, casos=tuple(c for c in snap.casos if fracao[c.id] > 0.0), hash="", **listas)


def projeto_da_etapa(projeto, edificio, etapa) -> em.EdificioDaEtapa:
    """`do_edificio` com o γf das etapas e as ações horizontais dela: o vento entra na fração informada, pela velocidade (a pressão vai com
    o quadrado dela), e o desaprumo, só quando marcado."""
    from estructo.criterios import valor_efetivo
    from estructo.modelo import Criterio
    x = em.do_edificio(projeto, edificio, etapa)
    gama = float(valor_efetivo(CRITERIO_GAMA, projeto.criterios, edificio.norma, edificio=edificio.id).valor)
    proprios = {"gama_f": gama, "gama_temperatura": gama, "gama_retracao": gama,
                "analise_acoes_horizontais": 1.0 if etapa.vento > 0.0 or etapa.desaprumo else 0.0,
                "desaprumo_no_portico": 1.0 if etapa.desaprumo else 0.0}
    x.projeto.criterios = [c for c in x.projeto.criterios if not (c.chave in proprios and c.escopo == "edifício" and c.alvo == x.edificio.id)] \
        + [Criterio(k, v, "edifício", x.edificio.id) for k, v in proprios.items()]
    # a carga concentrada do piso de steel deck é variável: entra na mesma fração (AS.9i2)
    x.edificio.conjuntos_metalicos = [replace(c, parametros={**c.parametros, "carga_concentrada": q * etapa.variavel})
                                      if (q := c.parametros.get("carga_concentrada")) else c for c in x.edificio.conjuntos_metalicos]
    x.edificio.vento = copy.copy(edificio.vento)
    x.edificio.vento.v0 = edificio.vento.v0 * max(etapa.vento, 0.0) ** 0.5
    return x


# --- da etapa ao modelo ---------------------------------------------------------------------------------------------------------------
def _ocorrencias_dos_lances(snap) -> dict:
    """{(pilar, planta, repetição): lance} e a inversa, pelo pórtico."""
    from estructo.analitico import combinacoes as cm
    return {(p, snap.no(bs[0].no_j).planta_id, bs[0].origem[0].ocorrencia): lance for (p, lance), bs in cm._barras_de_pilar(snap).items()}


def _cotas_dos_lances(snap) -> dict:
    """{(pilar, lance): (cota da base, cota do topo)} pelo pórtico."""
    from estructo.analitico import combinacoes as cm
    return {k: (cm._ponta(snap, bs[0], "i")[2], cm._ponta(snap, bs[-1], "j")[2]) for k, bs in cm._barras_de_pilar(snap).items()}


def _medidas(x, esforcos, avisos: list) -> dict:
    """{(pilar, lance): (comprimento, ℓe,x, ℓe,y)} dos lances da etapa, como o dimensionamento os tira do modelo, com as vigas e as lajes que
    já estão montadas."""
    from estructo.pilares.dimensionamento import entrada_do_lance
    from estructo.pilares.opcoes import opcoes_dos_criterios
    pilares = {p.id: p for p in x.edificio.pilares}
    por, medidas = {}, {}
    for e in esforcos:
        por.setdefault((e.pilar, e.lance), []).append(e)
    for (pid, lance), es in por.items():
        p = pilares[pid]
        try:
            la = entrada_do_lance(x.edificio, p, lance, es, opcoes=opcoes_dos_criterios(
                x.projeto.criterios, x.edificio.norma, edificio=x.edificio.id, pavimento=lance.partition("#")[0], elemento=pid)).lance
        except ValueError as erro:
            avisos.append(f"{p.nome}: comprimento de flambagem {SEM_A_ETAPA} ({erro})")
            continue
        medidas[(pid, lance)] = la.comprimento, la.le_x, la.le_y
    return medidas


def _no_lance(e, da_etapa, do_modelo):
    """A cota da estação de um lance da etapa (base, topo) na mesma fração do lance do modelo."""
    (b0, t0), (b1, t1) = da_etapa, do_modelo
    return b1 + (e.cota - b0) / (t0 - b0) * (t1 - b1)


def _pilares(x, snap_modelo, portico, avisos: list) -> list:
    """Os esforços dos lances da etapa nos lances do modelo. O lance contínuo na etapa e dividido no modelo (o nível ainda sem viga) vale
    para todos os lances do trecho, com o comprimento inteiro só nas combinações da etapa (`EsforcoPilar.do_lance`)."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.modelo import travamento_pilar as tp
    esforcos, av, _p_delta = pm.esforcos_do_dimensionamento(x.projeto, x.edificio, portico)
    avisos += [a for a in av if a not in avisos]
    do_modelo, cotas = _ocorrencias_dos_lances(snap_modelo), _cotas_dos_lances(snap_modelo)
    alvo = {}
    for (p, planta, k), lance in _ocorrencias_dos_lances(portico[0]).items():
        pav, k = x.ocorrencia(planta, k)
        alvo[(p, lance)] = do_modelo.get((x.no_modelo(p), pav, k))
    juntos: dict = {}                                                      # (pilar, lance contínuo) → os lances do trecho, na etapa
    for p in x.edificio.pilares:
        for de, para in tp.mapa_de_lances(x.edificio, p, tp.unir_ligado(x.projeto, x.edificio, p)).items():
            juntos.setdefault((p.id, para), [para]).append(de)
    por: dict = {}                                                         # (pilar, lance) → (cota da base, cota do topo), na etapa
    for e in esforcos:
        b, t = por.get((e.pilar, e.lance), (e.cota, e.cota))
        por[(e.pilar, e.lance)] = min(b, e.cota), max(t, e.cota)
    medidas = _medidas(x, esforcos, avisos)
    saida, sem = [], set()
    for e in esforcos:
        nome = marcada(e.combinacao, x.etapa.nome)
        for lance in juntos.get((e.pilar, e.lance), (e.lance,)):
            pilar, no_modelo = x.no_modelo(e.pilar), alvo.get((e.pilar, lance))
            if no_modelo is None:
                sem.add(e.pilar)
                continue
            saida.append(replace(e, pilar=pilar, lance=no_modelo, combinacao=nome, do_lance=medidas.get((e.pilar, e.lance)),
                                 cota=_no_lance(e, por[(e.pilar, e.lance)], cotas[(pilar, no_modelo)])))
    avisos += [f"{p.nome}: lance {SEM_A_ETAPA}, porque não foi achado no pórtico da estrutura acabada" for p in x.edificio.pilares if p.id in sem]
    return saida


def _vigas(x, edificio, portico, avisos: list) -> dict:
    from estructo.vigas import entrada as en
    from estructo.vigas import leitura as lt
    from estructo.vigas import processamento as pv
    from estructo.vigas import segunda_ordem as so
    if not pv.esforcos_do_portico(x.projeto, x.edificio):
        avisos.append("os esforços das vigas saem da grelha, e as etapas de montagem não entram neles")
        return {}
    segunda = so.do_projeto(x.projeto, x.edificio, portico)
    auxiliares = so.dos_auxiliares(x.projeto, x.edificio, portico)
    elastico = pv._elastico_com_transicao(x.projeto, x.edificio)
    saida: dict = {}
    for pav in x.edificio.pavimentos:
        origem, primeira = x.pavimentos[pav.id]
        figuras = en.figuras_ativas(edificio, origem) if pav.vigas else None
        for v in pav.vigas:
            ident = x.no_modelo(v.id)
            if v.perfil:
                continue
            try:
                eixo = en.entrada_da_viga(edificio, origem, ident, figuras).eixo
                esforco = pv.esforco_do_portico(x.edificio, pav.id, v.id, portico, eixo=eixo, segunda_ordem=segunda, elastico=elastico,
                                                auxiliares=auxiliares)
            except (en.ErroEntradaViga, lt.ErroLeitura) as erro:
                avisos.append(f"{v.nome} {SEM_A_ETAPA} ({erro})")
                continue
            # em cada planta em que o pavimento-tipo se divide, a repetição recomeça de 1: o nome leva a primeira do modelo
            sem_a_capa = x.sem_solidarizar(v, pav.id)
            if sem_a_capa and v.capa_h > 0.0 and min(min(d.m) for d in esforco.diagramas) < -MOMENTO_NA_LIGACAO:
                avisos.append(f"{v.nome} ligada na montagem: na etapa, a peça sem a capa é verificada como biapoiada; confira o momento negativo "
                              "na ligação")
            onde = x.etapa.nome if primeira == 1 else f"{x.etapa.nome}, da {primeira}ª repetição"
            for d in esforco.diagramas:
                novo = replace(d, nome=marcada(d.nome, onde), etapa=x.etapa.nome, sem_a_capa=sem_a_capa)
                novo.compactar()                                           # PRE.10b3: ficam com o pórtico até o fim do processamento
                saida.setdefault((origem, ident), []).append(novo)
    return saida


def _na_base(x, edificio, portico, avisos: list) -> tuple[list, dict]:
    """As ações na base dos pilares, com os ids do modelo. O pilar que ainda não está de pé entra com zero quando divide a sapata ou o bloco
    com um que já está; a fundação ainda sem pilar fica sem a combinação. A viga alavanca pede compressão nos dois pilares: com um só de
    pé, a etapa não entra nela, com aviso se for o da divisa."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.fundacoes.blocos.contrato import Esforcos
    lidas = pm.acoes_nas_fundacoes(x.projeto, x.edificio, portico, (FINALIDADES,))
    avisos += [a for a in lidas.avisos if a not in avisos]
    juntos, de_pe = [], {x.no_modelo(p.id) for p in x.edificio.pilares}
    for pav in edificio.pavimentos:
        de = {f.id: set(f.pilares) for f in (*pav.blocos, *pav.sapatas)}
        for va in pav.vigas_alavanca:
            if de.get(va.sapata_divisa, set()) & de_pe and not de.get(va.equilibrio, {va.equilibrio}) & de_pe:
                avisos.append(f"{va.nome} {SEM_A_ETAPA}: o pilar da divisa está de pé sem o do equilíbrio; escore-o ou monte os dois juntos")
        juntos += list(de.values())
    combinacoes, acoes = [], {}
    for c in lidas.combinacoes:
        nome = marcada(c.nome, x.etapa.nome)
        combinacoes.append(replace(c, nome=nome, etapa=x.etapa.nome))
        por = {x.no_modelo(p): e for p, e in lidas.acoes[c.nome].items()}
        for pilares in juntos:
            if pilares & set(por):
                por.update({p: Esforcos() for p in pilares - set(por)})
        acoes[nome] = por
    return combinacoes, acoes


def _gama_z(x, portico) -> tuple:
    from estructo.analitico import desaprumo as dp
    from estructo.analitico import estabilidade as es
    snap, resultados, combs, _av = portico
    favt = es.favt_do_projeto(x.projeto, x.edificio, snap, resultados, cache=es.cache_do_portico(portico))
    gamas, _mapa = dp.segunda_ordem_global(snap, resultados, combs, dp.limite_do_projeto(x.projeto, x.edificio), favt=favt)
    return tuple((g.combinacao, None if g.valor is None else float(g.valor)) for g in gamas)


def grelha_da_etapa(x, portico):
    """A função que dá a grelha resolvida de uma planta da etapa, com as cargas na fração dela. A grelha é linear: a fração entra no fator do
    caso nas combinações. A normal dos pilares que nascem em viga ou laje e a carga do aço solto nas vigas (D-4360) vêm do pórtico, já na fração, e
    são divididas por ela."""
    from estructo.analitico import combinacoes as cm
    from estructo.vigas import processamento as pv
    prontas: dict = {}
    fracao = {c.id: fracao_do_caso(c.id, c.tipo or cm.TIPO_DO_CASO.get(c.id, ""), x.etapa) for c in portico[0].casos}
    normais = {p: {c: n / fracao[c] for c, n in casos.items() if fracao.get(c)} for p, casos in pv.normais_e_aco_solto(x.edificio, portico).items()}

    def da_planta(pavimento_id: str):
        if pavimento_id not in prontas:
            proc = pv.resolver_grelha(x.projeto, x.edificio, pavimento_id, normais=normais)
            na_grelha = {c.id: fracao_do_caso(c.id, c.tipo or cm.TIPO_DO_CASO.get(c.id, ""), x.etapa) for c in proc.snapshot.casos}
            proc.combinacoes = [replace(c, parcelas=tuple((k, f * na_grelha[k]) for k, f in c.parcelas)) for c in proc.combinacoes
                                if c.finalidade in (cb.ELU, cb.CARACTERISTICA, cb.FREQUENTE)]
            prontas[pavimento_id] = proc
        return prontas[pavimento_id]
    return da_planta


def _radiers(x, portico, grelha, avisos: list) -> dict:
    from estructo.fundacoes import radier, radier_etapas
    alvos = radier.lajes_radier(x.edificio)
    if not alvos:
        return {}
    leituras, _av = radier.ler_do_portico(x.projeto, x.edificio, portico, alvos, grelha, x.etapa.variavel)
    saida = {}
    for _pav, laje in alvos:
        lida = leituras[laje.id]
        if isinstance(lida, ValueError):
            avisos.append(f"{laje.nome} {SEM_A_ETAPA} ({lida})")
        else:
            saida[x.no_modelo(laje.id)] = radier_etapas.com_o_nome(lida, lambda c: marcada(c, x.etapa.nome), x.no_modelo)
    return saida


def _puncao(x, edificio, portico, grelha, avisos: list) -> dict:
    """{(pavimento, pilar) do modelo: [`EsforcoPilar` de ELU]} dos pilares que a punção do modelo verifica, de onde ela os tira: o pórtico no
    Modelo VI, com o pilar sem viga, e a grelha nos outros."""
    from estructo.puncao import do_modelo as dm
    from estructo.puncao import do_portico as dp
    verificados = {(pav.id, p.id) for pav in edificio.pavimentos if pav.lajes for p in dm.pilares_candidatos(edificio, pav)}
    if not verificados:
        return {}
    do_portico = dp.calcular(x.projeto, x.edificio, portico)
    saida: dict = {}
    for pav in x.edificio.pavimentos:
        origem, primeira = x.pavimentos[pav.id]
        onde = x.etapa.nome if primeira == 1 else f"{x.etapa.nome}, da {primeira}ª repetição"
        for p in dm.pilares_candidatos(x.edificio, pav) if pav.lajes else ():
            alvo = (origem, x.no_modelo(p.id))
            if alvo not in verificados:
                continue
            poli, lance = dm.secao_do_pilar(x.edificio, pav, p)
            try:
                centro = dm.pilar_calcpunc(p, poli, lance)[1]
                vigas = frozenset(v.id for v in dm.vigas_no_pilar(pav, poli))
                lidos = [] if vigas else dm.do_portico_ao_pilar(do_portico.get(pav.id, {}).get(p.id, ()))
                es = lidos or dm.esforcos_do_pilar(grelha(pav.id), p.id, centro, vigas)
            except ValueError as erro:                                     # ErroPuncao é ValueError
                avisos.append(f"{p.nome}: punção {SEM_A_ETAPA} ({erro})")
                continue
            saida.setdefault(alvo, []).extend(replace(e, combinacao=marcada(e.combinacao, onde)) for e in es)
    return saida


# --- cálculo ---------------------------------------------------------------------------------------------------------------------------
def tem_etapas(edificio) -> bool:
    from estructo.modelo.pre_moldado import e_pre_moldado
    return e_pre_moldado(edificio) and bool(edificio.pre_moldado.etapas)


def portico_da_etapa(x, extras: bool = True):
    """O `PorticoResolvido` do edifício da etapa (`projeto_da_etapa`), com as grelhas dela soltas no fim; as do modelo ficam. `extras` False:
    sem o enrijecido e o VTN, para quem só mostra."""
    from estructo.analitico import grelha
    from estructo.aplicacoes import pilares_do_modelo as pm
    with grelha.mesas_da_etapa():
        return pm.portico_resolvido(x.projeto, x.edificio, x.etapa.nome, extras=extras, etapa=x.etapa)


def para_consulta(projeto, edificio, etapa_id: str) -> tuple:
    """(snapshot, resultados, combinações, avisos) do pórtico da etapa, com os elementos pelos ids do modelo, para mostrar os esforços."""
    etapa = next((e for e in edificio.pre_moldado.etapas if e.id == etapa_id), None)
    if etapa is None:
        raise ValueError("a etapa de montagem não existe mais no modelo.")
    x = projeto_da_etapa(projeto, edificio, etapa)
    snap, resultados, combinacoes, avisos = portico_da_etapa(x, extras=False)

    def no_modelo(objeto):
        return replace(objeto, origem=tuple(replace(o, elemento_id=x.no_modelo(o.elemento_id)) for o in objeto.origem))
    if x.elementos:
        listas = {f.name: tuple(no_modelo(o) for o in lista) for f in fields(snap)
                  if isinstance(lista := getattr(snap, f.name), tuple) and lista and hasattr(lista[0], "origem")}
        snap = replace(snap, **listas)
    return snap, resultados, list(combinacoes), list(avisos)


def calcular(projeto, edificio, etapa, snap_modelo) -> CalculoDaEtapa:
    """Uma etapa: o pórtico dela resolvido e os esforços levados ao modelo (`snap_modelo`: o pórtico da estrutura acabada)."""
    from estructo.analitico import grelha
    from estructo.fundacoes import planta_cargas
    x = projeto_da_etapa(projeto, edificio, etapa)
    portico = portico_da_etapa(x)
    avisos: list[str] = list(portico[3])
    gama_z = _gama_z(x, portico) if etapa.vento > 0.0 or etapa.desaprumo else ()
    vigas = _vigas(x, edificio, portico, avisos)
    pilares = _pilares(x, snap_modelo, portico, avisos)
    combinacoes, acoes = _na_base(x, edificio, portico, avisos)
    with grelha.mesas_da_etapa():
        da_planta = grelha_da_etapa(x, portico)
        radiers = _radiers(x, portico, da_planta, avisos)
        puncao = _puncao(x, edificio, portico, da_planta, avisos)
    planta = planta_cargas.da_etapa(x.projeto, x.edificio, portico, etapa.nome)
    return CalculoDaEtapa(etapa.nome, vigas, pilares, combinacoes, acoes, gama_z, tuple(avisos), radiers, puncao, planta)


def com_etapas(projeto, edificio, portico):
    """O pórtico da estrutura acabada com o cálculo de cada etapa em `portico.etapas`. A etapa que não fecha fica fora da envoltória, com
    aviso de gravidade nas ocorrências do processamento."""
    if not tem_etapas(edificio) or getattr(portico, "etapas", ()):
        return portico
    etapas, avisos, da_acabada = [], portico[3], set(portico[3])
    recebidas = _recebidas(len(edificio.pre_moldado.etapas))
    for k, e in enumerate(edificio.pre_moldado.etapas):
        r, recebidas[k] = recebidas[k], None
        if r is None:
            r = uma_etapa(projeto, edificio, e, portico[0])
        if isinstance(r, str):
            avisos.append(f"pilares, vigas e fundações {SEM_A_ETAPA} «{e.nome}»: {r}")
            continue
        etapas.append(r)
        avisos += [f"{e.nome}: {a}" for a in r.avisos if a not in da_acabada and not a.startswith("DESAPRUMO")
                   and not (e.vento <= 0.0 and a.startswith("VENTO"))]
        avisos += avisos_da_estabilidade(r)
    portico.etapas = tuple(etapas)
    return portico


def uma_etapa(projeto, edificio, etapa, snap_modelo=None):
    """O `CalculoDaEtapa`, ou o texto do erro da etapa que não monta, que não para as outras. A falta de memória não é da etapa: sobe.
    `snap_modelo` None: a geometria do pórtico da estrutura acabada, que é tudo o que a etapa lê dele. A 2ª ordem guardada não fica com o
    pórtico da etapa."""
    from estructo.analitico import portico
    from estructo.aplicacoes import pilares_do_modelo as pm
    antes = pm._SEGUNDA_ORDEM[0]
    try:
        return calcular(projeto, edificio, etapa, snap_modelo or portico.gerar(projeto, edificio))
    except MemoryError:
        raise
    except Exception as erro:                                              # noqa: BLE001
        return str(erro)[:160] or type(erro).__name__
    finally:
        pm._SEGUNDA_ORDEM[0] = antes


# --- nos processos do global (PRE.10b3) ------------------------------------------------------------------------------------------------
# Cada etapa volta por arquivo ao processo do pórtico. A que não veio (None: processo morto, falta de memória, disco cheio, pórtico grande) ele
# mesmo calcula: a falha passageira não tira a etapa da envoltória. O arquivo de marca (`A_CAMINHO`) existe enquanto a entrega está por vir;
# apagá-lo não pede espaço em disco, e por isso quem espera sempre fica sabendo que ela acabou.
_PRONTAS_EM: list = [None]
A_CAMINHO = ".a-caminho"


def nos_processos(edificio) -> bool:
    return tem_etapas(edificio)


def num_processo(projeto, edificio, etapa):
    """`uma_etapa` num processo de trabalho. None no pórtico grande: vários deles ao mesmo tempo não cabem na memória, e o processo do pórtico
    os calcula um por vez, depois do dele."""
    from estructo.analitico import portico
    from estructo.aplicacoes import portico_em_etapas
    snap = portico.gerar(projeto, edificio)
    return None if portico_em_etapas.grande(snap) else uma_etapa(projeto, edificio, etapa, snap)


@contextmanager
def recebendo(caminho: str | None):
    """Dentro dele, `com_etapas` lê as etapas desse arquivo."""
    antes, _PRONTAS_EM[0] = _PRONTAS_EM[0], caminho
    try:
        yield
    finally:
        _PRONTAS_EM[0] = antes


def arquivo_das_etapas() -> str | None:
    return _PRONTAS_EM[0]


def esperar_entrega() -> None:
    """Até a entrega acabar, com arquivo ou sem. Só no processo filho do programa: com ele morto, desiste."""
    from estructo.execucao_global import ESPERA_DAS_GRELHAS
    from estructo.processos_trabalho import programa_morto
    caminho = _PRONTAS_EM[0]
    while caminho and os.path.exists(caminho + A_CAMINHO) and not os.path.exists(caminho):
        if programa_morto():
            raise RuntimeError("processo principal encerrado antes das etapas de montagem")
        time.sleep(ESPERA_DAS_GRELHAS)


def _recebidas(n: int) -> list:
    if not _PRONTAS_EM[0]:
        return [None] * n
    from estructo.execucao_global import _portico_do_arquivo
    esperar_entrega()
    try:
        lidas = _portico_do_arquivo(_PRONTAS_EM[0])
    except (OSError, EOFError, pickle.UnpicklingError):
        return [None] * n
    return lidas if isinstance(lidas, list) and len(lidas) == n else [None] * n


def anunciar(caminho: str) -> bool:
    """A marca de que as etapas virão por `caminho`; falso (cada uma no processo do pórtico) se o disco não a aceita."""
    try:
        with open(caminho + A_CAMINHO, "wb"):
            return True
    except OSError:
        return False


def entregar(caminho: str, futuros) -> None:
    """Espera as etapas dos outros processos e as grava para o do pórtico."""
    from estructo.execucao_global import _entregar_grelhas, _insistir
    try:
        saida = []
        for f in futuros:
            try:
                saida.append(f.result())
            except BaseException:                                          # noqa: BLE001 (processo morto, sem memória ou cancelado)
                saida.append(None)
        _entregar_grelhas(caminho, saida)
    except OSError:                                                        # disco cheio, sem permissão ou arquivo preso
        apagar_entrega(caminho)
    finally:
        while True:                                                        # a marca que fica deixaria o pórtico à espera
            try:
                _insistir(lambda: os.remove(caminho + A_CAMINHO))
                break
            except PermissionError:
                continue


def apagar_entrega(caminho: str) -> None:
    for resto in (caminho, caminho + ".parcial"):
        with suppress(OSError):
            os.remove(resto)


def avisos_da_estabilidade(r: CalculoDaEtapa) -> list[str]:
    if not r.gama_z:
        return []
    instaveis = [n for n, g in r.gama_z if g is None]
    if instaveis:
        return [f"{r.nome}: instável ou sem γz aplicável em {len(instaveis)} combinação(ões), a primeira {instaveis[0]}"]
    nome, g = max(r.gama_z, key=lambda t: t[1])
    return [f"{r.nome}: γz até {g:.3f} ({nome})".replace(".", ",")]


# --- o que o dimensionamento lê ----------------------------------------------------------------------------------------------------------
def diagramas_da_viga(portico, pavimento_id: str, viga_id: str) -> tuple:
    return tuple(d for r in getattr(portico, "etapas", ()) for d in r.vigas.get((pavimento_id, viga_id), ()))


def esforcos_dos_pilares(portico) -> list:
    return [e for r in getattr(portico, "etapas", ()) for e in r.pilares]


def na_planta_de_cargas(portico) -> list:
    return [r.planta for r in getattr(portico, "etapas", ())]


def na_puncao(portico) -> dict:
    """{pavimento: {pilar: [`EsforcoPilar`]}} de todas as etapas."""
    saida: dict = {}
    for r in getattr(portico, "etapas", ()):
        for (pav, pilar), es in r.puncao.items():
            saida.setdefault(pav, {}).setdefault(pilar, []).extend(es)
    return saida


def nas_fundacoes(portico, finalidades) -> tuple[list, dict]:
    """(combinações das `finalidades`, ações) das etapas."""
    combinacoes, acoes = [], {}
    for r in getattr(portico, "etapas", ()):
        combinacoes += [c for grupo in finalidades for c in r.combinacoes if c.finalidade in grupo]
        acoes.update(r.acoes)
    return combinacoes, acoes
