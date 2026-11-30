"""Registro do último processamento global do edifício (D.2P, PRC-03). Sem Qt.

Guarda a revisão do projeto, a assinatura da planta de fôrmas de cada pavimento e a dos dados do edifício (chave
"edificio") no fim do global; o plano
(`estructo.processamento`) compara com a geometria atual para saber se o global é obrigatório. Só a execução
(G05 em diante) grava aqui; até lá o registro fica vazio ("nunca processado").
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class RegistroProcessamento:
    revisao: int = -1                                       # -1 = nunca processado
    data: str = ""
    formas: dict[str, str] = field(default_factory=dict)   # pavimento_id (ou "edificio") → assinatura
    # P.13c: a Central de avisos e erros do último processamento (`estructo.avisos.Central.para_dicionario`)
    avisos: dict[str, list] = field(default_factory=dict)
    # R.1 (28/11/2026): assinatura de cada grupo do último processamento e o aceite do engenheiro por grupo
    # ({grupo: {"assinatura", "data", "responsavel", "situacao"}}; `estructo.resultados_grupos`)
    grupos_processados: dict[str, str] = field(default_factory=dict)
    conferencias: dict[str, dict] = field(default_factory=dict)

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
    from estructo.avisos import Central
    try:
        if not isinstance(r.avisos, dict) or not all(isinstance(v, list) for v in r.avisos.values()):
            raise ValueError
        Central.de_dicionario(r.avisos)
    except (ValueError, KeyError, TypeError):
        erros.append("avisos da Central do último processamento inválidos.")
    if not isinstance(r.grupos_processados, dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in r.grupos_processados.items()):
        erros.append("assinaturas dos grupos do último processamento inválidas.")
    if not isinstance(r.conferencias, dict) or not all(
            isinstance(k, str) and isinstance(v, dict) and isinstance(v.get("assinatura"), str)
            for k, v in r.conferencias.items()):
        erros.append("conferências dos grupos inválidas.")
    return erros
