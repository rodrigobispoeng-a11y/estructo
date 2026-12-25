"""O que a IA pode pedir ao Tekla (TK.6, D-3332). Sem Qt.

O que grava no Tekla ou no edifício só acontece no botão da pessoa, em qualquer nível da sessão, e nunca num modelo de `MODELOS_PROTEGIDOS`.
A ponte não salva o modelo, e a IA não tem como pedir isso.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.tekla.ponte_windows import ErroDoTekla

MODELOS_PROTEGIDOS = ("TESTE",)              # o modelo particular do Eng. Rodrigo (25/12/2026)


def nome_do_modelo(estado: dict) -> str:
    return str(estado.get("modelo") or "").removesuffix(".db1")


def criterios_do_edificio(projeto, edificio):
    from estructo import criterios as cr
    return lambda chave: cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor


@dataclass
class PedidoIA:
    """O pedido, que a janela da ponte mostra marcado, e o relatório do que foi feito."""
    cliente: str
    nome: str = ""
    substituir: bool = False
    apagar: bool = False
    armaduras: bool = False
    confirmado: dict = field(default_factory=dict)       # o modelo que estava na janela quando a pessoa confirmou
    relatorio: list[tuple[str, str]] = field(default_factory=list)
    erro: str = ""

    def conferir_modelo(self, estado: dict) -> None:
        """O modelo lido é o que a pessoa confirmou na janela."""
        if self.confirmado and self.esperado != {k: str(estado.get(k) or "") for k in ("modelo", "pasta")}:
            raise ErroDoTekla(f"O modelo aberto no Tekla mudou depois da confirmação (agora é {nome_do_modelo(estado) or 'nenhum'}). Nada foi feito.")

    @property
    def esperado(self) -> dict:
        """Vai com a gravação: a ponte confere de novo, no mesmo passo em que grava."""
        return {k: str(self.confirmado.get(k) or "") for k in ("modelo", "pasta")}

    def conferir_gravacao(self, estado: dict) -> None:
        """Antes de gravar: além disso, o modelo não é protegido."""
        nome = nome_do_modelo(estado)
        if nome.strip().casefold() in {m.casefold() for m in MODELOS_PROTEGIDOS}:
            raise ErroDoTekla(f"O modelo {nome} é protegido: a IA não grava nele.")
        self.conferir_modelo(estado)
