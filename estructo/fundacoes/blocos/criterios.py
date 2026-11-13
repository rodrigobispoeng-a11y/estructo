"""Critérios dos blocos sobre estacas lidos do catálogo (`estructo.criterios`, categoria Fundações). Sem Qt.

Regra geral do Eng. Rodrigo (13/11/2026): toda opção configurável, por norma ou por decisão do engenheiro, fica nos
critérios. Aqui os valores efetivos (padrão → escritório → edifício → elemento) viram os parâmetros que os módulos dos
blocos recebem, inclusive as escolhas (método de reações, estacas sem tração, solução da treliça, tirantes) com os
tipos de critério do P.8a.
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
    metodo_reacoes: str                 # "Rígido 6 GL (R2)" ou "Nokkentved (R1)"
    estacas_sem_tracao: bool
    solucao_trelica: str                # "elástica" ou "mínimo aço"
    tirantes: str                       # "contorno", "delaunay" ou "todas"

    def reacoes(self):
        """Função de reações do critério (assinatura `f(bloco, carga)`)."""
        from estructo.fundacoes.blocos import reacoes as rc
        if self.metodo_reacoes.startswith("Nokkentved"):
            return rc.nokkentved
        if self.estacas_sem_tracao:
            return lambda bloco, carga: rc.rigido_6gl(bloco, carga, frozenset(e.id for e in bloco.estacas))
        return rc.rigido_6gl


_CAMPOS = {"espacamento_min_d": "blocos_espacamento_min_d", "folga_borda": "blocos_folga_borda",
           "eficiencia_grupo": "blocos_eficiencia_grupo", "fator_horizontal": "blocos_fator_horizontal",
           "beta": "blocos_beta_bielas", "tg_min": "blocos_tg_min",
           "fracao_distribuicao": "blocos_fracao_distribuicao", "consumo_cimento": "blocos_consumo_cimento",
           "wk_pele": "blocos_wk_pele", "phi_pele": "blocos_phi_pele", "phi_tirante": "blocos_phi_tirante",
           "phi_d_linha": "blocos_phi_d_linha", "metodo_reacoes": "blocos_metodo_reacoes",
           "estacas_sem_tracao": "blocos_estacas_sem_tracao", "solucao_trelica": "blocos_solucao_trelica",
           "tirantes": "blocos_tirantes"}


def parametros(sobrescritas=(), norma: str = "NBR 6118:2023", edificio: str | None = None,
               elemento: str | None = None) -> ParametrosBlocos:
    """Valores efetivos para um bloco (`elemento` = id do bloco)."""
    v = {campo: cr.valor_efetivo(chave, sobrescritas, norma, edificio=edificio, elemento=elemento).valor
         for campo, chave in _CAMPOS.items()}
    return ParametrosBlocos(**v)
