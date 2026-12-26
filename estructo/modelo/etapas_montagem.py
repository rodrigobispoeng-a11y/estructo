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
from dataclasses import dataclass, field, fields, is_dataclass, replace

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


def mudar_piso(etapas, indice: int, regiao: str, piso: int, *, solidarizada: bool = False) -> None:
    """A tabela com o piso novo da região na etapa `indice`. As outras células da região acompanham: a solidarizada não passa da montada, e
    nenhuma etapa volta atrás do que a anterior já tinha."""
    e = etapas[indice]
    m, s = e.montada_ate(regiao), e.solidarizada_ate(regiao)
    m, s = (max(m, piso), piso) if solidarizada else (piso, min(s, piso))
    e.montada[regiao], e.solidarizada[regiao] = m, s
    for k, x in enumerate(etapas):
        a, b = x.montada_ate(regiao), x.solidarizada_ate(regiao)
        if k < indice:
            x.montada[regiao], x.solidarizada[regiao] = min(a, m), min(b, s)
        elif k > indice:
            x.montada[regiao], x.solidarizada[regiao] = max(a, m), max(b, s)


def nova_etapa(edificio, etapas) -> EtapaMontagem:
    """A etapa seguinte à última da tabela: o que estava montado fica solidarizado e cada região sobe até dois pavimentos."""
    regioes, ultimo = [r.id for r in edificio.pre_moldado.regioes], len(pisos(edificio)) - 1
    antes = etapas[-1] if etapas else EtapaMontagem()
    usados = {e.nome.strip().casefold() for e in etapas}
    nome = next(f"Etapa {k}" for k in range(len(etapas) + 1, 2 * len(etapas) + 2) if f"etapa {k}" not in usados)
    base = {r: max(antes.montada_ate(r), 0) for r in regioes}
    return replace(antes, nome=nome, id=str(uuid.uuid4()), montada={r: min(k + SEM_SOLIDARIZAR, ultimo) for r, k in base.items()}, solidarizada=base)


def atribuir_regiao(edificio, ids, regiao: str):
    """Comando: os pilares, vigas e lajes de `ids` passam à região de montagem `regiao` (vazia tira a região)."""
    from estructo.modelo import comandos as cm
    if regiao and all(r.id != regiao for r in edificio.pre_moldado.regioes):
        raise cm.ComandoRecusado("região de montagem que não existe neste edifício")
    ids = set(ids)
    escolha = [x for x, _t, _p in elementos(edificio) if x.id in ids]
    if not escolha:
        raise cm.ComandoRecusado("escolha pilares, vigas ou lajes")
    alterados = [y for x in escolha if x.regiao != regiao for y in cm.alterar(edificio, x.id, regiao=regiao).alterados]
    if not alterados:
        raise cm.ComandoRecusado("os elementos escolhidos já estão nessa região")
    nome = next((r.nome for r in edificio.pre_moldado.regioes if r.id == regiao), "")
    return cm.Diferenca(f"{len(alterados)} {'elemento' if len(alterados) == 1 else 'elementos'} em {nome}" if regiao
                        else f"Tirar a região de {len(alterados)} {'elemento' if len(alterados) == 1 else 'elementos'}",
                        edificio.id, alterados=tuple(alterados))


# --- a situação de cada peça ------------------------------------------------------------------------------------------------------------
SOLIDARIZADO, MONTADO = "solidarizado", "montado"


def situacoes(projeto, edificio, etapa: EtapaMontagem | None) -> dict[str, str]:
    """Peça da vista 3D («elemento@planta#repetição») → SOLIDARIZADO ou MONTADO na etapa; o que não está montado não aparece. None = a
    estrutura acabada."""
    if etapa is None:
        etapa, tudo = EtapaMontagem(), {r.id: len(pisos(edificio)) - 1 for r in edificio.pre_moldado.regioes}
        etapa.montada, etapa.solidarizada = dict(tudo), dict(tudo)
    parcial = do_edificio(projeto, edificio, etapa)
    numero = {(p.pavimento_id, p.indice): p.numero for p in pisos(edificio)}
    dono = {x.id: x for x, _t, _p in elementos(edificio)}
    saida: dict[str, str] = {}

    def marcar(ident: str, onde: tuple[str, int], de) -> None:
        r = regiao_de(edificio, de) if de is not None else ""
        saida[f"{ident}@{onde[0]}#{onde[1]}"] = SOLIDARIZADO if not r or numero[onde] <= max(etapa.solidarizada_ate(r), 0) else MONTADO
    from estructo.modelo.elementos import trechos_do_pilar
    for q in parcial.edificio.pilares:
        ident = parcial.no_modelo(q.id)
        for t in trechos_do_pilar(parcial.edificio, q):
            marcar(ident, parcial.ocorrencia(t.topo.pavimento_id, t.topo.indice), dono[ident])
    for pav in parcial.edificio.pavimentos:
        for f in fields(pav):
            for x in (lista if isinstance(lista := getattr(pav, f.name), list) else ()):
                if not is_dataclass(x) or not getattr(x, "id", ""):
                    continue
                ident = parcial.no_modelo(x.id)
                apoios = [y.elemento_id for y in getattr(x, "apoios", ()) if is_dataclass(y)]            # a escada segue o primeiro apoio
                de = dono.get(ident) or dono.get(parcial.no_modelo(getattr(x, "hospedeiro_id", "") or (apoios or [""])[0]))
                for k in range(1, repeticoes(pav) + 1):
                    marcar(ident, parcial.ocorrencia(pav.id, k), de)
    for x in parcial.edificio.barras_metalicas:
        saida[x.id] = SOLIDARIZADO
    return saida


# --- validação e avisos ---------------------------------------------------------------------------------------------------------------
def validar(edificio) -> list[tuple[str, str]]:
    """Erros (campo, mensagem) das regiões e etapas."""
    dados, base, erros = edificio.pre_moldado, "pre_moldado.etapas", []
    ids = [r.id for r in dados.regioes]
    nomes = [r.nome.strip().casefold() for r in dados.regioes]
    if len(set(ids)) < len(ids) or len(set(nomes)) < len(nomes) or not all(nomes):
        erros.append(("pre_moldado.regioes", "regiões de montagem sem nome ou com nome repetido."))
    nomes = [e.nome.strip().casefold() for e in dados.etapas]
    if len(set(nomes)) < len(nomes) or not all(nomes):
        erros.append((base, "etapas de montagem sem nome ou com nome repetido."))
    por_id, ultimo = {r.id: r.nome for r in dados.regioes}, len(pisos(edificio)) - 1
    anterior = None
    for k, e in enumerate(dados.etapas):
        for r, nome in por_id.items():
            if any(type(d.get(r, NENHUM)) is not int for d in (e.montada, e.solidarizada)):
                erros.append((f"{base}[{k}]", f"{e.nome}, {nome}: piso que não é um número inteiro."))
                continue
            m, s = e.montada_ate(r), e.solidarizada_ate(r)
            if not NENHUM <= m <= ultimo or not NENHUM <= s <= ultimo:
                erros.append((f"{base}[{k}]", f"{e.nome}, {nome}: piso fora do edifício."))
            elif s > m:
                erros.append((f"{base}[{k}]", f"{e.nome}, {nome}: solidarizada até {nome_do_piso(edificio, s)}, acima do que está montado "
                              f"({nome_do_piso(edificio, m)})."))
            inteiros = anterior is not None and all(type(d.get(r, NENHUM)) is int for d in (anterior.montada, anterior.solidarizada))
            if inteiros and (m < anterior.montada_ate(r) or s < anterior.solidarizada_ate(r)):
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
    """PRE-25: a peça montada numa etapa em que o que a recebe ainda não está: a viga no pilar ou em outra viga, a laje nas vigas do contorno
    e o pilar que nasce em viga ou laje."""
    dados, ultimo = edificio.pre_moldado, len(pisos(edificio)) - 1
    achadas: dict[tuple[str, str], list[str]] = {}

    def ate(etapa, x) -> int:
        r = regiao_de(edificio, x)
        return etapa.montada_ate(r) if r else ultimo
    primeiro = {}
    for p in pisos(edificio):
        primeiro.setdefault(p.pavimento_id, p.numero)
    for pav in edificio.pavimentos:
        k0 = primeiro[pav.id]
        for x, recebe in _recebem(edificio, pav, criterios):
            for e in dados.etapas:
                # o pilar que nasce na planta existe quando o primeiro lance dele está montado
                de_pe = ate(e, x) > k0 if x in edificio.pilares else ate(e, x) >= k0
                alto = k0 if x in edificio.pilares else min(ate(e, x), k0 + repeticoes(pav) - 1)
                if de_pe and ate(e, recebe) < alto:
                    nomes = achadas.setdefault((e.nome, recebe.nome), [])
                    if x.nome not in nomes:
                        nomes.append(x.nome)
    return [(SEM_APOIO, f"{etapa}: {apoio} ainda não está montado e recebe {_alguns(sorted(nomes))}.") for (etapa, apoio), nomes in achadas.items()]


def _recebem(edificio, pav, criterios):
    """(peça, o que a recebe) da planta, só com regiões diferentes: na mesma região as duas sobem juntas."""
    from estructo.modelo import consistencia_planta as cp
    from estructo.modelo import ligacoes_pre_moldadas as lig
    from estructo.vigas.entrada import PILAR, ErroEntradaViga, entrada_da_viga
    if len({regiao_de(edificio, x) for x, _t, p in elementos(edificio) if p is None or p is pav}) < 2:
        return
    pilares, vigas, por_id = {q.nome: q for q in edificio.pilares}, {v.nome: v for v in pav.vigas}, {v.id: v for v in pav.vigas}
    pares = []
    for x in lig.pecas_apoiadas(edificio, pav.id, 1, criterios):
        pares += [(x.viga, (pilares if a.tipo == PILAR else vigas).get(a.nome)) for a in (p.apoio for p in (x.p, x.q)) if a is not None]
    for v in pav.vigas:
        if v.moldada_no_local:
            try:
                apoios = entrada_da_viga(edificio, pav.id, v.id).apoios
            except (ErroEntradaViga, ZeroDivisionError):                 # a consistência da planta já acusa
                continue
            pares += [(v, pilares.get(a.nome)) for a in apoios if a.tipo == PILAR]
    pares += [(x, por_id.get(i)) for x in pav.lajes for i in x.vigas_contorno]
    for q in edificio.pilares:
        if q.nasce_pavimento_id == pav.id and q.nasce_em in ("Viga", "Laje"):
            pares += [(q, x) for x in cp.base_do_pilar(edificio, q, pav)]
    for x, recebe in pares:
        if recebe is not None and regiao_de(edificio, recebe) not in ("", regiao_de(edificio, x)):
            yield x, recebe


# --- o edifício da etapa -----------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class EdificioDaEtapa:
    projeto: object                       # só com o edifício da etapa e os critérios dele
    edificio: object
    etapa: EtapaMontagem
    pavimentos: dict[str, tuple[str, int]]       # id do pavimento da etapa → (id no modelo, repetição da primeira ocorrência dele)
    elementos: dict[str, str]                    # id do elemento da etapa → id no modelo, dos que mudaram de id
    numeros: dict[str, int]                      # id do pavimento da etapa → número do piso da primeira repetição dele

    def no_modelo(self, ident: str) -> str:
        return self.elementos.get(ident, ident)

    def sem_solidarizar(self, elemento, pavimento_id: str) -> bool:
        """A peça da planta da etapa está montada acima do piso solidarizado da região dela: a capa ainda não resiste."""
        regiao = regiao_de(self.edificio, elemento)
        return bool(regiao) and self.numeros[pavimento_id] > self.etapa.solidarizada_ate(regiao)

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


def _excecoes(excecoes, pav_id: str, novo_id: str, a: int, b: int) -> dict:
    """As exceções do pavimento-tipo que valem nas repetições `a` a `b`, renumeradas na planta nova."""
    from estructo.modelo.pavimento_tipo import chave
    return {chave(novo_id, k - a + 1): valores for k in range(a, b + 1) if (valores := (excecoes or {}).get(chave(pav_id, k)))}


SO_DESENHO = ("desenhos", "cortes")
FUNDACOES = ("blocos", "sapatas", "tubuloes")


def _trocar_ids(valor, mapa: dict[str, str]):
    """Os ids de `mapa` trocados em todos os campos do objeto, em profundidade. O objeto muda; textos e tuplas voltam novos."""
    if isinstance(valor, str):
        return mapa.get(valor, valor)
    if isinstance(valor, list):
        valor[:] = [_trocar_ids(x, mapa) for x in valor]
    elif isinstance(valor, tuple):
        return tuple(_trocar_ids(x, mapa) for x in valor) if any(not isinstance(x, (int, float)) for x in valor) else valor
    elif isinstance(valor, dict):
        for k in list(valor):
            v = _trocar_ids(valor.pop(k), mapa)
            valor[mapa.get(k, k) if isinstance(k, str) else k] = v
    elif is_dataclass(valor):
        if valor.__dataclass_params__.frozen:
            return replace(valor, **{f.name: _trocar_ids(getattr(valor, f.name), mapa) for f in fields(valor) if f.init})
        for f in fields(valor):
            setattr(valor, f.name, _trocar_ids(getattr(valor, f.name), mapa))
    return valor


def _soltar(viga, pav_id: str, repeticoes_: int) -> None:
    """A viga ainda não solidarizada, articulada em todas as cargas. A que se liga já na montagem e a moldada no local ficam como estão, em
    cada repetição."""
    from estructo.modelo.elementos import NA_MONTAGEM, SOLTA
    from estructo.modelo.pavimento_tipo import chave
    def ligada(valores) -> bool:
        return valores.get("capa_ligacao", viga.capa_ligacao) == NA_MONTAGEM or bool(valores.get("moldada_no_local", viga.moldada_no_local))
    todas = {chave(pav_id, k): dict((viga.excecoes or {}).get(chave(pav_id, k), {})) for k in range(1, repeticoes_ + 1)}
    base = viga.capa_ligacao if ligada({}) else SOLTA
    for valores in todas.values():
        certa = valores.get("capa_ligacao", viga.capa_ligacao) if ligada(valores) else SOLTA
        valores.pop("capa_ligacao", None)
        if certa != base:
            valores["capa_ligacao"] = certa
    viga.capa_ligacao, viga.excecoes = base, {k: v for k, v in todas.items() if v}


def _planta(pav, a: int, b: int, etapa: EtapaMontagem, numero: int, elementos_: dict[str, str], regiao, de_pe, apoios=()):
    """A planta com as repetições `a` a `b`, sem o que não está montado no piso `numero` (o da repetição `a`). `de_pe(id do pilar)`: o
    último piso a que o pilar chega na etapa; `apoios`: os pilares que são apoio nesta planta, um em cada planta nova."""
    nova = copy.copy(pav)
    for lista in SO_DESENHO:
        setattr(nova, lista, [])
    nova = copy.deepcopy(nova)
    nova.repeticoes, nova.cota = b - a + 1, pav.cota + (a - 1) * pav.pe_direito
    nova.id = pav.id if a == 1 else f"{pav.id}@{a}"
    if a > 1:
        nova.nome = f"{pav.nome} ({a} em diante)"

    def saiu(ident: str) -> bool:
        return ident in fora or de_pe(ident) < numero
    fora = {x.id for x in (*nova.vigas, *nova.lajes) if regiao(x) and numero > etapa.montada_ate(regiao(x))}
    nova.vigas = [x for x in nova.vigas if x.id not in fora]
    nova.lajes = [x for x in nova.lajes if x.id not in fora]
    nova.aberturas = [x for x in nova.aberturas if x.laje_id not in fora]
    nova.furos_viga = [x for x in nova.furos_viga if x.viga_id not in fora]
    nova.consolos = [x for x in nova.consolos if not saiu(x.hospedeiro_id)]
    nova.impactos_pilar = [x for x in nova.impactos_pilar if not saiu(x.pilar_id)]
    if a > 1:
        nova.cargas_empuxo = []                                          # vale uma vez, da base dela até a primeira repetição
    nova.escadas = [x for x in nova.escadas if not any(saiu(y.elemento_id) for y in x.apoios)]
    for lista in FUNDACOES:
        todas = getattr(nova, lista)
        ficam = [x for x in todas if not x.pilares or any(de_pe(i) > NENHUM for i in x.pilares)]
        fora |= {x.id for x in todas} - {x.id for x in ficam}
        for x in ficam:
            x.pilares = [i for i in x.pilares if de_pe(i) > NENHUM]
        setattr(nova, lista, ficam)
    nova.vigas_alavanca = [x for x in nova.vigas_alavanca if x.sapata_divisa not in fora and x.equilibrio not in fora and de_pe(x.equilibrio) > NENHUM]
    for x in nova.vigas:
        x.apoios = [i for i in x.apoios if not saiu(i)]
    for x in nova.lajes:
        x.vigas_contorno = [i for i in x.vigas_contorno if i not in fora]
    objetos = [x for f in fields(nova) if isinstance(getattr(nova, f.name), list) for x in getattr(nova, f.name) if is_dataclass(x)]
    for x in objetos:
        if isinstance(getattr(x, "excecoes", None), dict) and x.excecoes:
            x.excecoes = _excecoes(x.excecoes, pav.id, nova.id, a, b)
    if a > 1:
        novos = {x.id: f"{x.id}@{a}" for x in objetos if getattr(x, "id", "")}
        elementos_.update({n: v for v, n in novos.items()})
        for x in objetos:
            _trocar_ids(x, novos | {i: f"{i}@{a}" for i in apoios} | {pav.id: nova.id})
    for v in nova.vigas:
        if regiao(v) and numero > etapa.solidarizada_ate(regiao(v)):
            _soltar(v, nova.id, nova.repeticoes)
    return nova


def do_edificio(projeto, edificio, etapa: EtapaMontagem) -> EdificioDaEtapa:
    """O edifício como está na etapa, deduzido do modelo: sem o que não foi montado e com as vigas acima do piso solidarizado
    articuladas em todas as cargas. O modelo não muda. As escadas entram com os elementos em que se apoiam, e as fundações, com os pilares
    delas."""
    regioes = [r.id for r in edificio.pre_moldado.regioes]
    def regiao(x):
        return x.regiao if x.regiao in regioes else ""
    novo = copy.copy(edificio)
    novo.id, novo.nome = f"{edificio.id}@{etapa.id}", f"{edificio.nome} - {etapa.nome}"
    novo.documentos, novo.folhas, novo.vistas_folha, novo.cortes, novo.cotagens = [], [], [], [], []
    novo.pre_moldado = replace(edificio.pre_moldado, etapas=[])
    ordem, numeros, numero = sorted(edificio.pavimentos, key=lambda p: p.cota), {}, 0
    for pav in ordem:
        numeros[pav.id] = (numero, numero + repeticoes(pav) - 1)
        numero += repeticoes(pav)
    chegam = {p.id: _ultimo_piso(p, regiao(p), etapa, numeros) for p in edificio.pilares}

    def de_pe(ident: str) -> int:
        return chegam.get(ident, numero)                                 # o que não é pilar do modelo não sai
    novo.pavimentos, origem, trocados, pisos_da_planta = [], {}, {}, {}
    dos_antigos: dict[str, list] = {}                                    # id do pavimento no modelo → plantas da etapa
    for pav in ordem:
        k0 = numeros[pav.id][0]
        apoios = [q.id for q in edificio.pilares if q.apoio_na_planta and q.nasce_pavimento_id == pav.id]
        for a, b in _grupos(pav, k0, etapa, regioes):
            nova = _planta(pav, a, b, etapa, k0 + a - 1, trocados, regiao, de_pe, apoios)
            novo.pavimentos.append(nova)
            origem[nova.id] = (pav.id, a)
            pisos_da_planta[nova.id] = (k0 + a - 1, k0 + b - 1)
            dos_antigos.setdefault(pav.id, []).append((nova, a, b))
    novo.pilares = []
    for p in edificio.pilares:
        if chegam[p.id] > NENHUM:
            novo.pilares += _pilar(novo, edificio, p, chegam[p.id], dos_antigos, pisos_da_planta, trocados)
    # os pisos de cima sem nada montado saem
    topo = max((min(chegam[q.id], numero - 1) for q in edificio.pilares), default=0)
    while len(novo.pavimentos) > 1 and pisos_da_planta[(alto := novo.pavimentos[-1]).id][0] > topo and not alto.vigas and not alto.lajes:
        novo.pavimentos.pop()
        origem.pop(alto.id)
    if len(novo.pavimentos) < sum(len(x) for x in dos_antigos.values()):
        _sem_aco_acima(novo)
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
    return EdificioDaEtapa(da_etapa, novo, etapa, origem, trocados, {k: a for k, (a, _b) in pisos_da_planta.items()})


def _sem_aco_acima(novo) -> None:
    """As barras de aço que passam do último piso da etapa ainda não estão montadas."""
    topo = novo.instancias()[-1].cota
    ficam = [x for x in novo.barras_metalicas if max(x.inicio[2], x.fim[2]) <= topo + TOL]
    if len(ficam) < len(novo.barras_metalicas):
        ids = {x.id for x in ficam}
        novo.barras_metalicas = ficam
        novo.conjuntos_metalicos = [c for c in novo.conjuntos_metalicos if ids.issuperset((*c.base, *c.barras.values()))]


def _ultimo_piso(pilar, regiao: str, etapa: EtapaMontagem, numeros) -> int:
    """O número do piso a que o pilar chega na etapa; NENHUM se ele ainda não saiu da base."""
    nasce, morre = numeros.get(pilar.nasce_pavimento_id), numeros.get(pilar.morre_pavimento_id)
    if nasce is None or morre is None:
        return max((b for _a, b in numeros.values()), default=0)         # nasce ou morre inválido: a validação do modelo acusa
    ate = min(etapa.montada_ate(regiao), morre[1]) if regiao else morre[1]
    return ate if ate > nasce[0] or (pilar.apoio_na_planta and ate == nasce[0]) else NENHUM


def _pilar(novo, edificio, pilar, ate: int, dos_antigos, pisos_da_planta, trocados) -> list:
    """O pilar da etapa, até o piso `ate`. O apoio na planta, que não tem lance, fica um em cada planta do pavimento dele."""
    from estructo.modelo import pilar_inclinado
    from estructo.modelo.elementos import sincronizar_lances
    nasce, morre = dos_antigos.get(pilar.nasce_pavimento_id), dos_antigos.get(pilar.morre_pavimento_id)
    if not nasce or not morre:
        return [pilar]
    if pilar.apoio_na_planta:
        saida = []
        for p, a, b in nasce:
            if pisos_da_planta[p.id][0] <= ate:
                q = copy.copy(pilar)
                q.id = pilar.id if a == 1 else f"{pilar.id}@{a}"
                if a > 1:
                    q.nome = f"{pilar.nome}-{a}"
                    trocados[q.id] = pilar.id
                q.lances = [replace(lc, pavimento_id=p.id) for lc in pilar.lances]
                q.nasce_pavimento_id = q.morre_pavimento_id = p.id
                q.excecoes = _excecoes(pilar.excecoes, pilar.nasce_pavimento_id, p.id, a, b)
                saida.append(q)
        return saida
    base = nasce[0][0].id
    topo = next(p for p in novo.pavimentos if pisos_da_planta[p.id][0] <= ate <= pisos_da_planta[p.id][1])
    q = copy.copy(pilar)
    cortado = topo.id != morre[-1][0].id
    if cortado and q.desnivel_topo:
        q.desnivel_topo = 0.0
    q.nasce_pavimento_id, q.morre_pavimento_id = base, topo.id
    q.lances = [replace(lc, pavimento_id=p.id) for lc in pilar.lances for p, _a, _b in dos_antigos.get(lc.pavimento_id, ())]
    q.excecoes = {k: v for pav_id, plantas in dos_antigos.items() for p, a, b in plantas for k, v in _excecoes(pilar.excecoes, pav_id, p.id, a, b).items()}
    if pilar_inclinado.eh_inclinado(pilar):
        # o eixo é o do pilar inteiro: o topo de cada planta da etapa no ponto em que ele passa por ela
        def em(planta) -> tuple[float, float]:
            return pilar_inclinado.deslocamento_em(edificio, pilar, planta.cota + (planta.repeticoes - 1) * planta.pe_direito)
        if cortado:
            q.topo_dx, q.topo_dy = em(topo)
        if pilar.eixo_por_lance:
            por_id = {p.id: p for p in novo.pavimentos}
            for lc in q.lances:
                lc.dx_topo, lc.dy_topo = em(por_id[lc.pavimento_id])
    sincronizar_lances(novo, q)
    return [q]
