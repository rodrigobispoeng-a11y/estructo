"""P.15a: «Detalhar elementos» — gera no projeto os detalhes de armação dos elementos do modelo pelas aplicações de
cada tipo (pilares, blocos, sapatas e vigas alavanca, escadas lisas), num comando só (uma diferença, um desfazer).

Regra (PLANEJAMENTO 11.3 e D-345, adotada pela regra de não parar; D-391):
- detalhe novo (o elemento ainda não tem detalhe): entra no projeto «Gerada»;
- detalhe «Gerada» que o cálculo refaz diferente: é substituído (o desenho é do cálculo);
- detalhe «Editada», «Necessita verificação» ou «Verificada»: NÃO é sobrescrito; se o cálculo mudou (os dados da
  aplicação que geraram o detalhe não são os de agora), fica marcado `desatualizado` (sai a marca quando o cálculo
  voltar a dar o mesmo); a edição do desenho sozinha não marca;
- detalhe gerado cujo elemento sumiu do modelo: fica, com aviso (apagar é do usuário);
- grupo de iguais que se dividiu («B1=B3» → «B1» e «B3»): o detalhe antigo sai, com as vistas dele (Eng. Rodrigo,
  15/11/2026, D-391);
- detalhe «Gerada» refeito numa folha já emitida: a janela pede confirmação; confirmado, a folha passa a «Atualizar»;
  recusado, o detalhe fica e ganha a marca (`sem_refazer`);
- «Refazer pelo cálculo» (`refazer_pelo_calculo`) volta o detalhe marcado ao cálculo de agora, «Gerada».

O detalhe é reconhecido por (tipo, aplicação, pavimento, nome): o nome do detalhe é o dos elementos iguais («P1=P4»),
então elementos que passam a ser iguais ou deixam de ser viram detalhes novos e o antigo fica com o aviso.
"""
from __future__ import annotations

import copy
import pickle
import re
from dataclasses import asdict, dataclass, field, replace
from typing import Callable

from estructo.desenho import documento as dd
from estructo.desenho import verificacao as vf
from estructo.modelo import comandos as cm
from estructo.modelo.pre_moldado import e_pre_moldado

# Contrato único de detalhador (item 9 da revisão de otimização, 24/11/2026): cada tipo do «Detalhar elementos» é um
# `Detalhador` registrado em `DETALHADORES`, com os documentos que gera a partir do `Contexto` (projeto, edifício e os
# processamentos já feitos) e, quando o tipo admite «Igualar elementos similares», as chaves de igualação (id do
# elemento → chave de geometria e armação). `gerar`, `refazer_pelo_calculo`, `aplicacoes.igualar` e a janela leem o
# registro; tipo novo entra aqui, sem código novo nesses lugares. TIPOS, ROTULOS e DETALHES_DO_TIPO são vistas dele.


@dataclass
class Contexto:
    """O que um detalhador recebe: o projeto, o edifício e os processamentos que o global (ou a janela) já fez.
    `grelhas` ({id do pavimento: ProcessamentoGrelha}) e `muros` ({id do muro: ResultadoMuro}) são preenchidos pelo
    detalhador com o que faltar, para o tipo seguinte não resolver de novo."""
    projeto: object
    edificio: object
    pilares: object = None
    sapatas: object = None
    blocos: object = None
    grelhas: dict | None = None
    muros: dict | None = None
    cortinas: dict | None = None          # P.6h3: id da cortina → ResultadoCortina
    # «Refazer pelo cálculo» de um detalhe (revisão do editor, 27/11/2026): só as grelhas destes pavimentos (ids), sem
    # as flechas, que o detalhe não usa; None = todos, com o ELS (o Detalhar elementos e o global)
    pavimentos: frozenset | None = None
    detalhe: str | None = None            # e, nos pilares, só o detalhe deste nome (o pilar ou o grupo dele)
    # R.4 (relatório de lajes, 29/11/2026): id do pavimento → `lajes.processamento.ProcessamentoLajes` que o detalhe
    # das lajes calculou (os Relatórios leem dele; None = não guardar)
    lajes: dict | None = None
    # R.9: id → `resumos_piscinas_escadas.ResumoPiscina` / `ResumoEscada` do que o detalhe calculou (idem)
    piscinas: dict | None = None
    escadas: dict | None = None
    radiers: object = None                # SE.4b: `fundacoes.radier.ProcessamentoRadiers`
    escolha: object = None                # MET.22e: `metalica_desenho.Escolha`; None = a estrutura metálica inteira
    interacao: dict | None = None         # SE.6c: a interação solo-estrutura já calculada para os blocos, que os tubulões reaproveitam
    diafragmas: list | None = None        # PRE.23j: `lajes.diafragma_pre.Diafragma` do global; None = calcular aqui
    falha_do_diafragma: str = ""

    # o processamento que cada tipo usa (o mesmo campo serve vigas, lajes e punção: a grelha do pavimento)
    CAMPO = {"pilares": "pilares", "sapatas": "sapatas", "blocos": "blocos", "muros": "muros", "cortinas": "cortinas", "vigas": "grelhas",
             "consolos": "grelhas", "lajes": "grelhas", "puncao": "grelhas", "cabos_lajes": "grelhas", "radier": "radiers"}

    @classmethod
    def do_tipo(cls, projeto, edificio, tipo: str, proc=None) -> "Contexto":
        """O contexto com o processamento `proc` do tipo no campo certo (o botão «Igualar» da janela)."""
        campo = cls.CAMPO.get(tipo)
        return cls(projeto, edificio, **({campo: proc} if campo and proc is not None else {}))


@dataclass(frozen=True)
class Detalhador:
    tipo: str
    rotulo: str
    detalhes: frozenset                     # (tipo do documento, tipo da aplicação) que o tipo gera
    documentos: Callable                    # (Contexto) -> (documentos com pavimento_id, avisos)
    chaves_de_igualacao: Callable | None = None   # (Contexto) -> {id do elemento: chave}; None = sem igualação
    igualaveis: tuple = ()                  # tipos da aplicação cujo editor mostra «Igualar elementos similares»


# o padrão das chamadas sem `tipos` não processa as grelhas (fatia 1, 17/11/2026): as vigas pedem o cálculo do
# pavimento e entram quando escolhidas (a janela «Detalhar elementos» mostra todas marcadas)
PADRAO = ("pilares", "blocos", "tubuloes", "sapatas", "brocas", "radier", "escadas")
CAMPOS_DO_DESENHO = ("escala", "niveis", "objetos", "aplicacao", "multiplicador")


@dataclass
class Resultado:
    diferenca: cm.Diferenca
    novos: list = field(default_factory=list)            # nomes
    refeitos: list = field(default_factory=list)
    iguais: list = field(default_factory=list)
    desatualizados: list = field(default_factory=list)   # editados ou verificados que o cálculo daria diferente
    sem_elemento: list = field(default_factory=list)     # gerados antes, sem correspondente agora
    divididos: list = field(default_factory=list)        # grupos que se dividiram: o detalhe antigo sai (D-391)
    # refeitos que estão em folha já emitida: {id: nome}; a janela pede confirmação (D-391)
    refeitos_emitidos: dict = field(default_factory=dict)
    avisos: list = field(default_factory=list)
    # T.9: detalhes com armadura do TQS cuja fôrma mudou depois da importação: {id: nome}; ficam como estão, marcados ⚠,
    # e a janela pede confirmação (manter a armadura do TQS na fôrma nova ou liberar e voltar ao cálculo)
    forma_tqs_alterada: dict = field(default_factory=dict)
    pendentes_tqs: list = field(default_factory=list)     # os detalhes novos dessa situação, não criados

    def resumo(self) -> str:
        partes = [f"{len(self.novos)} novo(s)", f"{len(self.refeitos)} refeito(s)", f"{len(self.iguais)} sem mudança"]
        if self.forma_tqs_alterada:
            partes.append(f"{len(self.forma_tqs_alterada)} importado(s) do TQS com a fôrma alterada, não refeito(s): "
                          + ", ".join(self.forma_tqs_alterada.values()))
        if self.desatualizados:
            partes.append(f"{len(self.desatualizados)} editado(s) ou verificado(s) desatualizado(s), não sobrescrito(s): "
                          + ", ".join(self.desatualizados))
        if self.divididos:
            partes.append(f"{len(self.divididos)} grupo(s) dividido(s), detalhe antigo apagado: "
                          + ", ".join(self.divididos))
        if self.sem_elemento:
            partes.append(f"{len(self.sem_elemento)} sem elemento no modelo: " + ", ".join(self.sem_elemento))
        if self.avisos:
            partes.append(f"{len(self.avisos)} aviso(s)")
        return "; ".join(partes)


# --- geração ---------------------------------------------------------------------------------------------------------
def gerar(projeto, edificio, tipos=PADRAO, pilares=None, sapatas=None, blocos=None, grelhas=None, muros=None,
          andamento=None, cortinas=None, pavimentos=None, detalhe=None, lajes=None, piscinas=None,
          escadas=None, radiers=None, escolha=None, diafragmas=None) -> tuple[list, list[str]]:
    """Os documentos que as aplicações fazem hoje para o edifício (cada um com o `pavimento_id`), e os avisos.
    `pilares`: o `pilares.processamento.ProcessamentoPilares` do Dimensionar (fatia de pilares); com ele os pilares
    saem com a armação dimensionada, sem ele com a de partida (D-353). `sapatas`: o
    `fundacoes.sapatas.processamento.ProcessamentoSapatas` (fatia de sapatas); com ele as sapatas saem com a armadura
    do motor do SapataCalc, sem ele com a de partida. `blocos`: o `fundacoes.blocos.processamento.ProcessamentoBlocos`
    (fatia de blocos); com ele os blocos saem com a armação dimensionada pelo pórtico.

    Processamento global (22/11/2026, «integrar o detalhamento e dimensionamento ao processamento global»): `grelhas`
    ({id do pavimento: `vigas.processamento.ProcessamentoGrelha`}) são as grelhas já resolvidas no global, com as
    vigas dimensionadas: vigas, lajes e punção saem delas sem resolver de novo; o pavimento que falta é resolvido uma
    vez e guardado no mesmo dicionário (lajes e punção da mesma planta usam a mesma grelha). `muros`: {id do muro:
    `ResultadoMuro`} já calculados (os que faltam são calculados aqui e guardados). `andamento(tipo, k, n)` é chamado
    antes de cada tipo (janela de andamento; a exceção dele, o cancelamento, interrompe). `pavimentos` e `detalhe`
    restringem ao que o «Refazer pelo cálculo» de um detalhe precisa (ver `Contexto`). `lajes`: dicionário onde o
    detalhe das lajes guarda o processamento de cada pavimento (R.4, relatório de lajes); `piscinas` e `escadas`: idem, com o resumo de cada uma (R.9).
    `escolha`: os desenhos da estrutura metálica pedidos (MET.22e)."""
    ctx = Contexto(projeto, edificio, pilares, sapatas, blocos, grelhas, muros, cortinas, pavimentos, detalhe, lajes,
                   piscinas, escadas, radiers, escolha, diafragmas=diafragmas)
    docs, avisos = [], []
    for k, tipo in enumerate(tipos):
        if tipo not in DETALHADORES:
            raise ValueError(f"tipo de detalhamento desconhecido: {tipo}")
        if andamento is not None:
            andamento(tipo, k, len(tipos))
        feitos, av = DETALHADORES[tipo].documentos(ctx)
        docs += feitos
        avisos += [f"{ROTULOS[tipo]}: {a}" for a in av]
    # T.8: o elemento importado do TQS sem DWG nativo entra com o desenho do DXF no lugar do detalhe calculado
    from estructo.tqs.reserva_dxf import aplicar_reservas
    docs, av = aplicar_reservas(edificio, docs, tipos, pavimentos, pilares_do_pavimento(edificio, pavimentos)
                                if pavimentos is not None and "pilares" in tipos else frozenset())
    avisos += av
    from estructo.bim.posicao_detalhe import gravar_posicoes
    gravar_posicoes(edificio, docs)          # BIM.8: onde cada detalhe fica no modelo, para o IFC
    return docs, avisos


def pilares_do_pavimento(edificio, pavimentos) -> frozenset:
    """G.9: os nomes dos pilares com lance nas plantas `pavimentos` (ids), mais os que saem no mesmo detalhe que eles
    (igualados agora ou no detalhe que está no projeto: o grupo que se divide é refeito inteiro)."""
    nomes = {p.nome for p in edificio.pilares if any(la.pavimento_id in pavimentos for la in p.lances)}
    por_id = {p.id: p.nome for p in edificio.pilares}
    grupos = [{p.nome, por_id[p.igualado]} for p in edificio.pilares if getattr(p, "igualado", "") in por_id]
    grupos += [_nomes(chave(d)) for d in edificio.documentos if d.tipo == "armadura_pilar" and "=" in d.nome]
    while True:
        juntos = nomes.union(*(g for g in grupos if g & nomes))
        if juntos == nomes:
            return frozenset(nomes)
        nomes = juntos


def _no_escopo(edificio, pavimentos, tipos):
    """G.9: a função que diz se um documento é das plantas `pavimentos`: o detalhe delas ou, com os pilares pedidos, o de um
    pilar que passa por elas (o detalhe do pilar é do edifício, sem pavimento)."""
    if pavimentos is None:
        return lambda d: True
    pilares = pilares_do_pavimento(edificio, pavimentos) if "pilares" in tipos else frozenset()
    return lambda d: d.pavimento_id in pavimentos or (
        d.tipo == "armadura_pilar" and not d.pavimento_id and bool(_nomes(chave(d)) & pilares))


def _pilares(projeto, edificio, proc=None, so_do_detalhe=None, pavimentos=None, grelhas=None, diafragmas=None):
    from estructo import criterios as cr
    from estructo.aplicacoes import pilares_do_modelo as pm
    traspasse = cr.valor_efetivo("pilares_estribos_traspasse", getattr(projeto, "criterios", ()) or (), edificio.norma,
                                 edificio=edificio.id).valor                     # D-356
    # com o processamento (fatia de pilares): a armação dimensionada e os critérios do detalhamento (modelo, posição
    # do estribo, escalas); sem ele, a armação de partida (D-353)
    res, esf = (proc.resultados, proc.esforcos) if proc is not None else (None, None)
    arranque = pm.opcoes_de_arranque(projeto, edificio)                 # U.13e3f (D-317)
    # PRE.16b: o pilar pré-moldado sai por peça inteira, com a armadura única
    from estructo.aplicacoes import peca_pre_moldada_armadura as pa
    from estructo.aplicacoes import ligacoes_do_pilar
    pecas, avisos_pecas, feitos = pa.documentos(edificio, esf, getattr(projeto, "criterios", ()) or (), arranque,
                                                so_do_detalhe, res, traspasse, ligacoes_do_pilar.do_modelo(projeto, edificio, grelhas, diafragmas=diafragmas) if esf else None)
    so_pilares = None if pavimentos is None else pilares_do_pavimento(edificio, pavimentos)
    docs, avisos = pm.documentos(edificio, res, esf, traspasse, detalhe=pm.opcoes_de_detalhamento(projeto, edificio),
                                 arranque=arranque, so_do_detalhe=so_do_detalhe, fora=feitos,
                                 so_pilares=so_pilares)
    if so_pilares is not None:                       # G.9: do pavimento isolado, só as peças dos pilares dele
        pecas = [d for d in pecas if _nomes(chave(d)) & so_pilares]
    docs, avisos = pecas + docs, avisos_pecas + avisos
    for d in docs:
        d.pavimento_id = ""                                          # folha do edifício
    return docs, avisos


def _blocos(projeto, edificio, proc=None, interacao=None):
    from estructo.aplicacoes import blocos_do_modelo as bm
    from estructo.aplicacoes import estacas_do_modelo as em
    docs, avisos = [], []
    com_blocos = [pav for pav in edificio.pavimentos if getattr(pav, "blocos", None)]
    for pav in com_blocos:
        d, a = bm.documentos(edificio, pav, getattr(projeto, "criterios", ()) or (), proc=proc)
        for doc in d:
            doc.pavimento_id = pav.id
        docs += d
        avisos += a
    # Q.9g2 (D-254): as estacas dos blocos, pelo FundaCalc; 10/12/2026 (OBRA-7): um detalhe por armação, de todos os
    # pavimentos, no primeiro (vai à folha da locação das estacas, `gerar_folhas._estacas_na_folha`)
    conjunto, ac = _interacao_agregada(projeto, edificio, interacao)
    de, ae = em.documentos_por_armacao(edificio, com_blocos, getattr(projeto, "criterios", ()) or (), conjunto=conjunto)
    return docs + de, avisos + ac + ae


def _tubuloes(projeto, edificio, interacao=None):
    from estructo.aplicacoes import tubuloes_do_modelo as tm
    if not any(getattr(pav, "tubuloes", None) for pav in edificio.pavimentos):
        return [], []
    veio_dos_blocos = bool(interacao)
    conjunto, avisos = _interacao_agregada(projeto, edificio, interacao)
    docs, novos = tm.documentos(projeto, edificio, conjunto)
    situacao = _nao_atendem(conjunto.tubuloes) if conjunto is not None else []
    return docs, ([] if veio_dos_blocos else avisos) + situacao + novos            # os do pórtico já saíram com os blocos


def _interacao_agregada(projeto, edificio, guardada=None):
    """SE.8b: (`ModeloConjunto`, avisos) quando a fundação está agregada ao pórtico: a armadura das estacas e dos tubulões da prancha é a dos
    esforços dela. Senão, ou quando não dá para calcular (com aviso), None: saem pela carga admissível. `guardada`: o dicionário que passa o
    resultado dos blocos para os tubulões."""
    if guardada:
        return guardada["conjunto"], guardada["avisos"]
    conjunto, avisos = _calcular_a_interacao(projeto, edificio)
    if guardada is not None:
        guardada.update(conjunto=conjunto, avisos=avisos)
    return conjunto, avisos


def _nao_atendem(elementos) -> list[str]:
    return [f"{e.nome}: na interação solo-estrutura, {e.situacao[0].lower()}{e.situacao[1:]}" for e in elementos if not e.situacao.startswith("Atende")]


def _calcular_a_interacao(projeto, edificio):
    from estructo.criterios import valor_efetivo
    from estructo.fundacoes.interacao import modelo_conjunto as mc
    if not mc.tem_fundacao_profunda(edificio):
        return None, []
    base = valor_efetivo(mc.BASE_DO_PORTICO, getattr(projeto, "criterios", ()) or (), edificio.norma, edificio=edificio.id).valor
    if round(float(base)) != mc.mbl.DISCRETIZADA:
        return None, []
    try:
        m = mc.calcular(projeto, edificio)
        return m, [f"Interação solo-estrutura, pórtico: {a}" for a in m.avisos] + _nao_atendem(m.elementos)
    except Exception as erro:            # noqa: BLE001 (o pórtico que não resolve não tira os outros detalhes)
        return None, [f"Fundações profundas sem os esforços da interação solo-estrutura, armadas pela carga admissível: {erro}"]


def _interacao_das_sapatas(projeto, edificio, guardada=None):
    """(`ModeloConjunto`, avisos) para as vigas de rigidez, com a fundação agregada ao pórtico ou não: sem os esforços da interação elas não têm outro
    dimensionamento. Com a sapata rígida elas não trabalham: (None, []), a armadura mínima."""
    from estructo.analitico import molas_sapatas
    from estructo.criterios import valor_efetivo
    from estructo.fundacoes.interacao import modelo_conjunto as mc
    if guardada and (guardada["conjunto"] is not None or guardada["avisos"]):     # já calculado com os blocos, ou o pórtico não resolveu e eles avisaram
        return guardada["conjunto"], []
    if valor_efetivo(molas_sapatas.CRITERIO, getattr(projeto, "criterios", ()) or (), edificio.norma, edificio=edificio.id).valor == molas_sapatas.RIGIDA:
        return None, []
    try:
        m = mc.calcular(projeto, edificio, sapatas=True)
        return m, [f"Interação solo-estrutura, pórtico: {a}" for a in m.avisos]
    except Exception as erro:            # noqa: BLE001 (o pórtico que não resolve não tira os outros detalhes)
        return None, [f"Vigas de rigidez das sapatas sem os esforços da interação solo-estrutura: {erro}"]


def _brocas(projeto, edificio):
    from estructo.fundacoes.estacas import broca
    return broca.documentos(projeto, edificio)


def _radier(projeto, edificio, proc=None):
    """SE.4b: as plantas da armadura inferior e da superior, o corte da borda e a punção; sem o processamento, calcula."""
    from estructo.aplicacoes import radier_desenho
    from estructo.fundacoes import radier
    return radier_desenho.documentos(projeto, edificio, proc if proc is not None else radier.processar(projeto, edificio))


def _sapatas_e_vigas(projeto, edificio, proc=None, interacao=None):
    """`_sapatas` e, das que têm, a prancha das vigas de rigidez (SE.3f2b)."""
    from estructo.aplicacoes import vigas_rigidez_desenho as vr
    malhas: dict[str, float] = {}
    docs, avisos = _sapatas(projeto, edificio, proc, malhas)
    if not _tem_vigas_de_rigidez(edificio):
        return docs, avisos
    conjunto, novos = _interacao_das_sapatas(projeto, edificio, interacao)
    das_vigas, faltas = vr.documentos(projeto, edificio, malhas, conjunto)
    return docs + das_vigas, avisos + novos + faltas


def _tem_vigas_de_rigidez(edificio) -> bool:
    return any(s.vigas_rigidez for pav in edificio.pavimentos for s in getattr(pav, "sapatas", None) or [])


def _sapatas(projeto, edificio, proc=None, malhas: dict | None = None):
    """Sapatas isoladas e vigas alavanca (a sapata de divisa e a do equilíbrio saem no detalhe da alavanca, P.6a4),
    com os dados iniciais das aplicações completados pelo modelo (`do_modelo`), como a prancha da P.7h."""
    from estructo.aplicacoes import alavanca as av
    from estructo.aplicacoes import alavanca_desenho as avd
    from estructo.aplicacoes import conferencia_armadura as ca
    from estructo.aplicacoes import do_modelo as dm
    from estructo.aplicacoes import impossivel_dimensionar as imp
    from estructo.aplicacoes import sapata_desenho as sd
    from estructo.aplicacoes.indicacoes import marcar_multiplicador
    from estructo.desenho.tarja_igualado import tarjar
    docs, avisos = [], []
    titulos = bool(getattr(getattr(projeto, "criterios_pranchas", None), "titulos_corte_sapatas", False))
    for pav in edificio.pavimentos:
        alavancas = list(getattr(pav, "vigas_alavanca", []) or [])
        em_alavanca = {i for va in alavancas for i in (va.sapata_divisa, va.equilibrio)}
        for va in alavancas:
            d0 = av.dados_iniciais()
            try:
                # Q.9g4b: com o processamento, o arranjo da viga, da sapata de divisa e da sapata do equilíbrio pelo
                # motor do SapataCalc; sem ele (ou com falha), a armação de partida, avisada
                calc = (proc.alavancas.get(va.id) if proc is not None else None)
                motivo = imp.recusa_alavanca(calc)
                if motivo is not None:      # «IMPOSSÍVEL DIMENSIONAR» (ID.2, D-1291): a planta de forma com a tarja
                    avisos.append(f"{va.nome}: impossível dimensionar ({motivo})")
                    doc = imp.de_alavanca(edificio, pav, va, motivo)
                    docs.append(doc)
                    continue
                avisos += [f"{va.nome}: não atende em serviço ({a}); detalhe armado (D-1290)"
                           for a in (getattr(calc, "avisos", None) or ())]
                if calc is not None and calc.ok:
                    doc = avd.novo(calc.dados, calc.dados_s2)
                else:
                    if calc is not None:
                        avisos.append(f"{va.nome}: sem o dimensionamento ({calc.erro}); sai com a armação de partida")
                    doc = avd.novo(*dm.dados_da_viga_alavanca(edificio, pav, va, d0, av.sapata2_inicial(d0)))
            except (ValueError, KeyError, IndexError, ZeroDivisionError) as erro:
                avisos.append(f"{va.nome}: {erro}")
                continue
            doc.pavimento_id = pav.id
            docs.append(doc)
        recusadas: list = []
        feitos, av = dados_das_sapatas(edificio, pav, em_alavanca, proc, recusadas)
        avisos += av
        docs_l, av = documentos_corridas_l(edificio, pav, proc, recusadas)
        docs += docs_l
        avisos += av
        for s, motivo in recusadas:          # «IMPOSSÍVEL DIMENSIONAR» (07/12/2026): a planta com a tarja
            try:
                docs.append(imp.de_sapata(edificio, pav.id, s, motivo))
            except (ValueError, KeyError, IndexError) as erro:
                avisos.append(f"{s.nome}: {erro}")
        if malhas is not None:                 # cm, a armadura de baixo das duas direções, onde a viga de rigidez apoia
            malhas.update({s.id: sum(m.phi for k, m in d.malhas.items() if k.startswith("inferior")) / 10.0 for s, d in feitos})
        chaves = {s.id: assinatura_sapata(d) for s, d in feitos}
        grupos: dict[str, list] = {}
        for s, d in feitos:
            # «Igualar elementos similares» (Eng. Rodrigo, 21/11/2026): por padrão cada sapata no seu detalhe
            cabeca = getattr(s, "igualado", "") or s.id
            if cabeca != s.id and chaves.get(cabeca) != chaves[s.id]:
                avisos.append(f"{s.nome}: igualada, mas não tem mais a mesma geometria e armação da primeira do "
                              "grupo; sai no detalhe próprio")
                cabeca = s.id
            grupos.setdefault(cabeca, []).append((s, d))
        for pares in grupos.values():
            membros = [d for _s, d in pares]
            exigidos = {s.id: exigido_da_sapata(proc, s.id) for s, _d in pares}
            nome = "=".join(d.nome for d in membros)
            try:
                doc = sd.novo(replace(membros[0], nome=nome), titulos_corte=titulos)
                doc.pavimento_id, doc.multiplicador = pav.id, len(membros)
                guardar_exigido(doc, ca.juntar(*exigidos.values()))
                marcar_multiplicador(doc)
                docs.append(doc)
                for s, d in pares[1:]:
                    proprio = sd.novo(d, titulos_corte=titulos)
                    proprio.pavimento_id = pav.id
                    guardar_exigido(proprio, exigidos[s.id])
                    tarjar(proprio, nome)
                    docs.append(proprio)
            except (ValueError, KeyError, IndexError, ZeroDivisionError) as erro:
                avisos.append(f"{nome}: {erro}")
    return docs, avisos


def exigido_da_sapata(proc, sapata_id: str) -> dict:
    """A área exigida por posição (`motor.envoltoria`["exigido"]) da sapata processada; vazio sem processamento."""
    armadura = proc.armadura(sapata_id) if proc is not None else None
    return dict((armadura or {}).get("exigido") or {})


def guardar_exigido(doc, exigido: dict) -> None:
    """Conferência adotada × calculada (22/11/2026): o detalhe gerado leva as exigências do cálculo para o editor."""
    if exigido:
        doc.aplicacao["exigido"] = exigido


def _corrida_calculada(edificio, pav, s, proc):
    from estructo.fundacoes.sapatas import processamento as ps
    item = (getattr(proc, "corridas", {}) or {}).get(s.id) if proc is not None else None
    if item is None:
        from estructo.modelo import Projeto
        item = ps.calcular_corrida(Projeto(edificios=[edificio]), edificio, pav.id, s)
    return item


def documentos_corridas_l(edificio, pav, proc=None, recusadas: list | None = None) -> tuple[list, list[str]]:
    """Corridas contínuas em L (Eng. Rodrigo, 27/11/2026): um documento cada (`corrida_l_desenho`), com o cálculo
    do processamento (ou feito aqui, com os critérios padrão); a que não fecha fica de fora, avisada, e entra em
    `recusadas` ((sapata, motivo), detalhe «IMPOSSÍVEL DIMENSIONAR», 07/12/2026)."""
    from estructo.aplicacoes import corrida_l_desenho as cl
    from estructo.fundacoes.sapatas import calculo as sk
    from estructo.modelo.blocos import cobrimento_do_bloco
    docs, avisos = [], []
    for s in getattr(pav, "sapatas", []) or []:
        if s.tipo != "Corrida" or not getattr(s, "eixo_parede", None):
            continue
        item = _corrida_calculada(edificio, pav, s, proc)
        if item.resultado is None or item.erro:
            avisos.append(f"{s.nome}: detalhe não gerado ({item.erro or 'sem cálculo'})")
            if item.erro and recusadas is not None:
                recusadas.append((s, item.erro))
            continue
        try:
            doc = cl.documento(s.nome, item.resultado, [tuple(q) for q in s.eixo_parede], float(s.largura_parede),
                               float(s.altura), cobrimento_do_bloco(edificio, s),
                               float(s.fck) if s.fck is not None else float(edificio.fck_fundacoes),
                               float(sk.PHI_PADRAO))
        except (ValueError, KeyError, IndexError, ZeroDivisionError) as erro:
            avisos.append(f"{s.nome}: {erro}")
            continue
        doc.pavimento_id = pav.id
        docs.append(doc)
    return docs, avisos


def _dados_da_corrida(edificio, pav, s, proc, feitos, avisos, recusadas=None):
    """Corrida sob parede (27/11/2026): o detalhe da sapata com o cálculo por metro (`sapata.dados_da_corrida`). Sem
    processamento, calcula com os critérios padrão do projeto vazio; sem cálculo que feche, fica de fora, avisada."""
    from estructo.aplicacoes import sapata as sp
    if getattr(s, "eixo_parede", None):        # a em L tem o detalhe próprio (`documentos_corridas_l`)
        return
    item = _corrida_calculada(edificio, pav, s, proc)
    if item.resultado is None or item.erro:
        avisos.append(f"{s.nome}: detalhe não gerado ({item.erro or 'sem cálculo'})")
        if item.erro and recusadas is not None:
            recusadas.append((s, item.erro))
        return
    ys = [y for _x, y in s.contorno]
    from estructo.modelo.blocos import cobrimento_do_bloco
    from estructo.fundacoes.sapatas import calculo as sk
    d = sp.dados_da_corrida(
        s.nome, item.resultado, max(ys) - min(ys), float(s.largura_parede), float(s.altura),
        cobrimento_do_bloco(edificio, s), float(s.fck) if s.fck is not None else float(edificio.fck_fundacoes),
        float(sk.PHI_PADRAO))
    if s.pilares:                     # sob pilar-parede: o pilar no lugar da parede, com os arranques
        from dataclasses import replace
        from estructo.aplicacoes import do_modelo as dm
        geral = dm.dados_da_sapata(edificio, pav.id, s, sp.dados_iniciais())
        d = replace(d, pilares=geral.pilares, parede=False, aco=geral.aco)
    feitos.append((s, d))


def dados_das_sapatas(edificio, pav, em_alavanca=(), proc=None, recusadas: list | None = None) -> tuple[list, list[str]]:
    """[(sapata, SapataDados)] do pavimento (as das alavancas ficam de fora) e os avisos. Com o processamento (fatia
    de sapatas), a envoltória do motor do SapataCalc (malhas, faixas e estribos); a sapata que o processamento não
    armou sai com a de partida, avisada. Com `recusadas`, a sapata que o processamento calculou e recusou (ERRO na
    Central, `impossivel_dimensionar.recusa_sapata`) não entra em `feitos` e vai para lá como (sapata, motivo), para o
    detalhe «IMPOSSÍVEL DIMENSIONAR» (07/12/2026)."""
    from estructo.aplicacoes import do_modelo as dm
    from estructo.aplicacoes import impossivel_dimensionar as imp
    from estructo.aplicacoes import sapata as sp
    feitos, avisos = [], []
    for s in getattr(pav, "sapatas", []) or []:
        if s.id in em_alavanca:
            continue
        if s.tipo == "Corrida":
            _dados_da_corrida(edificio, pav, s, proc, feitos, avisos, recusadas)
            continue
        if recusadas is not None and proc is not None and not getattr(s, "armadura_tqs", None):
            motivo = imp.recusa_sapata(proc.sapatas.get(s.id))
            if motivo is not None:
                avisos.append(f"{s.nome}: impossível dimensionar ({motivo})")
                recusadas.append((s, motivo))
                continue
        try:
            armadura = proc.armadura(s.id) if proc is not None else None
            if proc is not None and armadura is None:
                item = proc.sapatas.get(s.id)
                avisos.append(f"{s.nome}: sem a armadura dimensionada ({item.erro if item else 'não processada'}); "
                              "sai com a de partida")
            d = dm.dados_da_sapata(edificio, pav.id, s, sp.dados_iniciais(), armadura=armadura)
            if getattr(s, "armadura_tqs", None) and not d.tqs:          # T.5N3e
                avisos.append(f"{s.nome}: desenho do TQS ({s.armadura_tqs.get('arquivo') or 'DWG'}) fora do arranjo "
                              "importado (as duas malhas de baixo); sai com a armação do Estructo")
            feitos.append((s, d))
        except (ValueError, KeyError, IndexError, ZeroDivisionError) as erro:
            avisos.append(f"{s.nome}: {erro}")
    return feitos, avisos


def _arredondado(v):
    if isinstance(v, float):
        return round(v, 6) + 0.0
    if isinstance(v, dict):
        return tuple(sorted((str(k), _arredondado(x)) for k, x in v.items()))
    if isinstance(v, (list, tuple)):
        return tuple(_arredondado(x) for x in v)
    if hasattr(v, "__dataclass_fields__"):
        return _arredondado(asdict(v))
    return v


def assinatura_sapata(d) -> tuple:
    """O que precisa coincidir para duas sapatas saírem no mesmo detalhe: os dados da aplicação sem o nome, com os
    pilares pela ordem (sem os ids) e as faixas, os perfis e as placas de base na ordem dos pilares."""
    ids = [p[0] for p in d.pilares]
    pilares = tuple(_arredondado(p[1:]) for p in d.pilares)
    faixas = tuple(_arredondado(d.faixas.get(i)) for i in ids)
    resto = {k: v for k, v in asdict(d).items() if k not in ("nome", "pilares", "faixas", "perfis", "placas")}
    metalicos = tuple(_arredondado((d.perfis.get(i), d.placas.get(i))) for i in ids)
    return _arredondado(resto), pilares, faixas, metalicos


def chaves_sapatas(edificio, proc=None) -> dict[str, tuple]:
    """«Igualar elementos similares» (21/11/2026): id da sapata → (pavimento, `assinatura_sapata`)."""
    chaves = {}
    for pav in edificio.pavimentos:
        em_alavanca = {i for va in getattr(pav, "vigas_alavanca", []) or [] for i in (va.sapata_divisa, va.equilibrio)}
        feitos, _ = dados_das_sapatas(edificio, pav, em_alavanca, proc)
        chaves.update({s.id: (pav.id, assinatura_sapata(d)) for s, d in feitos})
    return chaves


def _escadas(projeto, edificio, resumos=None):
    """As escadas de cada pavimento; `resumos`: {id: ResumoEscada} preenchido para os Relatórios (R.9)."""
    from estructo.aplicacoes import escada_com_patamar as ecp
    from estructo.aplicacoes import escada_lisa as el
    from estructo.cargas.somatorios import escada_na_area_inclinada
    docs, avisos = [], []
    inclinada = escada_na_area_inclinada(projeto, edificio)
    conjuntos = ecp.detalhados(edificio, inclinada)
    for pav in edificio.pavimentos:
        if getattr(pav, "escadas", None):
            d, a = el.documentos(edificio, pav, inclinada, conjuntos)
            for doc in d:
                doc.pavimento_id = pav.id
            docs += d
            avisos += a
            if resumos is not None:
                from estructo import resumos_piscinas_escadas as rpe
                resumos.update(rpe.resumos_das_escadas(edificio, pav, inclinada, conjuntos))
    return docs, avisos


def _piscinas(projeto, edificio, resumos=None):
    """PS.5b: a armação de cada piscina do modelo (cortes, croquis e tabela), pelo cálculo com os critérios da Central;
    PS.5d: e as plantas positiva e negativa do fundo, detalhado como laje; PS.5i: a planta de fôrmas cotada, com níveis;
    tudo em 1:25 (28/11/2026 17h11). RS.2: o reservatório tem o detalhamento dele (uma folha por parede, a fôrma do
    fundo e da tampa e as plantas dos dois). `resumos`: {id: ResumoPiscina} preenchido para os Relatórios (R.9)."""
    from estructo import resumos_piscinas_escadas as rpe
    from estructo.aplicacoes import impossivel_dimensionar as imp
    from estructo.aplicacoes import piscina_desenho as pd
    from estructo.aplicacoes import piscina_fundo_desenho as pf
    from estructo.aplicacoes import piscina_forma_desenho as pfo
    from estructo.aplicacoes import reservatorio_desenho as rd
    from estructo.aplicacoes import reservatorio_forma_desenho as rfo
    from estructo.piscinas import analise as an
    from estructo.piscinas import processamento as pp
    docs, avisos = [], []
    for pav in edificio.pavimentos:
        for pis in getattr(pav, "piscinas", None) or []:
            try:
                calc = pp.calcular(projeto, edificio, pav, pis)
                if resumos is not None:
                    resumos[pis.id] = rpe.resumo_da_piscina(calc, pis.id, pav.id)
                motivo = imp.recusa_piscina(calc)
                if motivo is not None:
                    # «IMPOSSÍVEL DIMENSIONAR» (ID.2, D-1291): a planta de fôrmas (só geometria) e os cortes com a
                    # tarja no lugar do detalhe armado; sem as plantas de armação do fundo
                    forma = rfo.documento(calc) if calc.entrada.reservatorio else pfo.documento(calc)
                    doc = imp.de_piscina(calc, motivo, pav.id, pis.id)
                    for d in (forma, doc):
                        d.pavimento_id = pav.id
                        docs.append(d)
                    avisos.append(f"{pis.nome}: impossível dimensionar ({motivo})")
                    avisos += [f"{pis.nome}: {a}" for a in calc.avisos]
                    continue
                if calc.entrada.reservatorio:
                    feitos = rd.documentos(calc)
                    for d in feitos:
                        d.pavimento_id = pav.id
                    docs += feitos
                    if not calc.atende:
                        avisos.append(f"{pis.nome}: não atende (detalhe gerado; ver as verificações do reservatório)")
                    avisos += [f"{pis.nome}: {a}" for a in calc.avisos]
                    continue
                doc = pd.documento(calc)
                # todo o detalhamento da piscina em 1:25 (pedido do Eng. Rodrigo, 28/11/2026 17h11 Cuiabá), também as
                # plantas do fundo (antes na escala das plantas de lajes)
                fundo = pf.documentos(calc, pf.ESCALA_PADRAO)
                forma = pfo.documento(calc)            # planta de fôrmas cotada, com níveis (28/11/2026 17h18)
            except (an.PiscinaInvalida, ValueError, StopIteration) as erro:
                avisos.append(f"{pis.nome}: não detalhada ({erro})")
                if resumos is not None and pis.id not in resumos:
                    resumos[pis.id] = rpe.ResumoPiscina(pis.id, pis.nome, pav.id, erro=str(erro))
                continue
            for d in (forma, doc, *fundo):
                d.pavimento_id = pav.id
                docs.append(d)
            if not calc.atende:
                avisos.append(f"{pis.nome}: não atende (detalhe gerado; ver as verificações em Calcular piscina)")
            avisos += [f"{pis.nome}: {a}" for a in calc.avisos]
    return docs, avisos


def _vigas(projeto, edificio, grelhas=None, pavimentos=None):
    """Fatia 1 (17/11/2026): as vigas de cada planta pelo processamento do pavimento (grelha → V.5 → V.6 → desenho)."""
    from estructo.aplicacoes import vigas_do_modelo as vm
    return vm.documentos(projeto, edificio, grelhas, pavimentos, servico=pavimentos is None)


def _lajes(projeto, edificio, grelhas=None, pavimentos=None, calculadas=None):
    """Fatia 1 de lajes (21/11/2026): plantas positiva e negativa das lajes maciças de cada pavimento pela grelha dele.
    `calculadas`: {id do pavimento: ProcessamentoLajes} preenchido com o que o detalhe calculou (R.4)."""
    from estructo.aplicacoes import laje_desenho as ld
    return ld.documentos(projeto, edificio, grelhas, pavimentos, calculadas=calculadas)


def _puncao(projeto, edificio, grelhas=None, pavimentos=None):
    """Fatia 1 de punção (22/11/2026): pilares sob laje lisa pelo motor e pelo desenho do PunçãoCalc (D-490)."""
    from estructo.aplicacoes import puncao_desenho as pd
    return pd.documentos(projeto, edificio, grelhas, pavimentos)


def _cabos_lajes(projeto, edificio, grelhas=None, pavimentos=None):
    """LP.6: a planta de cabos de cada pavimento com cabos em planta (`aplicacoes.cabos_laje_desenho`), com a tabela de
    protensão na prancha; LP.6b: a elevação dos cabos e os cortes das ancoragens (`aplicacoes.elevacao_cabos_desenho`)."""
    from estructo.aplicacoes import cabos_laje_desenho as cld
    from estructo.aplicacoes import elevacao_cabos_desenho as ecd
    docs, avisos = cld.documentos(projeto, edificio, grelhas, pavimentos)
    # LP.6b: a elevação dos cabos e os cortes das ancoragens, logo depois da planta de cada pavimento
    elev, av = ecd.documentos(projeto, edificio, pavimentos)
    por_pav = {d.pavimento_id: d for d in elev}
    saida = []
    for d in docs:
        saida.append(d)
        if d.pavimento_id in por_pav:
            saida.append(por_pav.pop(d.pavimento_id))
    return saida + list(por_pav.values()), avisos + av


def _consolos(projeto, edificio, grelhas=None, pavimentos=None):
    """P.12e1c2: os consolos com a reação das vigas da planta (`consolos_do_modelo`)."""
    from estructo.aplicacoes import consolos_do_modelo as cdm
    return cdm.documentos(projeto, edificio, grelhas, pavimentos)


def _calices(ctx):
    """PRE.14: o cálice dos pilares pré-moldados com as ações na base (`calices_do_modelo`)."""
    from estructo.aplicacoes import calices_do_modelo as cam
    return cam.documentos(ctx.projeto, ctx.edificio, ctx.sapatas, ctx.blocos, ctx.pilares)


def _pecas(projeto, edificio, grelhas=None, diafragmas=None):
    """As fôrmas das peças; as bainhas da armadura da capa saem nos pilares quando as vigas já estão calculadas (PRE.13b)."""
    from estructo.aplicacoes import ligacoes_do_pilar as lp
    from estructo.aplicacoes import peca_pre_moldada_desenho as pd
    from estructo.aplicacoes import painel_alveolar_desenho as pad
    from estructo.aplicacoes import painel_alveolar_montagem_desenho as pam
    from estructo.aplicacoes import painel_pi_desenho as pip
    from estructo.aplicacoes import painel_pi_montagem_desenho as ppm
    from estructo.lajes import ponta_pi
    from estructo.modelo import bainhas_da_capa as bc
    from estructo.modelo import pecas_alveolares as pal
    from estructo.modelo import pecas_pre_moldadas as pc
    criterios = getattr(projeto, "criterios", ()) or ()
    lista = pc.pecas(edificio, criterios)
    pilares, com_capa = any(p.elemento == pc.PILAR for p in lista), {p.pavimento_id for p in lista if p.com_capa}
    avisos = []
    if pilares and any(not getattr((grelhas or {}).get(k), "vigas", None) for k in com_capa):
        avisos.append("fôrma dos pilares pré-moldados sem as bainhas da armadura da capa: rode o processamento global, que calcula essas barras")
    da_forma, bainhas = lp.das_formas(projeto, edificio, lista, grelhas, diafragmas)
    for p in lista:
        avisos += [f"{p.nome}: {x}" for x in bc.conferir(bainhas.get(p.elemento_id, ()))]
    esperas_do_pi = ponta_pi.do_edificio(projeto, edificio, diafragmas)
    avisos += [f"{x.peca}: painel π sem as barras da ponta que passam a força do vento para a cinta: {x.motivo}" for x in esperas_do_pi.values() if x.motivo]
    do_pi = pip.documentos(edificio, criterios, esperas_do_pi) + ppm.documentos(edificio, criterios)
    posicoes = pal.posicoes(edificio)
    alveolares = pad.documentos(edificio, criterios, posicoes) + pam.documentos(edificio, criterios, posicoes)
    return pd.documentos(edificio, criterios, da_forma) + alveolares + do_pi, avisos


def _do_diafragma(ctx, avisos: list) -> list:
    """PRE.23j: o vento no diafragma da laje de painéis, do global ou calculado agora; a falha sai em `avisos` de cada tipo que o usa."""
    from estructo.lajes import diafragma_pre as dgp
    if ctx.diafragmas is None:
        try:
            ctx.diafragmas = dgp.do_modelo(ctx.projeto, ctx.edificio)
        except Exception as erro:                    # noqa: BLE001 (a prancha do pilar sai sem as bainhas da ligação, com o aviso)
            ctx.diafragmas = []
            ctx.falha_do_diafragma = f"vento no diafragma da laje de painéis não calculado ({erro}): faltam o aço dele e as bainhas e barras da ligação nos pilares"
    if ctx.falha_do_diafragma:
        avisos.append(ctx.falha_do_diafragma)
    return ctx.diafragmas


def _pilares_com_diafragma(ctx):
    avisos: list = []
    diafragmas = _do_diafragma(ctx, avisos) if ctx.pilares is not None else None
    docs, mais = _pilares(ctx.projeto, ctx.edificio, ctx.pilares, ctx.detalhe, ctx.pavimentos,
                          _guardar(ctx, "grelhas") if e_pre_moldado(ctx.edificio) else ctx.grelhas, diafragmas)
    return docs, [*avisos, *mais]


def _pecas_com_diafragma(ctx):
    avisos: list = []
    diafragmas = _do_diafragma(ctx, avisos)
    docs, mais = _pecas(ctx.projeto, ctx.edificio, ctx.grelhas, diafragmas)
    return docs + _montagem_das_pecas(ctx.projeto, ctx.edificio, ctx.grelhas, diafragmas), avisos + mais


def _montagem_das_pecas(projeto, edificio, grelhas=None, diafragmas=None) -> list:
    """PRE.17: a planta de montagem das vigas e dos pilares, por pavimento e etapa, com as marcas das pranchas de fôrma."""
    from estructo.aplicacoes import ligacoes_do_pilar as lp
    from estructo.aplicacoes import montagem_pecas_desenho as mpd
    from estructo.modelo import pecas_pre_moldadas as pc
    criterios = getattr(projeto, "criterios", ()) or ()
    lista = pc.pecas(edificio, criterios)
    return mpd.documentos(edificio, criterios, lp.das_formas(projeto, edificio, lista, grelhas, diafragmas)[0]) if lista else []


def _diafragma(ctx):
    """PRE.23j: a planta com a armadura do diafragma de cada pavimento com laje de painéis."""
    from estructo.aplicacoes import diafragma_desenho as dgd
    from estructo.aplicacoes import ligacoes_do_pilar as lp
    from estructo.modelo import pecas_pre_moldadas as pc
    avisos: list = []
    lista = _do_diafragma(ctx, avisos)
    if not lista:
        return [], avisos
    com_capa = {p.pavimento_id for p in pc.pecas(ctx.edificio, getattr(ctx.projeto, "criterios", ()) or ()) if p.com_capa}
    if any(not getattr((ctx.grelhas or {}).get(k), "vigas", None) for k in com_capa):
        avisos.append("as bainhas da ligação com os pilares podem encontrar as da armadura da capa das vigas: rode o processamento global, que calcula essas barras")
    ocupadas = lp.bainhas_dos_pilares(ctx.projeto, ctx.edificio, ctx.grelhas or {})
    docs, mais = dgd.documentos(ctx.projeto, ctx.edificio, lista, ocupadas, ctx.pavimentos)
    return docs, avisos + mais


def _metalicas(projeto, edificio, escolha=None):
    """MET.22: a montagem e a fabricação da estrutura metálica, pela geometria do modelo e pelos critérios do detalhe. `escolha`
    (`metalica_desenho.Escolha`): só esses desenhos."""
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.aplicacoes import metalica_folha as mf
    from estructo.desenho import folhas_metalicas as fm
    from estructo.modelo.pre_moldado import e_metalico
    if not e_metalico(edificio):
        return [], []
    from estructo.aplicacoes.ligacoes_verificadas import chave_do_modelo
    modelo = chave_do_modelo(projeto, edificio)              # MET.22c: a prancha diz quais ligações estão em dia com o pórtico
    pranchas = getattr(projeto, "criterios_pranchas", None)
    return md.documentos(edificio, getattr(projeto, "criterios", ()) or (), escolha, fm.limites(pranchas), modelo,
                         getattr(projeto, "norte", 0.0), not fm.uma_por_folha(pranchas, mf.CONJUNTOS))


def _muros(projeto, edificio, calculados=None):
    """Muros de arrimo (22/11/2026, processamento global): o cálculo do motor do MuroCalc
    (`fundacoes.muros.central.calcular_muro`, o mesmo do Calcular muro) e o detalhe aprovado (`muro_desenho`, versão 7
    de 16/11), um documento por trecho. O muro cujo cálculo dá erro ou não atende (ERRO na Central) sai só com a seção
    e a tarja «IMPOSSÍVEL DIMENSIONAR» (07/12/2026), com o aviso."""
    from estructo.aplicacoes import do_modelo as dmo
    from estructo.aplicacoes import impossivel_dimensionar as imp
    from estructo.aplicacoes import muro_desenho as md
    from estructo.fundacoes.muros.central import calcular_muro
    docs, avisos = [], []
    calculados = {} if calculados is None else calculados
    for pav in edificio.pavimentos:
        for m in getattr(pav, "muros", None) or []:
            res = calculados.get(m.id)
            if res is None:
                res = calculados[m.id] = calcular_muro(projeto, edificio, m)
            motivo = imp.recusa_muro(m, res)
            if motivo is not None:          # «IMPOSSÍVEL DIMENSIONAR» (07/12/2026): a seção com a tarja
                avisos.append(f"{m.nome}: impossível dimensionar ({motivo})")
                try:
                    docs += imp.de_muro(m, motivo, pav.id)
                except (ValueError, KeyError, IndexError) as erro:
                    avisos.append(f"{m.nome}: {erro}")
                continue
            try:
                dados = dmo.dados_do_muro(m, res, edificio, pav.id)
                feitos = md.documentos(dados)
            except (ValueError, KeyError, IndexError, ZeroDivisionError) as erro:
                avisos.append(f"{m.nome}: não detalhado ({getattr(res, 'erro', '') or erro})")
                continue
            for d in feitos:
                d.pavimento_id = pav.id
            docs += feitos
    return docs, avisos


def _cortinas(projeto, edificio, calculados=None):
    """Cortinas de estacas (P.6h3, pedido do Eng. Rodrigo de 27/11/2026: «da mesma forma que os muros»): o
    dimensionamento pelo motor do MuroCalc (`fundacoes.cortinas.dimensionamento`) e o detalhe padrão
    (`cortina_desenho`: corte típico e estacas pelo FundaCalc, viga de coroamento pelo detalhador de vigas), dois
    documentos por trecho, e os detalhes típicos com o método executivo do modelo do escritório (`cortina_tipicos`,
    P.6h3b), um por cortina, quando o modelo está na biblioteca de detalhes típicos. A cortina que o motor não resolve (dado inválido) não tem detalhe e vira aviso; a secante detalha desde o P.6h5."""
    from estructo.aplicacoes import cortina_desenho as cd
    from estructo.aplicacoes import cortina_tipicos as ct
    from estructo.aplicacoes import impossivel_dimensionar as imp
    from estructo.fundacoes.cortinas import dimensionamento as dc
    docs, avisos = [], []
    calculados = {} if calculados is None else calculados
    for pav in edificio.pavimentos:
        for c in getattr(pav, "cortinas", None) or []:
            res = calculados.get(c.id)
            if res is None:
                res = calculados[c.id] = dc.dimensionar_cortina(edificio, c, projeto)
            if res.erro:
                avisos.append(f"{c.nome}: não detalhada ({res.erro})")
                continue
            motivo = imp.recusa_cortina(res)
            if motivo is not None:
                # «IMPOSSÍVEL DIMENSIONAR» (ID.2, D-1291): o corte típico e a viga de coroamento de cada trecho, só
                # concreto, com a tarja; sem as estacas armadas, a armação da viga, as longarinas e os típicos
                avisos.append(f"{c.nome}: impossível dimensionar ({motivo})")
                try:
                    docs += imp.de_cortina(c, res, pav.cota, motivo, pav.id)
                except (ValueError, KeyError, IndexError, ZeroDivisionError) as erro:
                    avisos.append(f"{c.nome}: {erro}")
                avisos += [f"{c.nome}: {a}" for a in res.avisos]
                continue
            try:
                feitos = cd.documentos_da_cortina(c, res, pav.cota)
            except (ValueError, KeyError, IndexError, ZeroDivisionError) as erro:
                avisos.append(f"{c.nome}: não detalhada ({erro})")
                continue
            # P.6h3b: os detalhes típicos e o método executivo do modelo do escritório, um por cortina
            # P.6h8d: a atirantada com o modelo dela (DET-TIRANTES do escritório), em partes
            tipicos = ct.documentos(edificio, c, res, pav.cota)
            if tipicos is None:
                avisos.append(f"{c.nome}: {ct.AVISO_SEM_MODELO_ATIRANTADA if c.linhas_tirante else ct.AVISO_SEM_MODELO}")
            else:
                feitos += tipicos
            for d in feitos:
                d.pavimento_id = pav.id
            docs += feitos
            if res.estado != dc.ATENDE:
                avisos.append(f"{c.nome}: {res.estado.lower()} (detalhe gerado; ver as verificações da cortina)")
            avisos += [f"{c.nome}: {a}" for a in res.avisos]
            avisos += [f"{c.nome} ({t.nome}): {a}" for t in res.trechos for a in t.avisos]
    return docs, avisos


def _chaves_blocos(ctx) -> dict:
    from estructo.aplicacoes import blocos_do_modelo as bm
    criterios = getattr(ctx.projeto, "criterios", ()) or ()
    saida = {}
    for pav in ctx.edificio.pavimentos:
        if getattr(pav, "blocos", None):
            saida.update({i: (pav.id, c) for i, c in
                          bm.chaves_de_igualacao(ctx.edificio, pav, criterios, ctx.blocos).items()})
    return saida


def _chaves_pilares(ctx) -> dict:
    from estructo import criterios as cr
    from estructo.aplicacoes import pilares_do_modelo as pm
    criterios = getattr(ctx.projeto, "criterios", ()) or ()
    traspasse = cr.valor_efetivo("pilares_estribos_traspasse", criterios, ctx.edificio.norma,
                                 edificio=ctx.edificio.id).valor
    proc = ctx.pilares
    res, esf = (proc.resultados, proc.esforcos) if proc is not None else (None, None)
    return pm.chaves_de_igualacao(ctx.edificio, res, esf, traspasse, pm.opcoes_de_arranque(ctx.projeto, ctx.edificio))


def _chaves_vigas(ctx) -> dict:
    from estructo.aplicacoes import vigas_do_modelo as vm
    if ctx.grelhas is None:
        ctx.grelhas = {}
    return vm.chaves_de_igualacao(ctx.projeto, ctx.edificio, ctx.grelhas, ctx.pavimentos, ctx.pavimentos is None)


def _det(tipo, rotulo, detalhes, documentos, chaves=None, igualaveis=()) -> Detalhador:
    return Detalhador(tipo, rotulo, frozenset(detalhes), documentos, chaves, tuple(igualaveis))


# o pilar no modelo DET-PILARES gera também «pilar_lance»: os lances isolados e os trechos de prumada depois do 1º.
# Lajes e punção saem em planta por pavimento (não por elemento) e muros e escadas por trecho: sem igualação.
DETALHADORES: dict[str, Detalhador] = {d.tipo: d for d in (
    _det("pilares", "Pilares", {("armadura_pilar", "pilar"), ("armadura_pilar", "pilar_lance"),
                                ("armadura_pilar", "reserva_tqs_pilar")},
         _pilares_com_diafragma, _chaves_pilares,
         ("pilar", "pilar_lance")),
    _det("blocos", "Blocos de coroamento", {("armadura_fundacao", "bloco"), ("armadura_fundacao", "estaca"),
                                             ("armadura_fundacao", "reserva_tqs_bloco")},
         lambda c: _blocos(c.projeto, c.edificio, c.blocos, _guardar(c, "interacao")), _chaves_blocos, ("bloco",)),
    _det("tubuloes", "Tubulões", {("armadura_fundacao", "tubulao")},
         lambda c: _tubuloes(c.projeto, c.edificio, _guardar(c, "interacao"))),
    _det("sapatas", "Sapatas e vigas alavanca", {("armadura_fundacao", "sapata"), ("armadura_fundacao", "alavanca"),
                                                 ("armadura_fundacao", "viga_rigidez"), ("armadura_fundacao", "reserva_tqs_sapata")},
         lambda c: _sapatas_e_vigas(c.projeto, c.edificio, c.sapatas, _guardar(c, "interacao")), lambda c: chaves_sapatas(c.edificio, c.sapatas),
         ("sapata",)),
    # BR.1 (D-1400): estaca broca, o pilar marcado, detalhada como estaca pelo FundaCalc na prancha de fundações
    _det("brocas", "Estacas broca (FundaCalc)", {("armadura_fundacao", "broca")},
         lambda c: _brocas(c.projeto, c.edificio)),
    _det("radier", "Radier", {("armadura_fundacao", "radier")}, lambda c: _radier(c.projeto, c.edificio, c.radiers)),
    _det("muros", "Muros de arrimo (MuroCalc)", {("armadura_fundacao", "muro")},
         lambda c: _muros(c.projeto, c.edificio, _guardar(c, "muros"))),
    _det("cortinas", "Cortinas de estacas (MuroCalc)",
         {("armadura_fundacao", "cortina"), ("armadura_viga", "cortina"), ("detalhe_tipico", "cortina")},
         lambda c: _cortinas(c.projeto, c.edificio, _guardar(c, "cortinas"))),
    _det("escadas", "Escadas", {("armadura_escada", "escada"), ("armadura_escada", "escada_especial")},
         lambda c: _escadas(c.projeto, c.edificio, c.escadas)),
    _det("piscinas", "Piscinas e reservatórios", {("armadura_piscina", "piscina"), ("armadura_laje", "piscina"), ("forma_piscina", "piscina")},
         lambda c: _piscinas(c.projeto, c.edificio, c.piscinas)),
    _det("vigas", "Vigas (esforços da grelha do pavimento)", {("armadura_viga", "viga"), ("armadura_viga", "viga_peca"),
                                                                ("armadura_viga", "viga_capa"),
                                                                ("armadura_viga", "reserva_tqs_viga"),
                                                                ("detalhe_tipico", "tipico_furo_viga")},
         lambda c: _vigas(c.projeto, c.edificio, c.grelhas, c.pavimentos), _chaves_vigas, ("viga",)),
    _det("lajes", "Lajes maciças e treliçadas (esforços da grelha do pavimento)", {("armadura_laje", "laje"), ("forma_pre_moldado", "montagem_vigotas")},
         lambda c: _lajes(c.projeto, c.edificio, c.grelhas, c.pavimentos, c.lajes)),
    _det("diafragma", "Lajes de painéis: armadura do diafragma (vento)", {("armadura_laje", "diafragma")}, _diafragma),
    _det("puncao", "Punção em lajes lisas (PunçãoCalc, esforços da grelha do pavimento)", {("puncao", "puncao")},
         lambda c: _puncao(c.projeto, c.edificio, c.grelhas, c.pavimentos)),
    _det("cabos_lajes", "Lajes protendidas: planta e elevação dos cabos (editor de lajes protendidas)",
         {("armadura_laje", "cabos_laje"), ("armadura_laje", "elevacao_cabos_laje")},
         lambda c: _cabos_lajes(c.projeto, c.edificio, c.grelhas, c.pavimentos)),
    _det("consolos", "Consolos (reação das vigas)", {("armadura_consolo", "consolo")},
         lambda c: _consolos(c.projeto, c.edificio, c.grelhas, c.pavimentos)),
    _det("calices", "Cálices dos pilares pré-moldados", {("armadura_calice", "calice")}, _calices),
    # PRE.4: só geometria (não espera o processamento); sai no «Gerar detalhamento», etapa das peças pré-moldadas
    _det("pecas", "Peças pré-moldadas (fôrma)", {("forma_pre_moldado", "peca_pre_moldada"), ("forma_pre_moldado", "painel_alveolar"),
                                                ("forma_pre_moldado", "painel_pi"), ("armadura_laje", "painel_pi"),
                                                ("forma_pre_moldado", "montagem_paineis_pi"), ("forma_pre_moldado", "montagem_alveolares"),
                                                ("forma_pre_moldado", "montagem_pecas")},
         _pecas_com_diafragma),
    # MET.22: também só geometria, na etapa da estrutura metálica
    _det("metalicas", "Estrutura metálica (montagem e fabricação)", {("estrutura_metalica", "estrutura_metalica")},
         lambda c: _metalicas(c.projeto, c.edificio, c.escolha)),
)}
TIPOS = tuple(DETALHADORES)
ROTULOS = {t: d.rotulo for t, d in DETALHADORES.items()}
DETALHES_DO_TIPO = {t: set(d.detalhes) for t, d in DETALHADORES.items()}


def _guardar(ctx, campo: str) -> dict:
    """O dicionário do contexto onde o detalhador guarda o que calculou (criado na primeira vez)."""
    if getattr(ctx, campo) is None:
        setattr(ctx, campo, {})
    return getattr(ctx, campo)


# --- comparação e comando ----------------------------------------------------------------------------------------------
def chave(doc) -> tuple:
    """(tipo do documento, tipo da aplicação, pavimento, nome). O detalhe «IMPOSSÍVEL DIMENSIONAR» (07/12/2026) conta
    como o do elemento (`aplicacao["elemento"]`): substitui o detalhe armado dele e é substituído quando ele dimensiona."""
    a = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    tipo = a.get("tipo", "")
    if tipo == "impossivel_dimensionar":
        tipo = a.get("elemento", tipo)
    return (doc.tipo, tipo, doc.pavimento_id, a.get("vista_id") or doc.nome)          # MET.22g: a vista criada muda de nome


def _sem_ids(v):
    """O conteúdo sem os IDs (cada geração sorteia IDs novos para os objetos)."""
    if isinstance(v, dict):
        return {k: _sem_ids(x) for k, x in v.items() if k != "id"}
    if isinstance(v, (list, tuple)):
        return [_sem_ids(x) for x in v]
    return v


def _aplicacao_sem_objetos(doc, dados: dict | None = None) -> dict:
    """Os dados da aplicação sem a lista dos IDs dos objetos que ela gerou (`aplicacao["objetos"]`, P.6a3a) nem o mapa
    das barras da seção do pilar pelos IDs dos símbolos (`aplicacao["barras_secao"]`, editor de 22/11/2026).
    `dados`: o `para_dict(doc)` já feito (IU.F20: sem refazer a conversão)."""
    a = (dd.para_dict(doc) if dados is None else dados)["aplicacao"]
    a = {k: v for k, v in a.items() if k not in ("objetos", "barras_secao", "nascem_secao", "barras_do_corte", "pecas_dos_lances", "numeros",     # `numeros`: os da locação (SE.8b)
                                               "vistas", "pecas_no_desenho", "soldas_dos_cortes",                        # MET.30: só para as cotas e marcas do editor
                                               "projecoes", "ancoras", "escala_gerada", "criadas", "originais", "deslocadas", "ampliadas", "textos_das_vistas", "passos_devidos",  # MET.30b
                                               "dados_das_pecas", "barras_do_desenho")}                                  # MET.30c: o que as tags leem
    if a.get("exigido"):
        a["exigido"] = _exigido_sem_ids(a["exigido"])
    return _sem_ids(a)


def _exigido_sem_ids(v):
    """O As pedido pelo cálculo (P.15d2, `conferencia_armadura`) sem os IDs dos ferros: o que cada um tem de cobrir, na
    ordem do desenho."""
    if isinstance(v, list):
        return [_exigido_sem_ids(x) for x in v]
    if not isinstance(v, dict):
        return v
    return {k: ([_exigido_sem_ids(r) for r in x.values()] if k in ("ferros", "estribos") and isinstance(x, dict)
                else _exigido_sem_ids(x)) for k, x in v.items() if k not in ("desenhados", "outros", "ids_grampos")}


def mesmo_desenho(a, b) -> bool:
    """Os dois documentos têm o mesmo desenho (escala, níveis, objetos, dados da aplicação e multiplicador)."""
    da, db = dd.para_dict(a), dd.para_dict(b)
    return (all(_sem_ids(da[c]) == _sem_ids(db[c]) for c in CAMPOS_DO_DESENHO if c != "aplicacao")
            and _calculo_pela_ordem(a, da) == _calculo_pela_ordem(b, db))


def _exigido_de_antes(exigido: dict) -> dict:
    """O pedido da viga só com o que o detalhe guardava antes da V.8b: as seções e os estribos."""
    fora = ("envoltoria", "degraus", "concreto", "apoios", "positivos", "livres", "fyk", "pele")
    saida = {k: v for k, v in exigido.items() if k not in fora}
    if "lb_phi" in saida:                            # a viga (as seções das outras exigências não têm a altura útil)
        saida["secoes"] = [{k: v for k, v in sec.items() if k not in ("d", "k", "teto")} for sec in saida["secoes"]]
    return saida


def mesmo_calculo(atual, novo) -> bool:
    """O cálculo que gerou o detalhe atual é o mesmo de agora: os dados da aplicação (a edição do desenho não os muda)
    e o multiplicador. É o que decide a marca ⚠ do editado ou verificado (D-391, item 3)."""
    # pela ordem só com a armadura do cálculo gravada; a planta de lajes de antes do G.9 não a tem e fica ⚠
    from estructo.aplicacoes.laje_desenho import ARMADURA_CALCULADA
    dados = _calculo_pela_ordem if ARMADURA_CALCULADA in (atual.aplicacao or {}) else _aplicacao_sem_objetos
    antes, agora = dados(atual), dados(novo)
    if isinstance(antes.get("exigido"), dict) and isinstance(agora.get("exigido"), dict) and not {"envoltoria", "concreto"} <= set(antes["exigido"]):
        # V.8b a V.8e: o detalhe de viga gravado antes não tem o pedido completo; só por isso não fica desatualizado
        antes, agora = (dict(x, exigido=_exigido_de_antes(x["exigido"])) for x in (antes, agora))
    if agora.get("inclinacao") and "exigido" not in antes:      # V.8d: a viga inclinada passou a guardar o pedido
        agora = {k: v for k, v in agora.items() if k != "exigido"}
    if "inclinacao" not in antes:            # V.8a: a viga inclinada passou a guardar o ângulo no detalhe
        agora = {k: v for k, v in agora.items() if k != "inclinacao"}
    # de que pedido o desenho metálico saiu (MET.22e) e os trechos do perfil (AS.2w) não são cálculo
    antes, agora = ({k: v for k, v in x.items() if k not in ("inteira", "trechos")} for x in (antes, agora))
    return (antes == agora
            and atual.multiplicador == novo.multiplicador)


def _canonico(v):
    """Os números arredondados a 1e-6 (resíduos de ponto flutuante entre elementos iguais não diferenciam)."""
    if isinstance(v, float):
        return round(v, 6) + 0.0
    if isinstance(v, dict):
        return {k: _canonico(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_canonico(x) for x in v]
    return v


def assinatura_documento(doc, nome: str = "", outros_nomes=()) -> str:
    """O desenho do documento sem os ids (nem os `*_id` da aplicação), com os objetos em qualquer ordem, os números
    arredondados a 1e-6, o nome do elemento trocado por «#» e os
    `outros_nomes` (os dos apoios, por exemplo) por «@» (contrato do detalhador, item 9): dois elementos com a mesma
    assinatura saem no mesmo detalhe. Os nomes são trocados só como palavra inteira («V1» não mexe em «V12»)."""
    d = dd.para_dict(doc)
    partes = {c: _canonico(_sem_ids(d[c])) for c in CAMPOS_DO_DESENHO if c not in ("aplicacao", "multiplicador")}
    partes["objetos"] = sorted(repr(o) for o in partes["objetos"])     # a ordem de desenho não diferencia
    aplicacao = {k: v for k, v in _aplicacao_sem_objetos(doc).items() if not k.endswith("_id")}   # viga_id etc.
    conteudo = repr([partes, _canonico(aplicacao)])
    trocas = [(nome, "#")] if nome else []
    trocas += [(n, "@") for n in sorted(set(outros_nomes) - {nome, ""}, key=len, reverse=True)]
    for n, marca in trocas:
        conteudo = re.sub(rf"(?<![\w]){re.escape(n)}(?![\w])", marca, conteudo)
    return conteudo


def ids_unicos(doc) -> int:
    """10/12/2026 (OBRA-7, 03-TOPO-FUND2 «Armadura positiva»): um objeto repetido no documento (a mesma peça posta duas
    vezes, com o mesmo id) faz a validação recusar o comando INTEIRO do detalhamento, e nenhum detalhe do edifício
    entrava no projeto (vigas, lajes e pilares sem folha). A segunda ocorrência ganha uma cópia com id novo (o desenho
    não muda; os papéis da aplicação continuam no primeiro). Devolve quantos ids foram trocados."""
    vistos, trocados = set(), 0
    for k, o in enumerate(doc.objetos):
        if o.id in vistos:
            novo = copy.copy(o)
            novo.id = dd._novo_id()
            doc.objetos[k] = novo
            trocados += 1
            o = novo
        vistos.add(o.id)
    if trocados and isinstance(doc.aplicacao, dict) and isinstance(doc.aplicacao.get("objetos"), list):
        doc.aplicacao = {**doc.aplicacao, "objetos": [o.id for o in doc.objetos]
                         if len(doc.aplicacao["objetos"]) == len(doc.objetos) else doc.aplicacao["objetos"]}
    return trocados


def _copia(x):
    """O mesmo que `copy.deepcopy`, em um terço do tempo (MT.1): um galpão tem perto de cem desenhos com milhares de objetos."""
    return pickle.loads(pickle.dumps(x, pickle.HIGHEST_PROTOCOL))


def detalhar(projeto, edificio, tipos=PADRAO, docs=None, avisos=None, pilares=None, sapatas=None,
             blocos=None, grelhas=None, muros=None, cortinas=None, pavimentos=None, forcar: bool = False,
             radiers=None) -> Resultado:
    """A diferença que põe no edifício os detalhes de `tipos` (ou os `docs` já gerados, para os testes), pela regra do
    cabeçalho. Diferença vazia quando nada muda. `pavimentos` (ids): só os detalhes desses pavimentos são gerados e
    comparados (os outros ficam como estão); os pilares, os que passam por eles (G.9).
    `forcar`: o detalhe editado ou verificado também é refeito pelo cálculo
    («Gerar elevação e detalhamento dos cabos» sem preservar as edições, 11/12/2026)."""
    if any(t not in TIPOS for t in tipos):
        raise ValueError(f"tipo de detalhamento desconhecido: {[t for t in tipos if t not in TIPOS]}")
    if docs is None and "metalicas" in tipos:
        from estructo.aplicacoes import metalica_desenho as md
        m = md.com_as_marcas_dos_perfis(edificio, getattr(projeto, "criterios", None) or ())
        if m.edificio is not edificio:               # AS.2w: o desenho do perfil que trocou de marca troca de nome antes
            return m.juntar(detalhar(projeto, m.edificio, tipos, docs, avisos, pilares, sapatas, blocos, grelhas, muros, cortinas, pavimentos, forcar, radiers))
    if docs is None:
        docs, avisos = gerar(projeto, edificio, tipos, pilares, sapatas, blocos, grelhas, muros, cortinas=cortinas,
                             pavimentos=pavimentos, radiers=radiers)
    res = Resultado(cm.Diferenca(), avisos=list(avisos or []))
    for novo in docs:
        if ids_unicos(novo):
            res.avisos.append(f"{novo.nome}: objeto repetido no desenho; a cópia ganhou outro identificador")
    existentes = {}
    no_escopo = _no_escopo(edificio, pavimentos, tipos)
    for d in edificio.documentos:
        if _da_aplicacao(d) and no_escopo(d):
            if chave(d) in existentes:
                res.avisos.append(f"{d.nome}: dois detalhes com o mesmo nome no mesmo lugar; só o último é comparado")
            existentes[chave(d)] = d
    criados, alterados, vistos = [], [], set()
    n = len(edificio.documentos)
    from estructo.tqs.forma_importada import forma_mudou
    pendentes, travados = _pendentes_tqs(edificio, docs, existentes, forma_mudou)
    for novo in docs:
        k = chave(novo)
        vistos.add(k)
        atual = existentes.get(k)
        if atual is None:
            if id(novo) in pendentes:
                # T.9 (R15): detalhe novo com a armadura do TQS e a fôrma alterada (grupo de iguais que se dividiu,
                # detalhe apagado) não é criado sem a confirmação: fica pendente, com os outros do grupo antigo
                res.pendentes_tqs.append(novo)
                res.forma_tqs_alterada[novo.id] = novo.nome
                continue
            obj = _copia(novo)
            obj.verificacao, obj.desatualizado = vf.GERADA, False
            criados.append(cm.Entrada(obj.id, "DocumentoDesenho", "", n + len(criados), obj))
            res.novos.append(obj.nome)
            continue
        mudou_forma = forma_mudou(edificio, atual)
        if not mudou_forma and not forcar and _otimizada_fica(atual, novo):
            res.iguais.append(atual.nome)         # PG.34: a planta de lajes otimizada não volta ao arranjo rápido
            continue
        # MET.30b e 30c: o desenho de peça metálica de antes ganha as projeções, para criar vistas no editor, e os dados que as tags leem; o do pilar, as peças e as barras do corte de cada lance (T.7b, T.7g)
        sem_projecoes = any(c in (novo.aplicacao or {}) and c not in (atual.aplicacao or {}) for c in ("projecoes", "dados_das_pecas", "pecas_dos_lances", "barras_do_corte", "trechos"))
        refazer = not mudou_forma and (forcar or atual.verificacao == vf.GERADA) and (sem_projecoes or not mesmo_desenho(atual, novo))
        if mudou_forma:
            # T.9 (PLANEJAMENTO 13.8, R15): a armadura do TQS não vai sozinha para a fôrma nova; o detalhe fica como
            # está, marcado ⚠, até o engenheiro confirmar (manter) ou liberar a armadura do TQS
            depois = _copia(atual)
            depois.desatualizado = True
            res.forma_tqs_alterada[atual.id] = atual.nome
        elif refazer:
            depois = _copia(atual)
            for c in CAMPOS_DO_DESENHO:
                setattr(depois, c, _copia(getattr(novo, c)))
            depois.nome = novo.nome
            depois.desatualizado = False
            if forcar:
                depois.verificacao = vf.GERADA
            res.refeitos.append(atual.nome)
            if vf.folhas_emitidas_com(edificio, atual.id):
                res.refeitos_emitidos[atual.id] = atual.nome
        else:
            desatualizado = atual.verificacao != vf.GERADA and not mesmo_calculo(atual, novo)
            (res.desatualizados if desatualizado else res.iguais).append(atual.nome)
            if desatualizado == atual.desatualizado:
                # IU.F20 (06/12/2026): o detalhe fica como está (a mesma marca ⚠); a cópia inteira do documento
                # sairia igual ao atual e não entraria na diferença
                continue
            depois = _copia(atual)
            depois.desatualizado = desatualizado
        if depois != atual:
            alterados.append(cm.Entrada(atual.id, "DocumentoDesenho", "", antes=_copia(atual), depois=depois))
    _avisar_estribos_nas_duas_plantas(existentes, docs, alterados, res)
    pedidos = set().union(*(DETALHES_DO_TIPO[t] for t in tipos))
    criaveis = [d for d in docs if id(d) not in pendentes]      # T.9: o grupo antigo fica enquanto o novo está pendente
    from estructo.modelo.invalidacao import folhas_esperando_detalhe
    folhas = {f.id for f in folhas_esperando_detalhe(edificio)}
    esperando = {v.documento_id for v in edificio.vistas_folha if v.folha_id in folhas}
    apagados = []
    sem_detalhe = _estacas_sem_detalhe(edificio, docs)
    for k, d in existentes.items():
        if k in travados and k not in vistos:      # T.9: o grupo antigo de um pendente fica, marcado ⚠
            res.forma_tqs_alterada[d.id] = d.nome
            if not d.desatualizado:
                depois = _copia(d)
                depois.desatualizado = True
                alterados.append(cm.Entrada(d.id, "DocumentoDesenho", "", antes=_copia(d), depois=depois))
            continue
        if k not in vistos and (k[0], k[1]) in pedidos:
            # T.7: o detalhe do TQS levado ao editor não sai pelo cálculo (trava de cálculo); fica sem elemento
            if not getattr(d, "tqs_editor", None) and _dividido(k, criaveis) and (k[1] != "tubulao" or d.verificacao == vf.GERADA):
                res.divididos.append(d.nome)
                apagados += _entradas_apagar(edificio, d)
            elif d.verificacao == vf.GERADA and _trocado_com_impossivel(k, d, criaveis):
                # «IMPOSSÍVEL DIMENSIONAR» (07/12/2026): o pilar dividido em trechos («P1 Lances 1 - 6») que passa a
                # impossível («P1»), ou o contrário: os detalhes gerados antes do elemento saem
                res.divididos.append(d.nome)
                apagados += _entradas_apagar(edificio, d)
            elif _outras_estacas(d, sem_detalhe) or (k[1] == "tubulao" and _dividido(k, criaveis)) or _lances_em_outro(d, criaveis) \
                    or _planta_ampliada_refeita(d, criaveis):
                if d.verificacao == vf.GERADA:
                    res.divididos.append(d.nome)
                    apagados += _entradas_apagar(edificio, d)
                else:
                    res.desatualizados.append(d.nome)
                    res.avisos.append(f"{d.nome}: editado ou verificado; os elementos dele agora estão nos outros detalhes, apague-o para não contar o "
                                      "aço duas vezes")
                    if not d.desatualizado:
                        depois = _copia(d)
                        depois.desatualizado = True
                        alterados.append(cm.Entrada(d.id, "DocumentoDesenho", "", antes=_copia(d), depois=depois))
            elif _montagem_em_outras_etapas(d, docs, edificio):
                if d.verificacao == vf.GERADA:
                    res.divididos.append(d.nome)
                    apagados += _entradas_apagar(edificio, d)
                else:
                    res.desatualizados.append(d.nome)
                    res.avisos.append(f"{d.nome}: editada ou verificada; as etapas mudaram e as peças dela agora estão em outras plantas, apague-a")
                    if not d.desatualizado:
                        depois = _copia(d)
                        depois.desatualizado = True
                        alterados.append(cm.Entrada(d.id, "DocumentoDesenho", "", antes=_copia(d), depois=depois))
            elif _cisalhamento_sem_estribos(d, docs):
                res.avisos.append(f"{d.nome}: {'nenhuma barra complementar é mais necessária' if d.aplicacao['face'] == 'complementar' else 'nenhum estribo é mais necessário'}; "
                                  "a planta saiu do projeto")
                apagados += _entradas_apagar(edificio, d)
            else:
                res.sem_elemento.append(d.nome)
                if d.id in esperando and not d.desatualizado:
                    # SF.7: a fôrma mudou e o cálculo não deu o detalhe novo: o da folha é da fôrma antiga, marcado ⚠
                    depois = _copia(d)
                    depois.desatualizado = True
                    alterados.append(cm.Entrada(d.id, "DocumentoDesenho", "", antes=_copia(d), depois=depois))
    _avisar_lajes_nas_duas_plantas(existentes, docs, alterados, apagados, res)
    res.diferenca = cm.Diferenca(cm.DETALHAR_ELEMENTOS, edificio.id, criados=tuple(criados), alterados=tuple(alterados),
                                 apagados=tuple(apagados))
    from estructo.aplicacoes import metalica_escala as ms
    res.diferenca = ms.vistas_junto(edificio, res.diferenca, getattr(projeto, "criterios_pranchas", None))
    return res


def _estacas_sem_detalhe(edificio, docs) -> set[str] | None:
    """SE.8b: os diâmetros (cm, como no nome do detalhe) com alguma estaca do edifício fora dos detalhes gerados agora, porque o cálculo dela
    falhou. None: não foi gerado nenhum detalhe de estaca."""
    from estructo.desenho.locacao_estacas import blocos_com_estacas, e_detalhe_de_estaca, numeros_das_estacas
    novos = [d for d in docs if e_detalhe_de_estaca(d)]
    if not novos:
        return None
    com = {n for d in novos for n in d.aplicacao.get("numeros", ())}
    numeros = numeros_das_estacas(edificio)
    return {f"{e.diametro * 100:g}" for _p, b in blocos_com_estacas(edificio) for i, e in enumerate(b.estacas) if numeros[(b.id, i)] not in com}


def _outras_estacas(doc, sem_detalhe: set[str] | None) -> bool:
    """SE.8b: o detalhe das estacas dos blocos sem correspondente («Estacas Ø40») quando todas as estacas desse diâmetro saíram agora em outros
    («Ø40A», «Ø40B»), ou não há mais nenhuma. Se o cálculo de alguma falhou, o detalhe antigo fica."""
    from estructo.desenho.locacao_estacas import e_detalhe_de_estaca
    if sem_detalhe is None or not e_detalhe_de_estaca(doc):
        return False
    diametro = re.match(r"Estacas Ø(\d+(?:[.,]\d+)?)", doc.nome)
    return diametro[1].replace(",", ".") not in sem_detalhe if diametro else not sem_detalhe


def _lances_do_detalhe(doc) -> set[str]:
    """Os ids das escadas do detalhe: um, ou os dois lances do conjunto com o patamar (VI.10e8)."""
    a = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    if doc.tipo != "armadura_escada":
        return set()
    return set((a.get("conjunto") or {}).get("lances") or [i for i in (a.get("escada_id") or a.get("elemento_id"),) if i])


def _lances_em_outro(doc, docs) -> bool:
    """VI.10e8: os lances do detalhe sem correspondente saem agora no detalhe do conjunto com o patamar, ou, se ele era o do conjunto, cada
    um no seu."""
    lances = _lances_do_detalhe(doc)
    novos = [d for d in docs if _lances_do_detalhe(d) & lances]
    return bool(lances) and any((d.aplicacao or {}).get("conjunto") for d in (doc, *novos)) and \
        lances <= set().union(*map(_lances_do_detalhe, novos))


def _montagem_em_outras_etapas(doc, docs, edificio) -> bool:
    """D-4544: a planta de montagem de um pavimento cujas peças, as que ainda existem, saíram agora em plantas de outras etapas ou repetições."""
    def pecas(d) -> set:
        a = d.aplicacao or {}
        return set(a.get("lajes") or a.get("elementos") or ())
    tipo = (doc.aplicacao or {}).get("tipo")
    novas = [d for d in docs if d.pavimento_id == doc.pavimento_id and (d.aplicacao or {}).get("tipo") == tipo]
    if tipo not in ("montagem_vigotas", "montagem_paineis_pi", "montagem_alveolares", "montagem_pecas") or not novas:
        return False
    existem = {x.id for x in (*edificio.pilares, *(x for p in edificio.pavimentos for x in (*p.vigas, *p.lajes)))}
    return pecas(doc) & existem <= set().union(*map(pecas, novas))


def _cisalhamento_sem_estribos(doc, docs) -> bool:
    """D-2615 e D-3102: a planta de cisalhamento ou a positiva complementar gerada (não editada nem verificada) de um pavimento cujas
    plantas de lajes saíram agora sem ela: o cálculo não pede mais essas barras."""
    from estructo.aplicacoes import laje_desenho as ld
    if (doc.aplicacao or {}).get("face") not in (ld.CISALHAMENTO, ld.COMPLEMENTAR) or doc.verificacao != vf.GERADA:
        return False
    return any(d.pavimento_id == doc.pavimento_id and (d.aplicacao or {}).get("tipo") == ld.TIPO for d in docs)


def _planta_ampliada_refeita(doc, docs) -> bool:
    """D-3101: a planta à parte cujas lajes saíram agora em outra planta do pavimento: ficar com as
    duas contaria o aço delas duas vezes."""
    from estructo.aplicacoes import laje_desenho as ld
    a = doc.aplicacao or {}
    if ld.AMPLIADA not in a:
        return False
    return any(d.pavimento_id == doc.pavimento_id and set(a["lajes"]) & set((d.aplicacao or {}).get("lajes") or ()) for d in docs
               if (d.aplicacao or {}).get("tipo") == ld.TIPO)


def _avisar_estribos_nas_duas_plantas(existentes: dict, docs, alterados, res) -> None:
    """D-2615: a planta positiva de antes, editada ou verificada, fica como está e ainda traz os estribos, que saem também
    na planta de cisalhamento. O aviso diz para refazê-la, senão a relação de aço conta os estribos duas vezes."""
    from estructo.aplicacoes import laje_desenho as ld
    depois = {e.id: e.depois for e in alterados}
    com = {d.pavimento_id for d in docs if isinstance(d.aplicacao, dict) and d.aplicacao.get("face") == ld.CISALHAMENTO}
    for d in existentes.values():
        d = depois.get(d.id, d)
        if d.pavimento_id in com and ld.leva_estribos(d):
            res.avisos.append(f"{d.nome}: ainda traz os estribos, que agora estão também na planta de cisalhamento; refaça "
                              "esta planta pelo cálculo para não contar os estribos duas vezes")


def _avisar_lajes_nas_duas_plantas(existentes: dict, docs, alterados, apagados, res) -> None:
    """D-3101: a planta do pavimento editada ou verificada fica como está, com as lajes que agora saem também na planta à parte."""
    from estructo.aplicacoes import laje_desenho as ld
    depois = {e.id: e.depois for e in alterados}
    fora = {e.id for e in apagados}
    partes = [d for d in docs if ld.AMPLIADA in (d.aplicacao or {})]
    for d in existentes.values():
        d = depois.get(d.id, d)
        a = d.aplicacao if isinstance(d.aplicacao, dict) else {}
        if d.id in fora or a.get("tipo") != ld.TIPO or ld.AMPLIADA in a:
            continue
        for p in partes:
            if p.pavimento_id == d.pavimento_id and p.aplicacao["face"] == a.get("face") and set(p.aplicacao["lajes"]) & set(a.get("lajes") or ()):
                res.avisos.append(f"{d.nome}: ainda traz as lajes {p.aplicacao[ld.AMPLIADA]}, que agora estão também na planta à parte; refaça "
                                  "esta planta pelo cálculo para não contar o aço delas duas vezes")


def _nomes(k) -> set:
    return set(k[3].split(" ")[0].split("="))


def _pendentes_tqs(edificio, docs, existentes, forma_mudou) -> tuple[set, set]:
    """T.9: (ids dos documentos novos que ficam pendentes, chaves dos detalhes antigos travados). Pendente: o detalhe
    novo com armadura do TQS e fôrma alterada; e, se ele veio de um grupo antigo de iguais («B1=B4» → «B1», «B4»), o
    grupo antigo fica (travado, marcado ⚠) e os outros detalhes novos que saíram dele também ficam pendentes, para o
    mesmo elemento não sair detalhado duas vezes."""
    chaves_novas = {chave(d) for d in docs}
    novos = [d for d in docs if chave(d) not in existentes]
    pendentes = {id(d) for d in novos if forma_mudou(edificio, d)}
    antigos = [k for k in existentes if k not in chaves_novas]
    travados: set = set()
    mudou = True
    while mudou:
        mudou = False
        for d in novos:
            if id(d) not in pendentes:
                continue
            kd = chave(d)
            for k in antigos:
                if k not in travados and k[:3] == kd[:3] and _nomes(k) & _nomes(kd):
                    travados.add(k)
                    mudou = True
        for d in novos:
            kd = chave(d)
            if id(d) not in pendentes and any(k[:3] == kd[:3] and _nomes(k) & _nomes(kd) for k in travados):
                pendentes.add(id(d))
                mudou = True
    return pendentes, travados


def _dividido(k, docs) -> bool:
    """O detalhe «B1=B3» cujos elementos agora saem em outros detalhes do mesmo tipo e lugar (D-391: o antigo sai)."""
    nomes = k[3].split("=")
    if len(nomes) < 2:
        if k[1] != "tubulao" or not k[3]:                       # SE.6c: o «T1» que passa a sair em «T1=T2» também contaria duas vezes
            return False
    agora = {n for d in docs if chave(d)[:3] == k[:3] for n in d.nome.split("=")}
    return set(nomes) <= agora


def _trocado_com_impossivel(k, doc, docs) -> bool:
    """O detalhe `doc` (chave `k`, sem correspondente agora) é do mesmo elemento (o nome antes do primeiro espaço, no
    mesmo tipo de documento e lugar) de um detalhe novo, e um dos dois é o «IMPOSSÍVEL DIMENSIONAR»."""
    from estructo.aplicacoes.impossivel_dimensionar import eh_impossivel
    base = k[3].split(" ")[0]
    for d in docs:
        kd = chave(d)
        if (kd[0], kd[2]) == (k[0], k[2]) and kd[3].split(" ")[0] == base and (eh_impossivel(d) or eh_impossivel(doc)):
            return True
        # ID.2: as peças do detalhe armado de outro tipo de documento (as plantas do fundo da piscina, as longarinas e
        # os típicos da cortina) saem quando o elemento (mesmo nome, mesma aplicação, mesmo lugar) fica impossível
        if eh_impossivel(d) and kd[2] == k[2] and kd[1] == k[1] in ("piscina", "cortina") and \
                kd[3].split(" ")[0].split("-T")[0] == base.split("-T")[0]:
            return True
    return False


def _entradas_apagar(edificio, doc) -> list:
    """O documento e as vistas dele nas folhas (a folha emitida passa a «Atualizar» pela invalidação)."""
    entradas = [cm.Entrada(v.id, "VistaFolha", "", k, v) for k, v in enumerate(edificio.vistas_folha)
                if v.documento_id == doc.id]
    k = next(i for i, d in enumerate(edificio.documentos) if d.id == doc.id)
    return entradas + [cm.Entrada(doc.id, "DocumentoDesenho", "", k, doc)]


def sem_refazer(res: Resultado, ids) -> Resultado:
    """O resultado sem refazer os detalhes `ids` (o engenheiro recusou refazer na folha emitida): eles ficam como estão,
    com a marca ⚠ (o cálculo mudou)."""
    ids = set(ids)
    alterados = []
    for e in res.diferenca.alterados:
        if e.tipo == "VistaFolha" and e.antes.documento_id in ids:      # MET.28b: a vista segue o desenho, que não mudou
            continue
        if e.id in ids:
            depois = copy.deepcopy(e.antes)
            depois.desatualizado = True
            if depois != e.antes:
                alterados.append(cm.Entrada(e.id, e.tipo, e.pavimento_id, antes=e.antes, depois=depois))
        else:
            alterados.append(e)
    nomes = {res.refeitos_emitidos[i] for i in ids if i in res.refeitos_emitidos}
    novo = copy.copy(res)
    novo.refeitos = [n for n in res.refeitos if n not in nomes]
    novo.desatualizados = res.desatualizados + sorted(nomes)
    novo.refeitos_emitidos = {i: n for i, n in res.refeitos_emitidos.items() if i not in ids}
    d = res.diferenca
    novo.diferenca = cm.Diferenca(d.descricao, d.edificio_id, criados=d.criados, alterados=tuple(alterados),
                                  apagados=d.apagados)
    return novo


def refazer_pelo_calculo(projeto, edificio, documento_id: str, grelhas=None) -> cm.Diferenca:
    """«Refazer pelo cálculo» (D-391): o detalhe volta a ser o do cálculo de agora, «Gerada», sem a marca; a edição
    feita nele se perde (a janela confirma antes). `grelhas`: as já resolvidas ({id do pavimento: grelha})."""
    doc = next((d for d in edificio.documentos if d.id == documento_id), None)
    if doc is None or not _da_aplicacao(doc):
        raise cm.ComandoRecusado("o detalhe não é de uma aplicação do Detalhar elementos")
    from estructo.tqs.forma_importada import forma_mudou
    if forma_mudou(edificio, doc):          # T.9 (R15): a armadura do TQS não vai para a fôrma nova sem confirmação
        raise cm.ComandoRecusado(f"{doc.nome}: a fôrma mudou depois da importação do TQS; confirme «Manter a armadura "
                                 "do TQS na fôrma nova» ou use «Liberar armadura do TQS» antes de refazer")
    tipos = [t for t, kinds in DETALHES_DO_TIPO.items() if chave(doc)[:2] in kinds]
    if not tipos:
        raise cm.ComandoRecusado(f"{doc.nome}: tipo de detalhe que o Detalhar elementos não refaz")
    # só o pavimento do detalhe, sem as flechas (antes `gerar` refazia as grelhas de todas as plantas com o ELS
    # não linear: 352 s no edifício-exemplo para refazer uma viga; revisão do editor, 27/11/2026)
    pavimentos = frozenset({doc.pavimento_id}) if doc.pavimento_id else None
    # e, nos pilares (folha do edifício), só o pilar ou o grupo do detalhe: 1,5 s → 0,2 s no exemplo
    docs, _ = gerar(projeto, edificio, tipos, grelhas=grelhas, pavimentos=pavimentos, detalhe=doc.nome)
    novo = next((d for d in docs if chave(d) == chave(doc)), None)
    if novo is None:
        raise cm.ComandoRecusado(f"{doc.nome}: o cálculo de agora não gera este detalhe (elemento apagado ou grupo "
                                 "de iguais mudou); use Detalhar elementos")
    depois = copy.deepcopy(doc)
    for c in CAMPOS_DO_DESENHO:
        setattr(depois, c, copy.deepcopy(getattr(novo, c)))
    depois.verificacao, depois.desatualizado = vf.GERADA, False
    depois.tqs_editor = {}                      # T.7: refeito pelo cálculo, deixa de ser o detalhe do TQS no editor
    depois.armadura_tekla = {}                  # TK.4c: idem, das barras que vieram do Tekla
    from estructo.aplicacoes import metalica_escala as ms
    return ms.vistas_junto(edificio, cm.Diferenca(
        f"Refazer {doc.nome} pelo cálculo", edificio.id,
        alterados=(cm.Entrada(doc.id, "DocumentoDesenho", "", antes=copy.deepcopy(doc), depois=depois),)), getattr(projeto, "criterios_pranchas", None))


def _sem_marca_rapida(doc):
    """Cópia rasa do documento sem a marca de textos rápidos na aplicação (PG.34)."""
    from estructo.aplicacoes import laje_desenho as ld
    outro = copy.copy(doc)
    outro.aplicacao = {k: v for k, v in doc.aplicacao.items() if k != ld.TEXTOS_RAPIDOS}
    return outro


def _otimizada_fica(atual, novo) -> bool:
    """PG.34: a planta de lajes já otimizada (sem a marca de textos rápidos) diante da nova do processamento global
    (com a marca) e do mesmo cálculo fica como está: só os textos mudariam, para pior."""
    from estructo.aplicacoes import laje_desenho as ld
    if not (ld.tem_textos_rapidos(novo) and not ld.tem_textos_rapidos(atual) and _da_aplicacao(atual)
            and atual.aplicacao.get("tipo") == ld.TIPO and atual.multiplicador == novo.multiplicador):
        return False
    if ld.leva_estribos(atual) and not ld.leva_estribos(novo):      # D-2615: os estribos passaram para a planta deles
        return False
    return _calculo_pela_ordem(atual) == _calculo_pela_ordem(_sem_marca_rapida(novo))


def _calculo_pela_ordem(doc, dados: dict | None = None) -> dict:
    """Os dados da aplicação (`_aplicacao_sem_objetos`) com os dicionários indexados pelos ids dos objetos (papéis e
    distribuição 3D das lajes, que cada geração sorteia de novo) indexados pela posição do objeto no documento.
    G.9: sem isso a planta de lajes saía «refeita» (e a editada ou verificada, ⚠) a cada processamento do mesmo modelo.
    `dados`: como em `_aplicacao_sem_objetos`."""
    ordem = {o.id: k for k, o in enumerate(doc.objetos)}
    a = _aplicacao_sem_objetos(doc, dados)
    return {k: ({ordem[i]: x for i, x in v.items()} if isinstance(v, dict) and v and all(i in ordem for i in v)
                else v) for k, v in a.items()}


def plantas_de_lajes_rapidas(edificio) -> list:
    """As plantas de lajes do edifício que saíram do processamento global sem o arranjo fino dos textos (PG.34)."""
    from estructo.aplicacoes import laje_desenho as ld
    return [d for d in edificio.documentos if ld.tem_textos_rapidos(d)]


def _textos_por_pavimento(edificio, documento_ids=None) -> tuple:
    """(Resultado com os avisos, {id do pavimento: plantas a refazer}) do «Otimizar textos das lajes»."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.tqs.forma_importada import forma_mudou
    alvo = [d for d in edificio.documentos if ld.tem_textos_rapidos(d)
            and (documento_ids is None or d.id in documento_ids)]
    res = Resultado(cm.Diferenca(), avisos=[])
    por_pav: dict = {}
    for d in alvo:
        if d.verificacao != vf.GERADA:
            res.avisos.append(f"{d.nome}: editada à mão; não otimizada (use «Refazer pelo cálculo» antes)")
            continue
        if forma_mudou(edificio, d):
            res.forma_tqs_alterada[d.id] = d.nome      # T.9: como no Detalhar elementos, fica como está
            continue
        por_pav.setdefault(d.pavimento_id, []).append(d)
    return res, por_pav


def encomendar_textos(projeto, edificio, documento_ids=None, grelhas=None, processos: int = 1):
    """GD.6/GD.10 (14/12/2026): os processos de trabalho com as plantas de lajes de cada pavimento já encomendadas
    (com as grelhas, `processos` > 1 e mais de um pavimento; senão nada): um `ExitStack` a passar ao
    `otimizar_textos_lajes(encomendados=)`, que o fecha. Quem encomenda antes pode fazer outra coisa enquanto os
    processos trabalham (o «Gerar detalhamento» monta as folhas de fôrmas), desde que não mude o edifício."""
    from contextlib import ExitStack

    from estructo.aplicacoes import laje_desenho as ld
    _res, por_pav = _textos_por_pavimento(edificio, documento_ids)
    pilha = ExitStack()
    com_grelha = {k: g for k, g in (grelhas or {}).items() if k in por_pav and g is not None}
    if processos > 1 and len(com_grelha) > 1:
        from concurrent.futures import ProcessPoolExecutor

        from estructo.processos_trabalho import limitar_fios_de_algebra
        from estructo.vigas import processamento as pv
        from estructo.lajes import do_portico as das_lajes
        from estructo.puncao import do_portico
        limitar_fios_de_algebra()
        do_portico.garantir(projeto, edificio)             # D-2739: uma vez aqui, e não em cada processo
        das_lajes.garantir(projeto, edificio)              # D-3944
        inicio, args = pv.iniciadores(projeto, pilha)      # GD.10b: o projeto em pickle uma vez só
        ex = pilha.enter_context(ProcessPoolExecutor(min(processos, len(com_grelha)), initializer=inicio,
                                                     initargs=args))
        with ld.textos_rapidos(False):
            pilha.enter_context(ld.encomendadas(ld.encomendar(edificio, com_grelha, ex)))
        pilha.executor = ex          # GD.10: quem encomendou pode pôr outra conta nos mesmos processos (os cabos)
    return pilha


def otimizar_textos_lajes(projeto, edificio, documento_ids=None, aviso=None, grelhas=None,
                          processos: int = 1, enquanto=None, encomendados=None) -> Resultado:
    """«Otimizar textos das lajes» (PG.34, Eng. Rodrigo, 11/12/2026): as plantas de lajes escolhidas (todas as que
    saíram rápidas, sem `documento_ids`) refeitas pelo cálculo com o arranjo fino dos textos, o desenho de sempre;
    um pavimento por vez, as duas faces juntas. A planta editada à mão não é refeita (a edição se perderia): fica
    como está, com aviso. `aviso(feitos, total, texto)`: andamento. `grelhas` (GD.5): {id do pavimento: grelha
    resolvida} do último global, com o modelo igual ao de agora; o pavimento que falta resolve a sua, como antes.
    `processos` > 1 (GD.6, 14/12/2026): com as grelhas, os pavimentos saem em paralelo em processos de trabalho (a
    mesma conta das encomendas do global, PG.27), postos aqui na mesma ordem. `enquanto()` (GD.8): chamada logo
    depois das encomendas, enquanto os processos trabalham (o «Gerar detalhamento» calcula os cabos nesse tempo); ela
    não pode mudar o edifício. `encomendados` (GD.10): os de `encomendar_textos`, feitos antes por quem chama, com o
    edifício igual; fechados aqui."""
    from estructo.aplicacoes import laje_desenho as ld
    res, por_pav = _textos_por_pavimento(edificio, documento_ids)
    alterados = []
    pilha = encomendados if encomendados is not None else \
        encomendar_textos(projeto, edificio, documento_ids, grelhas, processos)
    with pilha:
        if enquanto is not None:
            enquanto()
        for k, (pav_id, docs_pav) in enumerate(por_pav.items()):
            if aviso is not None:
                aviso(k, len(por_pav), f"Otimizando os textos: {docs_pav[0].nome.split(' - ')[0]}")
            with ld.textos_rapidos(False):
                novos, avisos = gerar(projeto, edificio, ("lajes",), pavimentos=frozenset({pav_id}), grelhas=grelhas)
            _trocar_pelo_otimizado(edificio, docs_pav, novos, avisos, res, alterados)
    if aviso is not None:
        aviso(len(por_pav), len(por_pav), "Textos otimizados")
    res.diferenca = cm.Diferenca("Otimizar textos das lajes", edificio.id, alterados=tuple(alterados))
    return res


def _trocar_pelo_otimizado(edificio, docs_pav, novos, avisos, res, alterados) -> None:
    """As plantas `docs_pav` de um pavimento com o desenho das refeitas (`novos`), em `alterados`."""
    res.avisos += avisos
    por_chave = {chave(n): n for n in novos}
    for d in docs_pav:
        novo = por_chave.get(chave(d))
        if novo is None:
            res.sem_elemento.append(d.nome)
            continue
        depois = copy.deepcopy(d)
        for c in CAMPOS_DO_DESENHO:
            setattr(depois, c, copy.deepcopy(getattr(novo, c)))
        depois.desatualizado = False
        alterados.append(cm.Entrada(d.id, "DocumentoDesenho", "", antes=copy.deepcopy(d), depois=depois))
        res.refeitos.append(d.nome)
        if vf.folhas_emitidas_com(edificio, d.id):
            res.refeitos_emitidos[d.id] = d.nome


def _da_aplicacao(doc) -> bool:
    return isinstance(doc.aplicacao, dict) and bool(doc.aplicacao.get("tipo"))
