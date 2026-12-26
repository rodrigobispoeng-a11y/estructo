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

from dataclasses import replace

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


@pytest.mark.lento
def test_pilar_parede_do_modelo_verifica_as_faixas():
    """U.11a2 e U.11b2b2: pilar 100 × 19 cm do modelo (100 > 5·19: pilar-parede, 14.4.2.4), ℓ = 3,0 m: lâmina isolada
    (A), λ = 3,46·300/19 = 54,6 ≥ 35, sem dispensa (15.9.2); as faixas da 15.9.3 entram na busca e a pendência sai.
    Nd = 1500, My = 300 kN·m (global, no plano da lâmina: comprime +x, que é +u com o pilar a 0°). Faixas: ai ≤ 3·0,19
    = 0,57 → 2 faixas de 0,50 (centros u = ∓0,25, área 0,095). σ = 1500/0,19 ± 300·u/(0,19·1³/12) = 7894,74 ± 18947,4·u:
    N1 = 0,095·(7894,74 − 4736,84) = 300,0; N2 = 0,095·(7894,74 + 4736,84) = 1200,0 kN. Sem Myid (só o mínimo):
    M1d,mín = Ni·(0,015 + 0,03·0,19) = 0,0207·Ni = 6,21 e 24,84; αb = 0,6 (15.9.3); ℓe = ℓ = 3,0 (D-308).
    κ direto da faixa 2: 0,95·M² + (0,0361·1200 − 1200·9/320 − 0,95·0,6·24,84)·M − 1200·0,0361·0,6·24,84 = 0 →
    0,95·M² − 4,5888·M − 645,6413 = 0 → M = (4,5888 + √(21,057 + 2453,44))/1,9 = (4,5888 + 49,744)/1,9 = 28,596 kN·m.
    Faixa 1: 0,95·M² − 1,1472·M − 40,3526 = 0 → M = (1,1472 + √(1,3161 + 153,34))/1,9 = 7,149 kN·m.
    Pilar 50 × 19 (não é pilar-parede): sem faixas e sem pendência."""
    from estructo.pilares import dimensionamento as dm
    from tests.test_pilar_dimensionamento_modelo import _esforcos, _modelo
    ed, p, fund = _modelo(b=1.00, h=0.19)
    p.cobrimento = 0.03
    r = dm.dimensionar_pilares(ed, _esforcos(p.id, fund.id, n=1500.0, my=300.0))[(p.id, fund.id)]
    assert r.localizados.pilar_parede and not r.localizados.dispensa
    assert r.localizados.laminas[0].lam == pytest.approx(3.46 * 300 / 19)
    fx = {d.faixa.indice: d.faixa for d in r.faixas}
    assert [fx[1].ni, fx[2].ni] == pytest.approx([300.0, 1200.0])
    assert [fx[1].md_tot, fx[2].md_tot] == pytest.approx([7.149, 28.596], abs=1e-3)
    assert r.ok and not r.pendencias
    ed, p, fund = _modelo(b=0.50, h=0.19)
    p.cobrimento = 0.03
    r = dm.dimensionar_pilares(ed, _esforcos(p.id, fund.id, n=600.0))[(p.id, fund.id)]
    assert not r.localizados.pilar_parede and not r.pendencias and not r.faixas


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


def test_faixas_do_exemplo_25_do_kimura_a_mao():
    """U.11b1, 15.9.3. Kimura, exemplo 25: lâmina 224 × 19 cm, Nd = 7840 kN, M1xd = 1260 kN·m (no plano da lâmina),
    m1yd = 62,5 kN·m/m no topo (fora do plano); o livro divide em 4 faixas de 19 × 56 cm (3h = 57 cm).
    À mão: n_d(x) = Nd/b + 12·M1xd·x/b³ = 3500 + 15120/11,239424·x = 3500 + 1345,2647·x (kN/m, x do centro);
    faixa de ponta [0,56; 1,12]: Ni = 3500·0,56 + 1345,2647·(1,12² − 0,56²)/2 = 1960 + 632,8125 = 2592,8125 kN;
    faixa do meio [0; 0,56]: Ni = 1960 + 1345,2647·0,56²/2 = 1960 + 210,9375 = 2170,9375 kN; as do outro lado,
    por simetria, 1960 − 210,9375 = 1749,0625 e 1960 − 632,8125 = 1327,1875 kN; Myid = m1yd·ai = 62,5·0,56 = 35 kN·m.
    (Na primeira conta arredondei 1345,30 e cheguei a 2592,83 e 1327,17; refeito sem arredondar o coeficiente.)
    No núcleo: lâmina ao longo de u, My = 1260 (σ varia com u) e Mx = 62,5·2,24 = 140 (σ varia com v)."""
    lams = laminas_da_secao("Retangular", 2.24, 0.19)
    fs = pp.esforcos_das_faixas(lams, 7840.0, 140.0, 1260.0)
    assert [round(f.largura, 6) for f in fs] == [0.56] * 4
    assert [f.n for f in fs] == pytest.approx([1327.1875, 1749.0625, 2170.9375, 2592.8125], abs=0.01)
    assert sum(f.n for f in fs) == pytest.approx(7840.0)
    assert all(f.m == pytest.approx(35.0) for f in fs)


def test_faixas_numa_u_a_mao():
    """U.11b1: U de alma 2,00 × 0,20 (em v = −2/9) e abas 0,80 × 0,20 (em u = ±0,90, centro em v = 5/18);
    A = 0,40 + 2·0,16 = 0,72 m², centroide na origem (0,40·2/9 = 0,32·5/18). Simétrica em u: Iuv = 0.
    Iv = ∫u² = 0,20·2³/12 + 2·(0,16·0,81 + 0,80·0,20³/12) = 0,133333 + 0,260267 = 0,3936 m⁴;
    Iu = ∫v² = 0,40·(2/9)² + 2·0,20³/12 + 2·(0,16·(5/18)² + 0,20·0,80³/12) = 0,021086 + 0,041758 = 0,062844 m⁴.
    N = 3000, Mx = 150, My = −400: σ(u, v) = 3000/0,72 − 400·u/0,3936 + 150·v/0,062844 (kPa).
    Faixas de no máximo 3h = 0,60: alma em 4 de 0,50 (centros u = ±0,25, ±0,75; área 0,10), abas em 2 de 0,40
    (centros v = 0,0778 e 0,4778; área 0,08). σ é linear, então Ni = σ(centro)·área:
    alma 439,85 / 389,03 / 338,22 / 287,41; aba u = −0,9: 421,36 / 497,73; aba u = +0,9: 275,01 / 351,39 (soma 3000).
    Myid = ∫σ·n na espessura: alma (n = +v) 150/0,062844·0,50·0,20³/12 = 0,796; abas (n = −u, de baixo para cima)
    400/0,3936·0,40·0,20³/12 = 0,271 kN·m."""
    lams = laminas_da_secao("Em U", 2.0, 1.0, [(2.0, 0.20), (1.0, 0.20), (1.0, 0.20)])
    fs = pp.esforcos_das_faixas(lams, 3000.0, 150.0, -400.0)
    por = {(f.lamina, f.indice): f for f in fs}
    assert [round(por["L1", i].largura, 6) for i in (1, 2, 3, 4)] == [0.5] * 4
    assert [por["L1", i].n for i in (1, 2, 3, 4)] == pytest.approx([439.85, 389.03, 338.22, 287.41], abs=0.01)
    assert [por["L2", i].n for i in (1, 2)] == pytest.approx([421.36, 497.73], abs=0.01)
    assert [por["L3", i].n for i in (1, 2)] == pytest.approx([275.01, 351.39], abs=0.01)
    assert sum(f.n for f in fs) == pytest.approx(3000.0)
    assert [por["L1", i].m for i in (1, 2, 3, 4)] == pytest.approx([0.796] * 4, abs=0.001)
    assert [por[k, i].m for k in ("L2", "L3") for i in (1, 2)] == pytest.approx([0.271] * 4, abs=0.001)


def test_segunda_ordem_das_faixas_do_exemplo_25_a_mao():
    """U.11b2a, 15.9.3 com o κ aproximado (15.8.3.3.3), como no exemplo 25 do Kimura (comparação, não oráculo).
    Lâmina 224 × 19, ℓe = ℓ = 3,0 m (caso A), λ = 3,0·√12/0,19 = 54,70; fcd = 35/1,4 = 25 MPa; Myid = 35 kN·m no
    topo e 0 na base (o m1yd só no topo). Faixa de ponta (4): Ni = 2592,8125 kN.
    M1d,mín = 2592,8125·(0,015 + 0,03·0,19) = 53,6712 > 35 → M1d,A = 53,6712 e αb = 0,6 (15.9.3; a fórmula da 15.8.2
    também dá 0,6 + 0,4·0/35 = 0,6). λ1 = 35 (αb = 1 do caso d, sem o teto: conservador) < 54,70 → com 2ª ordem.
    κ direto: 5h·M² + (h²·N − N·ℓe²/320 − 5h·αb·M1)·M − N·h²·αb·M1 = 0, com αb·M1 = 32,2027:
    0,95·M² + (93,6005 − 72,9229 − 30,5926)·M − 3014,1928 = 0 → 0,95·M² − 9,9149·M − 3014,1928 = 0 →
    M = (9,9149 + √(98,305 + 11453,93))/1,9 = (9,9149 + 107,4814)/1,9 = 61,788 kN·m.
    Conferência pela forma iterativa: ν = 2592,8125/(0,56·0,19·25000) = 0,97474; κ = 32·(1 + 5·61,788/(0,19·2592,81))·ν
    = 50,752; αb·M1/(1 − λ²/(120·κ/ν)) = 32,2027/(1 − 2991,7/6248,0) = 32,2027/0,52118 = 61,788 (fecha).
    Faixa do meio (3): Ni = 2170,9375; M1d,mín = 44,9384 > 35 → αb = 0,6; o mesmo 2º grau dá 51,734 kN·m."""
    lams = laminas_da_secao("Retangular", 2.24, 0.19)
    topo = pp.esforcos_das_faixas(lams, 7840.0, 140.0, 1260.0)
    base = pp.esforcos_das_faixas(lams, 7840.0, 0.0, 1260.0)
    ver = pp.dispensa_efeitos_localizados(lams, 3.0, fixado_nas_lajes=True)
    so = {f.indice: f for f in pp.segunda_ordem_das_faixas(topo, base, ver, 25000.0, 3.0)}
    assert so[4].ni == pytest.approx(2592.8125) and so[4].m1d_a == pytest.approx(53.6712, abs=1e-4)
    assert so[4].alfa_b == pytest.approx(0.6) and not so[4].dispensada
    assert so[4].lam == pytest.approx(54.696, abs=1e-3)
    assert so[4].md_tot == pytest.approx(61.788, abs=1e-3)
    assert so[3].md_tot == pytest.approx(51.734, abs=1e-3)
    assert so[1].ni == pytest.approx(1327.1875)


def test_segunda_ordem_das_faixas_lamina_dispensada_e_tracionada():
    """U.11b2a: lâmina com λi < 35 num pilar fixado nas lajes fica sem 2ª ordem localizada (Md,tot = M1d,A); faixa
    tracionada nos dois extremos sai da lista. Lâmina 2,00 × 0,20 com ℓ = 1,5 m (caso A): λ = 1,5·√12/0,20 = 25,98.
    N = 500, My = 400 (no plano): σ = 500/0,4 ± 400·u/(0,2·8/12) = 1250 ± 3000·u; faixas de 0,50 (4):
    Ni = 0,1·σ(centro): u = −0,75 → 0,1·(1250 − 2250) = −100 (tração, fora); −0,25 → 50; 0,25 → 200; 0,75 → 350.
    Sem Myid: M1d,A = M1d,mín = Ni·(0,015 + 0,006) = 0,021·Ni → 1,05; 4,2; 7,35 kN·m."""
    lams = laminas_da_secao("Retangular", 2.0, 0.20)
    fs = pp.esforcos_das_faixas(lams, 500.0, 0.0, 400.0)
    ver = pp.dispensa_efeitos_localizados(lams, 1.5, fixado_nas_lajes=True)
    so = pp.segunda_ordem_das_faixas(fs, fs, ver, 25000.0, 1.5)
    assert [f.indice for f in so] == [2, 3, 4]
    assert [f.ni for f in so] == pytest.approx([50.0, 200.0, 350.0])
    assert all(f.dispensada for f in so)
    assert [f.md_tot for f in so] == pytest.approx([1.05, 4.2, 7.35])


def test_segunda_ordem_das_faixas_le_padrao_e_da_lamina():
    """U.11b2a, D-308: lâmina 2,24 × 0,19 com as duas extremidades apoiadas, ℓ = 3,0. Padrão: ℓe = ℓ = 3,0 (λ = 54,70,
    com 2ª ordem). Com o ℓe da lâmina: β = 3/2,24 = 1,3393 > 1, caso C, ℓe = 3/(2·1,3393) = 1,12 m e
    λ = 1,12·√12/0,19 = 20,42 < λ1 = 35: sem 2ª ordem (Md,tot = M1d,A = M1d,mín = 53,6712 na faixa de ponta).
    Pilar não fixado nas lajes, para a 15.9.2 não dispensar a lâmina (com a dispensa, nenhuma faixa teria 2ª ordem)."""
    lams = laminas_da_secao("Retangular", 2.24, 0.19)
    topo = pp.esforcos_das_faixas(lams, 7840.0, 140.0, 1260.0)
    base = pp.esforcos_das_faixas(lams, 7840.0, 0.0, 1260.0)
    ver = pp.dispensa_efeitos_localizados(lams, 3.0, fixado_nas_lajes=False,
                                          vinculos={"L1": (pp.APOIADA, pp.APOIADA)})
    padrao = {f.indice: f for f in pp.segunda_ordem_das_faixas(topo, base, ver, 25000.0, 3.0)}
    lamina = {f.indice: f for f in pp.segunda_ordem_das_faixas(topo, base, ver, 25000.0, 3.0, le_da_lamina=True)}
    assert padrao[4].le == pytest.approx(3.0) and padrao[4].md_tot == pytest.approx(61.788, abs=1e-3)
    assert lamina[4].le == pytest.approx(1.12) and lamina[4].lam == pytest.approx(20.42, abs=0.01)
    assert lamina[4].dispensada and lamina[4].md_tot == pytest.approx(53.6712, abs=1e-4)


def test_segunda_ordem_das_faixas_dispensa_so_do_pilar_inteiro():
    """U.11b2a (revisão): L com L1 de 3,00 × 0,20 e L2 de 0,40 × 0,20 (aba de 0,60 até a face de fora), ℓ = 3,0, fixado
    nas lajes. Figura 15.4, caso B (uma extremidade apoiada): L1 β = 1, ℓe = 3/(1 + 1/9) = 2,70, λi = 3,46·270/20 =
    46,71 ≥ 35; L2 β = 5, ℓe = 3/(1 + (5/3)²) = 0,794 ≥ 0,3·3 = 0,90 → 0,90, λi = 15,57 < 35. A 15.9.2 pede a condição em
    todas as lâminas: o pilar não é dispensado, e as faixas da L2 (ℓe = ℓ = 3,0, λ = 3·√12/0,20 = 51,96 > λ1 = 35)
    têm 2ª ordem, mesmo com a L2 sozinha abaixo de 35."""
    lams = laminas_da_secao("Em L", 3.0, 0.6, [(3.0, 0.2), (0.6, 0.2)])
    ver = pp.dispensa_efeitos_localizados(lams, 3.0, fixado_nas_lajes=True)
    lv = {x.id: x for x in ver.laminas}
    assert lv["L1"].lam == pytest.approx(46.71) and lv["L2"].lam == pytest.approx(15.57) and not ver.dispensa
    fs = pp.esforcos_das_faixas(lams, 1000.0, 0.0, 0.0)
    so = [f for f in pp.segunda_ordem_das_faixas(fs, fs, ver, 25000.0, 3.0) if f.lamina == "L2"]
    assert so and all(not f.dispensada and f.lam == pytest.approx(51.96, abs=0.01) for f in so)


def _barras_kimura():
    from estructo.concreto.secao.geometria import Barra
    us = (-1.06, -0.56, 0.0, 0.60, 1.06)
    return [Barra(u, y, 20.0) for u in us for y in (-0.05, 0.05)] + [Barra(0.3, 0.20, 20.0)]


def test_barras_de_cada_faixa_a_mao():
    """U.11b2b1: lâmina 224 × 19 (eixo de u = −1,12 a 1,12, em v = 0), faixas de 0,56: t em [0; 0,56], [0,56; 1,12],
    [1,12; 1,68], [1,68; 2,24] (t = u + 1,12). Barras φ20 em u = −1,06 / −0,56 / 0 / 0,60 / 1,06 e v = ±0,05, e uma em
    v = 0,20 (fora da espessura). t = 0,06 / 0,56 (divisa 1|2) / 1,12 (divisa 2|3) / 1,72 / 2,18.
    Faixa 1 (centro t = 0,28): x = −0,22 (φ20) e x = +0,28 (divisa, φ20/√2 = 14,142), 2 de cada → 4 barras.
    Faixa 2 (centro 0,84): x = −0,28 e +0,28, as duas de divisa → 4 barras de 14,142.
    Faixa 3 (centro 1,40): só a divisa em x = −0,28 → 2 barras de 14,142 (t = 1,72 já é da faixa 4).
    Faixa 4 (centro 1,96): x = −0,24 e +0,22, φ20 → 4 barras."""
    (lam,) = laminas_da_secao("Retangular", 2.24, 0.19)
    fx = pp.divisao_em_faixas(lam)
    bs = _barras_kimura()
    def resumo(i):
        return sorted((round(b.x, 6), round(b.y, 6), round(b.bitola_mm, 3)) for b in pp.barras_da_faixa(lam, *fx[i], bs))
    assert resumo(0) == [(-0.22, -0.05, 20.0), (-0.22, 0.05, 20.0), (0.28, -0.05, 14.142), (0.28, 0.05, 14.142)]
    assert resumo(1) == [(-0.28, -0.05, 14.142), (-0.28, 0.05, 14.142), (0.28, -0.05, 14.142), (0.28, 0.05, 14.142)]
    assert resumo(2) == [(-0.28, -0.05, 14.142), (-0.28, 0.05, 14.142)]
    assert resumo(3) == [(-0.24, -0.05, 20.0), (-0.24, 0.05, 20.0), (0.22, -0.05, 20.0), (0.22, 0.05, 20.0)]


def test_verificar_faixas_limite_de_compressao_a_mao():
    """U.11b2b1: faixa 2 do teste anterior (56 × 19, 4 barras de φ14,142: As = 4·π·0,014142²/4 = 6,283 cm²), C35:
    fcd = 25 MPa, ηc = 1. Nenhum ponto da superfície passa de N = 0,85·fcd·Ac + As·fyd = 0,85·25000·0,1064 +
    6,283e-4·434783 = 2261,0 + 273,2 = 2534,2 kN: Ni = 4000 não passa (o motivo nomeia a faixa L1-2). Com Ni = 800 e
    Md,tot = 20 a resposta é a da superfície de interação da seção montada à mão (motor já validado no U.2)."""
    from estructo.concreto.secao.elu import dentro_da_superficie
    from estructo.concreto.secao.geometria import Barra, SecaoConcreto
    from estructo.concreto.secao.materiais import Concreto
    (lam,) = laminas_da_secao("Retangular", 2.24, 0.19)
    conc = Concreto(35.0)
    base = pp.SegundaOrdemFaixa("L1", 2, 0.56, 0.19, 3.0, 54.7, 4000.0, 0.0, 0.0, 0.6, False, 20.0)
    motivo = pp.verificar_faixas([lam], _barras_kimura(), [pp.DemandaFaixa("ELU1", base)], conc)
    assert motivo is not None and "L1-2" in motivo and "ELU1" in motivo
    leve = replace(base, ni=800.0)
    mao = SecaoConcreto.retangular(conc, 0.56, 0.19, [Barra(x, y, 20.0 / 2 ** 0.5) for x in (-0.28, 0.28)
                                                       for y in (-0.05, 0.05)])
    esperado = dentro_da_superficie(mao, 800.0, 20.0, 0.0) and dentro_da_superficie(mao, 800.0, -20.0, 0.0)
    assert esperado
    assert pp.verificar_faixas([lam], _barras_kimura(), [pp.DemandaFaixa("ELU1", leve)], conc) is None


def test_barra_no_encontro_de_duas_laminas_nao_conta_duas_vezes():
    """U.11b2b (revisão): na L com L1 de 3,00 × 0,20 e L2 de 0,40 × 0,20 (aba de 0,60), a L2 começa na face de cima da
    L1. Uma barra φ20 exatamente nessa face, no eixo da L2, cai nas duas lâminas: entra em cada uma com φ20/√2 =
    14,142 (metade da área), e uma barra só da L2 (no meio dela) fica com φ20."""
    from estructo.concreto.secao.geometria import Barra
    lams = laminas_da_secao("Em L", 3.0, 0.6, [(3.0, 0.2), (0.6, 0.2)])
    l2 = next(x for x in lams if x.id == "L2")
    encontro, meio = Barra(l2.u0, l2.v0, 20.0), Barra(l2.u0, (l2.v0 + l2.v1) / 2.0, 20.0)
    bs = pp._barras_divididas_entre_laminas(lams, [encontro, meio])
    assert [round(b.bitola_mm, 3) for b in bs] == [14.142, 20.0]
