"""S.3g (regra do Eng. Rodrigo de 13/11/2026: toda opção configurável vai aos critérios): as constantes de modelo da
análise viraram critérios, com o padrão medido no TQS. Cada teste muda o critério e confere o efeito com conta à mão.
"""
import pytest

from estructo import criterios as cr
from estructo.analitico import cargas, portico
from estructo.modelo import Criterio, Pavimento
from test_grelha_pavimento import _caso, _gerar
from test_portico_espacial import _pilar_poligonal, _projeto

NOVOS = {"portico_mola_base_horizontal": 500000.0, "portico_mola_base_torcao": 500000.0,
         "portico_p1_comprimento": 0.10, "portico_p1_fator_inercia": 0.75, "portico_j_pilar_poligonal": 1.0e-5,
         "grelha_g11_fator_espessura": 1.5, "grelha_g11_divisor_rotacao": 4.0, "grelha_g11_divisor_z": 4.0,
         "grelha_lance_fundacao": 1.0}


def test_padroes_sao_os_medidos_no_tqs():
    """Padrões: 50 000 tf/m × 10 (D-18, D-260), 0,10 m e 0,75 (D-188), 1e-5 (D-180), 1,5·h e 4/4 (D-186)."""
    for chave, valor in NOVOS.items():
        d = cr.POR_CHAVE[chave]
        assert d.padrao == pytest.approx(valor) and d.valido(valor) and "Análise" in d.elementos


def _portico(**valores):
    proj, ed, _cob, _laje = _caso(plastifica=False)
    proj.criterios.append(Criterio("portico_secao_t", 0.0, "edifício", ed.id))
    for chave, v in valores.items():
        proj.criterios.append(Criterio(chave, v, "edifício", ed.id))
    return portico.gerar(proj, ed)


def test_p1_pelos_criterios():
    """Comprimento 0,20 m e fator 0,5: I = 0,5 × 0,20 × 0,20³/12 × (1/3) / 1 / 1,1 (pilares 20 × 20, lance de 3 m)."""
    s = _portico(portico_p1_comprimento=0.20, portico_p1_fator_inercia=0.5)
    esperado = 0.5 * 0.20 * 0.20 ** 3 / 12 * (1 / 3.0) / 1.1
    vigas = [b for b in s.barras if b.origem[0].motivo == "trecho_viga"]
    assert vigas and all(m.comprimento == pytest.approx(0.20) and m.inercia == pytest.approx(esperado, rel=1e-9)
                         for b in vigas for m in (b.mola_i, b.mola_j))


def test_molas_da_base_pelos_criterios():
    """Mola horizontal 1 000 kN/m e torção 0 (restrita): UX e UY em mola, RZ presa."""
    s = _portico(portico_mola_base_horizontal=1000.0, portico_mola_base_torcao=0.0)
    for v in s.vinculos:
        assert dict(v.molas) == {"UX": 1000.0, "UY": 1000.0}
        assert v.restricoes[5] and not v.restricoes[0] and not v.restricoes[1]


def _coef_g11(proj, ed, cob):
    g = _gerar(proj, ed, cob)
    return g, [dict(((a, b), k) for a, b, k in v.mola_regra.coeficientes) for v in g.vinculos
               if v.mola_regra is not None and v.mola_regra.coeficientes]


def test_g11_pelos_criterios():
    """Laje lisa (sem vigas), pilares 20 × 20, laje de 0,12. Padrão: d = mín(0,20; 1,5 × 0,12) = 0,18; com o fator 1,0:
    d = 0,12. k_z = largura·d/L/divisor_z: passando o divisor de 4 para 8, k_z vai a (0,12/0,18)·(4/8) = 1/3 do
    padrão; o braço da face ao nó do meio é d/2 = 0,06 (termo UZ–giro = k_z·0,06)."""
    proj, ed, cob, _laje = _caso(plastifica=False, vigas=())
    _g, padrao = _coef_g11(proj, ed, cob)
    for chave, v in (("grelha_g11_fator_espessura", 1.0), ("grelha_g11_divisor_rotacao", 2.0),
                     ("grelha_g11_divisor_z", 8.0)):
        proj.criterios.append(Criterio(chave, v, "edifício", ed.id))
    g, novo = _coef_g11(proj, ed, cob)
    assert {p.chave: p.valor for p in g.parametros}["G11_divisores"] == (2.0, 8.0)
    assert padrao and len(novo) == len(padrao)
    for a, b in zip(padrao, novo):
        assert b[("UZ", "UZ")] == pytest.approx(a[("UZ", "UZ")] / 3, rel=1e-9)
        braco = max(abs(b.get(("UZ", "RX"), 0.0)), abs(b.get(("UZ", "RY"), 0.0))) / b[("UZ", "UZ")]
        assert braco == pytest.approx(0.06, rel=1e-9)


def test_central_mostra_o_j_pequeno_sem_arredondar_a_zero():
    from estructo_ui.janelas.criterios import _num
    assert _num(1.0e-5) == "1,000e-05" and _num(0.0) == "0,000" and _num(0.75) == "0,750"


def test_j_do_pilar_poligonal_pelo_criterio():
    """J = 2·10⁻³ m⁴ no edifício: a seção do pilar poligonal sai com esse J."""
    proj, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    fund = ed.pavimentos[0]
    p = _pilar_poligonal(ed, "P1", 1.0, 2.0, [(-0.2, -0.1), (0.2, -0.1), (0.2, 0.1), (-0.2, 0.1)], fund, fund)
    proj.criterios.append(Criterio("portico_j_pilar_poligonal", 2.0e-3, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    (b,) = s.barras_de(p.id)
    assert next(x for x in s.secoes if x.id == b.secao_id).j == pytest.approx(2.0e-3)


def test_divisor_de_rotacao_do_g11_no_pavimento():
    """Escopo de pavimento: divisor de rotação 2 (padrão 4) só na Cobertura. Pela fórmula do G11, RX–RX = k_t·c² +
    k_n·s² + k_z·r_y², com k_t e k_n ∝ 1/divisor e k_z sem mudança: RX–RX novo = 2·(RX–RX antigo − k_z·r_y²) +
    k_z·r_y², com r_y = (UZ–RX)/k_z (o braço). Idem RY–RY com r_x."""
    proj, ed, cob, _laje = _caso(plastifica=False, vigas=())
    _g, padrao = _coef_g11(proj, ed, cob)
    proj.criterios.append(Criterio("grelha_g11_divisor_rotacao", 2.0, "pavimento", cob.id))
    g, novo = _coef_g11(proj, ed, cob)
    assert {p.chave: p.valor for p in g.parametros}["G11_divisores"] == (2.0, 4.0)
    for a, b in zip(padrao, novo):
        kz = a[("UZ", "UZ")]
        ry, rx = a.get(("UZ", "RX"), 0.0) / kz, -a.get(("UZ", "RY"), 0.0) / kz
        assert b[("RX", "RX")] == pytest.approx(2 * (a[("RX", "RX")] - kz * ry * ry) + kz * ry * ry, rel=1e-9)
        assert b[("RY", "RY")] == pytest.approx(2 * (a[("RY", "RY")] - kz * rx * rx) + kz * rx * rx, rel=1e-9)
        assert b[("UZ", "UZ")] == pytest.approx(kz, rel=1e-12)
