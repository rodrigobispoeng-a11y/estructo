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
_TIPOS_PELO_NOME = {"armadura_pilar": ("Pilar",), "armadura_fundacao": ("BlocoEstacas", "Sapata", "VigaAlavanca"),
                    "armadura_muro": ("Muro",), "armadura_escada": ("Escada",)}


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
    from estructo.desenho.planta_folha import e_desenho_da_tela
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
        if e_desenho_da_tela(doc) or so_verificacao(entrada.antes, entrada.depois):
            continue
        if por_documento is None:          # uma passada pelas vistas (o processamento muda centenas de detalhes)
            por_documento = {}
            for v in edificio.vistas_folha:
                if v.folha_id in folhas:
                    por_documento.setdefault(v.documento_id, []).append(v.folha_id)
        for f_id in por_documento.get(entrada.id, ()):
            marcar(folhas[f_id], em.DETALHAMENTO, doc.tipo, doc.nome)
    if plantas:
        armacao = {f.id for f in edificio.folhas if e_armadura(f.conteudo)}
        mudados = {entrada.id: entrada for entrada in (*dif.criados, *dif.alterados, *dif.apagados)
                   if entrada.tipo not in _DOCUMENTACAO and entrada.tipo not in _ANOTACOES}
        for f in edificio.folhas:
            if f.id not in armacao and _depende_das_plantas(f, plantas):
                for natureza, tipo, nome in alteracoes or ([em.DADOS, "", ""],):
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
    if not plantas:
        return Invalidacao(e.id, (), False, tuple(marcadas), len(marcadas))
    for f_id in _marcar_folhas(e, _alteracoes_do_modelador(dif), plantas):
        if f_id not in marcadas:
            marcadas.append(f_id)
    return Invalidacao(e.id, plantas, global_obrigatorio(projeto, e), tuple(marcadas), len(e.folhas))


def _depende_das_plantas(folha, plantas) -> bool:
    """D-345 (Eng. Rodrigo, 14/11/2026: marcar só as folhas em que houve alteração): a folha de fôrmas, locação ou
    cargas do pavimento alterado, ou do edifício todo, muda com o modelador; a folha de armação muda quando os
    detalhes dela mudam (o redimensionamento refaz o documento, que marca as folhas que o mostram)."""
    from estructo.desenho.folha import e_armadura
    if e_armadura(folha.conteudo):
        return False
    return not folha.pavimento_id or folha.pavimento_id in plantas


def _marcar_folhas(edificio, alteracoes=(), plantas=()) -> list[str]:
    """Mudança no modelador: as folhas emitidas que dependem das plantas alteradas (D-345), com o que mudou."""
    marcadas = []
    for folha in edificio.folhas:
        if folha.status not in (em.EMITIDA, ATUALIZAR):
            continue
        if not _depende_das_plantas(folha, plantas):
            continue
        for natureza, tipo, nome in alteracoes or ([em.DADOS, "", ""],):
            em.registrar_alteracao(folha, natureza, tipo, nome)
        if folha.status == ATUALIZAR:
            marcadas.append(folha.id)
    return marcadas


def global_obrigatorio(projeto, edificio) -> bool:
    from estructo import processamento as prc
    return not edificio.processamento.existe or bool(
        prc.plantas_alteradas(edificio, edificio.processamento, projeto.criterios))


def invalidar_edificio(projeto, edificio, referencia) -> Invalidacao:
    """Janela Dados do edifício (troca do conteúdo inteiro): compara as assinaturas de fôrmas do
    estado de referência (o de antes) com o atual e, se alguma mudou, marca as folhas."""
    from estructo import processamento as prc
    antes = prc.assinaturas(referencia, projeto.criterios)
    agora = prc.assinaturas(edificio, projeto.criterios)
    plantas = tuple(sorted(k for k in set(antes) | set(agora) if antes.get(k) != agora.get(k)))
    if not plantas:
        return Invalidacao(edificio.id, (), False, (), 0)
    from estructo.desenho.folha import e_armadura
    for f in edificio.folhas:                     # SF.1: as folhas do pavimento mudado ficam desatualizadas
        if not e_armadura(f.conteudo) and _depende_das_plantas(f, plantas):
            em.marcar_desatualizada(f, em.DADOS, "", "")
    return Invalidacao(edificio.id, plantas, global_obrigatorio(projeto, edificio),
                       tuple(_marcar_folhas(edificio, plantas=plantas)), len(edificio.folhas))


def folhas_a_atualizar(edificio) -> list[str]:
    return [f.id for f in edificio.folhas if f.status == ATUALIZAR]


def marcar_refeitas(projeto, edificio, ids, folhas=None) -> tuple[list[str], list[str]]:
    """SF.1: as folhas `ids` cujos desenhos acabaram de ser refeitos do modelo de agora ficam em dia, menos a de armação
    com fôrma de elemento mudada enquanto o processamento global está pendente (o detalhe é da fôrma antiga até o
    global refazê-lo). `folhas`: a lista onde marcar (a cópia da emissão); None = a do edifício. Devolve (títulos em
    dia, títulos que esperam o global)."""
    from estructo.desenho.folha import e_armadura
    pendente = None
    em_dia, falta_global = [], []
    for f in (edificio.folhas if folhas is None else folhas):
        if f.id not in ids or not f.desatualizada:
            continue
        if e_armadura(f.conteudo) and any(n == em.FORMA for n, _t, _n in f.desatualizada):
            if pendente is None:
                pendente = global_obrigatorio(projeto, edificio)
            if pendente:
                falta_global.append(f.titulo)
                continue
        em.marcar_em_dia(f)
        em_dia.append(f.titulo)
    return em_dia, falta_global


def folhas_desatualizadas(edificio) -> list[str]:
    """SF.1: as folhas cujo desenho ficou para trás do modelo (qualquer status da emissão)."""
    return [f.id for f in edificio.folhas if f.desatualizada]
