"""Etapas de montagem do edifício pré-moldado (PRE.9, ADR-0022, 4; D-3614). Sem Qt.

Como no TQS PREO: o edifício é dividido em regiões, e uma tabela diz, em cada etapa, até que piso cada região está montada e até que piso
está solidarizada. O elemento sem região entra em todas as etapas. A última situação é a estrutura acabada, que não fica na tabela.

O piso é contado de baixo para cima, com as repetições: 0 é o mais baixo e −1 quer dizer nenhum.

A etapa não copia dados: `do_edificio` deduz o edifício parcial do modelo de agora, só com o que está montado e com as ligações daquele
momento. As cargas da etapa são só o peso próprio no padrão; as frações das outras entram nas combinações (PRE.10).
"""
from __future__ import annotations

import copy
import math
import uuid
from dataclasses import dataclass, field, replace

from estructo.modelo.niveis import repeticoes


NENHUM = -1
SEM_SOLIDARIZAR = 2                     # pavimentos montados sem solidarizar (NBR 9062:2017, 11.2.2)
ALTURA_SEM_SOLIDARIZAR = 12.0           # m, idem
TOL = 1e-6
SEM_ESTABILIDADE, SEM_APOIO, ALTA_DEMAIS, SEM_REGIAO = "PRE-24", "PRE-25", "PRE-26", "PRE-27"
FRACOES = {"permanente": "carga permanente", "variavel": "carga variável", "vento": "vento", "temperatura": "temperatura e retração"}


@dataclass
class RegiaoMontagem:
    nome: str = "Região 1"
    id: str = field(default_factory=lambda: str(uuid.uuid4()))


@dataclass
class EtapaMontagem:
    nome: str = "Etapa 1"
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    montada: dict[str, int] = field(default_factory=dict)            # id da região → último piso montado; ausente = nenhum
    solidarizada: dict[str, int] = field(default_factory=dict)       # idem, último piso solidarizado
    # fração de cada carga que age na etapa, além do peso próprio
    permanente: float = 0.0
    variavel: float = 0.0
    vento: float = 0.0
    temperatura: float = 0.0
    desaprumo: bool = False

    def montada_ate(self, regiao: str) -> int:
        return int(self.montada.get(regiao, NENHUM))

    def solidarizada_ate(self, regiao: str) -> int:
        return int(self.solidarizada.get(regiao, NENHUM))


def ler_lista(valores, classe) -> list:
    """Do arquivo (dicionários) para os objetos; campo desconhecido = TypeError (arquivo inválido)."""
    return [classe(**v) if isinstance(v, dict) else v for v in valores]


# --- pisos -----------------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Piso:
    numero: int
    nome: str
    cota: float
    pavimento_id: str
    indice: int              # repetição do pavimento, de 1 em diante


def pisos(edificio) -> list[Piso]:
    return [Piso(k, i.nome, float(i.cota), i.pavimento_id, i.indice) for k, i in enumerate(edificio.instancias())]


def nome_do_piso(edificio, numero: int) -> str:
    lista = pisos(edificio)
    return "nenhum" if numero < 0 or not lista else lista[min(numero, len(lista) - 1)].nome


def elementos(edificio):
    """(elemento, tipo, pavimento ou None) do que pode ter região."""
    yield from ((p, "Pilar", None) for p in edificio.pilares)
    for pav in edificio.pavimentos:
        yield from ((v, "Viga", pav) for v in pav.vigas)
        yield from ((x, "Laje", pav) for x in pav.lajes)


def regiao_de(edificio, elemento) -> str:
    """O id da região do elemento; vazio sem região ou com uma que não existe neste edifício (elemento copiado de outro)."""
    return elemento.regiao if any(r.id == elemento.regiao for r in edificio.pre_moldado.regioes) else ""


# --- sugestão -----------------------------------------------------------------------------------------------------------------------
def sugerir(edificio) -> tuple[list[RegiaoMontagem], list[EtapaMontagem]]:
    """Uma região só e as etapas com, no máximo, dois pavimentos ou 12 m sem solidarizar (NBR 9062:2017, 11.2.2). Em cada etapa, o que
    subiu na anterior já está solidarizado."""
    regioes = list(edificio.pre_moldado.regioes) or [RegiaoMontagem()]
    lista = pisos(edificio)
    etapas, ate = [], 0
    while ate < len(lista) - 1:
        novo = ate + 1
        while novo < len(lista) - 1 and novo - ate < SEM_SOLIDARIZAR and lista[novo + 1].cota - lista[ate].cota <= ALTURA_SEM_SOLIDARIZAR + TOL:
            novo += 1
        etapas.append(EtapaMontagem(f"Etapa {len(etapas) + 1}", montada={r.id: novo for r in regioes}, solidarizada={r.id: ate for r in regioes}))
        ate = novo
    return regioes, etapas


# --- validação e avisos ---------------------------------------------------------------------------------------------------------------
def validar(edificio) -> list[tuple[str, str]]:
    """Erros (campo, mensagem) das regiões e etapas."""
    dados, base, erros = edificio.pre_moldado, "pre_moldado.etapas", []
    ids = [r.id for r in dados.regioes]
    nomes = [r.nome.strip().casefold() for r in dados.regioes]
    if len(set(ids)) < len(ids) or len(set(nomes)) < len(nomes) or not all(nomes):
        erros.append(("pre_moldado.regioes", "regiões de montagem sem nome ou com nome repetido."))
    por_id, ultimo = {r.id: r.nome for r in dados.regioes}, len(pisos(edificio)) - 1
    anterior = None
    for k, e in enumerate(dados.etapas):
        for r, nome in por_id.items():
            m, s = e.montada_ate(r), e.solidarizada_ate(r)
            if not NENHUM <= m <= ultimo or not NENHUM <= s <= ultimo:
                erros.append((f"{base}[{k}]", f"{e.nome}, {nome}: piso fora do edifício."))
            elif s > m:
                erros.append((f"{base}[{k}]", f"{e.nome}, {nome}: solidarizada até {nome_do_piso(edificio, s)}, acima do que está montado "
                              f"({nome_do_piso(edificio, m)})."))
            if anterior is not None and (m < anterior.montada_ate(r) or s < anterior.solidarizada_ate(r)):
                erros.append((f"{base}[{k}]", f"{e.nome}, {nome}: a etapa volta atrás do que a {anterior.nome} já tinha."))
        for campo, texto in FRACOES.items():
            v = getattr(e, campo)
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not 0.0 <= v <= 2.0:
                erros.append((f"{base}[{k}].{campo}", f"{e.nome}: fração de {texto} fora de 0 a 200 %."))
        anterior = e
    return erros


def _alguns(nomes) -> str:
    return ", ".join(nomes[:8]) + (f" e mais {len(nomes) - 8}" if len(nomes) > 8 else "")


def avisos(edificio, criterios=()) -> list[tuple[str, str]]:
    from estructo.modelo.pre_moldado import e_pre_moldado
    if not e_pre_moldado(edificio) or not edificio.pre_moldado.etapas:
        return []
    dados, lista, saida = edificio.pre_moldado, pisos(edificio), []
    for e in dados.etapas:
        if e.vento <= 0.0 and not e.desaprumo:
            saida.append((SEM_ESTABILIDADE, f"{e.nome}: sem vento nem desaprumo, a estabilidade desta etapa da montagem não é conferida."))
        for r in dados.regioes:
            m, s = e.montada_ate(r.id), max(e.solidarizada_ate(r.id), 0)
            if 0 <= m < len(lista) and s < len(lista) and (m - s > SEM_SOLIDARIZAR or lista[m].cota - lista[s].cota > ALTURA_SEM_SOLIDARIZAR + TOL):
                altura = f"{lista[m].cota - lista[s].cota:.1f}".replace(".", ",")
                saida.append((ALTA_DEMAIS, f"{e.nome}, {r.nome}: {m - s} pavimentos e {altura} m montados sem solidarizar; a NBR 9062 (11.2.2) "
                              "limita a dois pavimentos ou 12 m sem cálculo próprio."))
    faltam = sorted(x.nome for x, _t, _p in elementos(edificio) if not regiao_de(edificio, x) and not getattr(x, "moldada_no_local", False))
    if faltam:
        saida.append((SEM_REGIAO, f"sem região de montagem, presentes em todas as etapas: {_alguns(faltam)}."))
    return saida + _sem_apoio(edificio, criterios)


def _sem_apoio(edificio, criterios) -> list[tuple[str, str]]:
    """PRE-25: a viga montada numa etapa em que o pilar ou a viga que a recebe ainda não está."""
    from estructo.modelo import ligacoes_pre_moldadas as lig
    from estructo.vigas.entrada import PILAR
    dados = edificio.pre_moldado
    numero = {(p.pavimento_id, p.indice): p.numero for p in pisos(edificio)}
    pilares = {q.nome: q for q in edificio.pilares}
    achadas: dict[tuple[str, str], list[str]] = {}
    def de(x):
        return regiao_de(edificio, x)
    for pav in edificio.pavimentos:
        vigas = {v.nome: v for v in pav.vigas}
        for x in lig.pecas_apoiadas(edificio, pav.id, 1, criterios) if len(dados.regioes) > 1 else ():
            for apoio in (p.apoio for p in (x.p, x.q) if p.apoio is not None):
                recebe = (pilares if apoio.tipo == PILAR else vigas).get(apoio.nome)
                if recebe is None or de(recebe) in ("", de(x.viga)):
                    continue
                for e in dados.etapas:
                    ate = min(e.montada_ate(de(x.viga)) if de(x.viga) else len(numero) - 1, numero[pav.id, 1] + repeticoes(pav) - 1)
                    if ate >= numero[pav.id, 1] and e.montada_ate(de(recebe)) < ate:
                        nomes = achadas.setdefault((e.nome, apoio.nome), [])
                        if x.viga.nome not in nomes:
                            nomes.append(x.viga.nome)
    return [(SEM_APOIO, f"{etapa}: {apoio} ainda não está montado e recebe {_alguns(sorted(nomes))}.") for (etapa, apoio), nomes in achadas.items()]


# --- o edifício da etapa -----------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class EdificioDaEtapa:
    projeto: object                       # só com o edifício da etapa e os critérios dele
    edificio: object
    etapa: EtapaMontagem
    pavimentos: dict[str, tuple[str, int]]       # id do pavimento da etapa → (id no modelo, repetição da primeira ocorrência dele)
    elementos: dict[str, str]                    # id do elemento da etapa → id no modelo, dos que mudaram de id

    def no_modelo(self, ident: str) -> str:
        return self.elementos.get(ident, ident)

    def ocorrencia(self, pavimento_id: str, indice: int = 1) -> tuple[str, int]:
        """(pavimento, repetição) no modelo da repetição `indice` da planta da etapa."""
        pav, primeira = self.pavimentos[pavimento_id]
        return pav, primeira + indice - 1


def _grupos(pav, primeiro: int, etapa: EtapaMontagem, regioes) -> list[tuple[int, int]]:
    """[(primeira, última)] repetições seguidas em que todas as regiões estão na mesma situação."""
    situacao = [tuple((primeiro + k <= etapa.montada_ate(r), primeiro + k <= etapa.solidarizada_ate(r)) for r in regioes)
                for k in range(repeticoes(pav))]
    grupos, inicio = [], 0
    for k in range(1, len(situacao) + 1):
        if k == len(situacao) or situacao[k] != situacao[inicio]:
            grupos.append((inicio + 1, k))
            inicio = k
    return grupos


def _excecoes(elemento, pav_id: str, novo_id: str, a: int, b: int) -> dict:
    """As exceções do pavimento-tipo que valem nas repetições `a` a `b`, renumeradas na planta nova."""
    from estructo.modelo.pavimento_tipo import chave
    return {chave(novo_id, k - a + 1): valores for k in range(a, b + 1) if (valores := (elemento.excecoes or {}).get(chave(pav_id, k)))}


LIGADOS = ("vigas", "lajes", "aberturas", "furos_viga", "consolos", "bordos")


def _planta(pav, a: int, b: int, etapa: EtapaMontagem, numero: int, elementos_: dict[str, str], regiao):
    """A planta com as repetições `a` a `b`, sem o que não está montado no piso `numero` (o da repetição `a`)."""
    from estructo.modelo.elementos import NA_MONTAGEM, SOLTA
    nova = copy.copy(pav)
    nova.repeticoes, nova.cota = b - a + 1, pav.cota + (a - 1) * pav.pe_direito
    nova.id = pav.id if a == 1 else f"{pav.id}@{a}"
    if a > 1:
        nova.nome = f"{pav.nome} ({a} em diante)"
    for lista in LIGADOS:
        setattr(nova, lista, [copy.copy(x) for x in getattr(pav, lista)])
    fica = {x.id for x in (*nova.vigas, *nova.lajes) if not regiao(x) or numero <= etapa.montada_ate(regiao(x))}
    todos = {x.id for x in (*nova.vigas, *nova.lajes)}
    nova.vigas = [x for x in nova.vigas if x.id in fica]
    nova.lajes = [x for x in nova.lajes if x.id in fica]
    nova.aberturas = [x for x in nova.aberturas if x.laje_id not in todos or x.laje_id in fica]
    nova.furos_viga = [x for x in nova.furos_viga if x.viga_id in fica]
    nova.consolos = [x for x in nova.consolos if x.hospedeiro_id not in todos or x.hospedeiro_id in fica]
    novos = {x.id: x.id if a == 1 else f"{x.id}@{a}" for lista in LIGADOS for x in getattr(nova, lista)}
    elementos_.update({n: v for v, n in novos.items() if n != v})
    for lista in LIGADOS:
        for x in getattr(nova, lista):
            x.id = novos[x.id]
            if isinstance(getattr(x, "excecoes", None), dict) and x.excecoes:
                x.excecoes = _excecoes(x, pav.id, nova.id, a, b)
    for v in nova.vigas:
        v.apoios = [novos.get(i, i) for i in v.apoios if i not in todos or i in fica]
        if regiao(v) and numero > etapa.solidarizada_ate(regiao(v)) and v.capa_ligacao != NA_MONTAGEM and not v.moldada_no_local:
            v.capa_ligacao = SOLTA
            v.excecoes = {k: {c: x for c, x in e.items() if c != "capa_ligacao"} for k, e in (v.excecoes or {}).items()}
    for x in nova.lajes:
        x.vigas_contorno = [novos.get(i, i) for i in x.vigas_contorno if i not in todos or i in fica]
    for lista, campo in (("aberturas", "laje_id"), ("furos_viga", "viga_id"), ("consolos", "hospedeiro_id")):
        for x in getattr(nova, lista):
            setattr(x, campo, novos.get(getattr(x, campo), getattr(x, campo)))
    return nova


def do_edificio(projeto, edificio, etapa: EtapaMontagem) -> EdificioDaEtapa:
    """O edifício como está na etapa, deduzido do modelo: sem o que não foi montado e com as vigas acima do piso solidarizado
    articuladas em todas as cargas. O modelo não muda; os objetos sem alteração são os mesmos dele."""
    regioes = [r.id for r in edificio.pre_moldado.regioes]
    def regiao(x):
        return x.regiao if x.regiao in regioes else ""
    novo = copy.copy(edificio)
    novo.id, novo.nome = f"{edificio.id}@{etapa.id}", f"{edificio.nome} - {etapa.nome}"
    novo.documentos, novo.folhas, novo.vistas_folha = [], [], []
    novo.pre_moldado = replace(edificio.pre_moldado, etapas=[])
    novo.pavimentos, origem, trocados, pisos_da_planta, numero = [], {}, {}, {}, 0
    dos_antigos: dict[str, list] = {}                                   # id do pavimento no modelo → plantas da etapa
    for pav in sorted(edificio.pavimentos, key=lambda p: p.cota):
        for a, b in _grupos(pav, numero, etapa, regioes):
            nova = _planta(pav, a, b, etapa, numero + a - 1, trocados, regiao)
            novo.pavimentos.append(nova)
            origem[nova.id] = (pav.id, a)
            pisos_da_planta[nova.id] = (numero + a - 1, numero + b - 1)
            dos_antigos.setdefault(pav.id, []).append((nova, a, b))
        numero += repeticoes(pav)
    novo.pilares = [q for p in edificio.pilares if (q := _pilar(novo, p, regiao(p), etapa, dos_antigos, pisos_da_planta)) is not None]
    vivos = {p.id for p in edificio.pilares} - {q.id for q in novo.pilares}
    for pav in novo.pavimentos:
        pav.consolos = [c for c in pav.consolos if c.hospedeiro_id not in vivos]
    # os pisos de cima sem nada montado saem
    topo = max((pisos_da_planta[q.morre_pavimento_id][1] for q in novo.pilares), default=0)
    while len(novo.pavimentos) > 1 and pisos_da_planta[(alto := novo.pavimentos[-1]).id][0] > topo and not alto.vigas and not alto.lajes:
        novo.pavimentos.pop()
        origem.pop(alto.id)
    criterios = []
    for c in projeto.criterios:
        if c.escopo == "edifício":
            if c.alvo == edificio.id:
                criterios.append(replace(c, alvo=novo.id))
        elif c.escopo == "pavimento" and c.alvo in dos_antigos:
            criterios += [replace(c, alvo=p.id) for p, _a, _b in dos_antigos[c.alvo] if p.id in origem]
        else:
            criterios.append(c)
            criterios += [replace(c, alvo=n) for n, v in trocados.items() if v == c.alvo]
    da_etapa = copy.copy(projeto)
    da_etapa.edificios, da_etapa.criterios = [novo], criterios
    return EdificioDaEtapa(da_etapa, novo, etapa, origem, trocados)


def _pilar(novo, pilar, regiao, etapa, dos_antigos, pisos_da_planta):
    """O pilar até o último piso montado da região dele; None se ainda não saiu da base."""
    from estructo.modelo.elementos import sincronizar_lances
    nasce, morre = dos_antigos.get(pilar.nasce_pavimento_id), dos_antigos.get(pilar.morre_pavimento_id)
    if not nasce or not morre:
        return pilar                                                     # nasce ou morre inválido: a validação do modelo acusa
    base, topo = nasce[0][0].id, morre[-1][0].id
    ate = etapa.montada_ate(regiao) if regiao else pisos_da_planta[topo][1]
    if ate < pisos_da_planta[topo][1]:
        inteiras = [p.id for p in novo.pavimentos if pisos_da_planta[p.id][1] <= ate]
        if not inteiras or pisos_da_planta[inteiras[-1]][1] <= pisos_da_planta[base][0]:
            return None
        topo = inteiras[-1]
    q = copy.copy(pilar)
    if topo != morre[-1][0].id and q.desnivel_topo:
        q.desnivel_topo = 0.0
    q.nasce_pavimento_id, q.morre_pavimento_id = base, topo
    q.lances = [replace(lc, pavimento_id=p.id) for lc in pilar.lances for p, _a, _b in dos_antigos.get(lc.pavimento_id, ())]
    q.excecoes = {k: v for pav_id, plantas in dos_antigos.items() for p, a, b in plantas for k, v in _excecoes(pilar, pav_id, p.id, a, b).items()}
    if topo != morre[-1][0].id and q.inclinado:
        return _inclinado(novo, pilar, q)
    sincronizar_lances(novo, q)
    return q


def _inclinado(novo, pilar, q):
    """O pilar inclinado cortado na etapa: o topo dele fica no ponto do eixo em que a parte montada termina."""
    from estructo.modelo.elementos import plantas_do_pilar, sincronizar_lances
    ultimo = plantas_do_pilar(novo, q)[-1].id
    lance = next((lc for lc in q.lances if lc.pavimento_id == ultimo), None)
    if lance is not None:
        q.topo_dx, q.topo_dy = lance.dx_topo, lance.dy_topo
    sincronizar_lances(novo, q)
    return q
