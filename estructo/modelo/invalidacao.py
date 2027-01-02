"""Diferenças alimentando a invalidação (H.4b = G.1; pedidos PRC-03 e PRC-04; PLANEJAMENTO 8.3). Sem Qt.

Cada diferença confirmada pelo `Historico` (e cada desfazer ou refazer) passa por `invalidar`:

- quais plantas de fôrmas mudaram: a planta do elemento; para o pilar, todas as plantas por onde
  ele passa, antes e depois da mudança (nasce/morre pode ter mudado);
- se o processamento global é obrigatório: vem do plano do `estructo.processamento` (assinaturas
  das plantas contra o último global, D-16), que é a fonte persistida; desfazer até o conteúdo do
  último global volta a liberar o processamento do pavimento (equivalência da 8.3);
- as folhas emitidas que dependem das plantas alteradas passam a "Atualizar" (D-345, decisão do Eng. Rodrigo de
  14/11/2026: só as folhas em que houve alteração): fôrmas, locação e cargas do pavimento alterado ou do edifício
  todo; as de armação, quando os detalhes delas mudam (abaixo). Todas as folhas do edifício entram na contagem do
  plano (PRC-04).

P.7g (DOC-20): além do modelador, mudar um documento de desenho do edifício (detalhe de armadura) marca as folhas
que têm vista dele, e mexer numa vista (posição, escala, recorte; criar ou apagar) marca a folha dela. Cada folha
marcada guarda o que mudou (`emissao.registrar_alteracao`), para a descrição automática da revisão (DOC-21).

SF.1 (Eng. Rodrigo, 19/12/2026): além da revisão da emissão, toda folha (gerada, emitida ou não) cujo desenho ficou
para trás fica «Desatualizada» (`Folha.desatualizada`, `_marcar_desatualizadas`): a de fôrmas, locação, cargas,
cortes e perspectivas quando a planta dela (ou o edifício, na folha do edifício) muda; a de armação quando um detalhe
dela muda (editor, processamento) ou quando a fôrma de um elemento detalhado nela muda (`posicao_modelo` do detalhe).
Os desenhos da própria folha (planta, corte, notas e tabela refeitos, `planta_folha.e_desenho_da_tela`) e a
disposição das vistas são a folha sendo montada: não marcam. A marca sai quando a folha é atualizada («Gerar
detalhamento», «Atualizar folha» ou a emissão, que refazem os desenhos do modelo de agora).

Hipótese conservadora (DUVIDAS D-21): desfazer também marca as folhas e nunca devolve uma folha de
"Atualizar" para "Emitida", porque a emissão registrada não guarda o conteúdo para comparar.
SF.3 (23/12/2026): a folha de cortes do edifício e a de perspectivas não mostram cotas, textos, eixos nem cargas, e
não são marcadas por eles; a folha com um pavimento encartado é marcada quando ele muda; mudar a linha de um corte
marca as plantas que a desenham e a folha do corte do edifício (`marcar_cortes`; as linhas não passam pelo `Historico`).
SF.6: criar ou mudar um eixo marca todas as folhas com planta de fôrmas e a da locação geral; o terreno ligado em
qualquer pavimento, a da locação geral; e o corte do edifício posto noutra folha a marca com qualquer planta.
SF.5: a tabela geral de cargas muda com as reações, conferidas depois do global (`desenho.tabela_cargas_folha`).

`invalidar_edificio` faz o mesmo para a janela Dados do edifício, que não passa pelo `Historico`.
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.modelo import emissao as em
from estructo.modelo.emissao import ATUALIZAR


@dataclass(frozen=True)
class Invalidacao:
    edificio_id: str
    plantas: tuple[str, ...]          # ids das plantas de fôrmas alteradas
    global_obrigatorio: bool
    folhas_para_atualizar: tuple[str, ...]   # ids das folhas emitidas que passaram a "Atualizar"
    folhas_desatualizadas: int        # todas as folhas do edifício (emitidas ou não)

    @property
    def vazia(self) -> bool:
        return not self.plantas


def _plantas_da_entrada(entrada) -> set[str]:
    if entrada.tipo != "Pilar":
        return {entrada.pavimento_id} if entrada.pavimento_id else set()
    plantas: set[str] = set()
    for obj in (entrada.objeto, entrada.antes, entrada.depois):
        if obj is not None:
            plantas |= {lc.pavimento_id for lc in obj.lances}
            plantas |= {obj.nasce_pavimento_id, obj.morre_pavimento_id} - {""}
    return plantas


def plantas_alteradas(dif) -> list[str]:
    plantas: set[str] = set()
    for entrada in (*dif.criados, *dif.alterados, *dif.apagados):
        plantas |= _plantas_da_entrada(entrada)
    if getattr(dif, "niveis", None):                   # AS.2d: a cota de um pavimento muda também os vizinhos
        plantas |= {n.id for n in dif.niveis[1]}
    return sorted(plantas)


_ANOTACOES = ("DesenhoPlanta", "Eixo")
_DOCUMENTACAO = ("DocumentoDesenho", "VistaFolha")


def _objetos(entrada):
    return [o for o in (entrada.objeto, entrada.antes, entrada.depois) if o is not None]


def _alteracoes_do_modelador(dif) -> list[list[str]]:
    """[natureza, tipo, nome] das entradas do modelador, na ordem da diferença."""
    saida = []
    for entrada in (*dif.criados, *dif.alterados, *dif.apagados):
        if entrada.tipo in _DOCUMENTACAO:
            continue
        nome = next((str(o.nome) for o in _objetos(entrada) if getattr(o, "nome", "")), "")
        natureza = em.ANOTACAO if entrada.tipo in _ANOTACOES else em.FORMA
        item = [natureza, entrada.tipo, "" if natureza == em.ANOTACAO else nome]
        if item not in saida:
            saida.append(item)
    return saida


def _marcar_documentacao(edificio, dif) -> list[str]:
    """Documentos e vistas alterados (P.7g): as folhas com vista do documento, ou a folha da vista."""
    marcadas = []

    def marcar(folha_id, natureza, tipo, nome):
        f = next((x for x in edificio.folhas if x.id == folha_id), None)
        if f is not None and em.registrar_alteracao(f, natureza, tipo, nome) and f.id not in marcadas:
            marcadas.append(f.id)

    for entrada in (*dif.criados, *dif.alterados, *dif.apagados):
        if entrada.tipo == "DocumentoDesenho":
            from estructo.desenho.verificacao import so_verificacao
            if so_verificacao(entrada.antes, entrada.depois):     # P.7j: verificar não muda o desenho
                continue
            doc = _objetos(entrada)[-1]
            for v in edificio.vistas_folha:
                if v.documento_id == entrada.id:
                    marcar(v.folha_id, em.DETALHAMENTO, doc.tipo, doc.nome)
            # P.9f: o elemento feito por aplicação está no memorial do edifício e no do pavimento dele
            tipo_app = (getattr(doc, "aplicacao", None) or {}).get("tipo")
            if tipo_app in ("sapata", "alavanca", "muro"):
                for f in edificio.folhas:
                    if em.e_memorial(f) and f.pavimento_id in ("", None, doc.pavimento_id):
                        marcar(f.id, em.DETALHAMENTO, tipo_app, doc.nome)
        elif entrada.tipo == "VistaFolha":
            for v in _objetos(entrada):
                marcar(v.folha_id, em.DISPOSICAO, "VistaFolha", "")
    return marcadas


_CHAVES_DO_ELEMENTO = ("viga_id", "pilar_id", "laje_id", "bloco_id", "escada_id", "cortina_id", "elemento_id")
# o detalhe que se liga ao elemento pelo nome («P1», «P1 Lance 2», «B1=B3»): pilares e fundações
_TIPOS_PELO_NOME = {"armadura_pilar": ("Pilar",), "armadura_fundacao": ("BlocoEstacas", "Sapata", "Tubulao", "VigaAlavanca"),
                    "armadura_muro": ("Muro",), "armadura_consolo": ("Consolo",), "armadura_calice": ("Pilar", "BlocoEstacas", "Sapata"), "armadura_escada": ("Escada",)}


def _nomes_do_detalhe(nome: str) -> set[str]:
    return {x for x in (nome or "").split(" ")[0].split("=") if x}


def _detalha(doc, entrada, nome: str) -> bool:
    """SF.1: o detalhe `doc` (montado ou ainda pendente, M10: lido sem montar) é a armadura do elemento da `entrada`
    (mudado no modelador)? Pela posição no modelo (BIM.8), pelo id gravado pela aplicação (viga, pilar, laje...), pelo
    nome (pilares e fundações) e, na planta de armação de lajes, por qualquer laje do pavimento dela."""
    from estructo.modelo.documentos_sob_demanda import campo_do_item
    tipo = campo_do_item(doc, "tipo", "")
    ids = {x.get("id") for x in ((campo_do_item(doc, "posicao_modelo") or {}).get("elementos") or ())
           if isinstance(x, dict)}
    ap = campo_do_item(doc, "aplicacao") or {}
    if isinstance(ap, dict):
        ids |= {ap.get(k) for k in _CHAVES_DO_ELEMENTO if ap.get(k)}
        if ap.get("tipo") in ("painel_pi", "montagem_paineis_pi", "montagem_alveolares", "montagem_vigotas"):      # PRE.23: a peça sai em várias lajes; D-4544
            ids |= {*(ap.get("lajes") or ()), *(ap.get("de_pe") or ())}
        if ap.get("tipo") == "montagem_pecas":                          # PRE.17: a planta com as vigas e os pilares que sobem nela
            ids |= set(ap.get("elementos") or ())
        if isinstance(ap.get("conjunto"), dict):           # VI.10e8: os lances e o patamar que saem num detalhe só
            ids |= {*(ap["conjunto"].get("lances") or ()), ap["conjunto"].get("patamar")}
    if entrada.id in ids:
        return True
    if entrada.tipo in _TIPOS_PELO_NOME.get(tipo, ()) and nome and nome in _nomes_do_detalhe(campo_do_item(doc, "nome")):
        return True
    pav = campo_do_item(doc, "pavimento_id", "")
    return tipo == "armadura_laje" and entrada.tipo == "Laje" and bool(pav) and pav == entrada.pavimento_id


def _marcar_desatualizadas(edificio, dif, plantas, alteracoes) -> list[str]:
    """SF.1: as folhas (qualquer status) cujo desenho ficou para trás com esta diferença; devolve as recém-marcadas."""
    if not edificio.folhas:
        return []
    from estructo.desenho.folha import e_armadura
    from estructo.desenho.planta_folha import TIPO_PLANTA_CARGAS, e_desenho_da_tela
    from estructo.desenho.verificacao import so_verificacao
    folhas = {f.id: f for f in edificio.folhas}
    novas: list[str] = []

    def marcar(f, natureza, tipo, nome):
        if em.marcar_desatualizada(f, natureza, tipo, nome) and f.id not in novas:
            novas.append(f.id)

    por_documento: dict[str, list[str]] | None = None
    for entrada in (*dif.criados, *dif.alterados, *dif.apagados):      # detalhes mudados (editor, processamento)
        if entrada.tipo != "DocumentoDesenho":
            continue
        doc = _objetos(entrada)[-1]
        cargas = doc.tipo == TIPO_PLANTA_CARGAS      # SF.5: desfazer a atualização traz as cargas antigas de volta
        if (e_desenho_da_tela(doc) and not cargas) or so_verificacao(entrada.antes, entrada.depois):
            continue
        if por_documento is None:          # uma passada pelas vistas (o processamento muda centenas de detalhes)
            por_documento = {}
            for v in edificio.vistas_folha:
                if v.folha_id in folhas:
                    por_documento.setdefault(v.documento_id, []).append(v.folha_id)
        for f_id in por_documento.get(entrada.id, ()):
            marcar(folhas[f_id], em.DETALHAMENTO, doc.tipo, "" if cargas else doc.nome)
    if plantas:
        mostradas, do_edificio = _desenhos_nas_folhas(edificio)
        armacao = {f.id for f in edificio.folhas if e_armadura(f.conteudo)}
        mudados = {entrada.id: entrada for entrada in (*dif.criados, *dif.alterados, *dif.apagados)
                   if entrada.tipo not in _DOCUMENTACAO and entrada.tipo not in _ANOTACOES}
        for f in edificio.folhas:
            for natureza, tipo, nome in _mudancas_na_folha(f, plantas, alteracoes, mostradas, do_edificio):
                marcar(f, natureza, tipo, nome)
        if mudados and armacao:
            nomes = {i: next((str(o.nome) for o in _objetos(x) if getattr(o, "nome", "")), "")
                     for i, x in mudados.items()}
            from estructo.modelo.documentos_sob_demanda import id_do_item, itens_crus
            docs = {id_do_item(x): x for x in itens_crus(edificio.documentos)}     # sem montar os pendentes (M10)
            for v in edificio.vistas_folha:
                d = docs.get(v.documento_id) if v.folha_id in armacao else None
                if d is None:
                    continue
                for i, entrada in mudados.items():
                    if _detalha(d, entrada, nomes[i]):
                        marcar(folhas[v.folha_id], em.FORMA, entrada.tipo, nomes[i])
    return novas


def invalidar(projeto, dif) -> Invalidacao:
    e = next((x for x in projeto.edificios if x.id == dif.edificio_id), None)
    plantas = tuple(plantas_alteradas(dif))
    if e is None:
        return Invalidacao(dif.edificio_id, (), False, (), 0)
    _marcar_desatualizadas(e, dif, plantas, _alteracoes_do_modelador(dif) if plantas else ())
    marcadas = _marcar_documentacao(e, dif)
    marcadas += [i for i in _marcar_eixos_e_terreno(e, dif) if i not in marcadas]
    if not plantas:
        return Invalidacao(e.id, (), False, tuple(marcadas), len(marcadas))
    for f_id in _marcar_folhas(e, _alteracoes_do_modelador(dif), plantas):
        if f_id not in marcadas:
            marcadas.append(f_id)
    return Invalidacao(e.id, plantas, global_obrigatorio(projeto, e), tuple(marcadas), len(e.folhas))


# SF.3: o que não tem sólido no modelo não aparece nos cortes do edifício nem nas perspectivas
_SO_COM_SOLIDOS = ("Cortes", "Perspectivas")
_SEM_SOLIDO = ("CargaPontual", "CargaCobertura", "CargaReservatorio", "CargaEmpuxo", "ImpactoPilar",
               "AlinhamentoAlvenaria")


def _que_a_folha_mostra(folha, alteracoes, mostradas) -> list:
    """As alterações do modelador que mudam o desenho da folha (sem nenhuma conhecida, os dados do edifício)."""
    if not alteracoes:
        return [[em.DADOS, "", ""]]
    if folha.conteudo not in _SO_COM_SOLIDOS or folha.id in mostradas:         # com uma planta posta nela, tudo
        return list(alteracoes)
    return _com_solido(alteracoes)


def _com_solido(alteracoes) -> list:
    return [a for a in alteracoes if a[0] != em.ANOTACAO and a[1] not in _SEM_SOLIDO]


def _mudancas_na_folha(folha, plantas, alteracoes, mostradas, do_edificio) -> list:
    """O que mudou no desenho da folha com as `plantas` alteradas; [] = nada. SF.6: o corte do edifício posto na folha de
    um pavimento (ou de armação) muda com o sólido de qualquer planta."""
    from estructo.desenho.planta_folha import TIPO_CORTE_EDIFICIO
    if _depende_das_plantas(folha, plantas, mostradas):
        return _que_a_folha_mostra(folha, alteracoes, mostradas)
    if TIPO_CORTE_EDIFICIO in do_edificio.get(folha.id, ()) and (not alteracoes or _com_solido(alteracoes)):
        # não a fôrma do elemento: na folha de armação ela quer dizer «o detalhe espera o global»
        return [[em.DETALHAMENTO, TIPO_CORTE_EDIFICIO, ""]]
    return []


def _desenhos_nas_folhas(edificio) -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """({id da folha: ids dos pavimentos das plantas de fôrmas nela, o próprio e os encartados}, {id da folha: tipos dos
    desenhos do edifício inteiro nela, `planta_folha.TIPOS_DO_EDIFICIO`}), sem montar os documentos pendentes (M10)."""
    from estructo.desenho.planta_folha import TIPO_PLANTA, TIPOS_DO_EDIFICIO
    from estructo.modelo.documentos_sob_demanda import campo_do_item, id_do_item, itens_crus
    pavimento, tipos = {}, {}
    for d in itens_crus(edificio.documentos):
        tipo = campo_do_item(d, "tipo")
        if tipo == TIPO_PLANTA:
            pavimento[id_do_item(d)] = campo_do_item(d, "pavimento_id", "")
        elif tipo in TIPOS_DO_EDIFICIO:
            tipos[id_do_item(d)] = tipo
    mostradas: dict[str, set[str]] = {}
    do_edificio: dict[str, set[str]] = {}
    for v in edificio.vistas_folha:
        if pavimento.get(v.documento_id):
            mostradas.setdefault(v.folha_id, set()).add(pavimento[v.documento_id])
        elif v.documento_id in tipos:
            do_edificio.setdefault(v.folha_id, set()).add(tipos[v.documento_id])
    return mostradas, do_edificio


def _plantas_mostradas(edificio) -> dict[str, set[str]]:
    return _desenhos_nas_folhas(edificio)[0]


def _marcar_eixos_e_terreno(edificio, dif) -> list[str]:
    """SF.6: os eixos são do edifício (a entrada não tem pavimento) e aparecem em todas as plantas de fôrmas e na locação
    geral; a locação geral também mostra o terreno, da referência externa de qualquer pavimento. Devolve os ids das
    folhas emitidas que passaram a «Atualizar»."""
    entradas = (*dif.criados, *dif.alterados, *dif.apagados)
    eixos = any(x.tipo == "Eixo" for x in entradas)
    terreno = any(x.tipo == "DesenhoPlanta" and _leva_terreno(o) for x in entradas for o in _objetos(x))
    if not (eixos or terreno) or not edificio.folhas:
        return []
    from estructo.desenho.planta_folha import TIPO_LOCACAO_GERAL
    mostradas, do_edificio = _desenhos_nas_folhas(edificio)
    marcadas = []
    for f in edificio.folhas:
        geral = TIPO_LOCACAO_GERAL in do_edificio.get(f.id, ())
        itens = [[em.ANOTACAO, "Eixo", ""]] if eixos and (geral or f.id in mostradas) else []
        itens += [[em.ANOTACAO, "DesenhoPlanta", ""]] if terreno and geral else []
        for item in itens:
            em.marcar_desatualizada(f, *item)
            if em.registrar_alteracao(f, *item) and f.id not in marcadas:
                marcadas.append(f.id)
    return marcadas


def _leva_terreno(desenho) -> bool:
    from estructo.desenho import referencia_externa as rx
    return rx.e_referencia(desenho) and bool(rx.config(desenho).get("terreno"))


def marcar_cortes(edificio, dono, antes, depois, exceto=frozenset()) -> list[str]:
    """SF.3: as linhas de corte do `dono` (o edifício ou um pavimento) passaram de `antes` a `depois`: ficam para trás as
    plantas que as desenham (todas, no corte do edifício) e a folha com o desenho do corte do edifício mudado. O corte
    apagado não marca a folha dele: não há de onde refazer o desenho. `exceto`: ids de folhas
    já desenhadas com as linhas novas. Devolve os ids das folhas marcadas."""
    from estructo.desenho.planta_folha import TIPO_CORTE_EDIFICIO
    from estructo.modelo.documentos_sob_demanda import campo_do_item, id_do_item, itens_crus
    velhos, novos = {c.id: c for c in antes}, {c.id: c for c in depois}
    mudados = {i for i in velhos.keys() | novos.keys() if velhos.get(i) != novos.get(i)}
    if not mudados or not edificio.folhas:
        return []
    alvo = {f_id: [em.ANOTACAO, "CortePlanta", ""] for f_id, pavs in _plantas_mostradas(edificio).items()
            if dono is edificio or dono.id in pavs}
    corte_do_doc = {id_do_item(d): (campo_do_item(d, "aplicacao") or {}).get("corte_id")
                    for d in itens_crus(edificio.documentos) if campo_do_item(d, "tipo") == TIPO_CORTE_EDIFICIO}
    itens = [(f_id, item) for f_id, item in alvo.items()]
    itens += [(v.folha_id, [em.DETALHAMENTO, TIPO_CORTE_EDIFICIO, novos[corte_do_doc[v.documento_id]].titulo])
              for v in edificio.vistas_folha if corte_do_doc.get(v.documento_id) in mudados & novos.keys()]
    folhas = {f.id: f for f in edificio.folhas}
    marcadas = []
    for f_id, item in itens:
        if f_id in folhas and f_id not in exceto:
            em.marcar_desatualizada(folhas[f_id], *item)
            em.registrar_alteracao(folhas[f_id], *item)
            if f_id not in marcadas:
                marcadas.append(f_id)
    return marcadas


def _depende_das_plantas(folha, plantas, mostradas) -> bool:
    """D-345 (Eng. Rodrigo, 14/11/2026: marcar só as folhas em que houve alteração): a folha de fôrmas, locação ou
    cargas do pavimento alterado, ou do edifício todo, muda com o modelador; a folha de armação muda quando os
    detalhes dela mudam (o redimensionamento refaz o documento, que marca as folhas que o mostram)."""
    from estructo.desenho.folha import e_armadura
    if e_armadura(folha.conteudo):
        return False
    return (not folha.pavimento_id or folha.pavimento_id in plantas
            or not mostradas.get(folha.id, set()).isdisjoint(plantas))         # SF.3: o pavimento encartado nela


def _marcar_folhas(edificio, alteracoes=(), plantas=()) -> list[str]:
    """Mudança no modelador: as folhas emitidas que dependem das plantas alteradas (D-345), com o que mudou."""
    marcadas = []
    mostradas, do_edificio = _desenhos_nas_folhas(edificio)
    for folha in edificio.folhas:
        if folha.status not in (em.EMITIDA, ATUALIZAR):
            continue
        mudancas = _mudancas_na_folha(folha, plantas, alteracoes, mostradas, do_edificio)
        for natureza, tipo, nome in mudancas:
            em.registrar_alteracao(folha, natureza, tipo, nome)
        if mudancas and folha.status == ATUALIZAR:
            marcadas.append(folha.id)
    return marcadas


def global_obrigatorio(projeto, edificio) -> bool:
    from estructo import processamento as prc
    return not edificio.processamento.existe or bool(
        prc.plantas_alteradas(edificio, edificio.processamento, projeto.criterios))


def _detalhamento_pendente(projeto, edificio) -> bool:
    """SF.7: algum grupo com detalhamento não foi processado por inteiro com o modelo de agora (o Dimensionar de uma aba
    resolve os esforços, mas o detalhe na folha continua o da fôrma antiga)."""
    from estructo import processamento as prc
    from estructo.execucao_global import DETALHES_DO_GRUPO
    registro = edificio.processamento
    if not registro.existe:
        return True
    atuais = prc.assinaturas_da_analise(edificio, projeto.criterios)
    return bool(prc.plantas_alteradas(edificio, registro, projeto.criterios, atuais)) or not (
        set(DETALHES_DO_GRUPO) <= prc.grupos_em_dia(edificio, registro, projeto.criterios, atuais))


def _detalhe_para_tras(edificio, folha) -> bool:
    from estructo.modelo.documentos_sob_demanda import por_id
    docs = por_id(edificio.documentos)
    vistos = (docs.get(v.documento_id) for v in edificio.vistas_folha if v.folha_id == folha.id)
    return any(d is not None and d.desatualizado for d in vistos)


def invalidar_edificio(projeto, edificio, referencia) -> Invalidacao:
    """Janela Dados do edifício (troca do conteúdo inteiro): compara as assinaturas de fôrmas do
    estado de referência (o de antes) com o atual e, se alguma mudou, marca as folhas."""
    from estructo import processamento as prc
    antes = prc.assinaturas(referencia, projeto.criterios)
    agora = prc.assinaturas(edificio, projeto.criterios)
    plantas = tuple(sorted(k for k in set(antes) | set(agora) if antes.get(k) != agora.get(k)))
    if not plantas:
        return Invalidacao(edificio.id, (), False, (), 0)
    mostradas, do_edificio = _desenhos_nas_folhas(edificio)
    for f in edificio.folhas:                     # SF.1: as folhas do pavimento mudado ficam desatualizadas
        if _mudancas_na_folha(f, plantas, (), mostradas, do_edificio):
            em.marcar_desatualizada(f, em.DADOS, "", "")
    return Invalidacao(edificio.id, plantas, global_obrigatorio(projeto, edificio),
                       tuple(_marcar_folhas(edificio, plantas=plantas)), len(edificio.folhas))


def folhas_a_atualizar(edificio) -> list[str]:
    return [f.id for f in edificio.folhas if f.status == ATUALIZAR]


def marcar_refeitas(projeto, edificio, ids, folhas=None) -> tuple[list[str], list[str]]:
    """SF.1: as folhas `ids` cujos desenhos acabaram de ser refeitos do modelo de agora ficam em dia, menos a de armação
    com fôrma de elemento mudada enquanto o detalhamento do global está pendente ou um detalhe dela ficou para trás ⚠
    (o detalhe é da fôrma antiga até o global refazê-lo). `folhas`: a lista onde marcar (a cópia da emissão); None = a do edifício. Devolve (títulos em
    dia, títulos que esperam o global)."""
    from estructo.desenho.folha import e_armadura
    pendente = None
    em_dia, falta_global = [], []
    for f in (edificio.folhas if folhas is None else folhas):
        if f.id not in ids or not f.desatualizada:
            continue
        if e_armadura(f.conteudo) and any(n == em.FORMA for n, _t, _n in f.desatualizada):
            if pendente is None:
                pendente = _detalhamento_pendente(projeto, edificio)
            if pendente or _detalhe_para_tras(edificio, f):
                falta_global.append(f.titulo)
                continue
        em.marcar_em_dia(f)
        em_dia.append(f.titulo)
    return em_dia, falta_global


def folhas_esperando_detalhe(edificio) -> list:
    """SF.6: as folhas de armação com fôrma de elemento mudada depois do detalhe que mostram."""
    from estructo.desenho.folha import e_armadura
    return [f for f in edificio.folhas
            if e_armadura(f.conteudo) and any(n == em.FORMA for n, _t, _n in f.desatualizada)]


def detalhes_refeitos(edificio, gerados) -> list[str]:
    """SF.6: o global acabou de detalhar o edifício (`gerados`: os documentos que ele calculou, já aplicados): a folha de
    armação deixa de esperar por ele quando todos os detalhes dela saíram deste cálculo e nenhum ficou para trás
    (editado, verificado ou do TQS, marcados ⚠). O detalhe que mudou já marcou a folha pelo próprio nome. Devolve os
    títulos das folhas que deixaram de esperar."""
    from estructo.aplicacoes.detalhar import chave
    from estructo.desenho.planta_folha import e_desenho_da_tela
    esperando = {f.id: f for f in folhas_esperando_detalhe(edificio)}
    if not esperando:
        return []
    from estructo.modelo.documentos_sob_demanda import por_id
    calculados = {chave(d) for d in gerados}
    docs = por_id(edificio.documentos)
    para_tras = set()
    for v in edificio.vistas_folha:
        d = docs.get(v.documento_id) if v.folha_id in esperando else None
        if d is not None and not e_desenho_da_tela(d) and d.tipo != "detalhe_tipico" and (
                d.desatualizado or chave(d) not in calculados):
            para_tras.add(v.folha_id)
    livres = [f for i, f in esperando.items() if i not in para_tras]
    for f in livres:
        f.desatualizada = [x for x in f.desatualizada if x[0] != em.FORMA]
    return [f.titulo for f in livres]


def folhas_desatualizadas(edificio) -> list[str]:
    """SF.1: as folhas cujo desenho ficou para trás do modelo (qualquer status da emissão)."""
    return [f.id for f in edificio.folhas if f.desatualizada]
