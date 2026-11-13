"""Critérios dos blocos sobre estacas lidos do catálogo (`estructo.criterios`, categoria Fundações). Sem Qt.

Regra geral do Eng. Rodrigo (13/11/2026): toda opção configurável, por norma ou por decisão do engenheiro, fica nos
critérios. Aqui os valores efetivos (padrão → escritório → edifício → elemento) viram os parâmetros que os módulos dos
blocos recebem. As escolhas entre métodos (reações, bielas, solução da treliça) entram quando o catálogo tiver
critérios de lista (frente do editor); até lá seguem como argumentos das funções.
"""
from __future__ import annotations

from dataclasses import dataclass

from estructo import criterios as cr


@dataclass(frozen=True)
class ParametrosBlocos:
    espacamento_min_d: float
    folga_borda: float                  # m
    eficiencia_grupo: bool
    fator_horizontal: float
    beta: float
    tg_min: float
    fracao_distribuicao: float
    consumo_cimento: float              # kg/m³
    wk_pele: float                      # mm
    phi_pele: float                     # mm
    phi_tirante: float                  # mm
    phi_d_linha: float                  # mm


_CAMPOS = {"espacamento_min_d": "blocos_espacamento_min_d", "folga_borda": "blocos_folga_borda",
           "eficiencia_grupo": "blocos_eficiencia_grupo", "fator_horizontal": "blocos_fator_horizontal",
           "beta": "blocos_beta_bielas", "tg_min": "blocos_tg_min",
           "fracao_distribuicao": "blocos_fracao_distribuicao", "consumo_cimento": "blocos_consumo_cimento",
           "wk_pele": "blocos_wk_pele", "phi_pele": "blocos_phi_pele", "phi_tirante": "blocos_phi_tirante",
           "phi_d_linha": "blocos_phi_d_linha"}


def parametros(sobrescritas=(), norma: str = "NBR 6118:2023", edificio: str | None = None,
               elemento: str | None = None) -> ParametrosBlocos:
    """Valores efetivos para um bloco (`elemento` = id do bloco)."""
    v = {campo: cr.valor_efetivo(chave, sobrescritas, norma, edificio=edificio, elemento=elemento).valor
         for campo, chave in _CAMPOS.items()}
    v["eficiencia_grupo"] = v["eficiencia_grupo"] >= 0.5
    return ParametrosBlocos(**v)
