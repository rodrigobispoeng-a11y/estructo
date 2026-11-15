"""U.11a1: dispensa dos efeitos localizados de 2ª ordem do pilar-parede (15.9.2, Figura 15.4;
`estructo/pilares/pilar_parede.py`).

Oráculos:
- Kimura, "Pilares de Concreto Armado", exemplo 25 (pilar-parede 224 × 19 cm, ℓ = 3,0 m, topo e base travados): uma
  lâmina, as duas extremidades verticais livres (caso A), ℓe = ℓ = 3,0 m, λ = 3,46·300/19 = 54,6 > 35: os efeitos
  localizados têm de ser calculados (o exemplo segue para as faixas da 15.9.3). O livro confirma a conclusão; o valor
  54,6 é cálculo à mão (não aparece no texto extraído da apostila).
- Figura 15.4 aplicada à mão nos outros casos (contas no docstring de cada teste).
"""
from __future__ import annotations

import pytest

from estructo.pilares import pilar_parede as pp
from estructo.pilares.laminas import laminas_da_secao


def test_kimura_exemplo_25_lamina_isolada():
    lams = laminas_da_secao("Retangular", 2.24, 0.19)
    r = pp.dispensa_efeitos_localizados(lams, 3.0, fixado_nas_lajes=True)    # topo e base travados no exemplo
    (lam,) = r.laminas
    assert r.pilar_parede and lam.vinculos == (pp.LIVRE, pp.LIVRE) and lam.caso == "A"
    assert lam.le == pytest.approx(3.0) and lam.lam == pytest.approx(3.46 * 300 / 19)     # 54,63
    assert not r.dispensa and r.processo_aproximado and "L1" in r.porque


def test_figura_15_4_a_mao():
    """ℓ = 3,0 m.
    B, b = 0,80: β = 3,75; ℓe = 3/(1 + 1,25²) = 3/2,5625 = 1,1707 ≥ 0,9.
    B, b = 0,40: β = 7,5; 3/(1 + 6,25) = 0,4138 < 0,3·3 = 0,9 → 0,9.
    C, b = 2,0: β = 1,5 > 1; ℓe = 3/(2·1,5) = 1,0.   C, b = 4,0: β = 0,75 ≤ 1; ℓe = 3/(1 + 0,5625) = 1,92.
    D, b = 0,40: β = 7,5 ≥ 7; ℓe = 2·0,40 = 0,80 ≤ 3.   D, b = 0,50: β = 6 < 7 → B: 3/(1 + 4) = 0,60 < 0,9 → 0,9.
    Engastada com apoiada: C (cabeçalho)."""
    A, L, E = pp.APOIADA, pp.LIVRE, pp.ENGASTADA
    casos = [((L, L), 0.8, 3.0, "A"), ((A, L), 0.8, 1.17073, "B"), ((L, A), 0.4, 0.9, "B"),
             ((A, A), 2.0, 1.0, "C"), ((A, A), 4.0, 1.92, "C"), ((E, L), 0.4, 0.8, "D"), ((L, E), 0.5, 0.9, "B"),
             ((E, A), 2.0, 1.0, "C")]
    for vs, b, le, caso in casos:
        assert pp.comprimento_equivalente(3.0, b, vs) == (pytest.approx(le, abs=1e-5), caso)


def test_u_com_vinculos_automaticos_e_dispensa():
    """U: alma lx × ea = 2,00 × 0,20 e abas l1 = l2 = 1,00 com e = 0,20; ℓ = 3,0 m.
    - alma L1 (2,00 de comprimento): as duas extremidades apoiadas nas abas (C); b = 2,00; β = 1,5 → ℓe = 1,0;
      λ = 3,46·1,0/0,20 = 17,3;
    - abas L2 e L3 (eixo de 0,80 da face da alma até a ponta): uma extremidade apoiada (B); b estendido até a face de
      fora da alma = 1,00; β = 3; ℓe = 3/(1 + 1) = 1,5; λ = 3,46·1,5/0,20 = 25,95.
    Todas < 35: dispensa. Pilar-parede: 2,00 > 5·0,20."""
    lams = laminas_da_secao("Em U", 2.0, 1.0, [(2.0, 0.20), (1.0, 0.20), (1.0, 0.20)])
    r = pp.dispensa_efeitos_localizados(lams, 3.0, fixado_nas_lajes=True)
    por = {lam.id: lam for lam in r.laminas}
    assert por["L1"].vinculos == (pp.APOIADA, pp.APOIADA) and por["L1"].b == pytest.approx(2.0)
    assert por["L1"].caso == "C" and por["L1"].lam == pytest.approx(17.3)
    for i in ("L2", "L3"):
        assert por[i].caso == "B" and por[i].b == pytest.approx(1.0) and por[i].lam == pytest.approx(25.95)
        assert pp.APOIADA in por[i].vinculos and pp.LIVRE in por[i].vinculos
    assert r.pilar_parede and r.dispensa
    assert not pp.dispensa_efeitos_localizados(lams, 3.0).dispensa      # padrão: condição a) não informada


def test_l_curta_apoia_uma_extremidade_so_e_vinculo_do_usuario():
    """L canto 1, abas (0,40; 0,20) e (0,40; 0,20), ℓ = 3,0: cada aba encosta na outra numa extremidade só (a perto
    do encontro), mesmo com a aba curta (0,40 < 2·0,20 não marca as duas). L1: b = 0,40, β = 7,5, B → 0,9 (mínimo
    0,3·ℓ); λ = 3,46·0,9/0,20 = 15,57. Não é pilar-parede (0,40 ≤ 5·0,20 nas duas). Com a extremidade do encontro
    engastada pelo usuário: D, ℓe = 2·0,40 = 0,80, λ = 13,84."""
    lams = laminas_da_secao("Em L", 0.40, 0.40, [(0.40, 0.20), (0.40, 0.20)])
    r = pp.dispensa_efeitos_localizados(lams, 3.0)
    l1 = next(lam for lam in r.laminas if lam.id == "L1")
    assert sorted(l1.vinculos) == sorted((pp.APOIADA, pp.LIVRE)) and l1.caso == "B"
    assert l1.le == pytest.approx(0.9) and l1.lam == pytest.approx(15.57)
    assert not r.pilar_parede
    vs = tuple(pp.ENGASTADA if v == pp.APOIADA else v for v in l1.vinculos)
    r2 = pp.dispensa_efeitos_localizados(lams, 3.0, vinculos={"L1": vs})
    l1 = next(lam for lam in r2.laminas if lam.id == "L1")
    assert l1.caso == "D" and l1.le == pytest.approx(0.8) and l1.lam == pytest.approx(13.84)


def test_redutor_085_com_topo_e_base_engastados():
    """Lâmina C de b = 4,0 e ℓ = 3,0 (β = 0,75 ≤ 1), espessura 0,20: λ = 3,46·1,92/0,20 = 33,216; com topo e base
    engastados, × 0,85 = 28,23. Lâmina A (β = 3/2,24 > 1) não reduz."""
    from estructo.pilares.laminas import LaminaPilar
    lam = LaminaPilar("L1", -2.0, 0.0, 2.0, 0.0, 0.20)
    r = pp.dispensa_efeitos_localizados([lam], 3.0, vinculos={"L1": (pp.APOIADA, pp.APOIADA)},
                                        engastado_topo_base=True)
    assert r.laminas[0].lam == pytest.approx(33.216 * 0.85) and r.laminas[0].reduzida
    r = pp.dispensa_efeitos_localizados(laminas_da_secao("Retangular", 2.24, 0.19), 3.0, engastado_topo_base=True)
    assert not r.laminas[0].reduzida and r.laminas[0].lam == pytest.approx(3.46 * 300 / 19)


def test_pilar_parede_do_modelo_sem_dispensa_fica_pendente():
    """U.11a2: pilar 100 × 19 cm do modelo (100 > 5·19: pilar-parede, 14.4.2.4), ℓ = 3,0 m: lâmina isolada (A),
    λ = 3,46·300/19 = 54,6 ≥ 35, sem dispensa (15.9.2). Como as faixas da 15.9.3 ainda não são calculadas no modelo,
    o lance sai com a pendência e não "atende"; a Central mostra o motivo. Pilar 50 × 19 (não é pilar-parede): sem
    pendência."""
    from estructo.pilares import dimensionamento as dm
    from tests.test_pilar_dimensionamento_modelo import _esforcos, _modelo
    ed, p, fund = _modelo(b=1.00, h=0.19)
    p.cobrimento = 0.03
    r = dm.dimensionar_pilares(ed, _esforcos(p.id, fund.id, n=1500.0))[(p.id, fund.id)]
    assert r.localizados.pilar_parede and not r.localizados.dispensa
    assert r.localizados.laminas[0].lam == pytest.approx(3.46 * 300 / 19)
    assert not r.ok and any("15.9.3" in m and "15.9.2" in m for m in r.pendencias)
    ed, p, fund = _modelo(b=0.50, h=0.19)
    p.cobrimento = 0.03
    r = dm.dimensionar_pilares(ed, _esforcos(p.id, fund.id, n=600.0))[(p.id, fund.id)]
    assert not r.localizados.pilar_parede and not r.pendencias


def test_vinculos_das_laminas_pelo_comando_de_dominio():
    """U.11a2: os vínculos entram pelo comando `alterar` (desfazível) e vão para a dispensa; vínculo desconhecido é
    erro na validação. Pilar 100 × 19, ℓ = 3,0, com as duas extremidades apoiadas pelo usuário: C, β = 3 > 1,
    ℓe = 3/(2·3) = 0,5; λ = 3,46·50/19 = 9,1 < 35: dispensa."""
    from estructo.modelo import comandos as cmd
    from estructo.modelo.elementos import validar_pilar
    from estructo.pilares import dimensionamento as dm
    from tests.test_pilar_dimensionamento_modelo import _modelo
    ed, p, fund = _modelo(b=1.00, h=0.19)
    dif = cmd.alterar(ed, p.id, vinculos_laminas={"L1": ["apoiada", "apoiada"]})
    cmd.aplicar(ed, dif)
    loc = dm.efeitos_localizados(p, p.lance(fund.id), 3.0)
    assert loc.laminas[0].caso == "C" and loc.laminas[0].lam == pytest.approx(3.46 * 50 / 19) and loc.dispensa
    cmd.reverter(ed, dif)
    assert not dm.efeitos_localizados(p, p.lance(fund.id), 3.0).dispensa
    p.vinculos_laminas = {"L1": ["presa", "livre"]}
    assert any(pr.caminho.endswith("vinculos_laminas") for pr in validar_pilar(ed, p, "p"))
