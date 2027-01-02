"""Fatia 1 (17/11/2026): detalhes das vigas do modelo pelo processamento de cada pavimento. Sem Qt.

Cada planta com vigas é processada pela grelha dela (`vigas.processamento.processar_pavimento`: grelha → esforços →
V.5 → V.6) e cada viga dimensionada vira um documento «armadura_viga» (`viga_desenho.documento`), no pavimento dela.
A viga que o dimensionamento recusa (esforço recusado, arranjo que não cabe, bielas, armadura acima da máxima) sai com
a geometria só, sem armadura, e a tarja «IMPOSSÍVEL DIMENSIONAR» (`impossivel_dimensionar`, Eng. Rodrigo, 07/12/2026);
antes ficava sem detalhe, só com o aviso. Sem armadura fictícia: o detalhe armado só existe com a armação calculada
(ordem do Eng. Rodrigo, 17/11/2026).
"""
from __future__ import annotations

from contextlib import contextmanager

from estructo.aplicacoes import viga_desenho as vd
from estructo.desenho.montagem import chave_natural
from estructo.modelo import pecas_pre_moldadas
from estructo.modelo.pre_moldado import e_pre_moldado
from estructo.tqs import so_tqs


def estribos_no_gabarito(projeto, edificio) -> bool:
    """Critério «Vigas: mostrar as linhas dos estribos dentro da viga» (18/11/2026)."""
    from estructo import criterios as cr
    crit = getattr(projeto, "criterios", ()) or ()
    return bool(cr.valor_efetivo("vigas_estribos_no_gabarito", crit, edificio.norma, edificio=edificio.id).valor)


def criterios_protensao(projeto, edificio) -> dict:
    """W.6: ponta para protensão e massa da monocordoalha da tabela de protensão (critérios de 23/11/2026, D-533) e a
    fretagem atrás das placas (φ, γp e mínimo de grampos, 27/11/2026, D-536)."""
    from estructo import criterios as cr
    crit = getattr(projeto, "criterios", ()) or ()
    v = lambda k: float(cr.valor_efetivo(k, crit, edificio.norma, edificio=edificio.id).valor)   # noqa: E731
    return {"ponta_protensao": v("protensao_ponta_protensao"), "massa_cordoalha": v("protensao_massa_cordoalha"),
            "fretagem": {"phi": v("protensao_fretagem_phi"), "gama_p": v("protensao_fretagem_gama_p"),
                         "minimo": int(round(v("protensao_fretagem_min")))}}


def _portico_das_vigas(projeto, edificio, avisos: list):
    """D-379: o pórtico resolvido para os esforços das vigas, quando o critério `vigas_esforcos` pede e o edifício tem
    pilares; o pórtico que não monta deixa as vigas pela grelha, com aviso."""
    from estructo.vigas import processamento as pr
    if not edificio.pilares or not pr.esforcos_do_portico(projeto, edificio):
        return None
    from estructo.aplicacoes import pilares_do_modelo as pm
    try:
        portico = pm.portico_resolvido(projeto, edificio, "vigas")
        from estructo.lajes import do_portico as das_lajes
        from estructo.puncao import do_portico
        do_portico.guardar(projeto, edificio, portico)     # D-2739: a punção das lajes não o resolve de novo
        das_lajes.guardar(projeto, edificio, portico)      # D-3944: nem o dimensionamento delas
        return portico
    except Exception as erro:                    # noqa: BLE001 (pórtico que não monta: vigas pela grelha)
        avisos.append(f"vigas pela grelha: o pórtico não resolveu ({str(erro)[:160]})")
        return None


def _por_peca(projeto, edificio, processadas: dict, plantas: list, recusadas: list, avisos: list) -> list:
    """Os desenhos das vigas pré-moldadas armadas por peça (PRE.16c, D-2821). As vigas que saem neles, e as que não atendem,
    deixam `plantas` e `recusadas` (alteradas aqui), com os avisos do dimensionamento da seção b × h delas. A armadura da capa das
    vigas com engaste sai em desenho próprio (PRE.11b, D-2928)."""
    from estructo.aplicacoes import viga_capa_desenho as vcd
    from estructo.aplicacoes import viga_pre_moldada_armadura as va
    from estructo.aplicacoes import viga_pre_moldada_desenho as vpd
    from estructo.colisao import capa_3d
    armadas, novos, tratadas = va.armar_vigas(projeto, edificio, processadas)
    fora = [(pav, v) for pav in edificio.pavimentos for v in pav.vigas if v.id in tratadas]
    dos_avisos = tuple(f"{pav.nome} {v.nome}: " for pav, v in fora)
    avisos[:] = [a for a in avisos if not a.startswith(dos_avisos)] if dos_avisos else avisos
    avisos += novos + [f"{pav.nome} {v.nome}: impossível dimensionar ({tratadas[v.id]})" for pav, v in fora if tratadas[v.id]]
    plantas[:] = [(pav, [x for x in feitas if x[0] is None or x[0].id not in tratadas]) for pav, feitas in plantas]
    recusadas[:] = [x for x in recusadas if x[1].id not in tratadas]
    recusadas += [(pav, v, tratadas[v.id]) for pav, v in fora if tratadas[v.id]]
    documentos = vpd.documentos(edificio, armadas, getattr(projeto, "criterios", ()) or ()) + vcd.documentos(edificio, armadas)
    capa_3d.levar_as_pecas(documentos)
    return documentos


def _dimensionadas(projeto, edificio, grelhas=None, pavimentos=None, servico=True, recusadas: list | None = None,
                  processadas: dict | None = None):
    """[(pavimento, [(viga do modelo ou None, viga processada, desenhar(nome) -> documento)])], avisos: as vigas
    dimensionadas de cada planta, em ordem natural. `grelhas`: {id do pavimento: ProcessamentoGrelha} do
    processamento global, com as vigas já dimensionadas; a planta que falta é processada aqui e guardada nele.
    `pavimentos` (ids): só essas plantas (o «Refazer pelo cálculo» de um detalhe, revisão do editor de 27/11/2026);
    `servico=False` não calcula as flechas, que o detalhe não usa (o ELS fica para o processamento global).
    `recusadas`: recebe (pavimento, viga do modelo, motivo) das vigas que o dimensionamento recusou (07/12/2026).
    `processadas`: recebe {id da viga: (processamento do pavimento, viga processada)}, recusadas inclusive (PRE.16c)."""
    from estructo.aplicacoes import impossivel_dimensionar as imp
    from estructo.vigas import processamento as pr
    plantas, avisos = [], []
    gabarito = estribos_no_gabarito(projeto, edificio)
    protensao = None
    portico = []                        # D-379: o pórtico resolvido uma vez, só se alguma planta precisar
    for pav in sorted(edificio.pavimentos, key=lambda p: p.cota):
        if not pav.vigas or (pavimentos is not None and pav.id not in pavimentos):
            continue
        if so_tqs.ativo():              # T.7e: só as vigas com a armadura do TQS, sem grelha nem esforços
            feitas = _do_tqs_sem_esforcos(projeto, edificio, pav, pav.vigas, "só com a armadura do TQS", gabarito, avisos)
            if feitas:
                plantas.append((pav, feitas))
            continue
        try:
            proc = grelhas.get(pav.id) if grelhas is not None else None
            if proc is None or not proc.vigas:
                if not portico:
                    portico.append(_portico_das_vigas(projeto, edificio, avisos))
                proc = pr.processar_pavimento(projeto, edificio, pav.id, servico=servico, portico=portico[0])
                from estructo.protensao import processamento as ppr     # protendidas (23/11/2026)
                ppr.processar_protendidas(projeto, edificio, proc, portico=portico[0])
                if grelhas is not None and servico:     # sem flechas não serve ao global
                    grelhas[pav.id] = proc
        except Exception as erro:                 # grelha que não monta ou mecanismo: o pavimento inteiro fica de fora
            avisos.append(f"{pav.nome}: grelha não resolvida ({str(erro)[:160]})")
            # T.10b: as vigas com a armadura do TQS saem mesmo assim, com o desenho do TQS e o erro na Central
            feitas = _do_tqs_sem_esforcos(projeto, edificio, pav, pav.vigas, f"grelha não resolvida: {str(erro)[:120]}",
                                          gabarito, avisos)
            if feitas:
                plantas.append((pav, feitas))
            continue
        feitas = []
        from estructo.modelo import elementos as el
        for vp in sorted(proc.vigas.values(), key=lambda x: chave_natural(x.nome)):
            if processadas is not None:
                processadas[getattr(vp, "viga_id", None)] = (proc, vp)
            v_mod = next((v for v in pav.vigas if v.id == getattr(vp, "viga_id", None)), None)
            if v_mod is not None and el.protendida_fora_da_emissao(v_mod, pav):
                avisos.append(f"{pav.nome} {vp.nome}: protendida sem desenho e sem cabos do TQS, fora das folhas "
                              "(D-1547)")
                continue
            if not vp.ok:
                v_tqs = next((v for v in pav.vigas if v.id == getattr(vp, "viga_id", None)
                              and getattr(v, "armadura_tqs", None)), None)
                # 17/12/2026 (OBRA-15): a protendida não sai pelo desenho do TQS (só a passiva, sem os cabos); vai para a
                # tarja «IMPOSSÍVEL DIMENSIONAR» com o aviso, como as outras, em vez de sumir das folhas sem aviso
                if v_tqs is not None and el.viga_protendida_no_detalhe(v_tqs):
                    v_tqs = None
                if v_tqs is not None:            # T.10b: a viga do TQS que o Estructo não dimensiona sai com o desenho
                    feitas += _do_tqs_sem_esforcos(projeto, edificio, pav, [v_tqs], vp.erro, gabarito, avisos)
                    continue
                avisos.append(f"{pav.nome} {vp.nome}: não dimensionada ({vp.erro})")
                _recusar(recusadas, pav, vp, imp.recusa_viga(vp))
                continue
            viga = next((v for v in pav.vigas if v.id == getattr(vp, "viga_id", None)), None)
            motivo = None if getattr(viga, "armadura_tqs", None) else imp.recusa_viga(vp)
            if motivo is not None and recusadas is not None:
                # ELU que não fecha (bielas, armadura acima da máxima, furo): a geometria com a tarja, sem armadura
                _recusar(recusadas, pav, vp, motivo)
                continue
            if getattr(vp, "protensao", None) is not None:     # viga protendida: passiva + cabos (W.6, 23/11/2026)
                if protensao is None:
                    protensao = criterios_protensao(projeto, edificio)
                desenhar = _desenho_protendida(vp, viga, gabarito, protensao)
            else:
                desenhar = _desenho_armada(vp, gabarito, pr.parametros_armacao(projeto, edificio, viga) if viga is not None else None)
            if viga is not None and pecas_pre_moldadas.detalhe_nao_executivo(edificio, viga):
                desenhar = _com_tarja_da_secao(desenhar)
            feitas.append((viga, vp, desenhar))
            avisos += [f"{pav.nome} {vp.nome}: {a}" for a in vp.avisos]
        plantas.append((pav, feitas))
    return plantas, avisos


def _recusar(recusadas, pav, vp, motivo) -> None:
    if recusadas is None or motivo is None:
        return
    viga = next((v for v in pav.vigas if v.id == getattr(vp, "viga_id", None)), None)
    if viga is not None:
        recusadas.append((pav, viga, motivo))


def _do_tqs_sem_esforcos(projeto, edificio, pav, vigas, motivo, gabarito, avisos) -> list:
    """T.10b: [(viga, viga processada, desenhar)] das vigas de `vigas` com a armadura do TQS (não protendidas),
    desenhadas sem os esforços do Estructo (`vigas.processamento.viga_do_tqs_sem_esforcos`); as outras viram aviso."""
    from estructo.modelo import elementos as el
    from estructo.vigas import processamento as pr
    feitas = []
    for v in sorted(vigas, key=lambda x: chave_natural(x.nome)):
        if not getattr(v, "armadura_tqs", None):
            continue
        if el.viga_protendida_no_detalhe(v):      # 17/12/2026: a protendida sem esforços não sai, mas fica avisada
            avisos.append(f"{pav.nome} {v.nome}: viga protendida sem detalhe ({motivo})")
            so_tqs.anotar(so_tqs.FORA, "Vigas", pav.nome, v.nome, "protendida: o desenho dos cabos pede o processamento")
            continue
        try:
            vp = pr.viga_do_tqs_sem_esforcos(projeto, edificio, pav, v, motivo)
        except Exception as erro:                 # noqa: BLE001 (entrada da viga que não monta: aviso, como antes)
            avisos.append(f"{pav.nome} {v.nome}: armadura do TQS sem detalhe ({str(erro)[:160]})")
            so_tqs.anotar(so_tqs.FORA, "Vigas", pav.nome, v.nome, f"armadura do TQS sem detalhe ({str(erro)[:160]})")
            continue
        feitas.append((v, vp, _desenho_armada(vp, gabarito)))
        avisos += [f"{pav.nome} {vp.nome}: {a}" for a in vp.avisos]
    return feitas


def _com_tarja_da_secao(desenhar):
    """PRE.4b (D-2787): o detalhe por viga, que desenha a peça como a caixa b × h, leva a tarja «DETALHE NÃO EXECUTIVO»."""
    from estructo.desenho.tarja_igualado import tarjar_nao_executivo

    def com_tarja(nome):
        doc = desenhar(nome)
        tarjar_nao_executivo(doc)
        return doc
    return com_tarja


def _desenho_armada(vp, gabarito, par=None):
    sem_calculo = getattr(vp, "erro_calculo", None) is not None

    def desenhar(nome):
        doc = vd.documento(vp.dimensionamento, vp.armacao, nome, estribos_no_gabarito=gabarito, sem_calculo=sem_calculo)
        if not sem_calculo and vp.armacao.origem != "TQS":       # P.15d3a: a armadura importada não é a do cálculo
            from estructo.aplicacoes import conferencia_viga as cv
            exigido = cv.exigencias(doc, vp.dimensionamento, vp.armacao, par, getattr(vp, "armacao_calculo", None))
            if exigido:
                doc.aplicacao["exigido"] = exigido
        return doc
    return desenhar


_SEM_CABOS = [False]


@contextmanager
def sem_cabos(ligado: bool = True):
    """GD.2 (Eng. Rodrigo, 11/12/2026): dentro do bloco, a viga protendida sai só com a passiva e a tarja «CABOS NÃO
    GERADOS» (`protensao.desenho.documento(..., com_cabos=False)`), como no processamento global; os cabos saem no
    «Gerar detalhamento» (etapa Protensão) ou no botão do editor (`protensao.gerar_cabos`)."""
    antes = _SEM_CABOS[0]
    _SEM_CABOS[0] = ligado
    try:
        yield
    finally:
        _SEM_CABOS[0] = antes


def _desenho_protendida(vp, viga, gabarito, protensao):
    from estructo.protensao import desenho as pdes
    # GD.2: o bloco `sem_cabos` vale na hora de desenhar; fora dele, None (pelo `Viga.cabos_gerados`)
    return lambda nome: pdes.documento(vp, viga, nome, estribos_no_gabarito=gabarito,
                                       com_cabos=False if _SEM_CABOS[0] else None, **protensao)


def _nomes_de_apoio(edificio) -> set[str]:
    """Os nomes de pilares e vigas: no detalhe são rótulos dos apoios e não mudam a armação (a viga igualada sai com
    os rótulos dos apoios da primeira do grupo, como as outras igualações)."""
    from estructo.modelo.elementos import nomes_exibidos
    return ({p.nome for p in edificio.pilares}
            | {v.nome for pav in edificio.pavimentos for v in pav.vigas}
            | set(nomes_exibidos(edificio).values()))           # os títulos do TQS que o detalhe mostra (09/12/2026)


def chaves_de_igualacao(projeto, edificio, grelhas=None, pavimentos=None, servico=True) -> dict[str, tuple]:
    """«Igualar elementos similares» das vigas (item 9 da revisão de otimização, 24/11/2026): id da viga →
    (pavimento, assinatura do detalhe sem o nome e sem os rótulos dos apoios). Duas vigas iguais têm o mesmo desenho."""
    from estructo.aplicacoes import detalhar as dtl
    plantas, _ = _dimensionadas(projeto, edificio, grelhas, pavimentos, servico)
    apoios = _nomes_de_apoio(edificio)
    return {viga.id: (pav.id, dtl.assinatura_documento(desenhar(vp.nome), vp.nome, apoios))
            for pav, feitas in plantas for viga, vp, desenhar in feitas if viga is not None}


def documentos(projeto, edificio, grelhas=None, pavimentos=None, servico=True) -> tuple[list, list[str]]:
    """Os detalhes das vigas e os avisos. `grelhas`: {id do pavimento: ProcessamentoGrelha} do processamento global.

    Igualação (como blocos, sapatas e pilares, item 9 da revisão de otimização): por padrão cada viga sai no seu
    detalhe. As vigas igualadas pelo botão «Igualar elementos similares» (campo `igualado`) saem no detalhe da
    primeira («V1=V3», com o `multiplicador`) e cada uma das outras no seu, com a tarja «Elemento IGUALADO»; a que
    deixou de ter o mesmo desenho da primeira sai no detalhe próprio, sem tarja, avisada."""
    from estructo.aplicacoes import detalhar as dtl
    from estructo.aplicacoes.indicacoes import marcar_multiplicador
    from estructo.aplicacoes import impossivel_dimensionar as imp
    from estructo.desenho.tarja_igualado import tarjar
    from estructo.aplicacoes import tipico_furo_vigas as tfv
    recusadas: list = []
    pre_moldado = e_pre_moldado(edificio)
    processadas: dict = {}
    # a peça pré-moldada é desenhada por grupo do edifício todo: refazer um detalhe precisa das vigas de todas as plantas
    plantas, avisos = _dimensionadas(projeto, edificio, grelhas, None if pre_moldado else pavimentos, servico, recusadas,
                                     processadas)
    docs = []
    if pre_moldado:
        docs = _por_peca(projeto, edificio, processadas, plantas, recusadas, avisos)
        if pavimentos is not None:
            plantas = [x for x in plantas if x[0].id in pavimentos]
            recusadas = [x for x in recusadas if x[0].id in pavimentos]
    impossiveis: dict = {}                          # «IMPOSSÍVEL DIMENSIONAR» (07/12/2026), por pavimento
    for pav, viga, motivo in recusadas:
        impossiveis.setdefault(pav.id, []).append(imp.de_viga(viga, motivo, pav.id, edificio=edificio))
    from estructo.modelo.elementos import nomes_exibidos
    for pav, feitas in plantas:
        exibido = nomes_exibidos(edificio, pav)     # 'VP101' da V901 (cartão do Eng. Rodrigo, 09/12/2026)
        proprios = {}
        for viga, vp, desenhar in feitas:
            try:
                doc = desenhar(exibido.get(vp.nome, vp.nome))
            except ValueError as erro:
                # 07/12/2026 (emissão real, obra OBRA-7: «V425 N8: quantidade deve ser inteiro positivo»): a viga
                # cujo desenho falha sai só com a geometria e a tarja, com o aviso; antes nenhuma viga da obra saía
                if viga is None:
                    raise
                avisos.append(f"{pav.nome} {vp.nome}: detalhe não gerado ({erro})")
                doc = imp.de_viga(viga, f"detalhe não gerado: {erro}", pav.id, edificio=edificio)
            doc.pavimento_id = pav.id
            proprios[id(vp)] = doc
        # DT.5c (cartão do Eng. Rodrigo de 08/12/2026): o típico de furo preenchido, um por grupo de furos iguais,
        # para a área de detalhes típicos da folha de vigas do pavimento
        com_furos = [(vp.dimensionamento, vp.armacao) for _v, vp, _d in feitas
                     if getattr(getattr(vp, "armacao", None), "furos", None)
                     and getattr(vp, "dimensionamento", None) is not None]
        tipicos, av_tipicos = tfv.documentos(pav.id, com_furos) if com_furos else ([], [])
        avisos += [f"{pav.nome} {a}" for a in av_tipicos]
        if not any(viga is not None and viga.igualado for viga, _vp, _d in feitas):
            docs += sorted([proprios[id(vp)] for _v, vp, _d in feitas] + impossiveis.get(pav.id, []),
                           key=lambda d: chave_natural(d.nome)) + tipicos
            continue
        apoios = _nomes_de_apoio(edificio)
        por_id = {viga.id: (vp, proprios[id(vp)]) for viga, vp, _d in feitas if viga is not None}
        grupos: dict = {}
        for viga, vp, desenhar in feitas:
            proprio_id = viga.id if viga is not None else id(vp)
            cabeca = (viga.igualado if viga is not None else "") or proprio_id
            if cabeca != proprio_id:
                vc, dc = por_id.get(cabeca, (None, None))
                if vc is not None and getattr(vp, "igualada_no_tqs", False):
                    # D-1764 (Eng. Rodrigo, 18/12/2026): a protendida igualada no TQS («detalhamento fora do projeto»)
                    # sai no detalhe da primeira, com a passiva do desenho do grupo e o cabo da primeira, mesmo que
                    # os números do cálculo de cada uma (perdas, alongamentos) mudem o desenho próprio
                    if (dtl.assinatura_documento(dc, vc.nome, apoios)
                            != dtl.assinatura_documento(proprios[id(vp)], vp.nome, apoios)):
                        avisos.append(f"{pav.nome} {vp.nome}: igualada no TQS; sai no detalhe da primeira do grupo, "
                                      "embora o detalhe próprio difira (confira cabos e protensão, D-1764)")
                elif vc is None or (dtl.assinatura_documento(dc, vc.nome, apoios)
                                    != dtl.assinatura_documento(proprios[id(vp)], vp.nome, apoios)):
                    avisos.append(f"{pav.nome} {vp.nome}: igualada, mas não tem mais o mesmo detalhe da primeira do "
                                  "grupo; sai no detalhe próprio")
                    cabeca = proprio_id
            grupos.setdefault(cabeca, []).append((vp, desenhar))
        feitos = []
        for membros in grupos.values():
            if len(membros) == 1:
                feitos.append(proprios[id(membros[0][0])])
                continue
            nome = "=".join(exibido.get(vp.nome, vp.nome) for vp, _d in membros)
            doc = membros[0][1](nome)
            doc.pavimento_id, doc.multiplicador = pav.id, len(membros)
            marcar_multiplicador(doc)
            feitos.append(doc)
            for vp, _d in membros[1:]:
                if getattr(vp, "igualada_no_tqs", False):
                    continue      # D-1764: «detalhamento fora do projeto» no TQS; sai só no título do grupo
                tarjar(proprios[id(vp)], nome)
                feitos.append(proprios[id(vp)])
        docs += sorted(feitos + impossiveis.get(pav.id, []), key=lambda d: chave_natural(d.nome)) + tipicos
    return docs, avisos
