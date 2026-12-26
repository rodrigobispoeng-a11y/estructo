"""W.7 (23/11/2026): ferramentas da aba «Protensão» do editor de armaduras. Sem Qt.

Cada ferramenta junta os cliques que a ferramenta de cabos pede (`protensao.editor.PEDIDOS`) e entrega a lista a
`ao_concluir(pontos)`, que transforma em ação do editor de cabos e grava na viga; o documento não muda aqui (o detalhe
se refaz pelo cálculo). `ao_concluir` recusa com `ComandoRecusado` (a ferramenta recomeça) ou devolve True."""
from __future__ import annotations

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho.ferramentas_documento import FERRAMENTAS, Ferramenta
from estructo.protensao import ferramentas_cabos as ped  # IU.F45: nomes sem o editor de cabos (ezdxf)

PREFIXO = "Protensão: "


class _CliqueProtensao(Ferramenta):
    ferramenta = ""

    def __init__(self, nivel: int = dd.NIVEL_PADRAO, ao_concluir=None, **_outras) -> None:
        super().__init__(nivel)
        self.ao_concluir = ao_concluir

    def _depois_do_clique(self, doc, selecionados):
        if len(self.pontos) < len(self.pedidos):
            return None
        pontos, self.pontos = list(self.pontos), []
        if self.ao_concluir is None:
            raise cd.ComandoRecusado("Protensão: só no editor de uma viga protendida")
        self.terminou = bool(self.ao_concluir(pontos))
        return None


def _classe(nome: str):
    return type(f"_Prot{len(FERRAMENTAS)}", (_CliqueProtensao,),
                {"nome": PREFIXO + nome, "ferramenta": nome, "pedidos": ped.PEDIDOS[nome]})


FERRAMENTAS_PROTENSAO = {PREFIXO + n: _classe(n) for n in ped.FERRAMENTAS}
FERRAMENTAS.update(FERRAMENTAS_PROTENSAO)
