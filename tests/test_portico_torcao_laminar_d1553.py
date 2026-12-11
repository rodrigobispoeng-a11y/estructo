"""D-1553: no pórtico, o pilar com «Inércia à torção aproximada» leva o J da torção laminar do TQS por lance.

Oráculo: o J que o TQS V26 gravou no .POR (rodada EST-NUCLEO-1, 10/12/2026, Modelo IV, divisor L106 = 2) para a parede
25 × 150 com lance de 3,06 m: J = 2,03·10⁻⁴ m⁴ (3 algarismos do .POR, tolerância 0,5 % fixada antes de rodar). Sem a
opção, o J da seção (retângulo, Saint-Venant) com o divisor dos pilares de barra única (D-1052) segue igual.
"""
from __future__ import annotations

import pytest

from estructo.analitico import portico
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el

H = 3.06


def _barra(opcao, criterios=()):
    ed = Edificio("T", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, H, "Fundação"),
                                                  Pavimento("Piso", H, 3.0, "Tipo")])
    fund = ed.pavimentos[0]
    p = el.Pilar("P1", x=0.0, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id, pilar_parede=opcao)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.25, 1.50
    ed.pilares.append(p)
    proj = Projeto(edificios=[ed])
    for chave, valor in criterios:
        proj.criterios.append(Criterio(chave, valor, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    assert s.erros == []
    barra = next(b for b in s.barras if b.origem[0].motivo == "lance_pilar")
    return barra, {x.id: x for x in s.secoes}[barra.secao_id]


def test_parede_com_torcao_aproximada_tem_o_j_do_tqs():
    barra, secao = _barra("Inércia à torção aproximada")
    assert secao.j == pytest.approx(2.03e-4, rel=5e-3)
    assert secao.fonte == "tqs_torcao_laminar"
    # o J laminar já vem dividido pelo L106: o divisor dos pilares de barra única (100) não entra
    assert {c: m[3] for c, m in barra.modificadores} == {"ELS": 1.0, "ELU_horizontal": 1.0, "ELU_vertical": 1.0}


def test_divisor_l106_do_criterio():
    _b, s2 = _barra("Inércia à torção aproximada")
    _b, s1 = _barra("Inércia à torção aproximada", [("portico_torcao_laminar_divisor", 1.0)])
    assert s1.j == pytest.approx(2.0 * s2.j, rel=1e-9)


def test_sem_a_opcao_fica_o_j_da_secao_com_o_divisor_dos_pilares():
    barra, secao = _barra("Não")
    assert secao.fonte != "tqs_torcao_laminar"
    assert {c: m[3] for c, m in barra.modificadores} == {"ELS": 0.01, "ELU_horizontal": 0.01, "ELU_vertical": 0.01}


def test_uma_faixa_so_fica_com_o_j_da_secao():
    # 25 × 150 com L103 = 2 m e L117 = 10 espessuras: uma faixa só; o TQS usa o J da seção
    barra, secao = _barra("Inércia à torção aproximada", [("portico_faixa_comprimento_max", 2.0),
                                                           ("portico_faixa_larguras_max", 10.0)])
    assert secao.fonte != "tqs_torcao_laminar"


def _barra_u(com_faixas_do_tqs):
    """U 250 × 200 com paredes de 20 cm (rodada EST-NUCLEO-2, TQS V26, divisor 1, lance 3,06 m: J = 0,2621 m⁴)."""
    from estructo.pilares.laminas import laminas_da_secao
    from estructo.pilares.torcao_laminar import faixas_das_laminas
    ed = Edificio("T", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, H, "Fundação"),
                                                  Pavimento("Piso", H, 3.0, "Tipo")])
    fund = ed.pavimentos[0]
    abas = [(2.5, 0.2), (2.0, 0.2), (2.0, 0.2)]
    p = el.Pilar("P1", x=0.0, y=0.0, forma="Em U", nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id,
                 pilar_parede="Inércia à torção aproximada")
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    faixas = [list(f.retangulo()) for f in faixas_das_laminas(laminas_da_secao("Em U", 2.5, 2.0, abas))]
    for lc in p.lances:
        lc.b, lc.h, lc.abas = 2.5, 2.0, list(abas)
        if com_faixas_do_tqs:          # como na importação: polígono com as faixas do «LAMINAS», deslocadas
            lc.abas = None
            lc.poligono = [(-1.25, -1.0), (1.25, -1.0), (1.25, 1.0), (1.05, 1.0), (1.05, -0.8), (-1.05, -0.8),
                           (-1.05, 1.0), (-1.25, 1.0)]
            lc.faixas_torcao = [[(u + 7.0, v - 3.0) for u, v in r] for r in faixas]
            p.forma = "Poligonal"
    ed.pilares.append(p)
    proj = Projeto(edificios=[ed])
    proj.criterios.append(Criterio("portico_torcao_laminar_divisor", 1.0, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    assert s.erros == []
    barra = next(b for b in s.barras if b.origem[0].motivo == "lance_pilar")
    return {x.id: x for x in s.secoes}[barra.secao_id]


@pytest.mark.parametrize("com_faixas_do_tqs", [False, True])
def test_u_pelas_abas_e_pelas_faixas_importadas(com_faixas_do_tqs):
    assert _barra_u(com_faixas_do_tqs).j == pytest.approx(0.2621, rel=1e-3)
