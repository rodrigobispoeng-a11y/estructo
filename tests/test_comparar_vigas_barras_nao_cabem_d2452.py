"""D-2452 (VI.11d3c, 22/12/2026): «Esp,bar» negativo no RELGER = as barras escolhidas pelo TQS não cabem na largura,
e o TQS refaz o d pelo CG das camadas (EST-OP-CARGAS-16B, V6 do Tipo 1, 15 × 50, vento forte: 10 ø50 com CG a 25,3 cm,
As+ 42,66 × 18,48 cm² do Estructo com o mesmo Md). A linha de As fica «informativo», à vista, sem contar.

Listagem SINTÉTICA (o RELGER do teste T.12a com o «Esp,bar» na linha de baixo); nada do TQS entra no repositório.
"""
from __future__ import annotations

from estructo.tqs import comparar_vigas as cv
from estructo.tqs import resultados_vigas as rv
from tests.test_tqs_resultados_vigas import RELGER, _vgesfs, _viga_estructo

LINHA_X_D = "       |                           x/dMx=0.45    | Arm.Lat.=[2 X -- B --- mm] - LN=  0.7      |"


def _relger(esp_vao: str) -> str:
    i = RELGER.index(LINHA_X_D)
    fim = RELGER.index("\n", i)
    extra = (f"\n[ cm  ]| Esp,bar =   2.6                         | Esp,bar  ={esp_vao:>5}                             "
             f"| Esp,bar =   2.6")
    return RELGER[:fim] + extra + RELGER[fim:]


def test_le_esp_bar_das_tres_secoes():
    v = rv.ler_relger(_relger("-3.0")).vigas["V1"].vaos[0]
    assert (v.esquerda.esp_bar, v.vao.esp_bar, v.direita.esp_bar) == (2.6, -3.0, 2.6)
    assert rv.ler_relger(RELGER).vigas["V1"].vaos[0].vao.esp_bar is None       # sem a linha: nada


def test_as_com_barras_que_nao_cabem_fica_informativo():
    esf, _av = rv.ler_vgesfs(_vgesfs())
    vp = _viga_estructo()
    vp.dimensionamento.flexao[0].resultado.as_adotada = 2.10 * 0.5        # metade: seria «fora»
    por = {x.grandeza: x for x in cv.comparar_viga(esf["V1"], vp, rv.ler_relger(_relger("-3.0"))).linhas}
    assert por["As vão (+)"].situacao == cv.INFO and "D-2452" in por["As vão (+)"].criterio
    assert por["As vão (+)"].tqs == 2.10                                   # o valor continua à vista
    por = {x.grandeza: x for x in cv.comparar_viga(esf["V1"], vp, rv.ler_relger(_relger(" 1.0"))).linhas}
    assert por["As vão (+)"].situacao == cv.FORA                           # cabem: conta como antes
