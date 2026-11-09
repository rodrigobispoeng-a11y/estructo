"""Diferenças alimentando a invalidação (H.4b = G.1; pedidos PRC-03 e PRC-04; PLANEJAMENTO 8.3). Sem Qt.

Cada diferença confirmada pelo `Historico` (e cada desfazer ou refazer) passa por `invalidar`:

- quais plantas de fôrmas mudaram: a planta do elemento; para o pilar, todas as plantas por onde
  ele passa, antes e depois da mudança (nasce/morre pode ter mudado);
- se o processamento global é obrigatório: vem do plano do `estructo.processamento` (assinaturas
  das plantas contra o último global, D-16), que é a fonte persistida; desfazer até o conteúdo do
  último global volta a liberar o processamento do pavimento (equivalência da 8.3);
- todas as folhas do edifício ficam desatualizadas, emitidas ou não (PRC-04): as emitidas passam a
  "Atualizar" (`emissao.marcar_alterada`); as outras ainda não têm conteúdo (G11A) e só entram na
  contagem do plano.

Hipótese conservadora (DUVIDAS D-21): desfazer também marca as folhas e nunca devolve uma folha de
"Atualizar" para "Emitida", porque a emissão registrada não guarda o conteúdo para comparar.
`invalidar_edificio` faz o mesmo para a janela Dados do edifício, que não passa pelo `Historico`.
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo.modelo.emissao import ATUALIZAR, EMITIDA, marcar_alterada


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


def invalidar(projeto, dif) -> Invalidacao:
    e = next((x for x in projeto.edificios if x.id == dif.edificio_id), None)
    plantas = tuple(plantas_alteradas(dif))
    if e is None or not plantas:
        return Invalidacao(dif.edificio_id, (), False, (), 0)
    return Invalidacao(e.id, plantas, global_obrigatorio(projeto, e), tuple(_marcar_folhas(e)), len(e.folhas))


def _marcar_folhas(edificio) -> list[str]:
    marcadas = []
    for folha in edificio.folhas:
        if folha.status == EMITIDA:
            marcar_alterada(folha)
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
                       tuple(_marcar_folhas(edificio)), len(edificio.folhas))


def folhas_a_atualizar(edificio) -> list[str]:
    return [f.id for f in edificio.folhas if f.status == ATUALIZAR]
