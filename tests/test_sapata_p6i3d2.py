"""P.6i3d2: esforços dos pilares por combinação levados ao centro da base da sapata, com o peso próprio e o reaterro.

Oráculos à mão (estática; convenção do contrato dos blocos e do SapataCalc: N > 0 compressão, My > 0 comprime o lado
+x, Mx > 0 comprime o lado −y; no centro do fundo da base My = Σ(My + N·x + Vx·z) e Mx = Σ(Mx − N·y − Vy·z), com (x, y)
o pilar em relação ao centro da base e z a altura do pé do pilar acima do fundo, h1; ex = My/N, ey = −Mx/N).

Caso base (o do P.6i3a): Fundação na cota 0; P1 40 × 40 em (5; 2), nascendo na Fundação; S1 isolada 2,00 × 2,00,
h1 = 0,60, h0 = 0,25, folga 0,05. γc = 25 kN/m³.
"""
import math

import pytest

from estructo.fundacoes.blocos.contrato import Esforcos
from estructo.fundacoes.sapatas import cargas as sc
from estructo.modelo import Edificio, Pavimento
from estructo.modelo import elementos as el
from estructo.modelo import sapatas as sp


def _caso(dims=(2.0, 2.0), h0=0.25, h1=0.60):
    ed = Edificio("S", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                  Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    fund, tipo = ed.pavimentos
    for nome, x in (("P1", 5.0), ("P2", 10.0)):
        p = el.Pilar(nome, id=nome, x=x, y=2.0, nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.40, 0.40
        ed.pilares.append(p)
    s = sp.sapata_sob_pilares(ed, fund.id, ["P1"], "Isolada", dimensoes=dims, altura=h1, altura_borda=h0, nome="S1")
    fund.sapatas.append(s)
    return ed, fund, s


# --- transporte ---------------------------------------------------------------------------------------------------
def test_transporte_pilar_no_centro():
    """N = 1000, Vx = 50, My = 100 no pé do pilar, z = 0,60: My = 100 + 50·0,60 = 130; Vy = −20, Mx = 40:
    Mx = 40 − (−20)·0,60 = 52. ex = 0,13, ey = −0,052."""
    a = sc.AcaoPilar("P1", Esforcos(N=1000.0, Vx=50.0, Vy=-20.0, Mx=40.0, My=100.0), 0.0, 0.0, 0.60)
    r = sc.resultante([a])
    assert (r.N, r.Hx, r.Hy, r.Mx, r.My) == pytest.approx((1000.0, 50.0, -20.0, 52.0, 130.0))
    assert (r.ex, r.ey) == pytest.approx((0.13, -0.052))


def test_transporte_pilar_fora_do_centro():
    """Dois pilares: 600 em (−0,6; 0) e 400 em (0,5; 0,3), sem momentos: My = −360 + 200 = −160, Mx = −(400·0,3) =
    −120; ex = −0,16, ey = 0,12 (o centro de cargas)."""
    r = sc.resultante([sc.AcaoPilar("A", Esforcos(N=600.0), -0.6, 0.0, 0.6),
                       sc.AcaoPilar("B", Esforcos(N=400.0), 0.5, 0.3, 0.6)])
    assert (r.ex, r.ey) == pytest.approx((-0.16, 0.12))


def test_rotacao_para_o_sistema_da_sapata():
    """Sapata girada de 90°: o x local é o +Y global e o y local é o −X global. Vx global = 10 vira Vy local = −10;
    My global = 100 (comprime o +X global, que é o −y local) vira Mx local = +100 (Mx > 0 comprime o −y)."""
    e = sc.para_local(Esforcos(N=5.0, Vx=10.0, My=100.0, T=3.0), math.pi / 2)
    assert (e.N, e.Vx, e.Vy, e.Mx, e.My, e.T) == pytest.approx((5.0, 0.0, -10.0, 100.0, 0.0, 3.0), abs=1e-12)


def test_peso_proprio_no_centroide():
    """N = 1000 no centro e peso 100 kN com o centroide em x = −0,2: My = −20, N = 1100, ex = −20/1100."""
    r = sc.resultante([sc.AcaoPilar("P1", Esforcos(N=1000.0), 0.0, 0.0, 0.6)], peso_proprio=100.0,
                      centroide=(-0.2, 0.0))
    assert r.N == pytest.approx(1100.0) and r.ex == pytest.approx(-20.0 / 1100.0)


# --- geometria do modelo ------------------------------------------------------------------------------------------
def test_centroide_da_chanfrada_com_plataforma_na_borda():
    """Base deslocada para o pilar ficar na borda: base local x ∈ [−0,2; 1,8], y ∈ [−1; 1] (centro em x = 0,8);
    plataforma (pilar ±0,20 + folga 0,05, limitada à base) x ∈ [−0,2; 0,25], y ∈ [−0,25; 0,25]. No sistema do centro
    da base: base x ∈ [−1; 1], plataforma x ∈ [−1; −0,55].
    Prisma da borda 2·2·0,25 = 1,0 m³, centroide 0. Tronco de altura 0,35, seção no parâmetro t ∈ [0, 1]: x de −1 a
    1 − 1,55·t (largura 2 − 1,55·t, centro −0,775·t), y de largura 2 − 1,5·t (faces planas, interpolação linear):
    V = 0,35·∫(2 − 1,55t)(2 − 1,5t) dt = 0,35·(4 − 3,05 + 0,775) = 0,60375;
    Σx·V = 0,35·∫(−0,775t)(4 − 6,1t + 2,325t²) dt = −0,27125·(2 − 6,1/3 + 2,325/4) = −0,148622.
    xc = −0,148622/1,60375 = −0,092672 em relação ao centro, isto é, 0,8 − 0,092672 no sistema local."""
    ed, fund, s = _caso()
    s.contorno = [(-0.2, -1.0), (1.8, -1.0), (1.8, 1.0), (-0.2, 1.0)]
    assert sp.plataforma(ed, fund.id, s) == pytest.approx((-0.2, 0.25, -0.25, 0.25))
    v_tronco = 0.35 * (4 - 3.05 + 0.775)
    mx = -0.27125 * (2 - 6.1 / 3 + 2.325 / 4)
    assert sp.volume_da_sapata(ed, fund.id, s) == pytest.approx(1.0 + v_tronco)
    u, v = sp.centroide_da_sapata(ed, fund.id, s)
    assert (u, v) == pytest.approx((0.8 + mx / (1.0 + v_tronco), 0.0), abs=1e-9)


def test_volume_do_reaterro():
    """Reta 2 × 2 × 0,60 com Df = 1,50: solo (1,50 − 0,60)·(4,00 − 0,16) = 3,456 m³. Chanfrada do P.6i3a (volume
    1,6125) com Df = 1,00: 1,00·4 − 1,6125 − 0,40·0,16 = 2,3235. Sem Df: None. Df < h1: recusado."""
    ed, fund, s = _caso(h0=0.60)
    assert sp.volume_do_reaterro(ed, fund.id, s) is None
    s.profundidade = 1.50
    assert sp.volume_do_reaterro(ed, fund.id, s) == pytest.approx(3.456)
    ed, fund, s = _caso()
    s.profundidade = 1.00
    assert sp.volume_do_reaterro(ed, fund.id, s) == pytest.approx(4.0 - 1.6125 - 0.40 * 0.16)
    s.profundidade = 0.50
    with pytest.raises(ValueError, match="Df"):
        sp.volume_do_reaterro(ed, fund.id, s)
    assert any(p.caminho.endswith("profundidade") for p in sp.validar_sapata(s, "s"))


def test_acoes_da_sapata_girada():
    """S1 girada de 90° (pilar quadrado, base 2 × 3 que vira 3 × 2 na planta): o pilar fica no centro da base, z = h1,
    e os esforços globais vão para o sistema local."""
    ed, fund, s = _caso(dims=(2.0, 3.0))
    s.angulo = math.pi / 2
    (a,) = sc.acoes_da_sapata(ed, fund.id, s, {"P1": Esforcos(N=800.0, Vx=10.0)})
    assert (a.x, a.y, a.z) == pytest.approx((0.0, 0.0, 0.60), abs=1e-9)
    assert (a.esforcos.Vx, a.esforcos.Vy) == pytest.approx((0.0, -10.0), abs=1e-12)
    with pytest.raises(ValueError, match="P2"):                     # esforço de pilar que não nasce na sapata
        sc.acoes_da_sapata(ed, fund.id, s, {"P2": Esforcos(N=1.0)})


# --- combinações e verificações ------------------------------------------------------------------------------------
def test_verificacoes_por_combinacao():
    """S1 reta 2 × 2 × 0,60 (peso 2,4·25 = 60 kN), Df = 1,50 (reaterro 3,456·18 = 62,208 kN), σadm = 400 kPa.
    - CAR1: N = 1000, My = 120 (sem cortante). Estrutural: N = 1060, ex = 120/1060 = 0,1132 < B/6: área 100 %.
      Solo: N = 1122,208, ex = 120/1122,208 = 0,10693; qmax = 1122,208/4·(1 + 6·0,10693/2) = 280,552 + 90 =
      370,552 kPa (= N/A + 6·M/B³ com M = 120: 280,552 + 90) ≤ 400: atende.
    - ELU1 (γ = 1,4 no peso próprio): N = 1400, My = 168; N = 1400 + 84 = 1484; ex = 0,1132: área 100 % ≥ 50 %;
      pressão não se aplica (σadm só nas características).
    - CAR2: N = 1000, My = 600: estrutural ex = 600/1060 = 0,5660 > 1/3; contato numa faixa 3·(1 − 0,5660) = 1,3019
      de 2,00 (65,1 %) < 2/3: não atende a área.
    - QP1: sem verificação (natureza de serviço)."""
    ed, fund, s = _caso(h0=0.60)
    s.profundidade, s.tensao_admissivel = 1.50, 400.0
    combs = [sc.CombinacaoSapata("CAR1", "característica", {"P1": Esforcos(N=1000.0, My=120.0)}),
             sc.CombinacaoSapata("ELU1", "ELU", {"P1": Esforcos(N=1400.0, My=168.0)}, fator_peso_proprio=1.4),
             sc.CombinacaoSapata("CAR2", "característica", {"P1": Esforcos(N=1000.0, My=600.0)}),
             sc.CombinacaoSapata("QP1", "quase permanente", {"P1": Esforcos(N=900.0)})]
    car1, elu1, car2, qp1 = sc.verificar_sapata(ed, fund.id, s, combs, gama_c=25.0, gama_reaterro=18.0)
    assert car1.resultante.peso_proprio == pytest.approx(60.0)
    assert car1.resultante.reaterro == pytest.approx(3.456 * 18.0)
    area, pressao = car1.verificacoes
    assert area.atende and area.valor == pytest.approx(1.0)
    assert pressao.atende and pressao.valor == pytest.approx(1122.208 / 4 + 90.0)
    assert elu1.natureza == "cálculo" and elu1.resultante.N == pytest.approx(1484.0)
    assert elu1.resultante.reaterro == pytest.approx(3.456 * 18.0 * 1.4)
    assert [v.atende for v in elu1.verificacoes] == [True, None]
    a2 = car2.verificacoes[0]
    assert not a2.atende and a2.valor == pytest.approx(3 * (1 - 600.0 / 1060.0) / 2.0)
    assert qp1.natureza is None and qp1.verificacoes == ()


def test_sem_df_a_pressao_fica_sem_verificar_e_vento_majora():
    """Sem Df a pressão no solo não é verificada (o reaterro nunca vira zero, como no SapataCalc). Com o vento como
    principal, σadm × 1,15 (NBR 6122:2022, 6.3.2): CAR1 acima com σadm = 340 não atende (370,552 > 340) e com o vento
    principal o limite 391 atende."""
    ed, fund, s = _caso(h0=0.60)
    s.tensao_admissivel = 340.0
    c = sc.CombinacaoSapata("CAR1", "característica", {"P1": Esforcos(N=1000.0, My=120.0)})
    (r,) = sc.verificar_sapata(ed, fund.id, s, [c], gama_c=25.0, gama_reaterro=18.0)
    assert r.verificacoes[1].atende is None and "Df" in r.verificacoes[1].nome + r.motivo
    s.profundidade = 1.50
    (r,) = sc.verificar_sapata(ed, fund.id, s, [c], gama_c=25.0, gama_reaterro=18.0)
    assert r.verificacoes[1].atende is False
    cv = sc.CombinacaoSapata("CAR1", "característica", c.esforcos, vento_principal=True)
    (r,) = sc.verificar_sapata(ed, fund.id, s, [cv], gama_c=25.0, gama_reaterro=18.0)
    assert r.verificacoes[1].atende and r.verificacoes[1].limite == pytest.approx(391.0)


def test_tracao_e_resultante_fora_nao_atendem():
    """N + peso negativo (tração) ou resultante fora da base: a área comprimida não atende, com o motivo."""
    ed, fund, s = _caso(h0=0.60)
    for e in (Esforcos(N=-500.0), Esforcos(N=100.0, My=500.0)):
        (r,) = sc.verificar_sapata(ed, fund.id, s, [sc.CombinacaoSapata("X", "ELU", {"P1": e})], 25.0, 18.0)
        assert r.contato is None and r.verificacoes[0].atende is False and r.motivo


def test_combinacoes_da_analise():
    """Da combinação da análise: o fator do peso próprio é o γ das permanentes (1,4 desfavorável, 1,0 favorável,
    1,0 em serviço) e o vento é principal na característica quando entra com fator 1,0 (secundário: ψ0 = 0,6)."""
    from estructo.analitico.combinacoes import CombinacaoAnalise
    from estructo.fundacoes.blocos import cargas as cb
    tipos = {"PP": cb.PERMANENTE, "Q": cb.VARIAVEL, "Vento 0°": cb.VENTO}
    combs = [CombinacaoAnalise("ELU1", "ELU", (("PP", 1.4), ("Q", 1.4))),
             CombinacaoAnalise("ELU2 (permanentes favoráveis)", "ELU", (("PP", 1.0), ("Vento 0°", 1.4))),
             CombinacaoAnalise("CAR1", "característica", (("PP", 1.0), ("Q", 0.5), ("Vento 0°", 1.0))),
             CombinacaoAnalise("CAR2", "característica", (("PP", 1.0), ("Q", 1.0), ("Vento 0°", 0.6)))]
    acoes = {c.nome: {"P1": Esforcos(N=1.0)} for c in combs}
    saida = sc.combinacoes_da_analise(combs, acoes, tipos)
    assert [c.fator_peso_proprio for c in saida] == [1.4, 1.0, 1.0, 1.0]
    assert [c.vento_principal for c in saida] == [False, False, True, False]
    assert saida[0].esforcos == {"P1": Esforcos(N=1.0)}
