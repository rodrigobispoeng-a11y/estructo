"""Registro do último processamento global do edifício (D.2P, PRC-03). Sem Qt.

Guarda a revisão do projeto e a assinatura da planta de fôrmas de cada pavimento no fim do global; o plano
(`estructo.processamento`) compara com a geometria atual para saber se o global é obrigatório. Só a execução
(G05 em diante) grava aqui; até lá o registro fica vazio ("nunca processado").
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class RegistroProcessamento:
    revisao: int = -1                                       # -1 = nunca processado
    data: str = ""
    formas: dict[str, str] = field(default_factory=dict)   # pavimento_id → assinatura da forma

    @property
    def existe(self) -> bool:
        return self.revisao >= 0


def validar_registro(r: RegistroProcessamento) -> list[str]:
    erros = []
    if not isinstance(r.revisao, int) or isinstance(r.revisao, bool) or r.revisao < -1:
        erros.append("revisão do último processamento inválida.")
    if not isinstance(r.data, str):
        erros.append("data do último processamento inválida.")
    if not isinstance(r.formas, dict) or not all(isinstance(k, str) and isinstance(v, str)
                                                  for k, v in r.formas.items()):
        erros.append("assinaturas das fôrmas inválidas.")
    return erros
