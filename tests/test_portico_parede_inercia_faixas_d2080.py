"""D-2080: nas cargas verticais, o pilar-parede com «Inércia à torção aproximada» tem a inércia do feixe de faixas.

Oráculo (cálculo manual, eixo paralelo de Steiner): parede reta b × h dividida em n faixas iguais de largura h/n. Cada
faixa tem A = b·h/n; os centros ficam a dₖ = (k − (n+1)/2)·h/n do centroide, Σ dₖ² = n·(n² − 1)/12·(h/n)², logo
Σ A·dₖ² = b·h³/12·(1 − 1/n²) e Σ Iₖ = n·b·(h/n)³/12 = b·h³/12 / n². Para 30 × 351 com o L103 de 1 m: n = ⌈3,51⌉ = 4,
ty = 15/16 e oy = 1/16 (fração de I = b·h³/12). Fora do plano todas as faixas têm d = 0: tz = 0 e oz = 1.
Com MULAXI 3 e redutor 0,8: fIy = 3·15/16 + 0,8/16 = 2,8625; com o principal × 10: 10·15/16 + 0,05 = 9,425.

Conferência (não oráculo): no .RSX do TQS V26 de uma obra real (Modelo VI, pasta privada), a parede 30 × 351 tem
EI/(E·0,8·I) = 3,64 no VTN e 11,95 no caso 1; a regra dá 2,8625/0,8 = 3,58 e 9,425/0,8 = 11,78 (1,5 % abaixo).
"""
from __future__ import annotations

import pytest

from estructo.analitico import portico, vtn
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.pilares import inercia_faixas as inf
from estructo.pilares.laminas import laminas_da_secao
from estructo.pilares.torcao_laminar import faixas_das_laminas

H = 3.06
CRIT = [("portico_mulaxi", 3.0), ("inercia_pilares", 0.8), ("portico_vtn", 0.0)]


def _gerar(opcao="Inércia à torção aproximada", criterios=(), b=0.30, h=3.51, forma="Retangular", abas=None,
           faixas_ldf=None, poligono=None, modelo="VI"):
    ed = Edificio("T", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, H, "Fundação"),
                                                  Pavimento("Piso", H, 3.0, "Tipo")])
    ed.modelo_estrutural = modelo                        # a regra foi medida no Modelo VI (D-2991)
    fund = ed.pavimentos[0]
    p = el.Pilar("P1", x=0.0, y=0.0, forma=forma, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id,
                 pilar_parede=opcao)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = b, h
        if abas:
            lc.abas = list(abas)
        if poligono:
            lc.abas, lc.poligono, lc.faixas_torcao = None, list(poligono), faixas_ldf
    if poligono:
        p.forma = "Poligonal"
    ed.pilares.append(p)
    proj = Projeto(edificios=[ed])
    for chave, valor in (dict(CRIT) | dict(criterios)).items():
        proj.criterios.append(Criterio(chave, valor, "edifício", ed.id))
    s = portico.gerar(proj, ed)
    assert s.erros == []
    barra = next(b for b in s.barras if b.origem[0].motivo == "lance_pilar")
    return s, barra, {x.id: x for x in s.secoes}[barra.secao_id]


def test_parede_reta_tem_o_feixe_de_faixas_nas_verticais():
    _s, barra, secao = _gerar()
    assert secao.iy == pytest.approx(0.30 * 3.51 ** 3 / 12.0, rel=1e-9)      # iy é a do plano da parede
    assert barra.inercia_faixas == pytest.approx((15 / 16, 0.8 / 16, 0.0, 0.8), abs=1e-6)
    mods = dict(barra.modificadores)
    assert mods["ELU_vertical"][:3] == pytest.approx((3.0, 3 * 15 / 16 + 0.8 / 16, 0.8), abs=1e-6)
    # vento e desaprumo e o ELS ficam como antes
    assert mods["ELU_horizontal"][:3] == pytest.approx((1.0, 0.8, 0.8))
    assert mods["ELS"][:3] == pytest.approx((1.0, 1.0, 1.0))


def test_vtn_refaz_a_inercia_com_o_mulaxi():
    s, barra, _secao = _gerar(criterios=[("portico_vtn", 1.0), ("portico_transicao_multiplicador", 10.0)])
    assert dict(barra.modificadores)["ELU_vertical"][:3] == pytest.approx((10.0, 9.425, 0.8), abs=1e-6)
    v = vtn.portico_vtn(s)
    bv = next(b for b in v.barras if b.id == barra.id)
    assert dict(bv.modificadores)["ELU_vertical"][:3] == pytest.approx((3.0, 2.8625, 0.8), abs=1e-6)


def test_criterio_desligado_e_pilar_comum_ficam_com_f_i():
    for opcao, crit in (("Inércia à torção aproximada", [("portico_parede_inercia_faixas", 0.0)]), ("Não", [])):
        _s, barra, _secao = _gerar(opcao, crit)
        assert barra.inercia_faixas is None
        assert dict(barra.modificadores)["ELU_vertical"][:3] == pytest.approx((3.0, 0.8, 0.8))


def test_uma_faixa_so_fica_com_f_i():
    # 40 × 95: uma faixa (como o TQS: EI/(E·0,8·I) = 1,00 nas verticais)
    _s, barra, _secao = _gerar(b=0.40, h=0.95)
    assert barra.inercia_faixas is None
    assert dict(barra.modificadores)["ELU_vertical"][1] == pytest.approx(0.8)


def test_hash_da_barra_sem_faixas_nao_muda():
    from estructo.analitico import contrato as ct
    _s, barra, _secao = _gerar("Não")
    assert "inercia_faixas" not in ct._texto_do_item("barras", barra)


def test_u_pelas_abas_e_pelas_faixas_importadas_dao_o_mesmo():
    """U 250 × 200 com paredes de 20 cm: as faixas do «LAMINAS» (origem e eixos do TQS, deslocadas) alinham pelos eixos
    principais e dão os mesmos fatores que as das abas; com fA = f = 1 o feixe é a própria seção (partição exata)."""
    abas = [(2.5, 0.2), (2.0, 0.2), (2.0, 0.2)]
    faixas = faixas_das_laminas(laminas_da_secao("Em U", 2.5, 2.0, abas))
    _s, b1, s1 = _gerar(b=2.5, h=2.0, forma="Em U", abas=abas)
    ldf = [[(u + 7.0, v - 3.0) for u, v in f.retangulo()] for f in faixas]
    poli = [(-1.25, -1.0), (1.25, -1.0), (1.25, 1.0), (1.05, 1.0), (1.05, -0.8), (-1.05, -0.8), (-1.05, 1.0),
            (-1.25, 1.0)]
    _s, b2, s2 = _gerar(b=2.5, h=2.0, faixas_ldf=ldf, poligono=poli)
    assert b1.inercia_faixas is not None and b2.inercia_faixas is not None
    t1 = sorted([b1.inercia_faixas[:2], b1.inercia_faixas[2:]])
    t2 = sorted([b2.inercia_faixas[:2], b2.inercia_faixas[2:]])
    assert [x for par in t1 for x in par] == pytest.approx([x for par in t2 for x in par], abs=1e-4)
    for ty, oy in t1:
        assert ty + oy / 0.8 == pytest.approx(1.0, abs=1e-6)


def test_fatores_da_parede_girada():
    """A mesma parede com as faixas a 90° dos eixos da seção: o alinhamento troca u e v."""
    lams = laminas_da_secao("Retangular", 3.51, 0.30)
    faixas = faixas_das_laminas(lams)
    iz, iy = 0.30 * 3.51 ** 3 / 12.0, 3.51 * 0.30 ** 3 / 12.0     # parede ao longo de y local
    ty, oy, tz, oz = inf.fatores(faixas, iy=iz, iz=iy)
    assert (ty, oy, tz, oz) == pytest.approx((15 / 16, 1 / 16, 0.0, 1.0), abs=1e-9)


def test_no_modelo_iv_as_verticais_ficam_com_a_inercia_dos_ventos():
    """D-2991. Oráculo: o FOR0001.RSX da OBRA-8 (Modelo IV, TQS V26, pilares «DSC 1», área × 10). EI = (Mi − Mj)·L/(2·|Δθ|) no
    plano da parede dá o mesmo valor nos casos verticais, nos VTN e nos ventos (P14 19 × 120: 76.746 tf·m² nos quatro)."""
    _s, barra, _secao = _gerar(modelo="IV")
    mods = dict(barra.modificadores)
    assert not barra.inercia_faixas
    assert mods["ELU_vertical"][0] == 3.0 and mods["ELU_vertical"][1:3] == mods["ELU_horizontal"][1:3] == (0.8, 0.8)
