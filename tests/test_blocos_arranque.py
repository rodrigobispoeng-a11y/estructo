"""Q.5d3: arranque do pilar vindo do dimensionamento do pilar na treliça B3 e na ancoragem (oráculos à mão).

As forças nas barras do arranque são dados de entrada (no app vêm de `estructo.pilares.contrato.arranque`); o que se
confere aqui é a estática da seção (resto comprimido por diferença), a força no arranque e o ℓb,nec da barra.
"""
from __future__ import annotations

import math

import pytest

from estructo.fundacoes.blocos import arranque as ar
from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos import nos as nv
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.reacoes import ForaDoDominio
from estructo.pilares import contrato as pc

X0, Y0 = 10.0, 20.0          # origem do bloco em coordenadas globais do edifício


def bloco_quatro(e=1.5, ap=0.4, h=1.1, d_est=0.4):
    c = e / 2 + d_est
    est = tuple(Estaca(f"E{i + 1}", sx * e / 2, sy * e / 2, d_est)
                for i, (sx, sy) in enumerate([(-1, -1), (1, -1), (1, 1), (-1, 1)]))
    return Bloco("B", ((-c, -c), (c, -c), (c, c), (-c, c)), h, est,
                 (PilarNoBloco("P1", 0, 0, retangulo(ap, ap)),), embutimento=0.05)


def arranque_global(forcas: dict) -> pc.ArranquePilar:
    """4 φ20 CA-50 nos cantos da seção 40×40 com cobrimento até o eixo de 5 cm, em coordenadas globais."""
    pos = [(-0.15, -0.15), (0.15, -0.15), (0.15, 0.15), (-0.15, 0.15)]
    return pc.ArranquePilar("P1", 0.0, tuple(pc.BarraArranque(X0 + x, Y0 + y, 20.0, 500.0) for x, y in pos), forcas)


# Oráculo à mão (combinação C: N = 500 kN, My = 100 kN·m; barras de −x tracionadas com 100 kN, as de +x comprimidas
# com 50 kN, dados do dimensionamento do pilar):
#   Nc = N − ΣFt = 500 − (−100 − 100) = 700 kN
#   ∫x·σc = My − ΣFt·x = 100 − 2·(−100)(−0,15) = 70 kN·m  → xc = 0,100 m
#   ∫y·σc = −Mx − ΣFt·y = 0 − [(−100)(−0,15) + (−100)(0,15)] = 0  → yc = 0
FORCAS_C = (-100.0, 50.0, 50.0, -100.0)


def test_traducao_para_o_bloco():
    a = ar.no_bloco(arranque_global({"C": FORCAS_C}), (X0, Y0))
    assert [(round(b.x, 9), round(b.y, 9)) for b in a.barras] == [(-0.15, -0.15), (0.15, -0.15), (0.15, 0.15),
                                                                     (-0.15, 0.15)]
    assert a.forcas["C"] == FORCAS_C and a.tracionadas("C") == [0, 3]


def test_arranque_do_pilar_na_trelica_e_na_ancoragem():
    b = bloco_quatro()
    arr = {"P1": ar.no_bloco(arranque_global({"C": FORCAS_C}), (X0, Y0))}
    c = Carregamento("C", {"P1": Esforcos(N=500, My=100)}, com_peso_proprio=False)
    res = bt.calcular(b, c, arranques=arr)
    m = res.modelo
    assert res.residuo < 1e-6
    trac = [n for n in m.nos if n.tipo == "pilar" and n.forca[2] > 0]
    comp = [n for n in m.nos if n.tipo == "pilar" and n.forca[2] < 0]
    assert sorted((round(n.xyz[0], 9), round(n.xyz[1], 9)) for n in trac) == [(-0.15, -0.15), (-0.15, 0.15)]
    assert all(n.forca[2] == pytest.approx(100.0) and n.bitola == 20.0 and n.fyk == 500.0 for n in trac)
    assert sum(-n.forca[2] for n in comp) == pytest.approx(700.0)
    assert sum(-n.forca[2] * n.xyz[0] for n in comp) == pytest.approx(70.0)
    assert sum(-n.forca[2] * n.xyz[1] for n in comp) == pytest.approx(0.0, abs=1e-9)
    assert all(n.forca[2] < 0 for n in comp)
    arranques = [r for r in res.barras if r.barra.tipo == "arranque"]
    assert len(arranques) == 2 and all(r.forca == pytest.approx(100.0) for r in arranques)   # equilíbrio vertical
    assert not any("PROVISÓRIA" in a for a in m.avisos)
    assert any("D-244" in a for a in m.avisos)
    # ℓb,nec da barra φ20 CA-50, fck 25, boa aderência, α = 1 (NBR 6118:2023, 9.3.2.1, 9.4.2.4, 9.4.2.5):
    #   fctd = 0,7·0,3·25^(2/3)/1,4 = 1,28248 MPa; fbd = 2,25·1,28248 = 2,88559 MPa; fyd = 434,783 MPa
    #   ℓb = (20/4)·434,783/2,88559 = 753,37 mm (> 25φ = 500); As·fyd = π·0,02²/4·434 783 = 136,591 kN
    #   As,calc/As,ef = 100/136,591 = 0,73212; ℓb,nec = 0,73212·753,37 = 551,56 mm (> 0,3ℓb, 10φ, 100 mm)
    #   disponível = h − d' = 1,10 − (0,05 + 0,0125) = 1,0375 m
    v = nv.verificar(res, b)
    anc = [a for a in v.ancoragens if a.barra.startswith("arranque")]
    assert len(anc) == 2
    for a in anc:
        assert a.phi_mm == 20.0
        assert a.lb_nec == pytest.approx(0.55156, abs=2e-4)
        assert a.lb_disp == pytest.approx(1.0375)
    assert not any("provisórios" in a for a in v.avisos)


def test_sem_a_combinacao_fica_a_tensao_linear_provisoria():
    b = bloco_quatro()
    arr = {"P1": ar.no_bloco(arranque_global({"outra": FORCAS_C}), (X0, Y0))}
    c = Carregamento("C", {"P1": Esforcos(N=100, My=100)}, com_peso_proprio=False)
    com = bt.montar(b, c, bt.rigido_6gl(b, c), arranques=arr)
    sem = bt.montar(b, c, bt.rigido_6gl(b, c))
    assert any("não tem a combinação C" in a for a in com.avisos)
    assert any("PROVISÓRIA" in a for a in com.avisos)
    assert [n.xyz for n in com.nos] == [n.xyz for n in sem.nos]


def test_origem_esquecida_recusa():
    b = bloco_quatro()
    c = Carregamento("C", {"P1": Esforcos(N=500, My=100)}, com_peso_proprio=False)
    with pytest.raises(ValueError, match="fora da seção"):
        bt.montar(b, c, bt.rigido_6gl(b, c), arranques={"P1": arranque_global({"C": FORCAS_C})})


def test_esforcos_que_nao_conferem_recusam():
    # N = 100, My = 100 com as barras de +x tracionadas (100 kN cada): Nc = 300 kN, ∫x·σc = 100 + 2·100·0,15 = 130,
    # xc = 0,433 m, fora da seção de meia largura 0,20 m
    b = bloco_quatro()
    arr = {"P1": ar.no_bloco(arranque_global({"C": (50.0, -100.0, -100.0, 50.0)}), (X0, Y0))}
    c = Carregamento("C", {"P1": Esforcos(N=100, My=100)}, com_peso_proprio=False)
    with pytest.raises(ForaDoDominio, match="não conferem"):
        bt.montar(b, c, bt.rigido_6gl(b, c), arranques=arr)


def test_pilar_sem_equilibrio_na_base_fica_de_fora(monkeypatch):
    class P:
        def __init__(self, id_):
            self.id = id_

    def falso(p):
        if p.id == "P2":
            raise pc.SemEquilibrioNaBase("passa da capacidade")
        return arranque_global({"C": FORCAS_C})

    monkeypatch.setattr(pc, "arranque", falso)
    arr, avisos = ar.dos_pilares([P("P1"), P("P2")], (X0, Y0))
    assert list(arr) == ["P1"] and math.isclose(arr["P1"].barras[0].x, -0.15)
    assert len(avisos) == 1 and "P2" in avisos[0]


def _pilar_60x30(N, Mx, My, Vx, Vy):
    from estructo.concreto.secao import Barra, Concreto, SecaoConcreto
    pos = [(x, y) for x in (-0.25, -0.083333, 0.083333, 0.25) for y in (-0.1, 0.1)]
    sec = SecaoConcreto.retangular(Concreto(30), 0.6, 0.3, [Barra(x, y, 16.0) for x, y in pos])
    ep = pc.EsforcoPilar("P1", "L1", "base", 0, "C", N=N, Mx=Mx, My=My, Vx=Vx, Vy=Vy)
    return pc.PilarEntrada("P1", X0, Y0, 0, (pc.LancePilar("L1", 3, 0, 3, 3, sec),), (ep,))


@pytest.mark.parametrize("N, Mx, My, Vx, Vy", [(800, 0, 200, 15, -10), (300, -40, 0, 15, 0), (300, 0, 200, 15, -10),
                                               (300, -40, 200, 15, -10)])
def test_arranque_do_pilar_com_cortante_equilibra(N, Mx, My, Vx, Vy):
    """Casos da revisão (forças das barras pelo próprio contrato do pilar, ELU): com cortante e a resultante de
    compressão perto da borda. Oráculo de estática: os nós do pilar somam (Vx, Vy, −N) e, em torno do ponto de
    referência na cota z_top, os momentos (Mx, My, T) que o cabeçalho do bielas leva a essa cota."""
    e = 1.6
    c = e / 2 + 0.4
    est = tuple(Estaca(f"E{i + 1}", sx * e / 2, sy * e / 2, 0.4)
                for i, (sx, sy) in enumerate([(-1, -1), (1, -1), (1, 1), (-1, 1)]))
    b = Bloco("B", ((-c, -c), (c, -c), (c, c), (-c, c)), 1.2, est, (PilarNoBloco("P1", 0, 0, retangulo(0.6, 0.3)),),
              embutimento=0.05, fck=30)
    arr, avisos = ar.dos_pilares([_pilar_60x30(N, Mx, My, Vx, Vy)], (X0, Y0))
    assert not avisos and arr["P1"].tracionadas("C")
    car = Carregamento("C", {"P1": Esforcos(N=N, Mx=Mx, My=My, Vx=Vx, Vy=Vy)}, com_peso_proprio=False)
    res = bt.calcular(b, car, arranques=arr)
    assert res.residuo < 1e-6
    m = res.modelo
    pil = [n for n in m.nos if n.tipo == "pilar"]
    comp = [n for n in pil if n.forca[2] < 0]
    assert len(comp) > 1                                     # a torção e o cortante têm braço
    assert sum(n.forca[0] for n in pil) == pytest.approx(Vx)
    assert sum(n.forca[1] for n in pil) == pytest.approx(Vy)
    assert sum(n.forca[2] for n in pil) == pytest.approx(-N)
    z = pil[0].xyz[2]
    # momento das forças dos nós em torno de (0, 0, z_top), r × f com r = (x, y, 0): Mx' = Σ y·fz, My' = −Σ x·fz.
    # O cortante sai do topo (h) e, sem mola transversal, vai às estacas como força não absorvida aplicada nos nós
    # delas na cota d' em vez da cabeça (z_cab): o braço total é h − z_top + (d' − z_cab), então
    #   Mx' = Mx − Vy·(h − z_top + d' − z_cab),  My' = My + Vx·(h − z_top + d' − z_cab)
    braco = b.altura - z + (m.d_linha - b.z_cabeca)
    mx = sum(n.xyz[1] * n.forca[2] for n in pil)
    my = sum(-n.xyz[0] * n.forca[2] for n in pil)
    mz = sum(n.xyz[0] * n.forca[1] - n.xyz[1] * n.forca[0] for n in pil)
    assert mx == pytest.approx(Mx - Vy * braco, abs=1e-6)
    assert my == pytest.approx(My + Vx * braco, abs=1e-6)
    assert mz == pytest.approx(0.0, abs=1e-6)
    for n in pil:                                           # todos dentro da seção do pilar
        assert abs(n.xyz[0]) <= 0.3 + 1e-9 and abs(n.xyz[1]) <= 0.15 + 1e-9


def test_zona_comprimida_do_pilar_q5d4():
    """Q.5d4 (D-244 decidida): compressão pela zona do ELU vinda do pilar. Zona sintética para o oráculo à mão: faixa
    0,40 × 0,10 m (y de 0,10 a 0,20) com σc = αc·fcd constante (εc2 desprezível), αc·fcd = 0,85·25 000/1,4 =
    15 178,57 kPa; 2 φ20 comprimidas na faixa (60 kN cada) e 2 φ20 tracionadas em y = −0,15 (−100 kN cada).
      concreto: 15 178,57·0,04 = 607,143 kN em y = 0,15; desconto nas barras: As·σc = π·0,02²/4·15 178,57 = 4,7685 kN
      compressão = 607,143 + 2·(60 − 4,7685) = 717,606 kN, toda em y = 0,15
      N = 717,606 − 200 = 517,606 kN; −Mx = Σ F·y = 717,606·0,15 + 200·0,15 = 137,641 ⇒ Mx = −137,641 kN·m; My = 0."""
    conc = pc.ConcretoArranque(25.0, 1.4, 0.85, 1e-9, 0.0035, 2.0)
    faixa = ((X0 - 0.2, Y0 + 0.1), (X0 + 0.2, Y0 + 0.1), (X0 + 0.2, Y0 + 0.2), (X0 - 0.2, Y0 + 0.2))
    zona = pc.ZonaComprimidaBase((0.0, 0.0, 0.01), (X0, Y0 + 0.1), ((X0 - 0.2, Y0 + 0.1), (X0 + 0.2, Y0 + 0.1)),
                                 (faixa,), (), 607.143 - 2 * 4.7685, (X0, Y0 + 0.15), conc)
    forcas = (-100.0, -100.0, 60.0, 60.0)
    pos = [(-0.15, -0.15), (0.15, -0.15), (0.15, 0.15), (-0.15, 0.15)]
    arr = pc.ArranquePilar("P1", 0.0, tuple(pc.BarraArranque(X0 + x, Y0 + y, 20.0, 500.0) for x, y in pos),
                           {"C": forcas}, {"C": zona})
    b = bloco_quatro()
    c = Carregamento("C", {"P1": Esforcos(N=517.606, Mx=-137.641)}, com_peso_proprio=False)
    m = bt.montar(b, c, bt.rigido_6gl(b, c), arranques={"P1": ar.no_bloco(arr, (X0, Y0))})
    comp = [n for n in m.nos if n.tipo == "pilar" and n.forca[2] < 0]
    assert sum(-n.forca[2] for n in comp) == pytest.approx(517.606 + 200, abs=1e-6)
    assert all(0.1 - 1e-9 <= n.xyz[1] <= 0.2 + 1e-9 for n in comp)          # nós na faixa comprimida do ELU
    # a faixa é dividida em quartos de 0,20 × 0,05 m (`dividir_secao`): σ·0,01 = 151,786 kN; cada φ20 comprimida
    # (em y = 0,15, na divisa entre quartos) entra em um só quarto do seu lado: 151,786 + 60 − 4,7685 = 207,017 kN
    assert sorted(-n.forca[2] for n in comp) == pytest.approx([151.786, 151.786, 207.017, 207.017], abs=2e-3)
    assert not any("PROVISÓRIA" in a for a in m.avisos)
