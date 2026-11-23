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
from dataclasses import asdict, dataclass, field, replace

from estructo.desenho import documento as dd
from estructo.desenho import verificacao as vf
from estructo.modelo import comandos as cm

TIPOS = ("pilares", "blocos", "sapatas", "muros", "escadas", "vigas", "lajes", "puncao")
# o padrão das chamadas sem `tipos` não processa as grelhas (fatia 1, 17/11/2026): as vigas pedem o cálculo do
# pavimento e entram quando escolhidas (a janela «Detalhar elementos» mostra todas marcadas)
PADRAO = ("pilares", "blocos", "sapatas", "escadas")
ROTULOS = {"pilares": "Pilares", "blocos": "Blocos de coroamento", "sapatas": "Sapatas e vigas alavanca",
           "muros": "Muros de arrimo (MuroCalc)", "escadas": "Escadas lisas", "vigas": "Vigas (esforços da grelha do pavimento)",
           "lajes": "Lajes maciças e treliçadas (esforços da grelha do pavimento)",
           "puncao": "Punção em lajes lisas (PunçãoCalc, esforços da grelha do pavimento)"}
CAMPOS_DO_DESENHO = ("escala", "niveis", "objetos", "aplicacao", "multiplicador")
# os detalhes que cada tipo gera: (tipo do documento, tipo da aplicação)
# o pilar no modelo DET-PILARES gera também «pilar_lance»: os lances isolados e os trechos de prumada depois do 1º
DETALHES_DO_TIPO = {"pilares": {("armadura_pilar", "pilar"), ("armadura_pilar", "pilar_lance")},
                    "blocos": {("armadura_fundacao", "bloco"), ("armadura_fundacao", "estaca")},
                    "sapatas": {("armadura_fundacao", "sapata"), ("armadura_fundacao", "alavanca")},
                    "muros": {("armadura_fundacao", "muro")},
                    "escadas": {("armadura_escada", "escada")},
                    "vigas": {("armadura_viga", "viga")},
                    "lajes": {("armadura_laje", "laje")},
                    "puncao": {("puncao", "puncao")}}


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

    def resumo(self) -> str:
        partes = [f"{len(self.novos)} novo(s)", f"{len(self.refeitos)} refeito(s)", f"{len(self.iguais)} sem mudança"]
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
          andamento=None) -> tuple[list, list[str]]:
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
    antes de cada tipo (janela de andamento; a exceção dele, o cancelamento, interrompe)."""
    docs, avisos = [], []
    for k, tipo in enumerate(tipos):
        if tipo not in TIPOS:
            raise ValueError(f"tipo de detalhamento desconhecido: {tipo}")
        if andamento is not None:
            andamento(tipo, k, len(tipos))
        feitos, av = (_pilares(projeto, edificio, pilares) if tipo == "pilares"
                      else _sapatas(projeto, edificio, sapatas) if tipo == "sapatas"
                      else _blocos(projeto, edificio, blocos) if tipo == "blocos"
                      else _muros(projeto, edificio, muros) if tipo == "muros"
                      else _GERADORES[tipo](projeto, edificio, grelhas) if tipo in ("vigas", "lajes", "puncao")
                      else _GERADORES[tipo](projeto, edificio))
        docs += feitos
        avisos += [f"{ROTULOS[tipo]}: {a}" for a in av]
    return docs, avisos


def _pilares(projeto, edificio, proc=None):
    from estructo import criterios as cr
    from estructo.aplicacoes import pilares_do_modelo as pm
    traspasse = cr.valor_efetivo("pilares_estribos_traspasse", getattr(projeto, "criterios", ()) or (), edificio.norma,
                                 edificio=edificio.id).valor                     # D-356
    # com o processamento (fatia de pilares): a armação dimensionada e os critérios do detalhamento (modelo, posição
    # do estribo, escalas); sem ele, a armação de partida (D-353)
    res, esf = (proc.resultados, proc.esforcos) if proc is not None else (None, None)
    docs, avisos = pm.documentos(edificio, res, esf, traspasse, detalhe=pm.opcoes_de_detalhamento(projeto, edificio),
                                 arranque=pm.opcoes_de_arranque(projeto, edificio))     # U.13e3f (D-317)
    for d in docs:
        d.pavimento_id = ""                                          # folha do edifício
    return docs, avisos


def _blocos(projeto, edificio, proc=None):
    from estructo.aplicacoes import blocos_do_modelo as bm
    from estructo.aplicacoes import estacas_do_modelo as em
    docs, avisos = [], []
    for pav in edificio.pavimentos:
        if getattr(pav, "blocos", None):
            d, a = bm.documentos(edificio, pav, getattr(projeto, "criterios", ()) or (), proc=proc)
            # Q.9g2 (D-254): as estacas dos blocos, pelo FundaCalc, na mesma prancha
            de, ae = em.documentos(edificio, pav, getattr(projeto, "criterios", ()) or ())
            d, a = d + de, a + ae
            for doc in d:
                doc.pavimento_id = pav.id
            docs += d
            avisos += a
    return docs, avisos


def _sapatas(projeto, edificio, proc=None):
    """Sapatas isoladas e vigas alavanca (a sapata de divisa e a do equilíbrio saem no detalhe da alavanca, P.6a4),
    com os dados iniciais das aplicações completados pelo modelo (`do_modelo`), como a prancha da P.7h."""
    from estructo.aplicacoes import alavanca as av
    from estructo.aplicacoes import alavanca_desenho as avd
    from estructo.aplicacoes import conferencia_armadura as ca
    from estructo.aplicacoes import do_modelo as dm
    from estructo.aplicacoes import sapata_desenho as sd
    from estructo.aplicacoes.indicacoes import marcar_multiplicador
    from estructo.desenho.tarja_igualado import tarjar
    docs, avisos = [], []
    for pav in edificio.pavimentos:
        alavancas = list(getattr(pav, "vigas_alavanca", []) or [])
        em_alavanca = {i for va in alavancas for i in (va.sapata_divisa, va.equilibrio)}
        for va in alavancas:
            d0 = av.dados_iniciais()
            try:
                # Q.9g4b: com o processamento, o arranjo da viga, da sapata de divisa e da sapata do equilíbrio pelo
                # motor do SapataCalc; sem ele (ou com falha), a armação de partida, avisada
                calc = (proc.alavancas.get(va.id) if proc is not None else None)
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
        feitos, av = dados_das_sapatas(edificio, pav, em_alavanca, proc)
        avisos += av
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
                doc = sd.novo(replace(membros[0], nome=nome))
                doc.pavimento_id, doc.multiplicador = pav.id, len(membros)
                guardar_exigido(doc, ca.juntar(*exigidos.values()))
                marcar_multiplicador(doc)
                docs.append(doc)
                for s, d in pares[1:]:
                    proprio = sd.novo(d)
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


def dados_das_sapatas(edificio, pav, em_alavanca=(), proc=None) -> tuple[list, list[str]]:
    """[(sapata, SapataDados)] do pavimento (as das alavancas ficam de fora) e os avisos. Com o processamento (fatia
    de sapatas), a envoltória do motor do SapataCalc (malhas, faixas e estribos); a sapata que o processamento não
    armou sai com a de partida, avisada."""
    from estructo.aplicacoes import do_modelo as dm
    from estructo.aplicacoes import sapata as sp
    feitos, avisos = [], []
    for s in getattr(pav, "sapatas", []) or []:
        if s.id in em_alavanca:
            continue
        try:
            armadura = proc.armadura(s.id) if proc is not None else None
            if proc is not None and armadura is None:
                item = proc.sapatas.get(s.id)
                avisos.append(f"{s.nome}: sem a armadura dimensionada ({item.erro if item else 'não processada'}); "
                              "sai com a de partida")
            feitos.append((s, dm.dados_da_sapata(edificio, pav.id, s, sp.dados_iniciais(), armadura=armadura)))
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
    pilares pela ordem (sem os ids) e as faixas na ordem dos pilares."""
    ids = [p[0] for p in d.pilares]
    pilares = tuple(_arredondado(p[1:]) for p in d.pilares)
    faixas = tuple(_arredondado(d.faixas.get(i)) for i in ids)
    resto = {k: v for k, v in asdict(d).items() if k not in ("nome", "pilares", "faixas")}
    return _arredondado(resto), pilares, faixas


def chaves_sapatas(edificio, proc=None) -> dict[str, tuple]:
    """«Igualar elementos similares» (21/11/2026): id da sapata → (pavimento, `assinatura_sapata`)."""
    chaves = {}
    for pav in edificio.pavimentos:
        em_alavanca = {i for va in getattr(pav, "vigas_alavanca", []) or [] for i in (va.sapata_divisa, va.equilibrio)}
        feitos, _ = dados_das_sapatas(edificio, pav, em_alavanca, proc)
        chaves.update({s.id: (pav.id, assinatura_sapata(d)) for s, d in feitos})
    return chaves


def _escadas(projeto, edificio):
    from estructo.aplicacoes import escada_lisa as el
    docs, avisos = [], []
    for pav in edificio.pavimentos:
        if getattr(pav, "escadas", None):
            d, a = el.documentos(edificio, pav)
            for doc in d:
                doc.pavimento_id = pav.id
            docs += d
            avisos += a
    return docs, avisos


def _vigas(projeto, edificio, grelhas=None):
    """Fatia 1 (17/11/2026): as vigas de cada planta pelo processamento do pavimento (grelha → V.5 → V.6 → desenho)."""
    from estructo.aplicacoes import vigas_do_modelo as vm
    return vm.documentos(projeto, edificio, grelhas)


def _lajes(projeto, edificio, grelhas=None):
    """Fatia 1 de lajes (21/11/2026): plantas positiva e negativa das lajes maciças de cada pavimento pela grelha dele."""
    from estructo.aplicacoes import laje_desenho as ld
    return ld.documentos(projeto, edificio, grelhas)


def _puncao(projeto, edificio, grelhas=None):
    """Fatia 1 de punção (22/11/2026): pilares sob laje lisa pelo motor e pelo desenho do PunçãoCalc (D-490)."""
    from estructo.aplicacoes import puncao_desenho as pd
    return pd.documentos(projeto, edificio, grelhas)


def _muros(projeto, edificio, calculados=None):
    """Muros de arrimo (22/11/2026, processamento global): o cálculo do motor do MuroCalc
    (`fundacoes.muros.central.calcular_muro`, o mesmo do Calcular muro) e o detalhe aprovado (`muro_desenho`, versão 7
    de 16/11), um documento por trecho. O muro cujo cálculo dá erro não tem detalhe e vira aviso com o nome dele."""
    from estructo.aplicacoes import do_modelo as dmo
    from estructo.aplicacoes import muro_desenho as md
    from estructo.fundacoes.muros.central import calcular_muro
    docs, avisos = [], []
    calculados = {} if calculados is None else calculados
    for pav in edificio.pavimentos:
        for m in getattr(pav, "muros", None) or []:
            res = calculados.get(m.id)
            if res is None:
                res = calculados[m.id] = calcular_muro(projeto, edificio, m)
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


_GERADORES = {"pilares": _pilares, "blocos": _blocos, "sapatas": _sapatas, "muros": _muros, "escadas": _escadas,
              "vigas": _vigas,
              "lajes": _lajes, "puncao": _puncao}


# --- comparação e comando ----------------------------------------------------------------------------------------------
def chave(doc) -> tuple:
    a = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    return (doc.tipo, a.get("tipo", ""), doc.pavimento_id, doc.nome)


def _sem_ids(v):
    """O conteúdo sem os IDs (cada geração sorteia IDs novos para os objetos)."""
    if isinstance(v, dict):
        return {k: _sem_ids(x) for k, x in v.items() if k != "id"}
    if isinstance(v, (list, tuple)):
        return [_sem_ids(x) for x in v]
    return v


def _aplicacao_sem_objetos(doc) -> dict:
    """Os dados da aplicação sem a lista dos IDs dos objetos que ela gerou (`aplicacao["objetos"]`, P.6a3a) nem o mapa
    das barras da seção do pilar pelos IDs dos símbolos (`aplicacao["barras_secao"]`, editor de 22/11/2026)."""
    a = dd.para_dict(doc)["aplicacao"]
    return _sem_ids({k: v for k, v in a.items() if k not in ("objetos", "barras_secao", "nascem_secao")})


def mesmo_desenho(a, b) -> bool:
    """Os dois documentos têm o mesmo desenho (escala, níveis, objetos, dados da aplicação e multiplicador)."""
    da, db = dd.para_dict(a), dd.para_dict(b)
    return (all(_sem_ids(da[c]) == _sem_ids(db[c]) for c in CAMPOS_DO_DESENHO if c != "aplicacao")
            and _aplicacao_sem_objetos(a) == _aplicacao_sem_objetos(b))


def mesmo_calculo(atual, novo) -> bool:
    """O cálculo que gerou o detalhe atual é o mesmo de agora: os dados da aplicação (a edição do desenho não os muda)
    e o multiplicador. É o que decide a marca ⚠ do editado ou verificado (D-391, item 3)."""
    return (_aplicacao_sem_objetos(atual) == _aplicacao_sem_objetos(novo)
            and atual.multiplicador == novo.multiplicador)


def detalhar(projeto, edificio, tipos=PADRAO, docs=None, avisos=None, pilares=None, sapatas=None,
             blocos=None, grelhas=None, muros=None) -> Resultado:
    """A diferença que põe no edifício os detalhes de `tipos` (ou os `docs` já gerados, para os testes), pela regra do
    cabeçalho. Diferença vazia quando nada muda."""
    if any(t not in TIPOS for t in tipos):
        raise ValueError(f"tipo de detalhamento desconhecido: {[t for t in tipos if t not in TIPOS]}")
    if docs is None:
        docs, avisos = gerar(projeto, edificio, tipos, pilares, sapatas, blocos, grelhas, muros)
    res = Resultado(cm.Diferenca(), avisos=list(avisos or []))
    existentes = {}
    for d in edificio.documentos:
        if _da_aplicacao(d):
            if chave(d) in existentes:
                res.avisos.append(f"{d.nome}: dois detalhes com o mesmo nome no mesmo lugar; só o último é comparado")
            existentes[chave(d)] = d
    criados, alterados, vistos = [], [], set()
    n = len(edificio.documentos)
    for novo in docs:
        k = chave(novo)
        vistos.add(k)
        atual = existentes.get(k)
        if atual is None:
            obj = copy.deepcopy(novo)
            obj.verificacao, obj.desatualizado = vf.GERADA, False
            criados.append(cm.Entrada(obj.id, "DocumentoDesenho", "", n + len(criados), obj))
            res.novos.append(obj.nome)
            continue
        depois = copy.deepcopy(atual)
        if atual.verificacao == vf.GERADA and not mesmo_desenho(atual, novo):
            for c in CAMPOS_DO_DESENHO:
                setattr(depois, c, copy.deepcopy(getattr(novo, c)))
            depois.desatualizado = False
            res.refeitos.append(atual.nome)
            if vf.folhas_emitidas_com(edificio, atual.id):
                res.refeitos_emitidos[atual.id] = atual.nome
        else:
            depois.desatualizado = atual.verificacao != vf.GERADA and not mesmo_calculo(atual, novo)
            (res.desatualizados if depois.desatualizado else res.iguais).append(atual.nome)
        if depois != atual:
            alterados.append(cm.Entrada(atual.id, "DocumentoDesenho", "", antes=copy.deepcopy(atual), depois=depois))
    pedidos = set().union(*(DETALHES_DO_TIPO[t] for t in tipos))
    apagados = []
    for k, d in existentes.items():
        if k not in vistos and (k[0], k[1]) in pedidos:
            if _dividido(k, docs):
                res.divididos.append(d.nome)
                apagados += _entradas_apagar(edificio, d)
            else:
                res.sem_elemento.append(d.nome)
    res.diferenca = cm.Diferenca("Detalhar elementos", edificio.id, criados=tuple(criados), alterados=tuple(alterados),
                                 apagados=tuple(apagados))
    return res


def _dividido(k, docs) -> bool:
    """O detalhe «B1=B3» cujos elementos agora saem em outros detalhes do mesmo tipo e lugar (D-391: o antigo sai)."""
    nomes = k[3].split("=")
    if len(nomes) < 2:
        return False
    agora = {n for d in docs if chave(d)[:3] == k[:3] for n in d.nome.split("=")}
    return set(nomes) <= agora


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


def refazer_pelo_calculo(projeto, edificio, documento_id: str) -> cm.Diferenca:
    """«Refazer pelo cálculo» (D-391): o detalhe volta a ser o do cálculo de agora, «Gerada», sem a marca; a edição
    feita nele se perde (a janela confirma antes)."""
    doc = next((d for d in edificio.documentos if d.id == documento_id), None)
    if doc is None or not _da_aplicacao(doc):
        raise cm.ComandoRecusado("o detalhe não é de uma aplicação do Detalhar elementos")
    tipos = [t for t, kinds in DETALHES_DO_TIPO.items() if chave(doc)[:2] in kinds]
    if not tipos:
        raise cm.ComandoRecusado(f"{doc.nome}: tipo de detalhe que o Detalhar elementos não refaz")
    docs, _ = gerar(projeto, edificio, tipos)
    novo = next((d for d in docs if chave(d) == chave(doc)), None)
    if novo is None:
        raise cm.ComandoRecusado(f"{doc.nome}: o cálculo de agora não gera este detalhe (elemento apagado ou grupo "
                                 "de iguais mudou); use Detalhar elementos")
    depois = copy.deepcopy(doc)
    for c in CAMPOS_DO_DESENHO:
        setattr(depois, c, copy.deepcopy(getattr(novo, c)))
    depois.verificacao, depois.desatualizado = vf.GERADA, False
    return cm.Diferenca(f"Refazer {doc.nome} pelo cálculo", edificio.id,
                        alterados=(cm.Entrada(doc.id, "DocumentoDesenho", "", antes=copy.deepcopy(doc),
                                              depois=depois),))


def _da_aplicacao(doc) -> bool:
    return isinstance(doc.aplicacao, dict) and bool(doc.aplicacao.get("tipo"))
