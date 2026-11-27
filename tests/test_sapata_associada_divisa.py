"""Sapatas especiais, fatia 1 (27/11/2026): sapata associada de divisa e base centrada na resultante.

Regra (Bowles, Foundation Analysis and Design, 5ª ed., 1996, §9-3, sapata associada retangular): o centroide da base
coincide com a resultante das cargas dos pilares, para a pressão no solo ficar uniforme; com um pilar na divisa, a
base começa na face dele e o comprimento é o dobro da distância da divisa à resultante.

Oráculo manual (caso A). Sistema local da sapata (u ao longo dos pilares). P1 na divisa: seção u ∈ [0; 0,20],
v ∈ [−0,20; 0,20], centro u1 = 0,10, N1 = 600 kN. P2 interno: u ∈ [4,00; 4,40], v ∈ [−0,20; 0,20], centro u2 = 4,20,
N2 = 900 kN.
- ū = (600 × 0,10 + 900 × 4,20) / 1500 = (60 + 3780) / 1500 = 2,560 m;
- divisa à esquerda (face do P1 em u = 0): B = 2 × (2,560 − 0) = 5,120 m → 5,15 m (de 5 em 5 cm, para cima, como as
  sapatas do escritório), base de u = 0 a 5,15 (≥ 4,40, cobre o P2); centroide em 2,575 (e = 1,5 cm);
- largura com aba de 0,40 m: v̄ = 0, meia largura = 0,20 + 0,40 = 0,60 m, L = 1,20 m (já múltiplo de 5 cm);
- pressão média: 1500 / (5,15 × 1,20) = 242,72 kPa.
Caso B (sem divisa, cargas diferentes, aba 0,40): meia base = max(2,56 − 0; 4,40 − 2,56) + 0,40 = 2,960 m, base de
5,92 → 5,95 m centrada em 2,56: u = −0,415 a 5,535.
Caso C: N1 = 900 e N2 = 100 com a divisa à esquerda → ū = (90 + 420) / 1000 = 0,510, B = 1,020 < 4,40: a base na
resultante não cobre o P2 (recusa; caso de viga alavanca).
"""
import pytest

from estructo.modelo import sapatas as sp

P1 = [(0.0, -0.2), (0.2, -0.2), (0.2, 0.2), (0.0, 0.2)]
P2 = [(4.0, -0.2), (4.4, -0.2), (4.4, 0.2), (4.0, 0.2)]


def _caixa(contorno):
    us, vs = [q[0] for q in contorno], [q[1] for q in contorno]
    return min(us), max(us), min(vs), max(vs)


def test_caso_a_divisa_a_esquerda_centro_na_resultante():
    c = sp.contorno_na_resultante([P1, P2], [600.0, 900.0], aba=0.40, lado_divisa="Esquerda")
    u0, u1, v0, v1 = _caixa(c)
    assert u0 == 0.0                                   # exatamente na face do pilar da divisa
    assert u1 == pytest.approx(5.15)
    assert (v0, v1) == pytest.approx((-0.6, 0.6))
    assert abs((u0 + u1) / 2 - 2.56) <= 0.025 + 1e-9
    assert 1500.0 / ((u1 - u0) * (v1 - v0)) == pytest.approx(242.72, abs=0.01)


def test_caso_b_sem_divisa_simetrica_na_resultante():
    c = sp.contorno_na_resultante([P1, P2], [600.0, 900.0], aba=0.40)
    u0, u1, _v0, _v1 = _caixa(c)
    assert (u0, u1) == pytest.approx((-0.415, 5.535))


def test_caso_c_resultante_perto_da_divisa_recusa():
    with pytest.raises(ValueError, match="viga alavanca"):
        sp.contorno_na_resultante([P1, P2], [900.0, 100.0], aba=0.40, lado_divisa="Esquerda")


def test_dimensoes_dadas_largura_fixa_e_comprimento_pela_resultante():
    c = sp.contorno_na_resultante([P1, P2], [600.0, 900.0], dimensoes=(9.0, 1.50), lado_divisa="Esquerda")
    assert _caixa(c) == pytest.approx((0.0, 5.15, -0.75, 0.75))


def test_associada_de_divisa_pelas_abas_encosta_na_face():
    c = sp.contorno_local("Associada", [P1, P2], aba=0.40, lado_divisa="Esquerda", com_divisa=True)
    assert _caixa(c) == pytest.approx((0.0, 4.80, -0.6, 0.6))
    # sem pedir divisa, a associada continua com abas em todos os lados (como antes)
    assert _caixa(sp.contorno_local("Associada", [P1, P2], aba=0.40)) == pytest.approx((-0.4, 4.8, -0.6, 0.6))


def test_cargas_invalidas():
    with pytest.raises(ValueError):
        sp.contorno_na_resultante([P1, P2], [600.0], aba=0.4)
    with pytest.raises(ValueError):
        sp.contorno_na_resultante([P1, P2], [0.0, 0.0], aba=0.4)


# --- no modelo: lançamento, cálculo pelo motor do SapataCalc e «Centrar a base na resultante» -----------------------
def caso_modelo():
    """P1 (20 × 40) na divisa x = 0, P2 (40 × 40) em x = 4,20 e P3 (40 × 40) em x = 9,20; V1 (P1–P2) e V2 (P2–P3) no
    Térreo e na Cobertura com 30 kN/m. S1 associada de divisa sob P1 e P2 (aba 0,40), S2 isolada sob P3."""
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo.modelo import elementos as el
    from test_grelha_pavimento import _pilar
    ed = Edificio("Associada de divisa", "Residencial", pavimentos=[
        Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Térreo", 3.0, 3.0, "Tipo"),
        Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    proj.obra = Obra("Associada de divisa", autores=["A"])
    fund, ter, cob = ed.pavimentos
    p1 = _pilar(ed, "P1", 0.10, 0.0, fund, ter, b=0.20, h=0.40)
    p2 = _pilar(ed, "P2", 4.20, 0.0, fund, ter, b=0.40, h=0.40)
    p3 = _pilar(ed, "P3", 9.20, 0.0, fund, ter, b=0.40, h=0.40)
    for pav in (ter, cob):
        for nome, a, b in (("V1", 0.10, 4.20), ("V2", 4.20, 9.20)):
            v = el.Viga(nome, b=0.20, h=0.50, pontos=[(a, 0.0), (b, 0.0)], sem_peso_proprio=True)
            v.cargas.append(el.CargaAplicada(valor=30.0, descricao="parede"))
            pav.vigas.append(v)
    s1 = sp.sapata_sob_pilares(ed, fund.id, [p1.id, p2.id], "Associada", aba=0.40, lado_divisa="Esquerda",
                               com_divisa=True, altura=0.60, altura_borda=0.60, nome="S1")
    s2 = sp.sapata_sob_pilares(ed, fund.id, [p3.id], "Isolada", aba=0.60, altura=0.60, altura_borda=0.60, nome="S2")
    for s in (s1, s2):
        s.tensao_admissivel, s.profundidade = 250.0, 1.0
    fund.sapatas += [s1, s2]
    return proj, ed


def _pressao_maxima(item):
    return max(v.valor for x in item.resultado.solo if x.natureza == "característica"
               for v in x.verificacoes[1:2] if v.valor is not None)


def test_modelo_associada_de_divisa_centrada_na_resultante():
    from estructo.fundacoes.sapatas import processamento as ps
    from estructo.modelo import comandos as cm
    proj, ed = caso_modelo()
    fund = ed.pavimentos[0]
    s = fund.sapatas[0]
    xs = [sp.para_planta(s, q)[0] for q in s.contorno]
    assert min(xs) == pytest.approx(0.0) and max(xs) == pytest.approx(4.80)      # na face do P1; aba no P2
    proc = ps.processar(proj, ed)
    antes = proc.sapatas[s.id]
    assert antes.ok
    car = max((c for c in antes.combinacoes if c.finalidade == "característica"),
              key=lambda c: sum(e.N for e in c.esforcos.values()))
    cargas = {k: float(e.N) for k, e in car.esforcos.items()}
    # oráculo: resultante pelos centros dos pilares (x = 0,10 e 4,20), à mão
    por_nome = {p.id: p for p in ed.pilares}
    xr = sum(n * por_nome[k].x for k, n in cargas.items()) / sum(cargas.values())
    cm.aplicar(ed, cm.alterar(ed, s.id, **sp.campos_na_resultante(ed, fund.id, s, cargas)))
    s = fund.sapatas[0]
    xs = [sp.para_planta(s, q)[0] for q in s.contorno]
    assert min(xs) == pytest.approx(0.0, abs=1e-9)
    assert abs((min(xs) + max(xs)) / 2 - xr) <= 0.025 + 1e-9
    par = sp.parametros_da_sapata(ed, fund.id, s)
    assert par["divisa"] is True and par["lado_divisa"] == "Esquerda"
    depois = ps.processar(proj, ed).sapatas[s.id]
    assert depois.ok
    assert _pressao_maxima(depois) < _pressao_maxima(antes)


def test_so_a_associada_se_centra():
    proj, ed = caso_modelo()
    fund = ed.pavimentos[0]
    with pytest.raises(ValueError, match="associada"):
        sp.campos_na_resultante(ed, fund.id, fund.sapatas[1], {ed.pilares[2].id: 100.0})


# --- telas -----------------------------------------------------------------------------------------------------------
def test_janela_de_lancamento_pilar_na_divisa(qtbot):
    from estructo_ui.sapatas.lancamento import DialogoSapata
    d = DialogoSapata(pilares=[("P1", P1), ("P2", P2)], tipo_fixo="Associada")
    qtbot.addWidget(d)
    assert not d.lado.isEnabled() and not d.valores()["divisa"]
    d.na_divisa.setChecked(True)
    assert d.lado.isEnabled() and d.valores()["divisa"] is True
    assert _caixa(d.previa.contorno) == pytest.approx((0.0, 4.80, -0.6, 0.6))
    assert d.previa.lado_divisa == "Esquerda"
    d2 = DialogoSapata()
    qtbot.addWidget(d2)
    assert d2.na_divisa.isHidden()                       # só a associada mostra a opção


def test_janela_de_calculo_centra_na_resultante(qtbot):
    from estructo.fundacoes.blocos.contrato import Esforcos
    from estructo.modelo import Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    proj, ed = caso_modelo()
    fund = ed.pavimentos[0]
    s = fund.sapatas[0]
    p1, p2 = s.pilares
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(proj)
    j._edificio_de_trabalho = lambda: ed
    j._selecionar_do_3d(frozenset({s.id}))
    w = j.calcular_sapata_selecionada({(p1, "G"): Esforcos(N=600.0), (p2, "G"): Esforcos(N=900.0)})
    assert w.centrar_bt.isVisibleTo(w) and w.resultado is not None
    assert w.cargas_da_resultante() == pytest.approx({p1: 600.0, p2: 900.0})
    assert w.centrar_na_resultante() is not None
    nova = fund.sapatas[0]
    xs = [sp.para_planta(nova, q)[0] for q in nova.contorno]
    xr = (600.0 * 0.10 + 900.0 * 4.20) / 1500.0                    # 2,560 m, à mão
    assert min(xs) == pytest.approx(0.0, abs=1e-9) and max(xs) == pytest.approx(5.15)
    assert abs((min(xs) + max(xs)) / 2 - xr) <= 0.025
    assert w.sapata is nova and w.resultado is not None
    w.close()


def test_sem_divisa_a_base_cresce_ate_a_aba():
    """Fatia 2 (associada na resultante sem divisa, 27/11/2026). Oráculo à mão: P1 em x ∈ [0; 0,20], P2 em
    [4,00; 4,40], N = 600 e 900 kN: r = (600·0,10 + 900·4,20)/1500 = 2,56 m; o pilar mais afastado da resultante
    está a 2,56 m (face de P1); a medida atual 4,80 m (meia 2,40) não cobre → com a aba de 0,40:
    2·(2,56 + 0,40) = 5,92 → 5,95 m; base de 2,56 − 2,975 = −0,415 a 5,535; em y a 1,20 dada cobre (±0,60)."""
    secoes = [[(0.0, -0.2), (0.2, -0.2), (0.2, 0.2), (0.0, 0.2)], [(4.0, -0.2), (4.4, -0.2), (4.4, 0.2), (4.0, 0.2)]]
    base = sp.contorno_na_resultante(secoes, [600.0, 900.0], aba=0.40, dimensoes=(4.80, 1.20))
    xs, ys = [x for x, _ in base], [y for _, y in base]
    assert (min(xs), max(xs)) == (pytest.approx(-0.415), pytest.approx(5.535))
    assert (min(ys), max(ys)) == (pytest.approx(-0.6), pytest.approx(0.6))
    with pytest.raises(ValueError, match="não cobre"):
        sp.contorno_na_resultante(secoes, [600.0, 900.0], dimensoes=(4.80, 1.20))
