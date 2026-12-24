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
    DefinicaoCriterio("pre_moldados_altura_aparelho", "Pré-moldados: altura do aparelho de apoio sob a viga", _G,
                      0.01, 0.0, 0.10, "dimensao_secao", "D-2830", _ESC, _DIM),
    # PRE.6a (ADR-0022, D-2835): fator f = K/(K + 3·E·I/L) da ponta solidarizada, 0 articulada a 1 engastada
    DefinicaoCriterio("pre_moldados_engaste_vigas", "Pré-moldados: engaste padrão das vigas solidarizadas, flexão vertical", _G,
                      0.0, 0.0, 1.0, "adimensional", "ADR-0022 e D-2835", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_engaste_lateral_vigas", "Pré-moldados: engaste padrão das vigas solidarizadas, flexão lateral",
                      _G, 0.0, 0.0, 1.0, "adimensional", "ADR-0022 e D-2835", _ESC, _DIM),
    # PRE.6b (ADR-0022, D-2837): a barra rígida do eixo do apoio ao ponto em que a viga assenta
    DefinicaoCriterio("pre_moldados_ponto_de_apoio", "Pré-moldados: ponto de apoio da viga no consolo ou na aba, fração do comprimento "
                      "a partir da face", _G, 0.6667, 0.0, 1.0, "adimensional", "ADR-0022 e D-2837", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_consolo_laje_no_pilar", "Pré-moldados: laje junto do pilar apoia só na viga e chega ao consolo "
                      "(1 sim, 0 apoia também no pilar)", _G, 1.0, 0.0, 1.0, "adimensional", "D-2837", _ESC, _DIM),
    # P.12e1c2 (D-2833): o consolo dimensionado no processamento global
    DefinicaoCriterio("pre_moldados_consolo_gama_n", "Pré-moldados: coeficiente de ajustamento γn do consolo", _G,
                      1.2, 1.0, 1.5, "adimensional", "NBR 9062:2017, 7.3.1.1; D-2833", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_consolo_hk_min", "Pré-moldados: força horizontal mínima no consolo, fração da vertical", _G,
                      0.165, 0.0, 1.0, "adimensional", "D-2252 e D-2833", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_comprimento_maximo", "Pré-moldados: comprimento máximo da peça", _G,
                      16.0, 3.0, 60.0, "comprimento", "D-2786 (fabricação e transporte)", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_peso_maximo", "Pré-moldados: peso máximo da peça", _G,
                      24.0 * KN_POR_TF, 10.0, 1000.0, "forca", "D-2786 (içamento e transporte)", _ESC, _DIM),
    DefinicaoCriterio("pre_moldados_escala_forma", "Pré-moldados: escala do desenho de fôrma da peça, 1:N", _G,
                      25.0, 10.0, 100.0, "adimensional", "D-2786 (escala do detalhamento do escritório)", _ESC, _DIM),
)

ELEMENTOS: dict[str, tuple[str, ...]] = {c.chave: ("Pré-moldados",) for c in CRITERIOS}
