"""SE.9: critérios da interação solo-estrutura para estacas, conferidos com o programa de referência (D-2796). Sem Qt.

Diferem dos do FundaCalc, que seguem nas calculadoras e nas estacas do edifício:
- capacidade de carga por um método só, com F1 e F2 próprios (D-2792);
- a carga passa ao solo primeiro pelo atrito; a ponta só recebe o que passa da resistência lateral;
- módulo de elasticidade do solo por faixa de NSPT, no lugar de E = α·K·N;
- coeficiente horizontal n_h·z em todo solo, com n_h interpolado entre os centros das faixas de NSPT;
- cada nó da barra leva o metro inteiro de fuste acima dele, com uma leitura de NSPT só, a do fim do metro contado da cabeça.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.fundacoes import kv_nspt
from estructo.fundacoes.estacas.fundacalc import parametros as pm

GRANDE_DIAMETRO = 0.60                   # m: escavada com F1 e F2 de grande diâmetro
F1_F2 = {pm.HELICE: (3.0, 3.8), pm.ESC_SECO: (3.0, 6.0), pm.ESC_FLUIDO: (3.5, 4.5), pm.RAIZ: (2.2, 2.4), pm.STRAUSS: (4.2, 3.9),
         pm.FRANKI: (2.3, 3.0), pm.PM_QUADRADA: (2.5, 3.5), pm.PM_CIRCULAR: (2.5, 3.5)}
F1_F2_GRANDE = (3.5, 7.0)
# (N máximo da faixa, E em kgf/cm²)
E_DO_SOLO = {pm.ARENOSO: ((4, 50.0), (8, 200.0), (18, 500.0), (40, 700.0), (math.inf, 900.0)),
             pm.ARGILOSO: ((2, 10.0), (5, 20.0), (10, 50.0), (19, 80.0), (math.inf, 150.0))}
# (N, n_h em tf/m⁴), linear entre os pontos: o centro e a média de cada faixa da tabela de Winkler do FundaCalc. Na areia fofa, o que
# a referência dá. Conferidos até N = 11; acima, pela mesma regra
N_H = {pm.ARENOSO: ((0.0, 125.0), (7.0, 300.0), (20.0, 500.0), (40.0, 800.0), (50.0, 1000.0)),
       pm.ARGILOSO: ((0.0, 37.5), (3.0, 150.0), (6.0, 300.0), (12.0, 500.0), (22.5, 700.0), (30.0, 800.0))}
TF = 9.80665


@dataclass
class ParametrosInteracao(pm.Parametros):
    leitura_por_metro: bool = True       # atrito de cada metro contado da cabeça com uma leitura só; False: divide o metro na leitura

    def modulo_do_solo(self, solo: str, n: float) -> tuple[float, float]:
        """(E em kPa, ν) pela faixa do NSPT; a rocha, na última faixa da areia."""
        classe = self.classe_solo(solo)
        n = math.inf if solo in pm.ROCHAS else math.floor(n + 0.5)
        return next(e for lim, e in E_DO_SOLO[classe] if n <= lim) * kv_nspt.KGF_CM2, self.nu_solo[classe]

    def coeficiente_horizontal(self, solo: str, n: float, z: float) -> float:
        """kN/m³ na profundidade z (m) abaixo da cabeça: n_h·z."""
        pontos = N_H[self.classe_solo(solo)]
        n = self.n_max if solo in pm.ROCHAS else n
        return float(np.interp(n, *zip(*pontos))) * TF * z


def parametros(diametro: float, metodo: str = pm.AOKI, fs: float = 2.0) -> ParametrosInteracao:
    """Os critérios desta frente com o método de capacidade de carga e o coeficiente global."""
    if metodo not in (pm.AOKI, pm.DECOURT):
        raise ValueError(f"Método de capacidade de carga desconhecido: {metodo}.")
    if fs < 1.0:
        raise ValueError("O coeficiente de segurança global não pode ser menor que 1.")
    par = ParametrosInteracao(fs_global=fs, usar_fs_decourt=False, usar_teixeira=False, criterio_final=metodo)
    for t, (f1, f2) in F1_F2.items():
        if t == pm.ESC_SECO and diametro >= GRANDE_DIAMETRO - 1e-9:
            f1, f2 = F1_F2_GRANDE
        par.tipos[t].update(F1=f1, F2=f2, F1_auto=False)
    return par
