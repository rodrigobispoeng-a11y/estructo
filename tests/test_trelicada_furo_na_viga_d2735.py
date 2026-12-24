"""VI.11e3t4 (D-2735, 24/12/2026): treliçada com furo encostado na viga ou a 20 cm dela, como o TQS V26.8 no EST-OP-LAJES-FBO (Piso 3).

Oráculos lidos à mão do FOR0005M.GRE (barras ao lado do furo, m) e do FOR0005.FAP (Mk em tf·m/m na nervura de 9 cm; o Md por vigota é
Mk · 1,4 · 9,80665 · 0,09). O modelo vem do próprio script que gerou o edifício mandado ao TQS."""
from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from estructo.lajes import dimensionamento as dm                                      # noqa: E402
from estructo.lajes import processamento as pl                                        # noqa: E402
from estructo.lajes import trelicada as tl                                            # noqa: E402
from estructo.lajes.faixas import Faixa, agrupar                                      # noqa: E402
from estructo.modelo import Criterio                                                  # noqa: E402
from estructo.modelo.elementos import Abertura                                        # noqa: E402

# laje → (Mk da faixa das vigotas inteiras no FAP, coordenadas das vigotas cortadas pelo furo)
FAP = {"L1": (14.582, (2.29, 2.71)), "L2": (6.558, (5.61,)), "L4": (11.628, (2.29, 2.71)), "L5": (6.485, (5.61,))}


@pytest.fixture(scope="module")
def piso3():
    from tools.obra_padrao_lajes_tqs import projeto_lajes
    proj = projeto_lajes(furo_borda=True)
    ed = proj.edificios[0]
    # os critérios da obra no TQS: concreto a 2,5 tf/m³, pontas das vigotas articuladas (divisor 200), engaste parcial e REDMOL da grelha
    for chave, valor in {"peso_especifico_concreto_armado": 2.5 * 9.80665, "grelha_divisor_plastificacao_trelicada": 200.0,
                         "grelha_divisor_plastificacao_borda_trelicada": 200.0, "grelha_redmol": 4.0,
                         "grelha_engaste_parcial_vigas": True, "grelha_lepmol": True}.items():
        proj.criterios.append(Criterio(chave, valor, "edifício", ed.id))
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 3")
    # o furo do TQS chega como «Furo em laje», sem a nervura que o shaft desenhado na laje ganha na borda
    for laje in pav.lajes:
        laje.nervura.forma.vazio_inferior_x = 0.33                  # nervura de 9 cm, como no FAP
        pav.aberturas += [Abertura(f"F-{laje.nome}", laje_id=laje.id, contorno=list(f), tipo="Furo em laje") for f in laje.furos]
        laje.furos = []
    res = pl.processar_pavimento(proj, ed, pav.id)
    return res, {lp.nome: lp for lp in res.lajes.values()}


def _trechos(res, lp, direcao, coord):
    """[(início, fim)] das barras da laje na linha `coord` da `direcao`, as seguidas juntas."""
    snap = res.grelha.snapshot
    k = 0 if direcao == "x" else 1
    ts = []
    for b in snap.barras:
        if b.tipo == "grelha_laje" and b.origem[0].elemento_id == lp.laje_id:
            p, q = snap.no(b.no_i), snap.no(b.no_j)
            p, q = (p.x, p.y), (q.x, q.y)
            if abs(p[1 - k] - coord) < 2e-3 and abs(q[1 - k] - coord) < 2e-3:
                ts.append((min(p[k], q[k]), max(p[k], q[k])))
    juntas = []
    for a, z in sorted(ts):
        if juntas and a - juntas[-1][1] < 1e-3:
            juntas[-1][1] = z
        else:
            juntas.append([a, z])
    return juntas


def test_balanco_de_4_m_e_recusado_com_o_motivo(piso3):
    """L1 e L4: o furo na viga de apoio deixa duas vigotas em balanço de 4,25 m. A grelha dá 19,4 kN·m (FAN: 15,66 · 1,4 · 9,80665 · 0,09 =
    19,35 na L1 e 20,10 na L4). Nervura de 9 × 16, fck 25, d ≈ 13,2 cm: o limite x/d = 0,45 dá
    0,85 · 0,8 · 0,45 · (1 − 0,4 · 0,45) · b · d² · fcd = 0,2509 · 0,09 · 0,132² · 17857 = 7,0 kN·m. O TQS arma com armadura dupla."""
    _res, lajes = piso3
    for nome, mk in (("L1", 15.66), ("L4", 16.27)):
        assert "balanço de 4,25 m" in lajes[nome].erro and "não cabe na nervura" in lajes[nome].erro
        lado = "x1" if nome == "L1" else "y0"
        maior = max(f.m * f.largura for f in lajes[nome].momentos.faixas_face[lado])
        assert maior == pytest.approx(mk * 1.4 * 9.80665 * 0.09, rel=0.05), nome
    assert [lajes[f"L{i}"].erro for i in (2, 3, 5, 6)] == [None] * 4


def test_balanco_curto_tem_ferro_em_cima_ate_o_furo(piso3):
    """L2, L3 e L5: a vigota cortada fica em balanço dos dois lados; no TQS a faixa do FAN vai da viga ao furo (1,74 m) com 0,63 a 0,70 cm²
    por vigota. Antes só havia o negativo de borda, com 1,00 m, e nada na viga onde as vigotas da vizinha correm na outra direção."""
    _res, lajes = piso3
    for nome, k, furo, coord in (("L2", 1, (2.2, 2.8), 5.61), ("L3", 0, (12.0, 13.0), 0.61), ("L5", 0, (7.2, 7.8), 5.61)):
        lp = lajes[nome]
        pontas = []
        for p in lp.armacao.posicoes:
            for f in p.faixas:
                if f.parcial and abs(f.eixo[0][1 - k] - coord) < 0.02:
                    assert f.quantidade * dm.area_barra(p.bitola) >= 0.70, (nome, p.nome)
                    assert p.trechos[1] == pytest.approx(100 * abs(f.eixo[1][k] - f.eixo[0][k]), abs=1)
                    pontas += [f.eixo[0][k], f.eixo[1][k]]
        assert len(pontas) == 4, nome
        assert min(abs(q - (furo[0] - 0.025)) for q in pontas) < 0.01 and min(abs(q - (furo[1] + 0.025)) for q in pontas) < 0.01, nome


def test_momento_das_vigotas_inteiras_como_no_fap(piso3):
    """A média e o pico só das vigotas entre as bordas dos furos: antes L2 e L5 davam 7,5 kN·m (TQS 8,1 e 8,0) e a vigota ao lado do
    furo da L1, 22,6 (TQS 18,0)."""
    _res, lajes = piso3
    for nome, (mk, cortadas) in FAP.items():
        t = lajes[nome].trelicada
        coords = sorted(v.coord for v in t.vigotas)
        inteiras = [v for v in t.vigotas if v.coord not in (coords[0], coords[-1])
                    and not any(abs(v.coord - c) < 0.02 for c in cortadas)]
        assert len(inteiras) >= 8, nome
        for v in inteiras:
            assert v.md == pytest.approx(mk * 1.4 * 9.80665 * 0.09, rel=0.02), (nome, v.coord)


def test_vigota_cortada_nao_leva_o_momento_da_laje(piso3):
    """O FAP dá a ela só o mínimo (o mesmo Mk na L1 e na L4) ou zero (L2 e L5): em balanço da transversal, sem tração embaixo."""
    _res, lajes = piso3
    for nome, (_mk, cortadas) in FAP.items():
        achadas = [v for v in lajes[nome].trelicada.vigotas if any(abs(v.coord - c) < 0.02 for c in cortadas)]
        assert achadas and all(v.md < 0.05 for v in achadas), nome


def test_barras_ao_lado_do_furo_como_no_gre(piso3):
    """L4: a tira de 8,5 cm vai da viga (y = 10,00) até 9,60, uma barra só de cada lado, e a faixa das pontas (y = 9,90) para no eixo dela,
    x = 1,958 e 3,042. L2: a faixa da borda ao longo das vigotas para no meio do último bloco, 1,738. L1: o toco de 28,5 cm (o TQS o leva a
    0,400, aqui 0,375, a 2,5 cm)."""
    res, lajes = piso3
    for x in (1.958, 3.042):
        (a, z), = _trechos(res, lajes["L4"], "y", x)
        assert (a, z) == pytest.approx((9.60, 10.0), abs=0.02), x
    borda = _trechos(res, lajes["L4"], "x", 9.90)
    assert borda[0][1] == pytest.approx(1.958, abs=0.005) and borda[-1][0] == pytest.approx(3.042, abs=0.005)
    assert _trechos(res, lajes["L2"], "y", 5.155)[0][1] == pytest.approx(1.738, abs=0.005)
    for y in (2.058, 2.942):
        (a, z), = _trechos(res, lajes["L1"], "x", y)
        assert (a, z) == pytest.approx((0.0, 0.40), abs=0.03), y


def test_media_e_pico_so_entre_os_furos():
    """Conta à mão da divisão: seis linhas de 0,42 m com m = 10, 10, 0, 0, 20, 10 kN·m/m e o furo de 0,9 a 1,6 (as duas do meio). %M1 = 0,8
    e %M2 = 0,25: M̄ = maior(0,8·Mmáx; média). Esquerda: maior(8; 10) = 10. Meio: 0. Direita: maior(16; 15) = 16, e Mlim = 20: uma faixa só."""
    fs = [Faixa("x", 0.21 + 0.42 * i, 0.42, m, "ELU1", "b", (0.0, 0.0), m) for i, m in enumerate((10.0, 10.0, 0.0, 0.0, 20.0, 10.0))]
    das = tl.momentos_entre_os_furos(agrupar(fs, 0.8, 0.25), [(0.9, 1.6)])
    assert [das[id(f)] for f in fs] == pytest.approx([10.0, 10.0, 0.0, 0.0, 16.0, 16.0])
    assert tl.momentos_entre_os_furos(agrupar(fs, 0.8, 0.25), []) == {}
