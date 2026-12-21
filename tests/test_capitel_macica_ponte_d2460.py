"""VI.11e (D-2460): capitel da laje MACIÇA lisa vai ao TQS com a espessura própria (CreateDropPanel com
dropPanelThickness), como o «capitel» do Modelador do TQS; o modelo-padrão de lajes especiais sai sem aviso na ida."""
import math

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


def _grelha_tipo():
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from estructo.vigas import processamento as vp
    proj = projeto_lajes()
    ed = proj.edificios[0]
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
