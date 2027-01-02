"""«Gerar detalhamento» (pedido do Eng. Rodrigo, 25/11/2026). Sem Qt.

As folhas não nascem do processamento: o usuário escolhe, livremente, o que vai para folhas (fôrmas, armaduras de
fundações, pilares, vigas, lajes, escadas, contenções) e de quais pavimentos, e o «Gerar detalhamento» monta:

- Fôrmas: uma folha «Formas» por pavimento escolhido que ainda não tem (a planta entra na emissão, P.7l).
- Armaduras: os detalhes da categoria que ainda não estão em folha nenhuma (o desenho tirado de propósito, com a tarja
  «Desenho fora do projeto», fica de fora), por pavimento (pilares, fundações e contenções são do edifício), entram na
  folha do mesmo conteúdo e pavimento ainda não emitida ou numa folha nova (nome padrão e primeiro formato preferido da
  Nomenclatura das folhas), na ordem da numeração e com as folhas de continuação («… 2», `arvore_detalhes
  .puxar_com_continuacao`).

Não muda o edifício: devolve as folhas novas e uma diferença única das vistas, para a tela pôr as folhas e executar a
diferença no desfazer (MCP: os mesmos dois passos).
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field

from estructo.desenho import folhas_metalicas as fm

FORMAS = "formas"
CATEGORIAS = (                                  # (chave, rótulo); as armaduras pela pasta da árvore
    (FORMAS, "Fôrmas"), ("fundacoes", "Armaduras de fundações"), ("pilares", "Armaduras de pilares"),
    ("vigas", "Armaduras de vigas"), ("lajes", "Armaduras de lajes"),
    # GD.1 (Eng. Rodrigo, 11/12/2026: «só protensão» como etapa própria): a planta e a elevação dos cabos das lajes
    # protendidas e as vigas protendidas (passiva e cabos); saem das etapas Lajes e Vigas
    ("protensao", "Protensão (cabos e vigas protendidas)"),
    ("escadas", "Armaduras de escadas"),
    ("contencoes", "Armaduras de contenções"),
    ("perspectivas", "Perspectivas da estrutura"),     # G.10 (26/11/2026): as quatro quinas do edifício em 3D
    ("pre_moldados", "Peças pré-moldadas (fôrma e armadura)"),      # PRE.4: só no edifício pré-moldado
    ("metalicas", "Estrutura metálica (montagem e fabricação)"),    # MET.22: só no edifício metálico
    ("cortes", "Cortes do edifício"),                  # EO.2 (07/12/2026): os cortes do edifício (`cortes_edificio`)
)
PRE_MOLDADOS = "pre_moldados"
METALICAS = "metalicas"
PERSPECTIVAS = "perspectivas"
CORTES = "cortes"
PROTENSAO = "protensao"
PASTAS_DA_PROTENSAO = ("lajes", "vigas")       # GD.1: as pastas da árvore de onde saem os detalhes da protensão
VAZIO_MINIMO_MM = 40.0          # vazio da coluna do carimbo que recebe detalhes ampliados (28/11/2026)
ROTULOS = dict(CATEGORIAS)


def categorias_do_edificio(edificio) -> tuple:
    """As `CATEGORIAS` que o edifício pode ter: as peças pré-moldadas, só no edifício pré-moldado (PRE.4), e a estrutura metálica, só no
    metálico (MET.22)."""
    from estructo.modelo.pre_moldado import e_metalico, e_pre_moldado
    so_em = {PRE_MOLDADOS: e_pre_moldado, METALICAS: e_metalico}
    return tuple(c for c in CATEGORIAS if c[0] not in so_em or so_em[c[0]](edificio))


@dataclass
class ResultadoGerar:
    novas: list = field(default_factory=list)           # Folha, a pôr na lista de emissão antes da diferença
    alteradas: list = field(default_factory=list)       # Folha já existente com a área do corte ajustada (cópia)
    diferenca: object = None
    nao_couberam: list = field(default_factory=list)    # nomes dos detalhes maiores que uma folha vazia
    resumo: list = field(default_factory=list)          # «Vigas — Térreo: 6 detalhes em 1 folha»
    # EO.2: os cortes do edifício propostos (`cortes_edificio.cortes_automaticos`) quando o edifício não tem nenhum;
    # a tela os grava em `Edificio.cortes` (no desfazer) junto com as folhas
    cortes: list = field(default_factory=list)


# SF.1 (Eng. Rodrigo, 19/12/2026): a etapa do «Gerar detalhamento» que atualiza cada conteúdo de folha
ETAPA_DO_CONTEUDO = {
    "Formas": FORMAS, "Locação": FORMAS, "Cargas": FORMAS,
    "Armação de fundações": "fundacoes", "Armação de pilares": "pilares", "Armação de vigas": "vigas",
    "Armação de lajes": "lajes", "Armação de lajes protendidas": PROTENSAO, "Armação de vigas protendidas": PROTENSAO,
    "Escadas e reservatórios": "escadas", "Perspectivas": PERSPECTIVAS, "Cortes": CORTES,
    "Peças pré-moldadas": PRE_MOLDADOS, "Estrutura metálica": METALICAS,
}


def desatualizadas_das_etapas(edificio, categorias, pavimentos=None) -> list[str]:
    """SF.1: as folhas desatualizadas que as etapas escolhidas atualizam: a do conteúdo da etapa (as de outros
    conteúdos, como detalhes e memorial, com qualquer etapa), do pavimento escolhido ou do edifício (pavimento vazio).
    `pavimentos`: ids; None = todos. Contenções saem na folha de fundações."""
    escolhidas = set(categorias)
    if "contencoes" in escolhidas:
        escolhidas.add("fundacoes")
    saida = []
    for f in edificio.folhas:
        if not f.desatualizada:
            continue
        if f.pavimento_id and pavimentos is not None and f.pavimento_id not in pavimentos:
            continue
        etapa = ETAPA_DO_CONTEUDO.get(f.conteudo)
        if etapa is None or etapa in escolhidas:
            saida.append(f.id)
    return saida


APLICACOES_PROTENDIDAS = frozenset({"cabos_laje", "elevacao_cabos_laje"})     # LP.6 e LP.6b


def conteudo_do_documento(doc, categoria: str) -> str:
    """O conteúdo da folha que recebe o detalhe da `categoria` (pasta da árvore): a planta e a elevação dos cabos das
    lajes protendidas vão para a folha «Armação de lajes protendidas» (07/12/2026); o resto, pela pasta."""
    from estructo.desenho.folha import CONTEUDO_DA_PASTA
    from estructo.modelo.emissao import CONTEUDO_PROTENDIDAS, CONTEUDO_VIGAS_PROTENDIDAS
    from estructo.protensao.desenho import CHAVE_APLICACAO
    aplic = getattr(doc, "aplicacao", None)
    if categoria == "lajes" and isinstance(aplic, dict) and aplic.get("tipo") in APLICACOES_PROTENDIDAS:
        return CONTEUDO_PROTENDIDAS
    if categoria == "vigas" and isinstance(aplic, dict) and CHAVE_APLICACAO in aplic:
        # OBRA-3 R02 (09/12/2026, folha 016 da entrega): a viga protendida (passiva e cabos) em folha própria
        return CONTEUDO_VIGAS_PROTENDIDAS
    return CONTEUDO_DA_PASTA[categoria]


def e_protensao(doc) -> bool:
    """GD.1 (11/12/2026): o detalhe é da etapa Protensão (planta ou elevação dos cabos das lajes, viga protendida)."""
    from estructo.protensao.desenho import CHAVE_APLICACAO
    aplic = getattr(doc, "aplicacao", None)
    return isinstance(aplic, dict) and (aplic.get("tipo") in APLICACOES_PROTENDIDAS or CHAVE_APLICACAO in aplic)


def _da_categoria(doc, categoria: str, pasta: str) -> bool:
    """O detalhe da `pasta` da árvore entra na `categoria` do Gerar detalhamento? A protensão sai das lajes e das vigas
    (GD.1) e vira etapa própria; o resto, pela pasta."""
    if categoria == PROTENSAO:
        return pasta in PASTAS_DA_PROTENSAO and e_protensao(doc)
    if pasta != categoria:
        return False
    return not (categoria in PASTAS_DA_PROTENSAO and e_protensao(doc))


def _conteudo(doc, categoria: str) -> str:
    """O conteúdo da folha do detalhe na `categoria` do Gerar detalhamento (a Protensão pela pasta do detalhe)."""
    if categoria == PROTENSAO:
        from estructo.desenho import arvore_detalhes as ad
        return conteudo_do_documento(doc, ad.pasta_efetiva(doc))
    return conteudo_do_documento(doc, categoria)


def _pecas_com_a_forma_ao_lado(edificio) -> set[str]:
    """PRE.16b: as peças cuja prancha de armadura já traz a fôrma; o desenho de fôrma sozinho não se repete na folha."""
    aps = [d.aplicacao for d in edificio.documentos if isinstance(getattr(d, "aplicacao", None), dict)]
    return {nome for ap in aps if ap.get("forma_ao_lado") for nome in ap.get("pecas", ())}


def _livres(edificio, categoria: str, pavimentos, desenhos=None) -> dict[str, list]:
    """{pavimento_id: [documento]} dos detalhes da categoria sem vista em folha nenhuma e sem a tarja de fora. `desenhos` (MET.22e): os
    nomes dos desenhos metálicos que podem entrar."""
    from estructo.desenho import arvore_detalhes as ad
    from estructo.desenho import tarja_igualado as tj
    from estructo.desenho.montagem import chave_natural
    ids = {p.id for p in edificio.pavimentos}
    com_vista = {v.documento_id for v in edificio.vistas_folha}
    grupos: dict[str, list] = {}
    com_forma = _pecas_com_a_forma_ao_lado(edificio) if categoria == PRE_MOLDADOS else set()
    for d in edificio.documentos:
        pasta = ad.pasta_efetiva(d)
        if d.tipo == "forma_pre_moldado" and com_forma.issuperset(d.aplicacao.get("pecas") or ("",)):
            continue
        if not _da_categoria(d, categoria, pasta) or d.id in com_vista or tj.fora_do_projeto(d):
            continue
        if categoria == METALICAS and desenhos is not None and d.nome not in desenhos:
            continue
        pav = "" if pasta in ad.PASTAS_DO_EDIFICIO or d.pavimento_id not in ids else d.pavimento_id
        if pavimentos is not None and pav and pav not in pavimentos:
            continue
        grupos.setdefault(pav, []).append(d)
    for lista in grupos.values():
        lista.sort(key=lambda d: (chave_natural(d.nome), d.id))
    return grupos


@dataclass
class FormasProntas:
    """GD.10 (14/12/2026): a parte das fôrmas de um `gerar` (os cortes automáticos e as folhas de fôrmas), feita antes e
    guardada para o `gerar` seguinte das mesmas categorias continuar dela: as diferenças em ordem (já desfeitas no
    edifício), as folhas novas, as trocadas pelas cópias e o que foi para o resultado. O «Gerar detalhamento» monta as
    fôrmas enquanto os processos refazem os textos das lajes (a planta de fôrmas não lê as plantas de lajes nem os
    cabos) e as entrega depois, como se tivessem sido feitas ali."""
    chave: tuple
    criados: list
    novas: list
    trocadas: list
    cortes: list
    resumo: list
    nao_couberam: list
    feitos: int
    cortes_prontos: dict = field(default_factory=dict)          # GD.23: {id do corte do edifício: documento}


def gerar(edificio, categorias, pavimentos=None, criterios=None, escritorio: bool | None = None,
          planta=None, corte=None, aviso=None, so_formas: bool = False,
          formas: FormasProntas | None = None, processos=None, desenhos=None) -> ResultadoGerar | FormasProntas:
    """As folhas das `categorias` (chaves de `CATEGORIAS`) para os `pavimentos` (ids; None = todos).

    Fôrmas (27/11/2026): `planta(pavimento_id, escala=None) -> (dxf em mm do modelo, N da escala 1:N)` (com
    `escala`, a planta feita nessa escala) e `corte(pavimento_id, escala) ->
    dxf em mm` (com `escala`, os textos com a altura impressa fixa; 04/12/2026) são da tela (o traçado sai da vista da planta e do corte esquemático); com elas, cada folha de fôrmas
    escolhida (nova ou já existente) recebe a planta e o corte como desenhos, se ainda não os tem (`planta_folha`).

    `aviso(feitos, total, texto)` (04/12/2026, janela de andamento): chamado ANTES de cada passo (a planta e o corte
    de cada pavimento, as perspectivas, cada pasta de detalhes de cada pavimento).

    GD.10 (14/12/2026): `so_formas` faz só os cortes automáticos e as folhas de fôrmas e devolve `FormasProntas` (o
    edifício volta como estava); `formas` (de um `gerar(..., so_formas=True)` das mesmas categorias e pavimentos)
    entrega essa parte pronta e segue com as outras. Quem chama garante que nada que as fôrmas leem mudou entre os
    dois (o «Gerar detalhamento» só muda no meio as plantas de lajes e os cabos).

    GD.23 (22/12/2026): `processos` (`formas_em_processos.Processos`): as folhas de fôrmas montadas em processos de
    trabalho e entregues na mesma ordem; None: uma de cada vez, aqui.

    MET.22e (25/12/2026): `desenhos`: os nomes dos desenhos da estrutura metálica que vão para as folhas (None = todos); o formato e o
    número de peças por folha de cada conjunto delas são os dos critérios (`folhas_metalicas`)."""
    from estructo.modelo import comandos as cm
    from estructo.modelo import emissao as em
    if escritorio is None:
        escritorio = getattr(criterios, "modelo_carimbo", "") == "Escritório"
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    escolhidos = set(pavimentos) if pavimentos is not None else None
    r = ResultadoGerar(diferenca=cm.Diferenca("Gerar detalhamento", edificio.id))
    criados, novas, trocadas = [], [], []
    pav_formas = [p for p in sorted(edificio.pavimentos, key=lambda p: -p.cota)
                  if FORMAS in categorias and (escolhidos is None or p.id in escolhidos)]
    outras = [c for c, _r in CATEGORIAS if c in categorias and c not in (FORMAS, PERSPECTIVAS, CORTES)]
    andamento = {"feitos": 0, "total": len(pav_formas) + (PERSPECTIVAS in categorias) + (CORTES in categorias)
                 + len(outras)}

    def passo(texto: str, mais: int = 0) -> None:
        andamento["total"] += mais
        if aviso is not None:
            aviso(andamento["feitos"], andamento["total"], texto)
        andamento["feitos"] += 1
    cortes_antes = list(edificio.cortes)
    chave = (tuple(sorted(categorias)), None if escolhidos is None else tuple(sorted(escolhidos)), id(edificio))
    if formas is not None and formas.chave != chave:
        raise ValueError("fôrmas prontas de outro «Gerar detalhamento»")
    if formas is not None:
        # GD.10: a parte das fôrmas como ela terminou: os cortes, as diferenças na ordem, as folhas novas e as cópias
        r.cortes = list(formas.cortes)
        edificio.cortes = cortes_antes + list(r.cortes)
        for dif in formas.criados:
            cm.aplicar(edificio, dif)
        criados += formas.criados
        for f in formas.novas:
            edificio.folhas.append(f)
        novas += formas.novas
        for i, original, copia in formas.trocadas:
            edificio.folhas[i] = copia
        trocadas += formas.trocadas
        r.resumo += formas.resumo
        r.nao_couberam += formas.nao_couberam
        andamento["feitos"] = formas.feitos
    elif CORTES in categorias and not any(getattr(c, "tipo", "") == "edificio" for c in edificio.cortes):
        # EO.2 (07/12/2026, OBRA-3): os cortes automáticos entram no modelo ANTES das plantas de fôrmas, que desenham a
        # linha e as letras deles; feitos só no fim, a planta refeita na emissão crescia e saía da moldura
        from estructo.desenho import cortes_edificio as ce
        usados = {c.titulo for c in edificio.cortes} | {c.titulo for p in edificio.pavimentos for c in p.cortes}
        r.cortes = ce.cortes_automaticos(edificio, usados)
        edificio.cortes = cortes_antes + list(r.cortes)
    pronto = None
    cortes_prontos = dict(formas.cortes_prontos) if formas is not None else {}
    try:
        if FORMAS in categorias and formas is None:
            from estructo.desenho import formas_entrega as fe
            from estructo.desenho import locacao_estacas as le
            em_processos = False
            if processos is not None and planta is not None and corte is not None:
                from estructo.desenho import formas_em_processos as fp
                em_processos = fp.montar(edificio, pav_formas, planta, corte, criterios, r, escritorio, novas, trocadas,
                                         criados, passo, processos, cortes_prontos, CORTES in categorias)
                if em_processos:
                    andamento["feitos"] = len(pav_formas)       # os encartados e os só da locação não avisam
            for p in pav_formas if not em_processos else ():
                passo(f"Planta de fôrmas e corte — {p.nome}")
                if le.so_na_locacao(edificio, p):
                    r.resumo.append(f"Fôrmas — {p.nome}: na planta de locação (D-1494)")
                    continue
                if fe.destino_do_encarte(edificio, p) is not None and not any(
                        x.conteudo == "Formas" and x.pavimento_id == p.id for x in edificio.folhas):
                    continue                # EO.3 (D-1323): vai encartado na folha do pavimento de baixo
                f = _folha_de_formas(edificio, p, criterios, escritorio, r, novas, trocadas)
                # a folha já emitida também recebe: a planta já saía nela ao emitir (P.7l), o conteúdo é o mesmo
                criados += _planta_e_corte(edificio, f, p, planta, corte, criterios, r)
                if getattr(p, "tipo", "") == em.TIPO_FUNDACAO and le.tem_estacas(edificio):
                    criados += _locacao_das_estacas(edificio, p, planta, corte, criterios, r, escritorio, novas,
                                                    trocadas)
        if so_formas:
            pronto = FormasProntas(chave, list(criados), list(novas), list(trocadas), list(r.cortes),
                                   list(r.resumo), list(r.nao_couberam), andamento["feitos"], cortes_prontos)
            return pronto
        if PERSPECTIVAS in categorias:
            passo("Perspectivas da estrutura")
        if PERSPECTIVAS in categorias and not any(f.conteudo == "Perspectivas" for f in edificio.folhas):
            folha, difs = _folha_de_perspectivas(edificio, escritorio, criterios)
            edificio.folhas.append(folha)
            novas.append(folha)
            criados += difs
            r.resumo.append(f"Perspectivas da estrutura: folha {folha.titulo}")
        for categoria, _rotulo in CATEGORIAS:
            if categoria in (FORMAS, PERSPECTIVAS, CORTES) or categoria not in categorias:
                continue
            livres = _livres(edificio, categoria, escolhidos, desenhos)
            if categoria == METALICAS:
                from estructo.desenho import localizacao_dos_pilares as lp
            if not livres:
                passo(ROTULOS[categoria])
            # 07/12/2026 (sequência das folhas): as lajes protendidas (cabos em planta e elevação) em folha própria
            grupos = [(pav, conteudo, [d for d in docs if _conteudo(d, categoria) == conteudo])
                      for pav, docs in livres.items()
                      for conteudo in dict.fromkeys(_conteudo(d, categoria) for d in docs)]
            for i_pav, (pav, conteudo, docs_pav) in enumerate(grupos):
                # a categoria conta como um passo; com vários pavimentos, um por pavimento
                passo(f"{ROTULOS[categoria]} — {nomes.get(pav, 'Edifício')}", 0 if i_pav == 0 else 1)
                # DT.5c (cartão do Eng. Rodrigo de 08/12/2026): os típicos de furo preenchidos vão para a área de
                # detalhes típicos da folha, depois dos detalhes das vigas
                # OBRA-3 R02 (09/12/2026): o detalhe de parede sobre laje que não coube embaixo da fabricação vai ao pé
                # da folha como os típicos (`aplicacao["no_pe_da_folha"]`, 017 da entrega)
                def _ao_pe(d):
                    return (getattr(d, "tipo", "") == "detalhe_tipico"
                            or bool(isinstance(d.aplicacao, dict) and d.aplicacao.get("no_pe_da_folha")))
                tipicos = [d for d in docs_pav if _ao_pe(d)]
                docs_pav = [d for d in docs_pav if not _ao_pe(d)]
                usadas = []
                for sufixo, docs in _grupos_de_folha(docs_pav) if docs_pav else ():
                    modo, formato = _arranjo_metalico(categoria, docs, criterios)
                    if modo == fm.INDIVIDUAL:
                        docs = _nas_folhas_individuais(edificio, docs, formato, criterios, escritorio, r, novas, criados)
                        if not docs:
                            continue
                        formato = ""
                    folha = next((f for f in reversed(edificio.folhas) if f.conteudo == conteudo
                                  and f.pavimento_id == pav and f.revisao < 0
                                  and (sufixo in f.titulo if sufixo else
                                       not any(x in f.titulo for x in SUFIXOS_FOLHA.values()))
                                  and (not formato or f.formato == formato)), None)
                    if folha is None:
                        titulo = em.titulo_sugerido(conteudo, nomes.get(pav, ""), edificio.folhas, escritorio,
                                                    pav, criterios)
                        titulo = _titulo_das_sapatas(edificio, conteudo, titulo, escritorio, criterios)
                        if sufixo:      # EO.4: as treliçadas em folhas positiva e negativa
                            titulo = _com_sufixo(titulo, sufixo, edificio.folhas, pav)
                        folha = em.Folha(titulo, conteudo, formato or em.formatos_preferidos(conteudo, criterios)[0], pav)
                        edificio.folhas.append(folha)
                        novas.append(folha)
                    p, fora = _puxar_sem_os_que_falham(edificio, folha, docs, criterios, len(docs) if categoria == METALICAS else 0)
                    for d, erro in fora:
                        # 07/12/2026 (emissão real, OBRA-7: «P404 N1: marca repetida no elemento» no
                        # desenho de reserva do TQS): o detalhe que não monta fica de fora com o motivo, e os outros saem
                        r.nao_couberam.append(d.nome)
                        r.resumo.append(f"{ROTULOS[categoria]} — {nomes.get(pav, 'Edifício')}: "
                                        f"{d.nome or 'detalhe'} não montado ({erro})")
                    docs = [d for d in docs if all(d is not x for x, _ in fora)]
                    if p is not None and folha in novas and not tipicos:
                        p = _no_menor_formato(edificio, folha, docs, p, conteudo, criterios)
                    if p is None:
                        if folha in novas:
                            novas.remove(folha)
                            edificio.folhas.remove(folha)
                        continue
                    cm.aplicar(edificio, p.diferenca)
                    criados.append(p.diferenca)
                    from estructo.desenho import folha as fl
                    if categoria == METALICAS and folha in novas and p.novas and not fl.vistas_da_folha(edificio, folha.id):
                        novas.remove(folha)          # MET.22d: a planta foi para o formato maior e esta ficou sem desenho
                        edificio.folhas.remove(folha)
                    else:
                        usadas.append(folha)
                    for f in p.novas:
                        edificio.folhas.append(f)
                        novas.append(f)
                        usadas.append(f)
                    faltam = {d for d in p.nao_couberam}
                    r.nao_couberam += [d.nome for d in docs if d.id in faltam]
                    n = len(docs) - len(faltam)
                    r.resumo.append(f"{ROTULOS[categoria]} — {nomes.get(pav, 'Edifício')}: {n} detalhe(s) em "
                                    f"{1 + len(p.novas)} folha(s)")
                if categoria == METALICAS:
                    lp.nas_folhas(edificio, usadas, criterios, criados)
                if tipicos:
                    if not usadas:              # as vigas já estavam em folha: a folha do pavimento ainda não emitida
                        usadas = [f for f in edificio.folhas if f.conteudo == conteudo and f.pavimento_id == pav
                                  and f.revisao < 0]
                    if not usadas:
                        titulo = em.titulo_sugerido(conteudo, nomes.get(pav, ""), edificio.folhas, escritorio, pav,
                                                    criterios)
                        f = em.Folha(titulo, conteudo, em.formatos_preferidos(conteudo, criterios)[0], pav)
                        edificio.folhas.append(f)
                        novas.append(f)
                        usadas = [f]
                    fora = _tipicos_nas_folhas(edificio, usadas, tipicos, criterios, criados)
                    r.resumo.append(f"{ROTULOS[categoria]} — {nomes.get(pav, 'Edifício')}: {len(tipicos)} típico(s) "
                                    "de furo na área de detalhes típicos" + (f" ({len(fora)} fora do papel)" if fora
                                                                             else ""))
                if conteudo == em.CONTEUDO_VIGAS_PROTENDIDAS and usadas:
                    _tipicos_nas_folhas_das_protendidas(edificio, usadas, criterios, criados, r)
        if CORTES in categorias:
            passo(ROTULOS[CORTES])
            criados += _folhas_de_cortes(edificio, escritorio, criterios, r, novas, cortes_prontos, planta)
    finally:
        edificio.cortes = cortes_antes          # os automáticos voltam em `r.cortes`; a tela os grava no desfazer
        for dif in reversed(criados):
            cm.reverter(edificio, dif)
        for f in novas:
            edificio.folhas.remove(f)
        for i, original, copia in trocadas:
            edificio.folhas[i] = original
            if pronto is None and (tuple(copia.area_corte or ()) != tuple(original.area_corte or ()) or
                                   copia.planta_no_pe != original.planta_no_pe or copia.formato != original.formato):
                r.alteradas.append(copia)
    r.novas = novas
    r.diferenca = cm.Diferenca("Gerar detalhamento", edificio.id,
                               criados=tuple(e for d in criados for e in d.criados),
                               alterados=tuple(e for d in criados for e in d.alterados),
                               apagados=tuple(e for d in criados for e in d.apagados))
    return r


def _tipicos_nas_folhas(edificio, folhas, docs, criterios, criados) -> list:
    """DT.5c: cada típico (documento já no edifício) na primeira das `folhas` onde couber, como o «Adicionar detalhe
    típico» (`folha.adicionar_detalhes_tipicos`): a área reservada aos típicos ou o pé da folha (`lugar_no_pe`), senão
    onde couber (`lugar_livre`), senão do lado de fora do papel da última (não sai na emissão). As diferenças aplicadas
    vão para `criados`; devolve os documentos que ficaram fora."""
    from estructo.desenho import folha as fl
    from estructo.modelo import comandos as cm
    fora = []
    for doc in docs:
        c = fl.caixa_ocupada(doc) or (0.0, 0.0, 0.0, 0.0)
        largura, altura = (c[2] - c[0]) * 1000.0 / doc.escala, (c[3] - c[1]) * 1000.0 / doc.escala
        alvo, posicao = folhas[-1], None
        for f in folhas:
            posicao = (fl.lugar_no_pe(edificio, f, largura, altura, criterios)
                       or fl.lugar_livre(edificio, f, largura, altura, criterios))
            if posicao is not None:
                alvo = f
                break
        if posicao is None:
            posicao = fl._lugar_fora(edificio, alvo, largura, altura, criterios)
            fora.append(doc)
        dif = fl.inserir_vista(edificio, alvo.id, doc.id, posicao=posicao, criterios=criterios)
        cm.aplicar(edificio, dif)
        criados.append(dif)
    return fora


def _tipicos_nas_folhas_das_protendidas(edificio, folhas, criterios, criados, r) -> None:
    """D-1695 (OBRA-9 R02, entrega 032–035): TODA folha das vigas protendidas tem a coluna de notas e o pé da folha
    (atenções, convenção dos cabos, notas de protensão, ancoragens), não só a última; a reserva deles já existe em
    todas (`folha.papel`)."""
    from estructo.desenho import folha as fl
    for f in folhas:
        # a folha que ficou sem detalhe (o detalhe não coube e foi para a seguinte) não é emitida: sem notas nem pé,
        # para não virar uma folha só de notas (OBRA-9 R02: VPROT201 não cabe na A1 e vai para a A0)
        if not fl.vistas_da_folha(edificio, f.id):
            continue
        _tipicos_das_protendidas(edificio, f, criterios, criados, r)


def _tipicos_das_protendidas(edificio, folha, criterios, criados, r) -> None:
    """OBRA-3 R02, folha 016 (09/12/2026): o pé da folha das vigas protendidas como a entrega do escritório (atenções,
    convenção dos cabos, notas de protensão, DET.01/DET.02 e detalhes das ancoragens): os detalhes típicos da
    biblioteca nomeados em `tipicos_vigas_protendidas`, como o «Adicionar detalhe típico» (o pé da folha, senão onde
    couber). A folha que já tem algum detalhe típico fica como está (a escolha do usuário)."""
    from estructo.desenho import folha as fl
    from estructo.modelo import comandos as cm
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    docs = {d.id: d for d in edificio.documentos}
    if any(_escolhido_pelo_usuario(docs.get(v.documento_id)) for v in fl.vistas_da_folha(edificio, folha.id)):
        return
    por_nome = _tipicos_por_nome()
    campos = campos_das_protendidas(edificio)
    notas = [_com_campos(por_nome[n], campos) for n in getattr(c, "notas_vigas_protendidas", []) if n in por_nome]
    if notas:
        _notas_das_protendidas(edificio, folha, notas, c, criados)
        r.resumo.append(f"Vigas protendidas: notas {', '.join(d.nome for d in notas)}")
    detalhes = [por_nome[n] for n in getattr(c, "tipicos_vigas_protendidas", []) if n in por_nome]
    if not detalhes:
        return
    detalhes = [_com_campos(d, campos) for d in detalhes]
    dif, fora = fl.adicionar_detalhes_tipicos(edificio, folha.id, detalhes, c)
    cm.aplicar(edificio, dif)
    criados.append(dif)
    r.resumo.append(f"Vigas protendidas: detalhes típicos {', '.join(d.nome for d in detalhes)}"
                    + (f" ({len(fora)} fora do papel)" if fora else ""))


def _tipicos_por_nome() -> dict:
    """{nome: detalhe típico} da biblioteca do usuário e, para o que falta nela, da padrão."""
    from estructo.desenho import detalhes_tipicos as dt
    por_nome = {}
    # a biblioteca do usuário é uma cópia da padrão feita uma vez (DT.1): o típico que entrou depois na padrão vem dela
    bibs = [biblioteca_de_tipicos()]
    if dt.caminho_da_padrao() is not None:
        try:
            bibs.append(dt.biblioteca_padrao())
        except (dt.ArquivoInvalido, OSError, ValueError):
            pass
    for bib in bibs:
        for d in (bib.detalhes if bib is not None else ()):
            por_nome.setdefault(d.nome, d)
    return por_nome


def _escolhido_pelo_usuario(doc) -> bool:
    """O detalhe típico posto pelo usuário (a folha que tem algum fica como está); as observações da tabela de cargas
    vão junto da tabela e não contam."""
    return (getattr(doc, "tipo", "") == "detalhe_tipico"
            and (getattr(doc, "aplicacao", None) or {}).get("tipo") != TIPO_OBS_TABELA_CARGAS)


TIPO_NOTAS_PROTENDIDAS = "notas_vigas_protendidas"


def _notas_das_protendidas(edificio, folha, notas, c, criados) -> None:
    """OBRA-3 R02, folha 016 (09/12/2026): a coluna de notas da entrega (memorial dos escoramentos, concreto,
    carregamentos, cobrimentos, protensão, normas) no alto da coluna do carimbo, uma embaixo da outra, encostadas à
    esquerda do carimbo e encostadas na moldura, como a entrega (o quadro da 016 vai da moldura ao carimbo). A coluna é a reserva «notas» da folha (`folha.papel`); o que não couber
    nela vai para onde couber, como o «Adicionar detalhe típico»."""
    import dataclasses

    from estructo.desenho import documento as dd
    from estructo.desenho import folha as fl
    from estructo.modelo import comandos as cm
    from estructo.modelo.emissao import _novo_id
    p = fl.papel_da_folha(folha, c)
    coluna = (p.reservas or {}).get("notas") or (p.carimbo[0], p.carimbo[3], p.moldura[2], p.moldura[3])
    topo = coluna[3]                # encostada na moldura e no carimbo, sem afastamento: o quadro das notas é a moldura
    for detalhe in notas:
        doc = dataclasses.replace(dd.de_detalhe(detalhe), id=_novo_id())
        doc.aplicacao = {"tipo": TIPO_NOTAS_PROTENDIDAS, "coluna_das_notas": True}
        dif = fl.documento_no_projeto(edificio, doc)
        cm.aplicar(edificio, dif)
        criados.append(dif)
        cx = fl.caixa_ocupada(doc) or (0.0, 0.0, 0.0, 0.0)
        largura, altura = (cx[2] - cx[0]) * 1000.0 / doc.escala, (cx[3] - cx[1]) * 1000.0 / doc.escala
        if topo - altura >= coluna[1] - 0.5 and largura <= coluna[2] - coluna[0] + 0.5:    # 0,5 mm: o traço
            posicao = (coluna[0], topo - altura)
            topo -= altura + c.espacamento_vertical
        else:
            posicao = (fl.lugar_livre(edificio, folha, largura, altura, c)
                       or fl._lugar_fora(edificio, folha, largura, altura, c))
        dif = fl.inserir_vista(edificio, folha.id, doc.id, posicao=posicao, criterios=c)
        cm.aplicar(edificio, dif)
        criados.append(dif)


def _mpa(v: float) -> str:
    return f"{float(v):g}".replace(".", ",")


def campos_das_protendidas(edificio, sobrescritas=()) -> dict[str, str]:
    """Os campos paramétricos dos típicos das vigas protendidas (pedido do Eng. Rodrigo, 09/12/2026: «o fck é um texto
    paramétrico, obtido a partir dos dados do edifício»): FCK_PROTENDIDOS = `Edificio.fck_vigas_protendidas` (Dados do
    edifício › Materiais, D-530), ECI_PROTENDIDOS = o Eci dele (NBR 6118 8.2.8, GPa) e FCKJ_PROTENSAO = o fckj no ato da protensão do critério `protensao_fckj`
    (o mesmo do dimensionamento), ambos em MPa."""
    from estructo import criterios as cr
    fckj = cr.valor_efetivo("protensao_fckj", sobrescritas, getattr(edificio, "norma", ""),
                            edificio=getattr(edificio, "id", None)).valor
    from estructo.normas.materiais_6118 import modulo_tangente_inicial
    eci = modulo_tangente_inicial(float(edificio.fck_vigas_protendidas)) / 1000.0      # NBR 6118 8.2.8, GPa
    return {"FCK_PROTENDIDOS": _mpa(edificio.fck_vigas_protendidas), "FCKJ_PROTENSAO": _mpa(fckj),
            "ECI_PROTENDIDOS": f"{eci:.1f}".replace(".", ",")}


def _com_campos(detalhe, campos: dict):
    """Cópia do detalhe típico com os campos «{NOME}» dos textos trocados pelos valores (`tipico_parametrico.CAMPO`);
    campo sem valor fica como está, para aparecer na conferência."""
    import copy

    from estructo.desenho import tipico_parametrico as tp
    if not any(a.texto and "{" in a.texto for a in detalhe.anotacoes):
        return detalhe
    novo = copy.deepcopy(detalhe)
    for a in novo.anotacoes:
        if a.texto and "{" in a.texto:
            a.texto = tp.CAMPO.sub(lambda m: str(campos.get(m.group(1), m.group(0))), a.texto)
    return novo


# EO.4 (Eng. Rodrigo, 07/12/2026): o pavimento com lajes treliçadas sai em duas folhas de lajes, positiva e negativa,
# como as 027 e 028 da entrega real da OBRA-3; o documento diz a folha e a ordem nela (`trelicada_desenho.marcar_folha`)
# D-2615 (Eng. Rodrigo, 23/12/2026): os estribos das lajes numa planta separada das de flexão, na folha dela
SUFIXOS_FOLHA = {"positiva": " - arm. positiva", "complementar": " - arm. positiva complementar", "negativa": " - arm. negativa",
                 "cisalhamento": " - arm. de cisalhamento",
                 "radier_inferior": " - radier, arm. inferior", "radier_superior": " - radier, arm. superior",      # SE.4b
                 "met_montagem": " - montagem", "met_ligacoes": " - bases e ligações", "met_conjuntos": " - conjuntos",      # MET.22
                 "met_chapas": " - chapas e lista de material", "met_lista": " - lista de material"}        # AS.2y


def _arranjo_metalico(categoria: str, docs, criterios) -> tuple[str, str]:
    """MET.22e: (uma ou várias por folha, formato) do conjunto de peças destes documentos; vazios, o de sempre."""
    from estructo.aplicacoes import trelicada_desenho as td
    return (fm.arranjo(criterios, (docs[0].aplicacao or {}).get(td.FOLHA_LAJES)) or ("", "")) if categoria == METALICAS else ("", "")


def _nas_folhas_individuais(edificio, docs, formato: str, criterios, escritorio, r, novas, criados) -> list:
    """MET.22e: cada peça na folha dela. Devolve os que não têm peça (a simbologia e a lista de material), que vão juntos como sempre."""
    from estructo.aplicacoes.metalica_folha import CHAPAS
    from estructo.aplicacoes import trelicada_desenho as td
    from estructo.modelo import emissao as em
    juntos = [d for d in docs if d.aplicacao.get(td.FOLHA_LAJES) == CHAPAS and not d.aplicacao.get("marca")]
    pecas = [d for d in docs if all(d is not x for x in juntos)]

    def titulo(sufixo: str) -> str:
        base = em.titulo_sugerido(em.CONTEUDO_METALICA, "", edificio.folhas, escritorio, "", criterios)
        return _com_sufixo(base, sufixo, edificio.folhas, "")
    fora, avisos = fm.individuais(edificio, pecas, formato, criterios, titulo, novas, criados)
    r.nao_couberam += [d.nome for d in fora]
    if pecas:
        r.resumo.append(f"{ROTULOS[METALICAS]}: {len(pecas) - len(fora)} desenho(s), um por folha em {formato}")
    r.resumo += avisos
    return juntos


def _grupos_de_folha(docs: list) -> list[tuple[str, list]]:
    """[(sufixo do título, documentos)]: um grupo só (sem sufixo) quando nenhum documento pede folha própria; senão um
    por folha pedida, na ordem positiva, negativa, cisalhamento e o resto, cada um na ordem pedida (`ordem_na_folha`)."""
    from estructo.aplicacoes import trelicada_desenho as td
    pedida = {d.id: (d.aplicacao or {}).get(td.FOLHA_LAJES) for d in docs}
    if not any(pedida.values()):
        return [("", docs)]
    saida = []
    for chave in (*SUFIXOS_FOLHA, None):
        grupo = [d for d in docs if pedida[d.id] == chave or (chave is None and pedida[d.id] not in SUFIXOS_FOLHA)]
        grupo.sort(key=lambda d: (d.aplicacao or {}).get(td.ORDEM_NA_FOLHA, 99))
        if grupo:
            saida.append((SUFIXOS_FOLHA.get(chave, ""), grupo))
    if any(s == SUFIXOS_FOLHA["met_lista"] for s, _g in saida):              # a lista tem a folha dela: a das chapas não a promete
        saida = [(" - chapas" if s == SUFIXOS_FOLHA["met_chapas"] else s, g) for s, g in saida]
    return saida


def _com_sufixo(titulo: str, sufixo: str, folhas, pavimento_id) -> str:
    """«Det. armadura das lajes - arm. positiva»; numerado como `titulo_sugerido` se o pavimento já tem uma assim."""
    base = titulo.split(" (")[0] + sufixo
    titulos = {f.titulo for f in folhas if f.pavimento_id == pavimento_id}
    if base not in titulos:
        return base
    n = 2
    while f"{base} ({n})" in titulos:
        n += 1
    return f"{base} ({n})"


def _detalhes_do_erro(erro: ValueError, docs) -> list:
    """Os detalhes que o erro da montagem nomeia. D5 (revisão de 10/12/2026): `ferros.ErroPosicao` traz o elemento
    (nome do detalhe ou «<id do documento>#k») e a escolha é por igualdade; erro sem ele cai na regra antiga, pelo
    começo da mensagem («P404 N1: ...»)."""
    elemento = getattr(erro, "elemento", None)
    if isinstance(elemento, str) and elemento:
        doc_id = elemento.split("#", 1)[0]
        return [d for d in docs if (d.nome and d.nome == elemento) or d.id == doc_id]
    return [d for d in docs if d.nome and str(erro).startswith(d.nome + " ")]


def _no_menor_formato(edificio, folha, docs, p, conteudo, criterios):
    """OBRA-3 R02 (10/12/2026, vigas do Ático e do Hall em A2 na entrega 030/019): a folha nova de vigas que recebeu
    todos os detalhes vai para o menor formato da série A, até `criterios.formato_minimo_vigas`, onde eles ainda cabem
    numa folha só (`criterios.menor_formato_vigas`). Devolve a montagem que vale; a folha fica com o formato dela."""
    from estructo.desenho import arvore_detalhes as ad
    from estructo.modelo import emissao as em
    # e a folha de lajes (cartão de 10/12/2026: a 032 do Ático, só a L401, em formato menor)
    sufixo = {"Armação de vigas": "vigas", "Armação de lajes": "lajes"}.get(conteudo)
    if sufixo is None or not getattr(criterios, f"menor_formato_{sufixo}", False) or p.novas or p.nao_couberam:
        return p
    serie = [f for f in em.FORMATOS_FOLHA if f.startswith("A") and len(f) == 2]
    minimo = getattr(criterios, f"formato_minimo_{sufixo}", "A2")
    if folha.formato not in serie or minimo not in serie:
        return p
    original = folha.formato
    for formato in serie[serie.index(original) + 1: serie.index(minimo) + 1]:
        folha.formato = formato
        try:
            q = ad.puxar_com_continuacao(edificio, folha.id, [d.id for d in docs], criterios)
        except ValueError:
            break
        if q.novas or q.nao_couberam:
            break
        p, original = q, formato
    folha.formato = original
    return p


def _puxar_sem_os_que_falham(edificio, folha, docs, criterios, max_folhas: int = 0):
    """(`puxar_com_continuacao`, [(documento, erro)]): o detalhe que o `ValueError` da montagem nomeia («P404 N1:
    marca repetida no elemento», `_detalhes_do_erro`) sai do grupo e a montagem se refaz com os outros; erro que não
    diz o detalhe tira o grupo todo. Sem nenhum que monte, (None, fora). `max_folhas`: o limite das folhas de continuação quando
    passa das 20 de sempre (MET.22d: a obra metálica com uma centena de conjuntos)."""
    from estructo.desenho import arvore_detalhes as ad
    fora = []
    while docs:
        try:
            return ad.puxar_com_continuacao(edificio, folha.id, [d.id for d in docs], criterios, *([max_folhas] if max_folhas > 20 else [])), fora
        except ValueError as erro:
            ruins = _detalhes_do_erro(erro, docs) or list(docs)
            fora += [(d, str(erro)) for d in ruins]
            docs = [d for d in docs if all(d is not x for x in ruins)]
    return None, fora


def _folha_de_formas(edificio, p, criterios, escritorio, r, novas, trocadas):
    """A folha de fôrmas do pavimento: a cópia da que já existe (em `trocadas`) ou a nova (em `novas`), já na lista."""
    from estructo.modelo import emissao as em
    f = next((x for x in edificio.folhas if x.conteudo == "Formas" and x.pavimento_id == p.id
              and not getattr(x, "locacao", "")), None)
    if f is not None:           # uma cópia: a área do corte pode crescer (volta como `alteradas`)
        return _copia_da_folha(edificio, f, trocadas)
    # 07/12/2026 (sequência das folhas): a planta do pavimento Fundação é a planta de locação
    nome = "Locação" if getattr(p, "tipo", "") == em.TIPO_FUNDACAO else "Formas"
    f = em.Folha(em.titulo_sugerido(nome, p.nome, edificio.folhas, escritorio, p.id, criterios),
                 "Formas", em.formatos_preferidos("Formas", criterios)[0], p.id)
    edificio.folhas.append(f)
    novas.append(f)
    r.resumo.append(f"Fôrmas — {p.nome}: folha {f.titulo}")
    return f


def _copia_da_folha(edificio, f, trocadas):
    i = edificio.folhas.index(f)
    edificio.folhas[i] = copy.copy(f)
    trocadas.append((i, f, edificio.folhas[i]))
    return edificio.folhas[i]


def _locacao_das_estacas(edificio, pavimento, planta, corte, criterios, r, escritorio, novas, trocadas) -> list:
    """10/12/2026 (regra geral do Eng. Rodrigo, OBRA-7 002 e 003): a obra em blocos sobre estacas sai com duas plantas
    de locação, a das estacas (esta folha, `Folha.locacao` "estacas") e a dos blocos e pilares (a planta de fôrmas do
    pavimento Fundação), com o mesmo arranjo da entrega: corte esquemático, locação geral e detalhes típicos."""
    f = _folha_das_estacas(edificio, pavimento, criterios, escritorio, r, novas, trocadas)
    return _planta_e_corte(edificio, f, pavimento, _planta_das_estacas(planta), corte, criterios, r)


def _folha_das_estacas(edificio, pavimento, criterios, escritorio, r, novas, trocadas):
    """A folha da locação das estacas do pavimento Fundação, como em `_folha_de_formas`."""
    from estructo.desenho import locacao_estacas as le
    from estructo.modelo import emissao as em
    f = next((x for x in edificio.folhas if x.conteudo == "Formas" and x.pavimento_id == pavimento.id
              and getattr(x, "locacao", "") == le.LOCACAO_ESTACAS), None)
    if f is not None:
        return _copia_da_folha(edificio, f, trocadas)
    f = em.Folha(em.titulo_sugerido("Locação das estacas", pavimento.nome, edificio.folhas, escritorio,
                                    pavimento.id, criterios),
                 "Formas", em.formatos_preferidos("Formas", criterios)[0], pavimento.id, locacao=le.LOCACAO_ESTACAS)
    edificio.folhas.append(f)
    novas.append(f)
    r.resumo.append(f"Locação das estacas — {pavimento.nome}: folha {f.titulo}")
    return f


def _planta_das_estacas(planta):
    """`planta` com a locação das estacas (None sem ela)."""
    if planta is None:
        return None
    from estructo.desenho import locacao_estacas as le

    def planta_estacas(pav, escala=None):
        return planta(pav, escala, locacao=le.LOCACAO_ESTACAS)
    if getattr(planta, "marca_da_estrutura", None) is not None:
        planta_estacas.marca_da_estrutura = planta.marca_da_estrutura       # EM.25
    if getattr(planta, "escala_da_vista", None) is not None:
        planta_estacas.escala_da_vista = planta.escala_da_vista         # GD.26
    if getattr(planta, "marca", None) is not None:
        planta_estacas.marca, planta_estacas.locacao = planta.marca, le.LOCACAO_ESTACAS
    return planta_estacas


# 10/12/2026 (OBRA-7, D-1493): a planta de fôrmas ou de locação que não cabe na escala da vista sobe de formato antes
# de cair de escala, até o A0 estendido do escritório (a entrega leva a locação em 1:50 no A0 de 1600 mm e as fôrmas no de
# 1400 mm); só na folha ainda não emitida
SEQUENCIA_FORMATOS_PLANTA = ("A4", "A3", "A2", "A1", "A0", "A0-EXT1", "A0-EXT2", "A0-EXT3")


def _planta_e_corte(edificio, folha, pavimento, planta, corte, criterios, r) -> list:
    """A planta e o corte na folha (`_planta_e_corte_no_formato`); a planta que só cabe numa escala menor que a da vista
    tenta antes os formatos maiores da `SEQUENCIA_FORMATOS_PLANTA` (D-1493), e fica no primeiro em que coube na escala
    da vista (no último, na escala que couber)."""
    from estructo.modelo import comandos as cm
    if (planta is None or folha.revisao >= 0 or folha.formato not in SEQUENCIA_FORMATOS_PLANTA
            or not getattr(criterios, "formato_cresce_planta", True)):
        return _planta_e_corte_no_formato(edificio, folha, pavimento, planta, corte, criterios, r)
    formatos = SEQUENCIA_FORMATOS_PLANTA[SEQUENCIA_FORMATOS_PLANTA.index(folha.formato):]
    feitas = {}

    def planta_lembrada(pav, escala=None):
        # a mesma planta em cada formato tentado (as cotas automáticas entram e saem iguais): feita uma vez só
        chave = (pav, escala, len(pavimento.desenhos))
        if chave not in feitas:
            feitas[chave] = planta(pav) if escala is None else planta(pav, escala)
        return feitas[chave]
    if getattr(planta, "marca", None) is not None:
        planta_lembrada.marca = planta.marca          # EM.21
        planta_lembrada.locacao = getattr(planta, "locacao", "")
    if getattr(planta, "escala_da_vista", None) is not None:
        planta_lembrada.escala_da_vista = planta.escala_da_vista        # GD.26
    if getattr(planta, "marca_da_estrutura", None) is not None:
        planta_lembrada.marca_da_estrutura = planta.marca_da_estrutura          # EM.25
    # GD.21 (22/12/2026): também uma vez só, e não a cada formato: o corte de cada escala, a caixa de cada desenho e as
    # cotas automáticas da planta (a mesma diferença entra e sai)
    # (GD.32: e a planta sem a tabela de consumo)
    caixas, cotas, textos, separadas, corte_lembrado = {}, {}, {}, {}, corte
    if corte is not None and _corte_com_escala(corte):
        def corte_lembrado(pav, escala):
            chave = ("corte", pav, escala, len(pavimento.desenhos))
            if chave not in feitas:
                feitas[chave] = corte(pav, escala)
            return feitas[chave]

    def desfazer(difs, antes):
        for dif in reversed(difs):
            cm.reverter(edificio, dif)
        folha.area_corte, folha.planta_no_pe = antes[0], antes[1]
        del r.resumo[antes[2]:]
        del r.nao_couberam[antes[3]:]
    for i, formato in enumerate(formatos):
        antes = (folha.area_corte, folha.planta_no_pe, len(r.resumo), len(r.nao_couberam))
        folha.formato = formato
        # nos formatos de passagem, sem refazer em outras escalas
        info = {"so_na_vista": i < len(formatos) - 1, "caixas": caixas, "cotas": cotas, "textos": textos,
                "separadas": separadas}
        difs = _planta_e_corte_no_formato(edificio, folha, pavimento, planta_lembrada, corte_lembrado, criterios, r, info)
        ultimo = i == len(formatos) - 1
        if not ultimo and "vista" in info and info["usada"] != info["vista"]:
            desfazer(difs, antes)
            continue
        if not ultimo and info.get("tabela_de_cargas_fora"):
            # 13/12/2026: a tabela geral de cargas também sobe o formato da locação (OBRA-1: A1 → A0, como a 002)
            desfazer(difs, antes)
            continue
        if i and info.get("usada") == info.get("vista"):
            r.resumo.append(f"{info.get('nome', 'Planta')}: formato {formato} para caber em 1:{info.get('vista')}")
            return difs
        if not (i and ultimo and info.get("usada")):
            return difs
        # 10/12/2026 (OBRA-7, fôrmas em 1:75 no A0 de 1400 mm da entrega): nem no maior formato coube na escala da
        # vista; a planta fica na escala que coube, no menor formato em que ela cabe
        usada = info["usada"]
        desfazer(difs, antes)
        for formato_menor in formatos:
            antes = (folha.area_corte, folha.planta_no_pe, len(r.resumo), len(r.nao_couberam))
            folha.formato = formato_menor
            info = {"escala_fixa": usada, "caixas": caixas, "cotas": cotas, "textos": textos,
                    "separadas": separadas}
            difs = _planta_e_corte_no_formato(edificio, folha, pavimento, planta_lembrada, corte_lembrado, criterios, r,
                                              info)
            if info.get("usada") == usada or formato_menor == formatos[-1]:
                r.resumo.append(f"{info.get('nome', 'Planta')}: formato {formato_menor} em 1:{usada} (1:"
                                f"{info.get('vista')} não coube nem no {formatos[-1]})")
                return difs
            desfazer(difs, antes)
    return []


def _planta_e_corte_no_formato(edificio, folha, pavimento, planta, corte, criterios, r, info=None) -> list:
    """A planta de fôrmas na área útil (na escala da vista; não cabendo, na seguinte de `ESCALAS_PLANTA`) e o corte
    esquemático no lugar reservado a ele, se a folha ainda não os tem. Devolve as diferenças já aplicadas."""
    from estructo.desenho import documento as dd
    from estructo.desenho import folha as fl
    from estructo.desenho import planta_folha as plf
    from estructo.modelo import comandos as cm
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    docs = {d.id: d for d in edificio.documentos}
    tem = {docs[v.documento_id].tipo for v in edificio.vistas_folha
           if v.folha_id == folha.id and v.documento_id in docs and plf.e_desenho_da_tela(docs[v.documento_id])}
    difs = []
    caixas = (info or {}).get("caixas", {})
    separadas = (info or {}).get("separadas", {})

    def sem_a_tabela(dxf) -> tuple:
        """O `planta_folha.sem_a_tabela` do desenho, uma vez por desenho (GD.32)."""
        if id(dxf) not in separadas:
            separadas[id(dxf)] = (dxf, plf.sem_a_tabela(dxf))
        return separadas[id(dxf)][1]

    def caixa_mm_de(dxf, sem_tabela=False):
        """A caixa (mm do modelo) do desenho, sem a tabela de consumo se `sem_tabela`; medida uma vez por desenho
        (GD.21)."""
        chave = (id(dxf), sem_tabela)
        if chave not in caixas:
            medido = sem_a_tabela(dxf)[0] if sem_tabela else dxf
            caixas[chave] = (dxf, plf._caixa_mm(medido))          # com o desenho: o id não volta noutro
        return caixas[chave][1]

    textos = (info or {}).get("textos", {})

    def texto_de(dxf) -> dict:
        """O texto e a assinatura do desenho, feitos uma vez por desenho (GD.26: o corte era gravado a cada formato;
        GD.32: também a planta, `PlantaSemTabela`, a mesma enquanto o desenho é o mesmo)."""
        if id(dxf) not in textos:
            textos[id(dxf)] = (dxf, plf._texto_e_assinatura(dxf))
        return textos[id(dxf)][1]

    def caixa_de(dxf, sem_tabela=False):
        return plf.caixa_do_documento(caixa_mm_de(dxf, sem_tabela))

    def por(doc, posicoes):
        dif = fl.documento_no_projeto(edificio, doc)
        cm.aplicar(edificio, dif)
        difs.append(dif)
        for escala, pos in posicoes:
            try:
                dif = fl.inserir_vista(edificio, folha.id, doc.id, escala=escala, posicao=pos, criterios=c)
            except cm.ComandoRecusado:
                continue
            cm.aplicar(edificio, dif)
            difs.append(dif)
            return escala
        cm.reverter(edificio, difs.pop())          # não entrou na folha: o documento não fica solto no projeto
        return None

    def so_a_vista(doc, escala, pos):
        """A vista de um documento que já está no projeto (o detalhe das estacas)."""
        try:
            dif = fl.inserir_vista(edificio, folha.id, doc.id, escala=escala, posicao=pos, criterios=c)
        except cm.ComandoRecusado:
            return None
        cm.aplicar(edificio, dif)
        difs.append(dif)
        return escala

    # o corte primeiro: a área reservada dele pode crescer, e a planta vai para o que sobra
    area = (fl.papel_da_folha(folha, c).reservas or {}).get("corte")
    if corte is not None and plf.TIPO_CORTE not in tem and area is not None and _corte_com_escala(corte):
        # 04/12/2026: o corte feito em cada escala tem os textos com `texto_minimo_corte` impressos; começa na
        # `escala_corte` (1:250, ~60 % do que saía); não cabendo, a área reservada cresce até A4 e, só passando
        # de A4, o corte vai à escala seguinte da lista
        a = c.afastamento_moldura / 2
        lw, lh = area[2] - area[0] - 2 * a, area[3] - area[1] - 2 * a
        n0 = int(getattr(c, "escala_corte", 250))
        candidatas = [n0] + [x for x in plf.ESCALAS_CORTE if x > n0]
        n = n0
        dxf = corte(pavimento.id, n)
        cx = caixa_de(dxf)       # GD.7: só a caixa (sem gravar o texto do DXF num documento)
        w_mm, h_mm = (cx[2] - cx[0]) * 1000.0, (cx[3] - cx[1]) * 1000.0
        cabe = w_mm / n <= lw + 1e-6 and h_mm / n <= lh + 1e-6
        if not cabe:
            # não cabe: a área reservada cresce (como no pedido de 27/11/2026 12h59), até uma folha A4, na escala
            # inicial; passando de A4, na seguinte da lista em que caiba
            for n in candidatas:
                dxf = corte(pavimento.id, n)
                cx = caixa_de(dxf)
                w_mm, h_mm = (cx[2] - cx[0]) * 1000.0, (cx[3] - cx[1]) * 1000.0
                dims = (max(area[2] - area[0], w_mm / n + 2 * a), max(area[3] - area[1], h_mm / n + 2 * a))
                if plf.cabe_em_a4(*dims):
                    break
            folha.area_corte = (round(dims[0], 1), round(dims[1], 1))
            area = fl.papel_da_folha(folha, c).reservas["corte"]
            lw, lh = area[2] - area[0] - 2 * a, area[3] - area[1] - 2 * a
            r.resumo.append(f"Corte esquemático — {pavimento.nome}: área reservada ajustada a "
                            f"{folha.area_corte[0]:g} × {folha.area_corte[1]:g} mm, em 1:{n}")
        doc = plf.documento(plf.TIPO_CORTE, f"Corte esquemático — {pavimento.nome}", dxf, n, pavimento.id,
                            caixa_mm_de(dxf), texto_de(dxf))
        _marcar_da_estrutura(doc, planta, folha, n)
        # centrado na largura e assentado no pé da área (08/12/2026, folha 002 da OBRA-3: como na entrega, o corte junto
        # do pé da folha deixa acima dele a altura do detalhe típico da sapata)
        pos = (area[0] + a + (lw - w_mm / n) / 2, area[1] + a)
        if por(doc, [(n, pos)]) is None:
            r.nao_couberam.append(doc.nome)
    elif corte is not None and plf.TIPO_CORTE not in tem and area is not None:
        # o desenho de textos fixos no modelo (sem escala): a escala é escolhida pelo menor texto (27/11/2026)
        dxf = corte(pavimento.id)
        doc = plf.documento(plf.TIPO_CORTE, f"Corte esquemático — {pavimento.nome}", dxf, 100, pavimento.id)
        cx = dd.caixa(doc)
        a = c.afastamento_moldura / 2
        w_mm, h_mm = (cx[2] - cx[0]) * 1000.0, (cx[3] - cx[1]) * 1000.0
        texto = plf.menor_texto_mm(dxf)
        # a escala em que o menor texto sai com pelo menos `texto_minimo_corte` mm (pedido de 27/11/2026 12h50)
        n, cabe = plf.escala_do_corte(w_mm, h_mm, area[2] - area[0] - 2 * a, area[3] - area[1] - 2 * a, texto,
                                      c.texto_minimo_corte)
        if not cabe:
            # não cabe: a área reservada desta folha cresce até caber, no máximo uma folha A4 (12h59)
            n, dims, texto_ok = plf.area_do_corte(w_mm, h_mm, area[2] - area[0], area[3] - area[1], a, texto,
                                                  c.texto_minimo_corte)
            folha.area_corte = (round(dims[0], 1), round(dims[1], 1))
            area = fl.papel_da_folha(folha, c).reservas["corte"]
            r.resumo.append(f"{doc.nome}: área reservada ajustada a {folha.area_corte[0]:g} × "
                            f"{folha.area_corte[1]:g} mm, em 1:{n}"
                            + ("" if texto_ok or texto is None else
                               f" (no limite de A4, texto de {texto / n:.1f} mm, menor que {c.texto_minimo_corte:g})"))
        doc.escala = n
        lw, lh = area[2] - area[0] - 2 * a, area[3] - area[1] - 2 * a
        pos = (area[0] + a + (lw - w_mm / n) / 2, area[1] + a + (lh - h_mm / n) / 2)     # centrado na área
        if por(doc, [(n, pos)]) is None:
            r.nao_couberam.append(doc.nome)
    if planta is not None and plf.TIPO_PLANTA not in tem:
        escala_da_vista = getattr(planta, "escala_da_vista", None)
        if escala_da_vista is not None:             # GD.26: as cotas antes, e a planta desenhada já com elas
            n = int(escala_da_vista())
            if getattr(c, "cotas_internas_formas", True):
                _cotar_planta(edificio, pavimento, n, difs, (info or {}).get("cotas"))
            dxf = planta(pavimento.id)[0]
        else:
            dxf, n = planta(pavimento.id)
            n = int(n)
            if getattr(c, "cotas_internas_formas", True) and _cotar_planta(
                    edificio, pavimento, n, difs, (info or {}).get("cotas")):
                dxf = planta(pavimento.id)[0]         # a planta com as cotas novas
        nome = (f"Planta de locação das estacas — {pavimento.nome}" if getattr(folha, "locacao", "")
                else f"Planta de fôrmas — {pavimento.nome}")
        usada = None
        # na escala da vista; não cabendo, nas seguintes, a planta refeita em cada uma (os textos mantêm a altura
        # impressa, pedido de 27/11/2026 12h50)
        fixa = (info or {}).get("escala_fixa")
        for e in ([int(fixa)] if fixa else [n] + [x for x in plf.ESCALAS_PLANTA if x > n]):
            if e != n and info is not None and info.get("so_na_vista") and not fixa:
                break
            if e != n:
                dxf = planta(pavimento.id, e)[0]
            # 07/12/2026: a tabela de consumo sai da planta e vai sobre o carimbo, alinhada pela direita dele
            cx = caixa_de(dxf, sem_tabela=True)
            w, h = (cx[2] - cx[0]) * 1000.0 / e, (cx[3] - cx[1]) * 1000.0 / e
            pos = fl.lugar_livre(edificio, folha, w, h, c)
            if pos is None and e == n and _pe_livre(edificio, folha, c):
                # EO.2 (07/12/2026, OBRA-3): a planta de 21 m caía para 1:75 só por causa da faixa dos detalhes
                # típicos no pé da folha, vazia; na entrega real a planta vai em 1:50 na altura toda da folha e os
                # detalhes típicos ficam ao lado. A planta fica na escala da vista e ocupa o pé (`planta_no_pe`)
                folha.planta_no_pe = True
                pos = fl.lugar_livre(edificio, folha, w, h, c)
                if pos is None:
                    folha.planta_no_pe = False
            if pos is not None:
                # GD.21: o documento (o texto do DXF e a marca do modelo) só do desenho que achou lugar; antes, um por
                # formato e escala tentados (OBRA-7: até 8 formatos por pavimento)
                dxf_planta, da_tabela = sem_a_tabela(dxf)
                tabela = plf.tabela_a_parte(dxf, da_tabela)         # nova a cada vez: a folha a estica
                doc = plf.documento(plf.TIPO_PLANTA, nome, dxf_planta, e, pavimento.id,
                                    caixa_mm_de(dxf, sem_tabela=True), texto_de(dxf_planta))
                _marcar_entrada(doc, planta, folha, e)
                usada = por(doc, [(e, pos)])
                if usada is not None:
                    break
        if usada is not None and tabela is not None:
            _tabela_sobre_o_carimbo(edificio, folha, doc, tabela, usada, c, por, planta)
        if info is not None:
            info.update(usada=usada, vista=n, nome=nome)
        if usada is None:
            r.nao_couberam.append(nome)
        elif usada != n:
            r.resumo.append(f"{nome}: não coube em 1:{n}, foi em 1:{usada}")
        if usada is not None:
            _tabela_de_cargas_na_folha(edificio, folha, pavimento, doc, c, so_a_vista, r, info, difs)
        if usada is not None:
            _locacao_geral_na_folha(edificio, folha, pavimento, doc, planta, c, por, r)
        if usada is not None:
            # OBRA-3 R02 (folha 012 da entrega): o pavimento encartado (a Cob. Hall) vai no alto, logo ao lado da
            # planta, antes dos detalhes típicos, que ocupam o que sobra junto das notas
            _encartes_na_folha(edificio, folha, pavimento, doc, planta, c, por, r)
        if usada is not None and getattr(folha, "locacao", ""):
            _estacas_na_folha(edificio, folha, pavimento, doc, c, so_a_vista, r, por)
        if usada is not None and getattr(c, "tipicos_formas", True):
            _tipicos_na_folha(edificio, folha, pavimento, doc, c, por, r)
    return difs


def _marcar_entrada(doc, planta, folha, escala: int) -> None:
    """EM.21 (14/12/2026): a planta desenhada aqui guarda a marca do modelo de agora (`planta.marca()`, da tela; a
    mesma do refazer da emissão, `planta_folha.chave_de_entrada`), e a 1ª emissão depois do «Gerar detalhamento» não
    a refaz se o modelo não mudou (OBRA-7: ~90 s de processador). Só a planta desenhada com a locação da folha
    (`planta.locacao`, EM.25: a das estacas): sem ela, a marca diria o contrário."""
    marca = getattr(planta, "marca", None)
    if marca is None or getattr(folha, "locacao", "") != getattr(planta, "locacao", ""):
        return
    from types import SimpleNamespace

    from estructo.desenho import planta_folha as plf
    chave = plf.chave_de_entrada(marca(), doc, SimpleNamespace(escala=int(escala)), folha)
    if chave is not None:
        doc.aplicacao["entrada"] = chave


def _marcar_da_estrutura(doc, planta, folha, escala: int) -> None:
    """EM.25 (23/12/2026): o corte esquemático e as notas de fôrmas desenhados aqui também guardam a marca da emissão
    (`planta.marca_da_estrutura()`, da tela): a 1ª emissão depois do «Gerar detalhamento» refazia todos para achar o
    mesmo desenho."""
    marca = getattr(planta, "marca_da_estrutura", None)
    if marca is None:
        return
    from types import SimpleNamespace

    from estructo.desenho import planta_folha as plf
    doc.aplicacao["entrada"] = plf.chave_de_entrada(marca(), doc, SimpleNamespace(escala=int(escala)), folha)


def _cotar_planta(edificio, pavimento, escala: int, difs, feitas: dict | None = None) -> bool:
    """EO.3 (Eng. Rodrigo, 07/12/2026): a planta de fôrmas que nunca passou pela cotagem automática (G.17) a recebe ao
    gerar a folha, também a importada do TQS. Se a planta já tem cotas (as do TQS ou lançadas à mão), nenhuma (D-1472);
    sem nenhuma, todas. Depois disso, «Cotar
    automaticamente» e as edições do usuário mandam (o registro da cotagem fica na planta). Devolve se mudou. `feitas`
    (GD.21): as cotas já calculadas desta planta em outro formato da folha, {escala: diferença}."""
    from estructo.desenho import cotagem_automatica as ca
    from estructo.modelo import comandos as cm
    if ca.registro_da_planta(edificio, pavimento.id) is not None:
        return False
    if any(d.cota_auto for d in pavimento.desenhos):
        return False
    if any(d.tipo.startswith("Cota") for d in pavimento.desenhos):
        # D-1472 (10/12/2026, OBRA-1 × entrega): com as cotas do TQS (ou lançadas à mão), nenhuma automática; as
        # cadeias de través das vigas internas atravessavam a planta e a entrega não as tem
        return False
    dif = (feitas or {}).get(escala)
    if dif is None:
        try:
            dif = ca.cotar(edificio, [pavimento.id], escala / 1000.0, ca.ESPECIES)
        except cm.ComandoRecusado:
            return False
        dif = _sem_cotas_repetidas(dif, pavimento)
        if feitas is not None:
            feitas[escala] = dif
    cm.aplicar(edificio, dif)
    difs.append(dif)
    return any(e.tipo == "DesenhoPlanta" for e in dif.criados)


TOL_COTA_REPETIDA = 0.01        # m: medida igual (as pontas no eixo da cota a menos disso)
DISTANCIA_COTA_REPETIDA = 1.0   # m: linhas de cota paralelas a menos disso medem a mesma coisa (hipótese D-1321)


def _intervalo(pontos, orientacao: str):
    k = 0 if orientacao == "horizontal" else 1
    a, b = sorted((pontos[0][k], pontos[1][k]))
    return a, b, pontos[2][1 - k]


def _cruza_viga(p, q, vigas) -> bool:
    """O segmento p–q corta o eixo de alguma viga (as duas linhas de cota estão em vãos diferentes)."""
    def lado(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    for v in vigas:
        pts = [tuple(x) for x in (getattr(v, "pontos", None) or ())]
        for a, b in zip(pts, pts[1:]):
            if lado(p, q, a) * lado(p, q, b) < 0 and lado(a, b, p) * lado(a, b, q) < 0:
                return True
    return False


def repetida(cota, existentes, vigas=()) -> bool:
    """A cota automática mede o mesmo trecho que outra cota da planta (a do TQS, a lançada à mão ou outra automática já
    aceita): mesma orientação, as mesmas pontas no eixo da cota (`TOL_COTA_REPETIDA`) e a linha no mesmo vão (nenhuma
    viga entre as duas linhas) ou a menos de `DISTANCIA_COTA_REPETIDA`. EO.3: na OBRA-3 a cadeia de través repetia
    272, 327 e 604,4 junto das cotas internas trazidas do TQS e, no salão, uma vez por viga que chega nele (hipótese
    D-1321: uma cota por vão e direção, como a entrega do escritório)."""
    a, b, pos = _intervalo(cota.pontos, cota.orientacao)
    for d in existentes:
        if len(d.pontos) < 3:
            continue
        ori = d.orientacao or ("horizontal" if abs(d.pontos[1][0] - d.pontos[0][0])
                               >= abs(d.pontos[1][1] - d.pontos[0][1]) else "vertical")
        if ori != cota.orientacao:
            continue
        a2, b2, pos2 = _intervalo(d.pontos, ori)
        if abs(a - a2) > TOL_COTA_REPETIDA or abs(b - b2) > TOL_COTA_REPETIDA:
            continue
        if abs(pos - pos2) <= DISTANCIA_COTA_REPETIDA:
            return True
        meio = (a + b) / 2
        p, q = ((meio, pos), (meio, pos2)) if ori == "horizontal" else ((pos, meio), (pos2, meio))
        if not _cruza_viga(p, q, vigas):
            return True
    return False


def _sem_cotas_repetidas(dif, pavimento):
    """A diferença da cotagem sem as cotas que repetem uma que a planta já tem (ou outra da mesma cotagem); as tiradas ficam lembradas no registro
    da planta como apagadas («Cotar automaticamente» não as devolve)."""
    from estructo.modelo.comandos import Diferenca, Entrada
    existentes = [d for d in pavimento.desenhos if d.tipo.startswith("Cota") and not d.cota_auto]
    criados, tiradas = [], []
    for e in dif.criados:
        if e.tipo == "DesenhoPlanta" and repetida(e.objeto, existentes, pavimento.vigas):
            tiradas.append(e.objeto.cota_auto)
            continue
        if e.tipo == "DesenhoPlanta":
            existentes.append(e.objeto)            # as aceitas também contam para as seguintes
        criados.append(e)
    if not tiradas:
        return dif
    indice = len(pavimento.desenhos)
    saida = []
    for e in criados:
        if e.tipo == "DesenhoPlanta":
            e = Entrada(e.id, e.tipo, e.pavimento_id, indice, e.objeto)
            indice += 1
        elif e.tipo == "CotagemPlanta":
            e.objeto.apagadas = list(e.objeto.apagadas) + tiradas
        saida.append(e)
    return Diferenca(dif.descricao, dif.edificio_id, criados=tuple(saida), alterados=dif.alterados,
                     apagados=dif.apagados)


def biblioteca_de_tipicos():
    """A biblioteca do escritório (a das Configurações); sem ela, a padrão do instalador (DT.1). None se não há."""
    from estructo.desenho import detalhes_tipicos as dt
    bib = dt.biblioteca_do_escritorio()
    if bib is None and dt.caminho_da_padrao() is not None:
        try:
            bib = dt.biblioteca_padrao()
        except (dt.ArquivoInvalido, OSError, ValueError):
            return None
    return bib


def tipicos_do_pavimento(edificio, pavimento, criterios, biblioteca) -> list:
    """EO.3: os detalhes típicos (da `biblioteca`) da folha de fôrmas do pavimento: a escolha lembrada nos critérios
    (`tipicos_por_pavimento`) ou, sem ela, os sugeridos pelo que o pavimento tem (`formas_entrega.tipicos_sugeridos`)."""
    from estructo.desenho import formas_entrega as fe
    if biblioteca is None:
        return []
    escolha = (getattr(criterios, "tipicos_por_pavimento", None) or {}).get(pavimento.id)
    nomes = escolha if escolha is not None else fe.tipicos_sugeridos(edificio, pavimento)
    por_nome = {}
    for d in biblioteca.detalhes:
        por_nome.setdefault(d.nome, d)
    return [por_nome[n] for n in nomes if n in por_nome]


def _estacas_na_folha(edificio, folha, pavimento, planta_doc, c, vista, r, por=None) -> None:
    """10/12/2026 (Eng. Rodrigo, OBRA-7 002): o detalhe da armação das estacas (o do FundaCalc, D-254) vai na folha da
    locação das estacas, na escala do documento (1:25, `estacas_do_modelo.ESCALA`), no alto da faixa entre a planta e as
    notas, antes dos detalhes típicos; sai das folhas dos blocos (já tem vista, não fica livre)."""
    from estructo.desenho import folha as fl
    from estructo.desenho import locacao_estacas as le
    pavs = {pavimento.id} | {p.id for p in le.outras_fundacoes(edificio, pavimento)}
    com_vista = {v.documento_id for v in edificio.vistas_folha}
    docs = sorted((d for d in edificio.documentos if le.e_detalhe_de_estaca(d) and d.pavimento_id in pavs
                   and d.id not in com_vista), key=lambda d: d.nome)
    zona = _zona_ao_lado(edificio, folha, planta_doc, c)
    postos = []
    for doc in docs:
        cx = fl.caixa_ocupada(doc) or (0.0, 0.0, 0.0, 0.0)
        larg, alt = (cx[2] - cx[0]) * 1000.0 / doc.escala, (cx[3] - cx[1]) * 1000.0 / doc.escala
        pos = _lugar_na_zona(edificio, folha, larg, alt, zona, c) or fl.lugar_livre(edificio, folha, larg, alt, c)
        if pos is None:
            r.nao_couberam.append(doc.nome)
            continue
        if vista(doc, doc.escala, pos) is not None:
            postos.append(doc.nome)
    docs_proj = {d.id: d for d in edificio.documentos}
    ja_tem = any((getattr(docs_proj.get(v.documento_id), "aplicacao", None) or {}).get("estacas")
                 for v in fl.vistas_da_folha(edificio, folha.id))
    if por is not None and not ja_tem:
        # D-1497 (OBRA-7 002): a tabela «FUNDAÇÃO» (blocos, diâmetro, número e comprimento das estacas) logo depois
        from estructo.desenho import documento as dd
        from estructo.desenho import planta_folha as plf
        dxf = le.dxf_da_tabela(edificio, pavimento, le.linhas_da_fundacao(edificio, pavimento))
        if dxf is not None:
            tab = plf.documento(plf.TIPO_TABELA, f"Fundação — {pavimento.nome}", dxf, le.ESCALA_TABELA, pavimento.id)
            tab.aplicacao["estacas"] = True
            cx = dd.caixa(tab)
            larg, alt = ((cx[2] - cx[0]) * 1000.0 / le.ESCALA_TABELA, (cx[3] - cx[1]) * 1000.0 / le.ESCALA_TABELA)
            pos = _lugar_na_zona(edificio, folha, larg, alt, zona, c) or fl.lugar_livre(edificio, folha, larg, alt, c)
            if pos is None:
                r.nao_couberam.append(tab.nome)
            else:
                por(tab, [(le.ESCALA_TABELA, pos)])
                postos.append("tabela Fundação")
    if postos:
        r.resumo.append(f"Locação das estacas — {pavimento.nome}: " + ", ".join(postos))


def _tipicos_na_folha(edificio, folha, pavimento, planta_doc, c, por, r) -> None:
    """EO.3 (Eng. Rodrigo, 07/12/2026): os detalhes típicos da planta na folha de fôrmas, como na entrega do escritório:
    numa coluna entre a planta e as notas, de cima para baixo (cada um no primeiro lugar livre, de cima para baixo,
    junto das notas); o que não couber ali vai ao pé da folha ou a outro lugar livre e, por fim, para
    fora do papel (não sai na emissão), como no «Adicionar detalhe típico». A folha que já tem algum detalhe típico fica
    como está (a escolha do usuário)."""
    import dataclasses

    from estructo.desenho import documento as dd
    from estructo.desenho import folha as fl
    from estructo.modelo.emissao import _novo_id
    docs = {d.id: d for d in edificio.documentos}
    if any(_escolhido_pelo_usuario(docs.get(v.documento_id)) for v in fl.vistas_da_folha(edificio, folha.id)):
        return
    detalhes = tipicos_do_pavimento(edificio, pavimento, c, biblioteca_de_tipicos())
    if not detalhes:
        return
    zona = _zona_ao_lado(edificio, folha, planta_doc, c)
    postos = []
    for det in detalhes:
        doc = dataclasses.replace(dd.de_detalhe(det), id=_novo_id())
        cx = fl.caixa_ocupada(doc) or (0.0, 0.0, 0.0, 0.0)
        larg, alt = (cx[2] - cx[0]) * 1000.0 / doc.escala, (cx[3] - cx[1]) * 1000.0 / doc.escala
        pos = _lugar_na_zona(edificio, folha, larg, alt, zona, c)
        pos = (pos or fl.lugar_no_pe(edificio, folha, larg, alt, c) or fl.lugar_livre(edificio, folha, larg, alt, c)
               or fl._lugar_fora(edificio, folha, larg, alt, c))
        if por(doc, [(doc.escala, pos)]) is not None:
            postos.append(det.nome)
    if postos:
        r.resumo.append(f"Detalhes típicos — {pavimento.nome}: " + ", ".join(postos))


def _titulo_das_sapatas(edificio, conteudo: str, titulo: str, escritorio: bool, criterios) -> str:
    """OBRA-3 R02, folha 003 (08/12/2026): fundação só em sapatas sai «Armadura das sapatas», o assunto da entrega do
    escritório; o nome padrão dos critérios (quando preenchido) e os outros tipos de fundação ficam como estão."""
    from estructo.modelo import emissao as em
    padrao = em.TITULOS_ESCRITORIO.get(conteudo, "")
    # D-1544 (OBRA-2, 10/12/2026): só em blocos sobre estacas, «Armadura dos blocos» (entrega 003–005)
    novo = TITULOS_POR_FUNDACAO.get(getattr(edificio, "fundacao", ""))
    if (not escritorio or conteudo != "Armação de fundações" or novo is None
            or em.nome_padrao(conteudo, escritorio, criterios) != padrao or not titulo.startswith(padrao)):
        return titulo
    return novo + titulo[len(padrao):]


TITULO_SAPATAS = "Armadura das sapatas"
TITULO_BLOCOS = "Armadura dos blocos"
TITULOS_POR_FUNDACAO = {"Sapatas": TITULO_SAPATAS, "Blocos sobre estacas": TITULO_BLOCOS}


def _zona_ao_lado(edificio, folha, planta_doc, c):
    """A faixa entre a planta e as notas (x0, y0, x1, y1 em mm de papel), na altura toda da moldura."""
    from estructo.desenho import folha as fl
    p = fl.papel_da_folha(folha, c)
    a = c.afastamento_moldura
    v_planta = next((v for v in edificio.vistas_folha if v.folha_id == folha.id and v.documento_id == planta_doc.id),
                    None)
    caixa_planta = fl.caixa_no_papel(v_planta, planta_doc) if v_planta is not None else None
    limite = ((p.reservas or {}).get("notas") or p.carimbo)[0] - a
    x0 = (caixa_planta[2] + c.espacamento_horizontal) if caixa_planta is not None else p.moldura[0] + a
    return (x0, p.moldura[1] + a, limite, p.moldura[3] - a)


def folha_da_tabela_de_cargas(edificio, pavimento, estrito: bool = True):
    """13/12/2026 (planta de cargas): a prancha de locação que recebe a tabela geral de cargas, como na entrega da
    OBRA-1 (002, «LOCAÇÃO DAS ESTACAS DA FUNDAÇÃO / TABELA GERAL DE CARGAS»): a locação das estacas, quando a obra tem
    estacas; senão a planta de fôrmas (locação) do pavimento Fundação. Sem `estrito`, a obra com estacas emitida antes
    da folha da locação das estacas (10/12/2026) usa a planta de locação. None sem a folha."""
    from estructo.desenho import locacao_estacas as le
    quer = le.LOCACAO_ESTACAS if le.tem_estacas(edificio) else ""
    folhas = [f for f in edificio.folhas if f.conteudo == "Formas" and f.pavimento_id == pavimento.id]
    achada = next((f for f in folhas if (getattr(f, "locacao", "") or "") == quer), None)
    if achada is None and not estrito:
        achada = next(iter(folhas), None)
    return achada


TIPO_OBS_TABELA_CARGAS = "obs_tabela_cargas"


def _tamanho_no_papel(doc) -> tuple[float, float]:
    """(largura, altura) em mm de papel."""
    from estructo.desenho import documento as dd
    from estructo.desenho import folha as fl
    cx = (fl.caixa_ocupada(doc) if doc.tipo == "detalhe_tipico" else None) or dd.caixa(doc)
    return (cx[2] - cx[0]) * 1000.0 / doc.escala, (cx[3] - cx[1]) * 1000.0 / doc.escala


def _com_valores(detalhe, valores: str | None):
    """PC.4: na planta NBR 6122 as cargas podem ser de cálculo; o «(VALORES CARACTERÍSTICOS)» fixo do detalhe típico da
    biblioteca dá lugar a `valores`. Sem ele (tabela geral), o detalhe como está."""
    import copy
    fixo = "(VALORES CARACTERÍSTICOS)"
    if not valores or not any(fixo in (a.texto or "") for a in detalhe.anotacoes):
        return detalhe
    novo = copy.deepcopy(detalhe)
    for a in novo.anotacoes:
        if a.texto:
            a.texto = a.texto.replace(fixo, f"({valores})")
    return novo


def observacoes_da_tabela_de_cargas(tabela_doc, criterios=None) -> list:
    """13/12/2026 (Eng. Rodrigo: as observações e a figura dos eixos «entram como detalhe típico»): os documentos dos
    detalhes típicos da biblioteca nomeados em `CriteriosPranchas.tipicos_tabela_cargas`, com o campo
    {SERIES_TABELA_CARGAS} = séries da tabela; ainda fora do projeto (vão junto da tabela, logo abaixo dela)."""
    import dataclasses

    from estructo.desenho import documento as dd
    from estructo.desenho import tipico_obs_tabela_cargas as to
    from estructo.modelo.emissao import _novo_id
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    nomes = list(getattr(c, "tipicos_tabela_cargas", []) or [])
    if not nomes:
        return []
    por_nome = _tipicos_por_nome()
    series = (tabela_doc.aplicacao or {}).get("series")
    campos = {to.CAMPO_SERIES: str(series)} if series is not None else {}
    saida = []
    for nome in nomes:
        if nome not in por_nome:
            continue
        detalhe = _com_valores(_com_campos(por_nome[nome], campos), (tabela_doc.aplicacao or {}).get("valores"))
        doc = dataclasses.replace(dd.de_detalhe(detalhe), id=_novo_id(), pavimento_id=tabela_doc.pavimento_id)
        doc.aplicacao = {"tipo": TIPO_OBS_TABELA_CARGAS, "tabela": tabela_doc.id}
        saida.append(doc)
    return saida


def _bloco_da_tabela(tabela_doc, obs, c) -> tuple[float, float, list]:
    """(largura, altura, [(doc, dx, dy)]) da tabela com as observações embaixo, alinhadas à esquerda; dx, dy = canto
    inferior esquerdo de cada um a partir do canto inferior esquerdo do bloco."""
    tamanhos = [_tamanho_no_papel(tabela_doc)] + [_tamanho_no_papel(d) for d in obs]
    gap = c.espacamento_vertical
    altura = tamanhos[0][1] + sum(gap + h for _w, h in tamanhos[1:])
    largura = max(w for w, _h in tamanhos)
    saida, topo = [], altura
    for d, (_w, h) in zip([tabela_doc, *obs], tamanhos):
        saida.append((d, 0.0, topo - h))
        topo -= h + gap
    return largura, altura, saida


def _lugar_da_tabela_de_cargas(edificio, folha, planta_doc, w, h, c):
    from estructo.desenho import folha as fl
    zona = _zona_ao_lado(edificio, folha, planta_doc, c)
    return _lugar_na_zona(edificio, folha, w, h, zona, c) or fl.lugar_livre(edificio, folha, w, h, c)


def _tabela_de_cargas_na_folha(edificio, folha, pavimento, planta_doc, c, so_a_vista, r, info=None,
                               difs=None) -> None:
    """13/12/2026: a tabela geral de cargas gerada na Documentação (`planta_cargas_desenho`, ainda sem vista) entra na
    prancha de locação no alto, junto das notas e ao lado da planta (entrega da OBRA-1, 002). Não cabendo, marca
    `info` para a folha nova subir de formato (A1 → A0)."""
    from estructo.desenho import planta_folha as plf
    from estructo.modelo.emissao import TIPO_FUNDACAO
    if getattr(pavimento, "tipo", "") != TIPO_FUNDACAO or folha_da_tabela_de_cargas(edificio, pavimento) is not folha:
        return
    com_vista = {v.documento_id for v in edificio.vistas_folha}
    doc = next((d for d in edificio.documentos if d.tipo == plf.TIPO_PLANTA_CARGAS and d.id not in com_vista
                and d.pavimento_id in ("", pavimento.id)), None)
    if doc is None:
        return
    obs = observacoes_da_tabela_de_cargas(doc, c)
    w, h, partes = _bloco_da_tabela(doc, obs, c)
    pos = _lugar_da_tabela_de_cargas(edificio, folha, planta_doc, w, h, c)
    if pos is not None and so_a_vista(doc, doc.escala, (pos[0] + partes[0][1], pos[1] + partes[0][2])) is not None:
        _observacoes_na_folha(edificio, folha, partes[1:], pos, c, difs if difs is not None else [])
        r.resumo.append(f"Tabela geral de cargas — {pavimento.nome}: 1:{doc.escala}")
    else:
        r.nao_couberam.append("Tabela geral de cargas")
        if info is not None:           # `_planta_e_corte` tenta o formato seguinte
            info["tabela_de_cargas_fora"] = True


def _observacoes_na_folha(edificio, folha, partes, origem, c, difs) -> None:
    """As observações (documentos fora do projeto) no projeto e na folha, cada uma em origem + (dx, dy)."""
    from estructo.desenho import folha as fl
    from estructo.modelo import comandos as cm
    for d, dx, dy in partes:
        dif = fl.documento_no_projeto(edificio, d)
        cm.aplicar(edificio, dif)
        difs.append(dif)
        try:
            dif = fl.inserir_vista(edificio, folha.id, d.id, posicao=(origem[0] + dx, origem[1] + dy), criterios=c)
        except cm.ComandoRecusado:
            continue
        cm.aplicar(edificio, dif)
        difs.append(dif)


def tabela_de_cargas_na_locacao(edificio, doc, criterios=None):
    """13/12/2026: a tabela geral de cargas `doc` (nova ou trocada) no projeto e, havendo a prancha de locação, nela,
    no lugar da tabela anterior (o canto superior direito fica) ou, sem ela, no alto ao lado da planta. Devolve
    (diferença numa ação só, sem aplicar; folha onde entrou ou None)."""
    from estructo.modelo import comandos as cm
    difs, folha = _tabela_de_cargas_aplicada(edificio, doc, criterios)
    for d in reversed(difs):
        cm.reverter(edificio, d)
    return cm.Diferenca("Tabela geral de cargas", edificio.id,
                        criados=tuple(e for d in difs for e in d.criados),
                        alterados=tuple(e for d in difs for e in d.alterados),
                        apagados=tuple(e for d in difs for e in d.apagados)), folha


def _tabela_de_cargas_aplicada(edificio, doc, criterios=None):
    from estructo.desenho import folha as fl
    from estructo.desenho import planta_folha as plf
    from estructo.modelo import comandos as cm
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    difs = []
    antiga = next((d for d in edificio.documentos if d.tipo == plf.TIPO_PLANTA_CARGAS
                   and d.pavimento_id in ("", doc.pavimento_id)), None)
    vista_antiga = next((v for v in edificio.vistas_folha if antiga is not None and v.documento_id == antiga.id),
                        None)
    # as observações anteriores (detalhe típico da tabela) saem junto
    obs_antigas = [d.id for d in edificio.documentos
                   if (d.aplicacao or {}).get("tipo") == TIPO_OBS_TABELA_CARGAS
                   and d.pavimento_id in ("", doc.pavimento_id)]
    ids = ([v.id for v in edificio.vistas_folha if v.documento_id in obs_antigas] + obs_antigas
           + ([vista_antiga.id] if vista_antiga else []) + ([antiga.id] if antiga is not None else []))
    if ids:                         # a tabela anterior sai (com a vista dela); a nova toma o lugar
        dif = cm.apagar(edificio, ids)
        cm.aplicar(edificio, dif)
        difs.append(dif)
    dif = fl.documento_no_projeto(edificio, doc)
    cm.aplicar(edificio, dif)
    difs.append(dif)
    pav = next((p for p in edificio.pavimentos if p.id == doc.pavimento_id), None)
    folha = folha_da_tabela_de_cargas(edificio, pav, estrito=False) if pav is not None else None
    if folha is None:
        return difs, None
    docs = {d.id: d for d in edificio.documentos}
    planta_doc = next((docs[v.documento_id] for v in fl.vistas_da_folha(edificio, folha.id)
                       if getattr(docs.get(v.documento_id), "tipo", "") == plf.TIPO_PLANTA), None)
    obs = observacoes_da_tabela_de_cargas(doc, c)
    w, h, partes = _bloco_da_tabela(doc, obs, c)
    pos = None                       # canto inferior esquerdo do bloco (tabela + observações)
    if vista_antiga is not None:     # o canto superior direito da tabela anterior fica onde estava
        (wa, ha), (wn, hn) = _tamanho_no_papel(antiga), _tamanho_no_papel(doc)
        pos = (vista_antiga.posicao[0] + wa - wn - partes[0][1], vista_antiga.posicao[1] + ha - hn - partes[0][2])
    if pos is None and planta_doc is not None:
        pos = _lugar_da_tabela_de_cargas(edificio, folha, planta_doc, w, h, c)
    if pos is None:                  # sem lugar no papel: fora dele, como o «Adicionar detalhe típico» (o usuário a move)
        pos = fl.lugar_livre(edificio, folha, w, h, c) or fl._lugar_fora(edificio, folha, w, h, c)
    try:
        dif = fl.inserir_vista(edificio, folha.id, doc.id, escala=doc.escala,
                               posicao=None if pos is None else (pos[0] + partes[0][1], pos[1] + partes[0][2]),
                               criterios=c)
    except cm.ComandoRecusado:
        return difs, None
    cm.aplicar(edificio, dif)
    difs.append(dif)
    _observacoes_na_folha(edificio, folha, partes[1:], pos, c, difs)
    return difs, folha


def dxf_da_locacao_geral(edificio, pavimento):
    """O DXF da locação geral dos eixos (1:`ESCALA_LOCACAO_GERAL`) pelo modelo de agora; None sem o que desenhar."""
    from estructo.desenho import config_dwg as cd
    from estructo.desenho import esquema_plotagem as ep
    from estructo.desenho import formas_entrega as fe
    from estructo.desenho import planta_dxf as pd
    tracos = fe.tracos_da_locacao_geral(edificio, pavimento)
    if not tracos:
        return None
    try:
        config = cd.do_edificio(edificio.config_dwg, ep.do_edificio(edificio.esquema_plotagem))
    except Exception:  # noqa: BLE001 (configuração inválida: a de fábrica)
        config = cd.padrao()
    return pd.gravar(tracos, config, None, "mm", fe.ESCALA_LOCACAO_GERAL)[0]


def _locacao_geral_na_folha(edificio, folha, pavimento, planta_doc, planta, c, por, r) -> None:
    """EO.3 (D-1325): na folha da planta de locação, a locação geral dos eixos em relação ao terreno (1:200), no
    alto da faixa entre a planta e as notas, como na entrega (002)."""
    from estructo.desenho import documento as dd
    from estructo.desenho import folha as fl
    from estructo.desenho import formas_entrega as fe
    from estructo.desenho import planta_folha as plf
    from estructo.modelo.emissao import TIPO_FUNDACAO
    if getattr(pavimento, "tipo", "") != TIPO_FUNDACAO:
        return
    docs = {d.id: d for d in edificio.documentos}
    if any(docs.get(v.documento_id) is not None and docs[v.documento_id].tipo == plf.TIPO_LOCACAO_GERAL
           for v in fl.vistas_da_folha(edificio, folha.id)):
        return
    dxf = dxf_da_locacao_geral(edificio, pavimento)
    if dxf is None:
        return
    n = fe.ESCALA_LOCACAO_GERAL
    doc = plf.documento(plf.TIPO_LOCACAO_GERAL, "Locação geral dos eixos", dxf, n, pavimento.id)
    _marcar_entrada(doc, planta, folha, n)               # SF.3
    cx = dd.caixa(doc)
    w, h = (cx[2] - cx[0]) * 1000.0 / n, (cx[3] - cx[1]) * 1000.0 / n
    pos = _lugar_na_zona(edificio, folha, w, h, _zona_ao_lado(edificio, folha, planta_doc, c), c) or \
        fl.lugar_livre(edificio, folha, w, h, c)
    if pos is not None and por(doc, [(n, pos)]) is not None:
        r.resumo.append(f"Locação geral dos eixos — {pavimento.nome}: 1:{n}")


def _encartes_na_folha(edificio, folha, pavimento, planta_doc, planta, c, por, r) -> None:
    """EO.3 (D-1323): os pavimentos pequenos encartados nesta folha (`formas_entrega.destino_do_encarte`), na escala da
    planta, no primeiro lugar livre entre a planta e as notas, de cima para baixo e junto da planta (a 012 da entrega
    da OBRA-3 põe a Cob. Hall no alto, ao lado da planta, e os detalhes típicos à direita e abaixo dela)."""
    from estructo.desenho import documento as dd
    from estructo.desenho import folha as fl
    from estructo.desenho import formas_entrega as fe
    from estructo.desenho import planta_folha as plf
    ja = {d.pavimento_id for d in edificio.documentos if getattr(d, "tipo", "") == plf.TIPO_PLANTA
          for v in fl.vistas_da_folha(edificio, folha.id) if v.documento_id == d.id}
    for enc in sorted(edificio.pavimentos, key=lambda p: p.cota):
        if enc.id in ja or fe.destino_do_encarte(edificio, enc) is not pavimento:
            continue
        dxf, n = planta(enc.id)
        n = int(n)
        dxf_planta, _tabela = plf.separar_tabela(dxf)
        nome = f"Planta de fôrmas — {enc.nome}"
        doc = plf.documento(plf.TIPO_PLANTA, nome, dxf_planta, n, enc.id)
        _marcar_entrada(doc, planta, folha, n)          # EM.25
        cx = dd.caixa(doc)
        w, h = (cx[2] - cx[0]) * 1000.0 / n, (cx[3] - cx[1]) * 1000.0 / n
        pos = _lugar_na_zona(edificio, folha, w, h, _zona_ao_lado(edificio, folha, planta_doc, c), c,
                             junto_da_planta=True) or fl.lugar_livre(edificio, folha, w, h, c)
        if pos is None or por(doc, [(n, pos)]) is None:
            r.nao_couberam.append(nome)
        else:
            r.resumo.append(f"{nome}: encartado na folha de {pavimento.nome}")


def _lugar_na_zona(edificio, folha, largura: float, altura: float, zona, c,
                   junto_da_planta: bool = False) -> tuple[float, float] | None:
    """Canto inferior esquerdo (mm) do primeiro lugar livre da `zona` (x0, y0, x1, y1 em mm de papel), varrendo da
    direita para a esquerda (junto das notas) e de cima para baixo, fora das vistas da folha (com o espaçamento dos critérios), do
    carimbo e das reservas que não são a dos detalhes típicos."""
    from estructo.desenho import folha as fl
    p = fl.papel_da_folha(folha, c)
    docs = {d.id: d for d in edificio.documentos}
    vistas = fl.vistas_da_folha(edificio, folha.id)
    # a reserva do corte esquemático só conta enquanto o corte não está na folha: posto, vale a caixa dele (a 002 da
    # entrega põe o detalhe da sapata logo acima do corte, dentro da altura que a reserva guardava)
    corte_posto = any(getattr(docs.get(v.documento_id), "tipo", "") == "corte_esquematico" for v in vistas)
    ocupados = [p.carimbo] + [r for k, r in (p.reservas or {}).items()
                              if k != "detalhes_tipicos" and not (k == "corte" and corte_posto)]
    for v in vistas:
        rr = fl.caixa_no_papel(v, docs[v.documento_id]) if v.documento_id in docs else None
        if rr is not None:
            ocupados.append((rr[0] - c.espacamento_horizontal, rr[1] - c.espacamento_vertical,
                             rr[2] + c.espacamento_horizontal, rr[3] + c.espacamento_vertical))
    x0, y0, x1, y1 = zona
    # em coluna junto das notas, como na entrega (009: as esperas no topo e os cobrimentos embaixo delas): da direita
    # para a esquerda e, em cada posição, de cima para baixo
    if junto_da_planta:            # o encarte: de cima para baixo e, em cada altura, da esquerda (junto da planta)
        y = y1 - altura
        while y >= y0 - 1e-9:
            x = x0
            while x + largura <= x1 + 1e-9:
                rr = (x, y, x + largura, y + altura)
                if not any(fl._cruza(rr, o) for o in ocupados):
                    return (x, y)
                x += 5.0
            y -= 5.0
        return None
    x = x1 - largura
    while x >= x0 - 1e-9:
        y = y1 - altura
        while y >= y0 - 1e-9:
            rr = (x, y, x + largura, y + altura)
            if not any(fl._cruza(rr, o) for o in ocupados):
                return (x, y)
            y -= 5.0
        x -= 5.0
    return None


def _cortes_sem_folha(edificio) -> list:
    """Os cortes do edifício (`Edificio.cortes` do tipo «edificio») que ainda não têm o desenho numa folha."""
    from estructo.desenho import cortes_edificio as ce
    com_vista = {v.documento_id for v in edificio.vistas_folha}
    ja = {(d.aplicacao or {}).get("corte_id") for d in edificio.documentos
          if ce.e_corte_do_edificio(d) and d.id in com_vista}
    return [c for c in edificio.cortes if getattr(c, "tipo", "") == "edificio" and c.id not in ja]


def _folhas_de_cortes(edificio, escritorio, criterios, r, novas, prontos=None, planta=None) -> list:
    """EO.2: um desenho por corte do edifício (`Edificio.cortes` do tipo «edificio»; sem nenhum, os automáticos que
    `gerar` pôs no modelo, que voltam em `r.cortes` para a tela gravar) que ainda não está em folha, nas folhas «Cortes» do edifício (dois por
    folha A1 na escala que couber, com as folhas de continuação). Devolve as diferenças já aplicadas. `prontos` (GD.23): {id do corte: documento já feito}."""
    from estructo.desenho import arvore_detalhes as ad
    from estructo.desenho import cortes_edificio as ce
    from estructo.desenho import folha as fl
    from estructo.modelo import comandos as cm
    from estructo.modelo import emissao as em
    difs, docs = [], []
    for corte in _cortes_sem_folha(edificio):             # com os automáticos de `gerar`
        doc = (prontos or {}).get(corte.id) or ce.documento(edificio, corte, criterios=criterios)
        dif = fl.documento_no_projeto(edificio, doc)
        cm.aplicar(edificio, dif)
        difs.append(dif)
        docs.append(doc)
    if not docs:
        return difs
    folha = next((f for f in reversed(edificio.folhas) if f.conteudo == ce.CONTEUDO and not f.pavimento_id
                  and f.revisao < 0), None)
    if folha is None:
        folha = em.Folha(em.titulo_sugerido(ce.CONTEUDO, "", edificio.folhas, escritorio, "", criterios),
                         ce.CONTEUDO, em.formatos_preferidos(ce.CONTEUDO, criterios)[0], "")
        edificio.folhas.append(folha)
        novas.append(folha)
    for d in docs:                      # SF.3: a 1ª emissão não refaz o corte se o modelo não mudou
        _marcar_da_estrutura(d, planta, folha, d.escala)
    p = ad.puxar_com_continuacao(edificio, folha.id, [d.id for d in docs], criterios)
    cm.aplicar(edificio, p.diferenca)
    difs.append(p.diferenca)
    for f in p.novas:
        edificio.folhas.append(f)
        novas.append(f)
    usadas = {v.folha_id for v in edificio.vistas_folha}
    if folha in novas and folha.id not in usadas:
        # OBRA-7 (10/12/2026): o corte maior que a folha nova foi todo para a continuação (que cresce até caber); a
        # folha nova vazia sai
        edificio.folhas.remove(folha)
        novas.remove(folha)
    faltam = set(p.nao_couberam)
    r.nao_couberam += [d.nome for d in docs if d.id in faltam]
    n_folhas = len({v.folha_id for v in edificio.vistas_folha if v.documento_id in {d.id for d in docs}})
    r.resumo.append(f"{ROTULOS[CORTES]}: {len(docs) - len(faltam)} corte(s) em {n_folhas} folha(s)")
    return difs


def _pe_livre(edificio, folha, c) -> bool:
    """A faixa dos detalhes típicos no pé da folha existe e está vazia (nenhuma vista dentro dela)."""
    from estructo.desenho import folha as fl
    faixa = (fl.papel_da_folha(folha, c).reservas or {}).get("detalhes_tipicos")
    if faixa is None:
        return False
    docs = {d.id: d for d in edificio.documentos}
    for v in fl.vistas_da_folha(edificio, folha.id):
        r = fl.caixa_no_papel(v, docs[v.documento_id]) if v.documento_id in docs else None
        if r is not None and fl._cruza(r, faixa):
            return False
    return True


def _tabela_sobre_o_carimbo(edificio, folha, planta_doc, tabela, escala: int, c, por, planta=None) -> None:
    """Pedido do Eng. Rodrigo (07/12/2026 12h53 Cuiabá): «deixe a tabela de quantitativos alinhada sobre o carimbo».
    A tabela de consumo da planta vira um desenho da folha, na escala da planta (o tamanho impresso não muda), com o
    canto inferior direito logo acima do carimbo, alinhado pela direita dele. Mora na coluna das notas."""
    from estructo.desenho import documento as dd
    from estructo.desenho import planta_folha as plf
    from estructo.desenho import folha as fl
    pav = next((p for p in edificio.pavimentos if p.id == planta_doc.pavimento_id), None)
    carimbo = fl.papel_da_folha(folha, c).carimbo
    largura = carimbo[2] - carimbo[0]                    # 13h20: a tabela com a largura do carimbo
    plf.esticar_tabela(tabela, largura * escala)
    doc = plf.documento(plf.TIPO_TABELA, f"Consumo previsto de materiais — {pav.nome if pav else ''}".rstrip(" —"),
                        tabela, escala, planta_doc.pavimento_id)
    doc.aplicacao["planta"] = planta_doc.id
    doc.aplicacao["coluna_das_notas"] = True
    doc.aplicacao["largura_mm"] = largura
    cx = dd.caixa(doc)
    altura = (cx[3] - cx[1]) * 1000.0 / escala
    pos = plf.posicao_da_tabela(folha, (cx[2] - cx[0]) * 1000.0 / escala, altura, c, edificio)
    if pos is not None:
        por(doc, [(escala, pos)])
        _notas_do_template(edificio, folha, planta_doc.pavimento_id, pos[1] + altura, c, por, planta)


ESCALA_NOTAS = 50          # a escala dos desenhos das notas e da simbologia (o tamanho impresso é o do template)


def _notas_do_template(edificio, folha, pavimento_id: str, topo_tabela: float, c, por, planta=None) -> None:
    """Pedido do Eng. Rodrigo (07/12/2026 13h40): as notas padrão de fôrmas do template do escritório, exatamente como
    nele, com os campos do projeto; a simbologia logo acima do carimbo (sob a tabela de consumo) e as notas logo acima
    da tabela, na largura do carimbo. Só com o template particular (fora do repositório) e nas folhas de fôrmas."""
    from estructo.desenho import planta_folha as plf
    from estructo.desenho import template_escritorio as te
    from estructo.desenho.carimbo import LARGURA_ESCRITORIO
    from estructo.desenho import folha as fl
    if not te.leva_notas(edificio, folha, c):
        return
    carimbo = fl.papel_da_folha(folha, c).carimbo
    k = (carimbo[2] - carimbo[0]) / LARGURA_ESCRITORIO
    n = int(round(ESCALA_NOTAS / k)) if k < 1.0 else ESCALA_NOTAS
    for tipo, nome, dxf, y in (
            (plf.TIPO_SIMBOLOGIA, "Simbologia", te.simbologia(n), carimbo[1] + te.FAIXA_SIMBOLOGIA[0] * k),
            (plf.TIPO_NOTAS, "Notas de fôrmas", te.notas(edificio, n), topo_tabela)):
        if dxf is None:
            continue
        doc = plf.documento(tipo, nome, dxf, n, pavimento_id)
        doc.aplicacao["coluna_das_notas"] = True
        if tipo == plf.TIPO_NOTAS:
            _marcar_da_estrutura(doc, planta, folha, n)
        from estructo.desenho import documento as dd
        cx = dd.caixa(doc)
        x = carimbo[0] + cx[0] * 1000.0 / n
        por(doc, [(n, (x, y + (cx[1] * 1000.0 / n if tipo == plf.TIPO_SIMBOLOGIA else 0.0)))])


def _corte_com_escala(corte) -> bool:
    """`corte(pavimento_id, escala)` refaz o corte na escala, com os textos de altura impressa fixa (04/12/2026)."""
    import inspect
    try:
        return "escala" in inspect.signature(corte).parameters
    except (TypeError, ValueError):
        return False


def _folha_de_perspectivas(edificio, escritorio: bool, criterios=None):
    """A folha «Perspectivas» (G.10): o documento das quatro quinas na faixa à esquerda do carimbo, encostado no alto
    à esquerda, e a NOTA logo acima do carimbo. Devolve (folha, diferenças já aplicadas)."""
    from estructo import perspectiva as pv
    from estructo.desenho import folha as fl
    from estructo.desenho import perspectivas_folha as pf
    from estructo.modelo import comandos as cm
    from estructo.modelo import emissao as em
    from estructo.modelo.pranchas import CriteriosPranchas
    c = criterios or CriteriosPranchas()
    conteudo = "Perspectivas"
    folha = em.Folha(em.titulo_sugerido(conteudo, "", edificio.folhas, escritorio, "", criterios), conteudo,
                     em.formatos_preferidos(conteudo, criterios)[0], "")
    p = fl.papel_da_folha(folha, c)
    a = c.afastamento_moldura
    x0, y0, x1, y1 = p.faixas_livres[1]                # a faixa à esquerda do carimbo, sem as áreas reservadas
    for k, r in (p.reservas or {}).items():
        if k == "notas" or r[0] >= x1 or r[2] <= x0:
            x1 = min(x1, r[0]) if k == "notas" and r[0] < x1 and r[3] > y0 else x1
            continue
        if r[1] <= y0 + 1e-6:                            # corte e detalhes típicos: no pé
            y0 = max(y0, r[3])
    areas = [(x0, y0, x1, y1)]
    # a outra opção: a largura toda da moldura, acima do carimbo e da NOTA (a que der figuras maiores fica)
    notas = (p.reservas or {}).get("notas")
    estilo = pv.EstiloPerspectiva.de_dict(getattr(c, "estilo_perspectiva", None) or None)
    # 08/12/2026: a NOTA (perspectiva só ilustrativa) só se o estilo pede; a entrega 001 do escritório não tem
    _larg_n, alt_n = pf.tamanho_da_nota_mm() if estilo.nota else (0.0, 0.0)
    # G.10b2: a perspectiva isolada do pavimento na coluna do carimbo, acima da NOTA (no alto à direita, como a
    # prancha 001); com ela, as quatro quinas ficam só na faixa à esquerda do carimbo
    pavimento = pf.pavimento_isolado(edificio, estilo)
    coluna = notas or (p.carimbo[0], p.carimbo[3], p.carimbo[2], p.moldura[3])
    # G.10b4: o QR code do modelo 3D com as INSTRUÇÕES logo acima da NOTA (com o link do modelo nos critérios)
    doc_qr = None
    # 08/12/2026: o bloco do Viewer 3D (celular, QR, INSTRUÇÕES e NOTA do escritório) no alto da coluna do carimbo
    doc_viewer = pf.documento_do_viewer(estilo.link_modelo) if estilo.bloco_viewer else None
    if doc_viewer is not None:
        pavimento = None
    if estilo.link_modelo and doc_viewer is None:
        larg_q, _alt_q = pf.tamanho_do_qr_mm()
        if larg_q <= coluna[2] - coluna[0] - a:
            doc_qr = pf.documento_do_qr(estilo.link_modelo)
    alt_qr = (pf.tamanho_do_qr_mm()[1] + 2 * a) if doc_qr is not None else 0.0
    area_pav = (coluna[0], coluna[1] + alt_n + 3 * a + alt_qr, coluna[2], p.moldura[3])
    doc_pav = None
    if pavimento is not None and area_pav[3] - area_pav[1] > 8 * a:
        try:
            doc_pav = pf.documento_do_pavimento(edificio, pavimento, area_pav[2] - area_pav[0] - 2 * a,
                                                area_pav[3] - area_pav[1] - 2 * a, estilo)
        except ValueError:
            doc_pav = None
    base = (notas[3] if notas is not None else p.carimbo[3]) + (0.0 if notas is not None else alt_n + 2 * a)
    if base < p.moldura[3] - 4 * a and doc_pav is None and doc_viewer is None:
        areas.append((p.moldura[0], max(base, y0), p.moldura[2], p.moldura[3]))
    # 28/11/2026: o vazio da coluna do carimbo entre o pavimento isolado e o QR/NOTA recebe os detalhes ampliados
    vazio = None
    if doc_pav is not None:
        from estructo.desenho.documento import caixa as _cx
        cp = _cx(doc_pav)
        kp = 1000.0 / doc_pav.escala
        altura_pav = (cp[3] + pf.ALTURA_TITULO_PAVIMENTO_MM / 2 * doc_pav.escala / 1000.0 - cp[1]) * kp
        vazio = (coluna[0] + a, area_pav[1], coluna[2] - a, area_pav[3] - a - altura_pav - a)
        if vazio[3] - vazio[1] < VAZIO_MINIMO_MM:
            vazio = None
    opcoes = []
    for area in areas:
        extra = None
        if vazio is not None and area is areas[0]:
            x0a, ya = area[0] + a, area[3] - a                      # o canto de cima à esquerda da área
            extra = (vazio[0] - x0a, ya - vazio[3], vazio[2] - x0a, ya - vazio[1])
        try:
            opcoes.append((pf.documento(edificio, area[2] - area[0] - 2 * a, area[3] - area[1] - 2 * a, estilo,
                                        area_extra_mm=extra), area))
        except ValueError:
            continue
    if not opcoes:
        raise ValueError("a folha não comporta as perspectivas")
    doc, esquerda = min(opcoes, key=lambda o: o[0].escala)
    nota = pf.documento_da_nota() if estilo.nota else None
    difs = []
    edificio.folhas.append(folha)                      # a vista precisa da folha (tirada de novo por quem chama)
    try:
        # 28/11/2026 15h30 Cuiabá: cada perspectiva (com as chamadas e os detalhes dela) e o título são desenhos
        # próprios na folha, que se arrastam e trocam de escala sozinhos; na montagem, todos na mesma origem
        partes = pf.separar(doc)
        for d in (*partes, *([nota] if nota is not None else [])):
            dif = fl.documento_no_projeto(edificio, d)
            cm.aplicar(edificio, dif)
            difs.append(dif)
        cx = dd_caixa(doc)
        k = 1000.0 / doc.escala
        topo = cx[3] + pf.ALTURA_TITULO_MM / 2 * doc.escala / 1000.0       # o título passa meia altura do ponto
        pos = (esquerda[0] + a + cx[0] * k, esquerda[3] - a - (topo - cx[1]) * k)
        ref = fl._referencia(doc)
        zero = (pos[0] - ref[0] * k, pos[1] - ref[1] * k)        # o ponto (0, 0) do documento no papel
        for d in partes:
            r = fl._referencia(d)
            dif = fl.inserir_vista(edificio, folha.id, d.id, posicao=(zero[0] + r[0] * k, zero[1] + r[1] * k),
                                   criterios=c)
            cm.aplicar(edificio, dif)
            difs.append(dif)
        if doc_viewer is not None:                     # no alto da coluna, alinhado à esquerda dela
            dif = fl.documento_no_projeto(edificio, doc_viewer)
            cm.aplicar(edificio, dif)
            difs.append(dif)
            cv = dd_caixa(doc_viewer)
            kv = 1000.0 / doc_viewer.escala
            pos_v = (coluna[0] + a + cv[0] * kv, p.moldura[3] - a - (cv[3] - cv[1]) * kv)
            dif = fl.inserir_vista(edificio, folha.id, doc_viewer.id, posicao=pos_v, criterios=c)
            cm.aplicar(edificio, dif)
            difs.append(dif)
        if doc_pav is not None:                        # no alto da coluna, alinhado à esquerda dela
            dif = fl.documento_no_projeto(edificio, doc_pav)
            cm.aplicar(edificio, dif)
            difs.append(dif)
            cp = dd_caixa(doc_pav)
            kp = 1000.0 / doc_pav.escala
            topo_p = cp[3] + pf.ALTURA_TITULO_PAVIMENTO_MM / 2 * doc_pav.escala / 1000.0
            pos_p = (area_pav[0] + a + cp[0] * kp, area_pav[3] - a - (topo_p - cp[1]) * kp)
            dif = fl.inserir_vista(edificio, folha.id, doc_pav.id, posicao=pos_p, criterios=c)
            cm.aplicar(edificio, dif)
            difs.append(dif)
        area = (p.reservas or {}).get("notas") or (p.carimbo[0], p.carimbo[3], p.carimbo[2], p.moldura[3])
        amm, pos_n = 0.0, (area[0] + a / 2, area[1])
        if nota is not None:
            cn = dd_caixa(nota)
            kn = 1000.0 / nota.escala
            amm = (cn[3] - cn[1]) * kn
            # o x 0 da nota (início das linhas) na borda esquerda do carimbo; a caixa do centro da linha mais curta
            pos_n = (area[0] + a / 2 + cn[0] * kn, min(area[1] + a, p.moldura[3] - a - amm))
        if nota is not None and pf.tamanho_da_nota_mm()[0] <= area[2] - area[0] - a / 2:
            dif = fl.inserir_vista(edificio, folha.id, nota.id, posicao=pos_n, criterios=c)
            cm.aplicar(edificio, dif)
            difs.append(dif)
        if doc_qr is not None:                         # G.10b4: acima da NOTA, alinhado à esquerda dela
            dif = fl.documento_no_projeto(edificio, doc_qr)
            cm.aplicar(edificio, dif)
            difs.append(dif)
            cq = dd_caixa(doc_qr)
            kq = 1000.0 / doc_qr.escala
            base_q = pos_n[1] + amm + 2 * a                # o pé das instruções a 2 afastamentos do topo da NOTA
            pos_q = (area[0] + a / 2 + cq[0] * kq, base_q)
            dif = fl.inserir_vista(edificio, folha.id, doc_qr.id, posicao=pos_q, criterios=c)
            cm.aplicar(edificio, dif)
            difs.append(dif)
    finally:
        edificio.folhas.remove(folha)
    return folha, difs


def dd_caixa(doc):
    from estructo.desenho import documento as dd
    from estructo.desenho import folha as fl
    return dd.caixa(fl.na_folha(doc)) or (0.0, 0.0, 0.0, 0.0)
