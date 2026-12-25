"""«Gerar elevação e detalhamento dos cabos» por elemento (pedido do Eng. Rodrigo, 11/12/2026). Sem Qt.

Nos editores de armaduras de vigas protendidas e de lajes protendidas, um botão gera (ou regera) na hora a elevação e o
detalhe dos cabos daquele elemento a partir das RPUs e do cabo calculado de agora, e a armadura e os cabos em 3D. Antes,
a pergunta «Preservar as edições manuais dos cabos?» (Eng. Rodrigo, 11/12/2026 10h09 Cuiabá):

- **Sim**: o que foi editado à mão continua. Na viga, `Viga.protensao_ajustes` (eixos, seções, cotas, ancoragens do
  detalhe) e `Viga.cabo_edicoes` (elevação e trechos retos do cabo médio, que valem no cálculo) e a edição à mão do
  documento (reaplicada pelo editor). Na laje, o perfil editado das RPUs (RPU azul) e, em planta, o alinhamento mexido
  (grips, desvio), as ancoragens invertidas, as intermediárias, as marcas de elevação/cotas e os cabos avulsos; o
  detalhe de cabos editado à mão fica (marcado ⚠ quando o cálculo mudou, como no Detalhar elementos).
- **Não**: tudo volta ao padrão dos critérios: viga sem ajustes nem edições do cabo; RPUs sem perfil editado (como o
  «Recalcular perfil»), cabos só das RPUs, detalhe refeito por cima da edição.

É a mesma função que o «Gerar detalhamento» usa para os cabos de um pavimento (thread «Reorganizar o fluxo global e
detalhamento»): `do_pavimento` devolve UMA diferença (cabos + RPUs + documentos), um Ctrl+Z.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field

from estructo.modelo import comandos as cm
from estructo.modelo import protensao_lajes as pl

TITULO = "Gerar elevação e detalhamento dos cabos"
PERGUNTA = ("Preservar as edições manuais dos cabos?\n\nSim: o perfil, o alinhamento, as ancoragens e o detalhe "
            "editados à mão continuam.\nNão: tudo volta ao padrão dos critérios (as edições se perdem).")


# ------------------------------------------------------------------------------------------------------------ viga
def campos_da_viga(viga, preservar: bool) -> dict:
    """Os campos da viga protendida para o comando `alterar` antes de refazer o detalhe pelo cálculo: os cabos passam a
    gerados (`cabos_gerados`, a tarja «CABOS NÃO GERADOS» sai); sem preservar, os ajustes do detalhe e as edições do
    cabo médio voltam ao padrão (só os que existem)."""
    campos = {} if getattr(viga, "cabos_gerados", True) else {"cabos_gerados": True}
    if preservar:
        return campos
    if getattr(viga, "protensao_ajustes", None):
        campos["protensao_ajustes"] = {}
    if getattr(viga, "cabo_edicoes", None):
        campos["cabo_edicoes"] = []
    return campos


# ------------------------------------------------------------------------------------------------------------ laje
@dataclass
class CabosDoPavimento:
    diferenca: cm.Diferenca
    cabos: list = field(default_factory=list)          # os cabos do pavimento depois de gerar
    por_rpu: dict = field(default_factory=dict)        # id da RPU → número de cabos
    avisos: list[str] = field(default_factory=list)
    preservados: int = 0                               # cabos que mantiveram alguma edição à mão
    documentos: object = None                          # o `detalhar.Resultado` dos documentos de cabos


def _pontas_padrao(rpus: dict, cabo) -> tuple[str, str] | None:
    rpu = rpus.get(cabo.rpu_id)
    return None if rpu is None else pl.pontas_da_ancoragem(rpu.ancoragem, max(int(cabo.indice) - 1, 0))


def _alongamentos_nas_pontas(novo, ini: str, fim: str) -> tuple[float, float]:
    """O alongamento calculado do cabo novo, levado às pontas ativas `ini`/`fim` (a mesma regra de
    `protensao_lajes.cabos_seguindo_a_ancoragem` sem a elevação: o total na ativa; dos dois lados, metade em cada)."""
    total = float(novo.alongamento_inicio) + float(novo.alongamento_fim)
    if ini == fim == "Ativa":
        return round(total / 2.0, 2), round(total / 2.0, 2)
    if ini == "Ativa":
        return round(total, 2), 0.0
    if fim == "Ativa":
        return 0.0, round(total, 2)
    return 0.0, 0.0


def juntar_cabos(novos: list, antigos: list, rpus, preservar: bool) -> tuple[list, int]:
    """Os cabos do pavimento depois de gerar: os `novos` (de `cabos_planta.gerar_todos`, pela RPU), cada um com o id do
    antigo de mesma RPU e mesmo índice (o mesmo cabo para o modelo); preservando, com o que foi editado à mão no antigo
    (alinhamento mexido, ancoragens fora do padrão da RPU, intermediárias, marcas de cotas, descrição) e os avulsos.
    Devolve (cabos, quantos mantiveram edição)."""
    por_rpu = {r.id: r for r in rpus}
    antigo_de = {(c.rpu_id, int(c.indice)): c for c in antigos if c.rpu_id}
    saida, preservados = [], 0
    for n in novos:
        n = copy.deepcopy(n)
        a = antigo_de.get((n.rpu_id, int(n.indice)))
        if a is not None:
            n.id = a.id
            if preservar:
                editado = False
                if a.alinhamento_editado and len(a.pontos) >= 2:
                    n.pontos, n.alinhamento_editado, editado = copy.deepcopy(a.pontos), True, True
                if (a.ancoragem_inicio, a.ancoragem_fim) != _pontas_padrao(por_rpu, a):
                    n.ancoragem_inicio, n.ancoragem_fim = a.ancoragem_inicio, a.ancoragem_fim
                    n.alongamento_inicio, n.alongamento_fim = _alongamentos_nas_pontas(n, a.ancoragem_inicio,
                                                                                      a.ancoragem_fim)
                    editado = True
                if a.intermediarias:
                    n.intermediarias, editado = list(a.intermediarias), True
                if a.cotar_elevacao or a.cotar_cruzamentos or a.descricao:
                    n.cotar_elevacao, n.cotar_cruzamentos, n.descricao = (a.cotar_elevacao, a.cotar_cruzamentos,
                                                                          a.descricao)
                preservados += editado
        saida.append(n)
    if preservar:
        saida += [copy.deepcopy(a) for a in antigos if not a.rpu_id]       # avulsos: só o engenheiro os lança
    return saida, preservados


def marcar_elevacao(cabos: list) -> int:
    """A elevação e as cotas (LP.6, `CaboLaje.cotar_elevacao`) no cabo do meio de cada RPU que não tem nenhum marcado:
    o detalhe dos cabos sai com a elevação de cada RPU. Devolve quantos marcou."""
    from estructo.lajes import cotas_cabos as cc
    marcadas = {c.rpu_id for c in cabos if c.rpu_id and c.cotar_elevacao}
    n = 0
    for c in cc.cabo_do_meio([c for c in cabos if c.rpu_id and len(c.pontos) >= 2]):
        if c.rpu_id not in marcadas and not c.cotar_elevacao:
            c.cotar_elevacao = True
            n += 1
    return n


def _rpu_sem_perfil(rpu):
    """A RPU com o perfil de volta aos critérios (o «Recalcular perfil» do editor, também o preservado pelo
    «Detalhar todas»)."""
    r = copy.deepcopy(rpu)
    r.perfil = []
    if r.detalhe:
        r.detalhe = {**r.detalhe, "perfil": [], "n": 0}
    return r


def do_pavimento(projeto, edificio, pavimento, grelha, central: dict, preservar: bool = True) -> CabosDoPavimento:
    """A diferença que gera os cabos de todas as RPUs do pavimento (`cabos_planta.gerar_todos`), junta as edições à mão
    (`juntar_cabos`, quando `preservar`), marca a elevação de cada RPU e põe ou refaz a planta e a elevação dos cabos
    do pavimento (detalhador «cabos_lajes», só deste pavimento; sem preservar, refaz também o detalhe editado)."""
    from estructo.aplicacoes import detalhar as dtl
    from estructo.lajes import cabos_planta as cp
    rpus_antes = list(pavimento.rpus)
    rpus = rpus_antes if preservar else [_rpu_sem_perfil(r) for r in rpus_antes]
    alt_rpus = [] if preservar else [
        cm.Entrada(a.id, "RegiaoProtensaoUniforme", pavimento.id, antes=copy.deepcopy(a), depois=d)
        for a, d in zip(rpus_antes, rpus) if (a.perfil, a.detalhe) != (d.perfil, d.detalhe)]
    cabos_antes = list(pavimento.cabos_laje)
    try:
        pavimento.rpus = rpus
        ger = cp.gerar_todos(grelha, edificio, pavimento, central)
        cabos, preservados = juntar_cabos(ger.cabos, cabos_antes, rpus, preservar)
        marcar_elevacao(cabos)
        pavimento.cabos_laje = cabos
        docs = dtl.detalhar(projeto, edificio, ("cabos_lajes",), pavimentos=frozenset({pavimento.id}),
                            forcar=not preservar)
    finally:
        pavimento.rpus, pavimento.cabos_laje = rpus_antes, cabos_antes
    d = docs.diferenca
    apagados = tuple(cm.Entrada(c.id, "CaboLaje", pavimento.id, i, c) for i, c in enumerate(cabos_antes))
    criados = tuple(cm.Entrada(c.id, "CaboLaje", pavimento.id, i, c) for i, c in enumerate(cabos))
    dif = cm.Diferenca(f"{TITULO} ({pavimento.nome}, {len(cabos)} cabo(s))", edificio.id,
                       criados=criados + d.criados, alterados=tuple(alt_rpus) + d.alterados,
                       apagados=apagados + d.apagados)
    return CabosDoPavimento(dif, cabos, dict(ger.por_rpu), list(ger.avisos) + list(docs.avisos), preservados, docs)


# ----------------------------------------------------------------------------------------------- viga (sem tela)
@dataclass
class CabosDaViga:
    diferenca: cm.Diferenca
    avisos: list[str] = field(default_factory=list)


def documento_da_viga(edificio, viga_id: str):
    """O detalhe «armadura_viga» da viga (o da aplicação, pelo `viga_id`), ou None."""
    return next((d for d in edificio.documentos if d.tipo == "armadura_viga" and isinstance(d.aplicacao, dict)
                 and d.aplicacao.get("viga_id") == viga_id), None)


def da_viga(projeto, edificio, viga_id: str, preservar: bool = True, grelhas=None) -> CabosDaViga:
    """A diferença que refaz o detalhe da viga protendida (passiva, elevação e detalhe dos cabos, 3D) pelo cálculo de
    agora (`detalhar.refazer_pelo_calculo`). Preservando: os ajustes e as edições do cabo da viga valem; o detalhe
    editado à mão não é sobrescrito (aviso; no editor, o botão reaplica a edição). Sem preservar: os campos voltam ao
    padrão (`campos_da_viga`) e o detalhe é refeito por cima. Sem detalhe ainda, aviso (o Detalhar elementos cria)."""
    from estructo.aplicacoes import detalhar as dtl
    from estructo.desenho import verificacao as vf
    viga = next((v for p in edificio.pavimentos for v in p.vigas if v.id == viga_id), None)
    if viga is None:
        return CabosDaViga(cm.Diferenca(), [f"viga {viga_id} não existe"])
    doc = documento_da_viga(edificio, viga_id)
    if doc is None:
        return CabosDaViga(cm.Diferenca(), [f"{viga.nome}: sem detalhe; gere pelo Detalhar elementos"])
    if preservar and doc.verificacao != vf.GERADA and getattr(viga, "cabos_gerados", True):
        return CabosDaViga(cm.Diferenca(), [f"{doc.nome}: detalhe editado à mão, não refeito (edições preservadas)"])
    campos = campos_da_viga(viga, preservar)
    alt_viga = cm.alterar(edificio, viga.id, **campos).alterados if campos else ()
    antes = {k: copy.deepcopy(getattr(viga, k)) for k in campos}
    try:
        for k, v in campos.items():
            setattr(viga, k, copy.deepcopy(v))
        d = dtl.refazer_pelo_calculo(projeto, edificio, doc.id, grelhas=grelhas)
    except cm.ComandoRecusado as recusa:
        return CabosDaViga(cm.Diferenca(), [str(recusa)])
    finally:
        for k, v in antes.items():
            setattr(viga, k, v)
    return CabosDaViga(cm.Diferenca(f"{TITULO} ({viga.nome})", edificio.id, alterados=tuple(alt_viga) + d.alterados))


# ------------------------------------------------------------------------------------------- edifício (sem tela)
def grelha_coerente(grelha) -> bool:
    """PG.55: todos os casos resolvidos da grelha (`ProcessamentoGrelha`) são do snapshot dela."""
    snap = getattr(grelha, "snapshot", None)
    resultados = getattr(grelha, "resultados", None)
    if snap is None or resultados is None:
        return False
    valores = resultados.values() if isinstance(resultados, dict) else resultados
    return all(getattr(r, "hash_snapshot", snap.hash) == snap.hash for r in valores)


def do_edificio(projeto, edificio, pavimentos=None, grelhas=None, aviso=None, preservar: bool = True) -> cm.Diferenca:
    """Os cabos do edifício (etapa «Protensão» do Gerar detalhamento): `do_pavimento` de cada pavimento com RPU e
    `da_viga` de cada viga protendida com detalhe, numa diferença só. `pavimentos`: ids (None = todos); `grelhas`:
    {id do pavimento: ProcessamentoGrelha} já resolvidas (a que falta é resolvida e guardada nele); `aviso(texto)`
    recebe os avisos."""
    from estructo.analitico import grelha
    from estructo.lajes import hiperestatico as hp
    from estructo.modelo import elementos as el
    from estructo.vigas import processamento as vpr
    grelhas = {} if grelhas is None else grelhas
    # PG.55 (13/12/2026): a grelha do processamento global pode ter casos resolvidos em outro snapshot (OBRA-3: o PP
    # dos pavimentos com RPU), e a elevação dos cabos recusava o caso («resultado de outro snapshot»), saindo sem
    # força nem alongamento; essa grelha é resolvida de novo aqui, como sem global
    for pid in [k for k, g in grelhas.items() if not grelha_coerente(g)]:
        del grelhas[pid]
    criados, alterados, apagados = [], [], []

    def avisar(textos, prefixo=""):
        for t in textos:
            if aviso is not None:
                aviso(prefixo + t)
    # PG.84 (24/12/2026): as grelhas que faltam (obra aberta sem processar de novo) num bloco só, antes dos cabos: o pórtico
    # das mesas e as grelhas de cima (pilares que nascem em viga) uma vez para todas as plantas (OBRA-7: 523 s em 5 plantas)
    falhas: dict[str, str] = {}
    with grelha.mesas_guardadas():
        for pav in edificio.pavimentos:
            if (pavimentos is None or pav.id in pavimentos) and grelhas.get(pav.id) is None and any(len(r.pontos) >= 2 for r in pav.rpus):
                try:
                    grelhas[pav.id] = vpr.resolver_grelha(projeto, edificio, pav.id)
                except Exception as erro:          # noqa: BLE001 — grelha que não monta: cabos pelo número dado
                    falhas[pav.id] = str(erro)[:120]
    for pav in edificio.pavimentos:
        if pavimentos is not None and pav.id not in pavimentos:
            continue
        if [r for r in pav.rpus if len(r.pontos) >= 2]:
            g = grelhas.get(pav.id)
            if pav.id in falhas:
                avisar([f"grelha não resolvida ({falhas[pav.id]})"], f"{pav.nome}: ")
            r = do_pavimento(projeto, edificio, pav, g, hp.central(projeto, edificio, pav), preservar)
            criados += r.diferenca.criados
            alterados += r.diferenca.alterados
            apagados += r.diferenca.apagados
            avisar(r.avisos, f"{pav.nome}: ")
        for v in pav.vigas:
            if el.viga_protendida(v):
                rv = da_viga(projeto, edificio, v.id, preservar, grelhas)
                alterados += rv.diferenca.alterados
                avisar(rv.avisos)
    return cm.Diferenca(TITULO, edificio.id, criados=tuple(criados), alterados=tuple(alterados),
                        apagados=tuple(apagados))
