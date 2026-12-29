"""PG.74 (24/12/2026): uma grelha só para os andares iguais de um pavimento-tipo. Sem Qt.

A transferência das lajes ao pórtico leva uma grelha por repetição da planta (`grelha.grelhas_da_transferencia`). Entre
dois andares da mesma planta a grelha só muda pelo que cada ocorrência tem de seu; quando isso é igual, a grelha de um é
a do outro em outra cota. Aqui a ocorrência se compara com as de baixo (`assinatura`) e, achando uma igual, a grelha
dela, já carregada e resolvida, vale para as duas (`copia`, `do_resultado`), em vez de ser gerada, carregada e resolvida
de novo.

O que entra na assinatura é o que `grelha._Gerador` e `cargas.carregar_grelha` leem da ocorrência, pelo resultado das
próprias funções deles, com as cotas medidas do andar:
- as exceções da repetição (H.3) dos elementos da planta e dos pilares;
- os pilares que apoiam o andar: contorno, vínculo e molas digitadas, lances de baixo e de cima (molas G7 e G11);
- as seções T das vigas pelo pórtico das mesas;
- as ligações das vigas pré-moldadas (PRE.6a), com o ponto de apoio (PRE.6b), que dependem dos pilares que terminam no andar;
- o somatório de cargas da ocorrência (peso próprio depois do recorte dos encontros, cargas lançadas, vazios);
- as pontas de escada que chegam ao andar e as cargas delas;
- as pontas de viga apoiadas nos requadros do piso metálico (AS.6k).
A geometria, os critérios, o fck e o resto da planta são os mesmos objetos nas repetições. Números iguais nas 9 casas do
contrato (`contrato.CASAS`, a mesma medida do hash das grelhas): a cota de cada andar deixa ruído de 1e-16 nas
subtrações.

Ficam fora, com a grelha própria de sempre: nível auxiliar, andar em que nasce pilar, planta com muro ou com laje sobre
base elástica (dependem da cota no terreno) e ponta de escada de outra planta ou sem apoio na cota.

A cópia tem a cota e a ocorrência do andar e um hash só dela; os ids de nós, barras e cargas são os da grelha de
origem (o pórtico põe a planta e a ocorrência nos ids que tira deles). `ESTRUCTO_GRELHA_POR_ANDAR=1` volta a uma grelha
por andar (medida e conferência)."""
from __future__ import annotations

import hashlib
import os
from dataclasses import fields, is_dataclass, replace

from estructo.analitico import contrato as ct
from estructo.analitico import rampas
from estructo.cargas import pisos_metalicos
from estructo.modelo import pavimento_tipo as pt
from estructo.modelo.requadros_na_planta import pontas_nos_requadros

# assinaturas já calculadas neste processo de trabalho: cada tarefa do global abre o seu contexto, e o modelo do processo
# não muda (`vigas.processamento.iniciar_processo`)
_DO_PROCESSO: dict = {}


# campos de `Laje` que põem a laje no terreno (BE.1, BE.4, SE.5): as molas dependem da cota
_BASE_ELASTICA = ("base_elastica", "base_elastica_kv", "base_elastica_tensao_admissivel", "base_elastica_nspt", "estacas")


def ligado() -> bool:
    return os.environ.get("ESTRUCTO_GRELHA_POR_ANDAR", "") != "1"


def _fixo(v):
    """`v` como tuplas comparáveis, com os números arredondados às casas do contrato."""
    if isinstance(v, bool) or v is None or isinstance(v, (str, int)):
        return v
    if isinstance(v, (list, tuple)):
        return tuple(_fixo(x) for x in v)
    if isinstance(v, dict):
        return tuple(sorted(((str(k), _fixo(x)) for k, x in v.items()), key=lambda i: i[0]))
    if isinstance(v, (set, frozenset)):
        return tuple(sorted(_fixo(x) for x in v))
    if is_dataclass(v) and not isinstance(v, type):
        return (type(v).__name__, *((f.name, _fixo(getattr(v, f.name))) for f in fields(v)))
    try:
        return ct.arred(v)                          # float e os números do numpy
    except (TypeError, ValueError):
        return repr(v)


def _pilares(g) -> tuple | None:
    """Os pilares da ocorrência como o gerador os lê, ou None se algum nasce nela."""
    from estructo.modelo.elementos import trechos_do_pilar
    aqui = (g.pav.id, g.k)
    for pilar in g.ed.pilares:
        trechos = trechos_do_pilar(g.ed, pilar)
        if trechos and (trechos[0].base.pavimento_id, trechos[0].base.indice) == aqui:
            return None
        if getattr(pilar, "apoio_na_planta", False) and pilar.nasce_pavimento_id == g.pav.id:
            return None
    g._nascendo = []
    g.ler_pilares()
    saida = [(pilar.id, _fixo(poli), _fixo(g.lances(pilar)), _fixo(g.lances(pilar, fundacao=True)))
             for pilar, poli, _c in g.pilares]
    return (tuple(saida), tuple(sorted(g.leitura)), _fixo(sorted(g.diag, key=repr)))


def _cargas(edificio, s) -> tuple:
    """O somatório da ocorrência, menos as parcelas dos pilares: o peso do lance não vai à grelha."""
    pilares = {p.id for p in edificio.pilares}
    lajes_e_vigas = [(p.caso, p.elemento_id, p.parte, p.intensidade, p.medida, p.total) for p in s.parcelas
                     if p.elemento_id not in pilares]
    return _fixo((lajes_e_vigas, s.vazios, s.areas_grelha, s.lajes_com_vigas))


def _pisos(edificio, g) -> tuple:
    """Onde a carga dos pisos metálicos cai em cada viga da ocorrência: o somatório só traz o total (AS.6)."""
    vigas = {v.id for v in g.pav.vigas}
    return _fixo([(c.id, c.a, c.b, c.permanente, c.variavel) for c in pisos_metalicos.cargas(edificio) if c.ocorrencia == g.k and c.id in vigas])


def _escadas(projeto, edificio, g, somar) -> tuple | None:
    """As pontas de escada que chegam à grelha, com a cota e a ocorrência medidas do andar, ou None se alguma vem de outra
    planta ou se uma escada do andar não acha apoio (o aviso traz a cota)."""
    from estructo.analitico import escadas as ae
    saida = []
    for p in (*ae.pontas(edificio), *rampas.pes(projeto, edificio)):
        if rampas.grelha_da_ponta(edificio, p) != (g.pav.id, g.k, 0):
            if p.grelha is None and (p.pavimento_id, p.ocorrencia) == (g.pav.id, g.k):
                return None
            continue
        if p.pavimento_id != g.pav.id:
            return None
        donos = {p.escada_id, *(laje for laje, _f in p.patamares)}
        if p.conjunto is not None:                   # D-3006: a reação depende das três peças
            if any(peca[2:] != (g.pav.id, p.ocorrencia) for peca in p.conjunto.pecas):
                return None
            donos |= {peca[1] for peca in p.conjunto.pecas}
            p = replace(p, conjunto=replace(p.conjunto, pecas=tuple(peca[:3] for peca in p.conjunto.pecas)))
        cargas = [(q.caso, q.elemento_id, q.parte, q.total) for q in somar(p.ocorrencia).parcelas
                  if q.elemento_id in donos]
        saida.append((_fixo(replace(p, z=p.z - g.z, ocorrencia=p.ocorrencia - g.k, grelha=None)), _fixo(cargas),
                      _excecoes(edificio, g.pav.id, p.ocorrencia)))
    return tuple(saida)


def _excecoes(edificio, pavimento_id: str, ocorrencia: int) -> tuple:
    return tuple(sorted((e.elemento_id, repr(e.campos)) for e in pt.listar_excecoes(edificio)
                        if (e.pavimento_id, e.indice) == (pavimento_id, ocorrencia)))


def assinatura(projeto, edificio, pavimento_id: str, ocorrencia: int, memo: dict | None = None) -> str | None:
    """O que a grelha desta ocorrência tem de seu (nível 0); None se ela não se compara com outra. `memo`: um dicionário
    para as ocorrências da mesma planta (sólidos e somatórios já lidos)."""
    from estructo.analitico import grelha
    from estructo.cargas import somatorios as som
    memo = {} if memo is None else memo
    pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
    if getattr(pav, "muros", None):
        return None
    lajes = [pt.ler(x, pavimento_id, ocorrencia) for x in pav.lajes]
    if any(any(getattr(x, campo, None) for campo in _BASE_ELASTICA) for x in lajes):
        return None

    def somar(k: int):
        if ("somatorio", k) not in memo:
            memo[("somatorio", k)] = som.somar(projeto, edificio, pavimento_id, k, memo.setdefault("solidos", {}))
        return memo[("somatorio", k)]
    g = grelha._Gerador(projeto, edificio, pavimento_id, ocorrencia)
    pilares = _pilares(g)
    if pilares is None:
        return None
    escadas = _escadas(projeto, edificio, g, somar)
    if escadas is None:
        return None
    g.ler_vigas()
    mesas = _fixo({v: [(s0, s1, s.id) for s0, s1, s in trechos] for v, trechos in g.mesas_do_portico().items()})
    tudo = (_excecoes(edificio, pavimento_id, ocorrencia), pilares, mesas,
            _fixo(g.ligacoes_da_planta()), _cargas(edificio, somar(ocorrencia)), escadas, _pisos(edificio, g),
            _fixo(pontas_nos_requadros(edificio, pav, ocorrencia)))
    return hashlib.sha256(repr(tudo).encode("utf-8")).hexdigest()


def representante(projeto, edificio, pavimento_id: str, ocorrencia: int, nivel: int = 0,
                  guardadas: dict | None = None) -> int:
    """A primeira ocorrência da planta com a grelha igual à desta (ela mesma, se nenhuma). `guardadas`: onde ficam as
    assinaturas (o contexto do global)."""
    if nivel or ocorrencia <= 1 or not ligado():
        return ocorrencia
    from estructo.analitico import grelha
    guardadas = {} if guardadas is None else guardadas
    chave = ("assinaturas", id(edificio), grelha._chave_criterios(projeto), pavimento_id)
    item = guardadas.get(chave)
    if item is None or item[0] is not edificio:
        item = guardadas[chave] = (edificio, {}, {})
    _e, feitas, memo = item

    def de(k: int):
        if k not in feitas:
            feitas[k] = assinatura(projeto, edificio, pavimento_id, k, memo)
        return feitas[k]
    minha = de(ocorrencia)
    if minha is None:
        return ocorrencia
    return next((k for k in range(1, ocorrencia) if de(k) == minha), ocorrencia)


def representante_no_processo(projeto, edificio, pavimento_id: str, ocorrencia: int, nivel: int = 0) -> int:
    """`representante` num processo de trabalho do global, com as assinaturas guardadas entre as tarefas dele."""
    try:
        return representante(projeto, edificio, pavimento_id, ocorrencia, nivel, _DO_PROCESSO)
    finally:
        for _edificio, _feitas, memo in _DO_PROCESSO.values():       # os sólidos e somatórios não ficam no processo
            memo.clear()


def cota(edificio, pavimento_id: str, ocorrencia: int) -> float:
    return next(i.cota for i in edificio.instancias_de(pavimento_id) if i.indice == ocorrencia)


def copia(base: ct.AnalysisSnapshot, ocorrencia: int, z: float) -> ct.AnalysisSnapshot:
    """A grelha carregada `base` na ocorrência `ocorrencia` da mesma planta, na cota `z`."""
    planta, de = next(p.valor for p in base.parametros if p.chave == "planta")
    if base.offsets or base.cascas or base.diafragmas or len({n.z for n in base.nos}) > 1:
        raise ValueError("a grelha tem mais que uma cota: não se copia para outro andar")
    z, passo = ct.arred(z), ocorrencia - de
    origens: dict = {}

    def origem(o):                     # a da carga da escada do andar de baixo segue uma ocorrência abaixo
        nova = origens.get(o)
        if nova is None:
            nova = origens[o] = tuple(replace(x, ocorrencia=x.ocorrencia + passo) for x in o)
        return nova

    def itens(lista):
        return tuple(replace(x, origem=origem(x.origem)) for x in lista)
    # o hash do conteúdo levaria 0,5 s por andar, no caminho crítico do pórtico; este sai do conteúdo da origem e do que
    # a cópia troca nele, e identifica a grelha do mesmo jeito
    novo = hashlib.sha256(f"{base.hash}|{planta}|{ocorrencia}|{z!r}".encode("utf-8")).hexdigest()
    return replace(
        base, hash=novo,
        parametros=tuple(replace(p, valor=(planta, ocorrencia)) if p.chave == "planta" else p for p in base.parametros),
        nos=tuple(replace(n, z=z, ocorrencia=ocorrencia, origem=origem(n.origem)) for n in base.nos),
        barras=itens(base.barras), vinculos=itens(base.vinculos), cargas=itens(base.cargas),
        cargas_concentradas=itens(base.cargas_concentradas), cargas_nodais=itens(base.cargas_nodais),
        engastamentos=itens(base.engastamentos), deformacoes_impostas=itens(base.deformacoes_impostas))


def do_resultado(r, para: ct.AnalysisSnapshot):
    """O resultado de um caso da grelha de origem como o da cópia `para` (os mesmos ids e números)."""
    return replace(r, hash_snapshot=para.hash)
