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


def invalidar(projeto, dif) -> Invalidacao:
    e = next((x for x in projeto.edificios if x.id == dif.edificio_id), None)
    plantas = tuple(plantas_alteradas(dif))
    if e is None:
        return Invalidacao(dif.edificio_id, (), False, (), 0)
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
    return Invalidacao(edificio.id, plantas, global_obrigatorio(projeto, edificio),
                       tuple(_marcar_folhas(edificio, plantas=plantas)), len(edificio.folhas))


def folhas_a_atualizar(edificio) -> list[str]:
    return [f.id for f in edificio.folhas if f.status == ATUALIZAR]
