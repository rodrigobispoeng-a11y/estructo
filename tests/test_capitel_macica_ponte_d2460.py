"""VI.11e (D-2460): capitel da laje MACIÇA lisa vai ao TQS com a espessura própria (CreateDropPanel com
dropPanelThickness), como o «capitel» do Modelador do TQS; o modelo-padrão de lajes especiais sai sem aviso na ida."""
import math

import pytest

from estructo.tqs import ida
from tools.obra_padrao_lajes_tqs import ESPESSURA_CAPITEL, projeto_lajes
from tools.tqs_ponte import montar_no_tqs as mt


def _pacote():
    proj = projeto_lajes()
    return ida.pacote(proj.edificios[0], proj)


def test_capitel_da_macica_no_pacote_e_no_plano():
    pk = _pacote()
    assert pk["avisos"] == []
    tipo = next(p for p in pk["plantas"] if p["nome"] == "Tipo")
    (laje,) = tipo["lajes"]
    assert laje["espessura"] == 16.0 and "nervura" not in laje
    assert laje["espessura_capitel"] == ESPESSURA_CAPITEL * 100
    assert len(laje["capiteis_macica"]) == 2 and len(laje["furos"]) == 2
    # capitel 1,60 × 1,60 em volta do P6 (5; 5), cm
    assert sorted(laje["capiteis_macica"][0]) == sorted([[420.0, 420.0], [580.0, 420.0], [580.0, 580.0],
                                                         [420.0, 580.0]])
    ops, _avisos = mt.plano(pk)
    caps = [op for op in ops if op[0] == "capitel"]
    assert [(op[1], op[2], op[4]) for op in caps] == [("Tipo", "L1", 26.0)] * 2


def test_macica_sem_capitel_nao_leva_chaves():
    pk = _pacote()
    cob = next(p for p in pk["plantas"] if p["nome"] == "Cobertura")
    assert all("capiteis_macica" not in lj for lj in cob["lajes"])


# Volta (LDF): como o TQS V25 gravou o EST-OP-LAJES (Tipo.LDF, 21/12/2026), só a geometria; o capitel da maciça vem
# com a altura total «HC 26.0» e o peso dos 10 cm a mais vai como ARE no caso 2 (peso próprio), que a importação não lê
LDF_LISA = ("GEOMETRIA\n"
            " 1 0.0, 0.0\n 2 1500.0, 0.0\n 3 1500.0, 1000.0\n 4 0.0, 1000.0\n"
            "  L1      GRE AREA 1500000.00     1     2     3     4 ANG 0.000\n"
            "CAPITEL  HC 26.0; 420.000000,420.000000; 580.000000,420.000000; -\n"
            "         580.000000,580.000000; 420.000000,580.000000; -\n"
            "         420.000000,420.000000;  NVD 207\n"
            "CAPITEL  420.0,420.0; 580.0,420.0; 580.0,580.0; 420.0,580.0; 420.0,420.0\nFIM\n"
            "DIMENSOES\n  L1     16.000 LARM 2 1\nFIM\n")


def test_capitel_da_macica_volta_do_ldf():
    from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
    from estructo.tqs.ldf import ler_ldf
    planta = ler_ldf(LDF_LISA, 9.80665)
    assert planta.capiteis_h == [0.26, None]
    e, _avisos = edificio_de_ldf("OP", [PlantaTQS("Tipo", "Tipo", 9.0, 3.0, planta)], 30.0)
    (laje,) = e.pavimentos[0].lajes
    assert laje.tipo == "Maciça" and laje.nervura is None
    assert laje.espessura_capitel == 0.26
    # o sem HC (altura da laje) não é capitel de maciça
    assert [sorted(c) for c in laje.capiteis_macica] == [sorted([(4.2, 4.2), (5.8, 4.2), (5.8, 5.8), (4.2, 5.8)])]


# --- VI.11e2: na grelha, como o FOR0005M.GRE do Tipo do EST-OP-LAJES (TQS V25, 21/12/2026) ------------------------------
# Oráculo (lido no .GRE, malha de 35 cm com origem 0; capitel do P6 de 4,20 a 5,80 nas duas direções):
# - linhas paralelas a x dentro do capitel em y = 4,200; 4,375; 4,550; … 5,775 (as da malha e uma a mais entre cada
#   duas, só de x = 4,20 a 5,80), e a malha de fora segue a 35 cm (5,95; 6,30);
# - barras do capitel: seção 7, h = 0,26, b = 0,175, I = b·h³/12 / 2 = 0,175 · 0,26³ / 24 = 1,282·10⁻⁴ m⁴ (o .GRE grava
#   1,282E-04); fora: seção 5, h = 0,16, b = 0,35, I sem divisor;
# - peso dos 10 cm a mais: ARE de 0,25 tf/m² (0,10 m × 2,5 tf/m³) no caso 2; à mão, nos dois capitéis fora do pilar de
#   40 × 40, com o γ do projeto (25 kN/m³; na obra importada do TQS, 2,5 tf/m³ = 24,52 kN/m³):
#   2 × (1,60² − 0,40²) × 0,10 × 25 = 12,000 kN.


def _grelha_tipo(**criterios):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from estructo.modelo import Criterio
    from estructo.vigas import processamento as vp
    proj = projeto_lajes()
    ed = proj.edificios[0]
    proj.criterios += [Criterio(k, v, "edifício", ed.id) for k, v in criterios.items()]
    pav = next(p for p in ed.pavimentos if p.nome == "Tipo")
    return proj, ed, pav, vp.grelha_carregada(proj, ed, pav.id)


def test_capitel_da_macica_na_grelha_como_o_tqs():
    import pytest
    from estructo.analitico import cargas as ac
    from estructo.modelo import pavimento_tipo as pt
    proj, ed, pav, snap = _grelha_tipo()
    nos = {n.id: n for n in snap.nos}
    secoes = {s.id: dict(s.dimensoes) for s in snap.secoes}
    ys = sorted({round(n.y, 4) for n in snap.nos if abs(n.x - 4.55) < 1e-6 and 4.0 < n.y < 6.4})
    assert ys == [4.2, 4.375, 4.55, 4.725, 4.9, 5.075, 5.25, 5.425, 5.6, 5.775, 5.95, 6.3]
    # D-2461 (VI.11e3): o capitel do P7 está na mesma faixa do P6 e também tem a malha dividida nas duas direções:
    # as linhas y = 4,375 … 5,775 têm barras de x = 4,2 a 5,8 e de x = 9,2 a 10,8, e só aí. Oráculo: FOR0005M.GRE do
    # Tipo do EST-OP-LAJES (TQS V25, 21/12/2026), barras da laje em y = 4,375
    em_x = sorted((round(min(nos[b.no_i].x, nos[b.no_j].x), 4), round(max(nos[b.no_i].x, nos[b.no_j].x), 4))
                  for b in snap.barras if b.tipo == "grelha_laje"
                  and abs(nos[b.no_i].y - 4.375) < 1e-6 and abs(nos[b.no_j].y - 4.375) < 1e-6)
    assert (em_x[0][0], em_x[-1][1]) == (4.2, 10.8)
    assert all(4.2 - 1e-6 <= a and c <= 5.8 + 1e-6 or 9.2 - 1e-6 <= a and c <= 10.8 + 1e-6 for a, c in em_x)
    assert any(a >= 9.2 - 1e-6 for a, _c in em_x)
    dentro, fora = set(), set()
    for b in snap.barras:
        if b.tipo != "grelha_laje":
            continue
        a, c = nos[b.no_i], nos[b.no_j]
        xm, ym = (a.x + c.x) / 2, (a.y + c.y) / 2
        s = secoes[b.secao_id]
        if 4.2 < xm < 5.8 and 4.2 < ym < 5.8 and math.dist((xm, ym), (5.0, 5.0)) > 0.3:
            dentro.add((s["b"], s["h"], tuple(round(x, 6) for x in b.modificadores[0][1])))
        elif 3.0 < xm < 4.0 and 3.0 < ym < 4.0:          # longe do furo de 0,40 × 0,40
            fora.add((s["b"], s["h"], tuple(round(x, 6) for x in b.modificadores[0][1])))
    assert dentro == {(0.175, 0.26, (1.0, 0.5, 0.5, round(1 / 6, 6)))}     # torção /6 como a laje
    assert fora == {(0.35, 0.16, (1.0, 1.0, 1.0, round(1 / 6, 6)))}
    laje = pav.lajes[0]
    geo = ac._Geometria(snap)
    barras = [b for b in snap.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id == laje.id]
    extra = ac._pp_dos_capiteis_macica(proj, ed, pav.id, geo, laje, pt.ler(laje, pav.id, 1), barras, 1)
    assert sum(-c.q[2] * geo.trecho(c.barra_id)[2] for c in extra) == pytest.approx(
        2 * (1.6 ** 2 - 0.4 ** 2) * 0.10 * 25.0, rel=1e-6)
    ids = {c.id for c in snap.cargas}
    assert extra and all(c.id in ids for c in extra)


def _trechos(snap, nos, eixo: int, valor: float, lo: float, hi: float) -> list[tuple[float, float]]:
    """Barras de laje sobre a reta eixo = valor (0: x, 1: y), com a outra coordenada em [lo, hi], como (início, fim)."""
    o = 1 - eixo
    saida = []
    for b in snap.barras:
        a, c = nos[b.no_i], nos[b.no_j]
        pa, pc = (a.x, a.y), (c.x, c.y)
        if b.tipo == "grelha_laje" and abs(pa[eixo] - valor) < 1e-6 and abs(pc[eixo] - valor) < 1e-6 and \
                lo - 1e-6 <= min(pa[o], pc[o]) and max(pa[o], pc[o]) <= hi + 1e-6:
            saida.append((round(min(pa[o], pc[o]), 4), round(max(pa[o], pc[o]), 4)))
    return sorted(saida)


def test_capitel_da_macica_guarda_o_no_a_5_cm_da_face_do_pilar():
    """D-2461 (VI.11e3): dentro do capitel da maciça, o cruzamento a 5 cm além da face do pilar sem viga tem nó (como o
    da nervurada, D-2420). Oráculo: FOR0005M.GRE do Tipo do EST-OP-LAJES (TQS V25, 21/12/2026), barras da linha
    y = 5,25 (face de cima do P7 em 5,20) de x = 9,45 a 10,5, e as da linha x = 10,15 de y = 5,20 a 5,425."""
    _proj, _ed, _pav, snap = _grelha_tipo()
    nos = {n.id: n for n in snap.nos}
    assert _trechos(snap, nos, 1, 5.25, 9.45, 10.5) == [(9.45, 9.625), (9.625, 9.8), (9.8, 9.975), (9.975, 10.15),
                                                        (10.15, 10.325), (10.325, 10.5)]
    assert _trechos(snap, nos, 0, 10.15, 5.2, 5.425) == [(5.2, 5.21), (5.21, 5.25), (5.25, 5.425)]
    # o mesmo na face da direita do P6 (x = 5,25)
    assert _trechos(snap, nos, 0, 5.25, 4.55, 5.6) == [(4.55, 4.725), (4.725, 4.9), (4.9, 5.075), (5.075, 5.25),
                                                       (5.25, 5.425), (5.425, 5.6)]


def test_macica_sem_barra_sobre_a_borda_do_furo():
    """D-2461 (VI.11e3): na maciça, a linha da malha que corre sobre a borda de um furo não tem barra ao longo dele.
    Oráculo: FOR0005M.GRE do Tipo do EST-OP-LAJES (TQS V25, 21/12/2026), shaft x 7,00–8,00 × y 7,00–8,50: a linha
    x = 7,00 só tem as barras de 6,65 a 7,00 e de 8,50 a 8,75; a y = 7,00, de 6,65 a 7,00 e de 8,00 a 8,40. O critério
    nasce desligado (com ele 0, a linha de bordo do furo fica, como antes)."""
    _proj, _ed, _pav, snap = _grelha_tipo()
    nos = {n.id: n for n in snap.nos}
    assert _trechos(snap, nos, 0, 7.0, 6.65, 8.75) == [(6.65, 7.0), (7.0, 7.35), (7.35, 7.7), (7.7, 8.05), (8.05, 8.4),
                                                       (8.4, 8.75)]
    _proj, _ed, _pav, snap = _grelha_tipo(grelha_furo_sem_linha_na_borda=1.0)
    nos = {n.id: n for n in snap.nos}
    assert _trechos(snap, nos, 0, 7.0, 6.65, 8.75) == [(6.65, 7.0), (8.5, 8.75)]
    assert _trechos(snap, nos, 1, 7.0, 6.65, 8.4) == [(6.65, 7.0), (8.0, 8.05), (8.05, 8.4)]


def test_negativo_sobre_o_pilar_do_capitel_com_a_altura_dele():
    """D-2462 (VI.11e3b): o negativo sobre o pilar dentro do capitel da maciça é dimensionado com a altura do capitel
    (TQS V25, faixas FAN do Tipo do EST-OP-LAJES sobre os capitéis do P6 e do P7: d de 21,5 a 22,9 cm na laje de 16 com
    capitel de 26). Antes, com d da laje (12,7 cm), o pico sobre o P7 não cabia e a laje inteira ficava sem
    dimensionamento. Conta à mão: d = h − c − φ/2 = 0,26 − c − φ/2; ρmín sobre h·1 m do capitel (Tabela 19.1)."""
    from estructo.lajes import dimensionamento as dm
    from estructo.lajes import lisa as ls
    from estructo.lajes import processamento as pl
    proj, ed, pav, _snap = _grelha_tipo()
    proc = pl.processar_pavimento(proj, ed, pav.id)
    (lp,) = proc.lajes.values()
    assert lp.erro is None
    par = pl.parametros(proj, ed, pav)
    sobre = [c for c in lp.dimensionamento.camadas if c.papel == ls.NEGATIVA_PILAR]
    assert sobre and all(c.face == dm.SUPERIOR for c in sobre)
    # D-2900: as linhas que passam pelo capitel; ao lado dele o TQS tem d de 12,1 a 13,2 cm, o da laje (mesmo FAN)
    no_capitel = [f.camada for f in lp.faixas_pilar if f.camada in sobre and f.zona == "pilar"]
    ao_lado = [f.camada for f in lp.faixas_pilar if f.camada in sobre
               and all(abs(q.coord - {"P6": (5.0, 5.0), "P7": (10.0, 5.0)}[f.pilar][1 if f.direcao == "x" else 0]) > 0.80
                       for q in f.alinhamentos)]
    assert len(no_capitel) == 4 and ao_lado
    for c in no_capitel:
        assert c.d == pytest.approx(ESPESSURA_CAPITEL - par.cobrimento - c.bitola / 2000)
    for c in ao_lado:
        assert c.d == pytest.approx(0.16 - par.cobrimento - c.bitola / 2000)
    # fora dos capitéis (negativos de borda da laje lisa) segue a laje de 16 cm
    borda = [c for c in lp.dimensionamento.camadas if c.papel == dm.NEGATIVA_BORDA]
    assert borda and all(c.d < 0.16 for c in borda)
