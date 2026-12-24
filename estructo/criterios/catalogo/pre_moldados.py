"""Critérios do catálogo: Pré-moldados (PRE.3, 24/12/2026). Sem Qt.

Só o que os Dados do edifício e as peças usam; coeficientes, içamento e desaprumo entram com as fatias que os calculam. Padrões e
diferenças para a NBR 9062:2017 na D-2781.
"""
from __future__ import annotations

from estructo.criterios.base import _DIM, DefinicaoCriterio
from estructo.unidades import KN_POR_TF

_G = "Pré-moldados"
_ESC = ("escritório", "edifício")

CRITERIOS: tuple[DefinicaoCriterio, ...] = (
    DefinicaoCriterio("pre_moldados_fck_saque", "Pré-moldados: fck de saque e transporte, fração do fck final", _G,
                      0.30, 0.10, 1.0, "adimensional", "D-2781 (NBR 9062:2017, 8.2.2.2)", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_fck_levantamento", "Pré-moldados: fck de levantamento, fração do fck final", _G,
                      0.70, 0.10, 1.0, "adimensional", "D-2781 (NBR 9062:2017, 8.2.2.2)", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_fck_minimo_norma",
                      "Pré-moldados: fck automático de saque e levantamento nunca abaixo do mínimo da norma (15 MPa)",
                      _G, False, 0.0, 0.0, "adimensional", "NBR 9062:2017, 8.2.2.2; D-2781", _ESC, _DIM, tipo="sim/não"),
    # PRE.4 (D-2786): a peça que a fábrica produz
    DefinicaoCriterio("pre_moldados_folga_viga", "Pré-moldados: folga entre a ponta da viga e o apoio", _G,
                      0.02, 0.0, 0.10, "dimensao_secao", "D-2786 (NBR 9062:2017, 3.1)", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_comprimento_maximo", "Pré-moldados: comprimento máximo da peça", _G,
                      16.0, 3.0, 60.0, "comprimento", "D-2786 (fabricação e transporte)", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_peso_maximo", "Pré-moldados: peso máximo da peça", _G,
                      24.0 * KN_POR_TF, 10.0, 1000.0, "forca", "D-2786 (içamento e transporte)", _ESC, _DIM),
    # PRE.16a (D-2788): o desenho de fôrma no formato do TQS
    DefinicaoCriterio("pre_moldados_escala_forma", "Pré-moldados: escala do desenho de fôrma da peça, 1:N", _G,
                      50.0, 10.0, 100.0, "adimensional", "D-2788", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_escala_secao", "Pré-moldados: escala das seções no desenho de fôrma, 1:N", _G,
                      25.0, 5.0, 100.0, "adimensional", "D-2788", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_alca_viga",
                      "Pré-moldados: distância da alça de içamento à ponta da viga armada, fração do comprimento", _G,
                      0.20, 0.05, 0.40, "adimensional", "D-2788", _ESC, _DIM),
)

ELEMENTOS: dict[str, tuple[str, ...]] = {c.chave: ("Pré-moldados",) for c in CRITERIOS}
