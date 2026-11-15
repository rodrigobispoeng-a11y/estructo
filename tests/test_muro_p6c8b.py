"""P.6c8b: flexão, cortante e arranjo do muro lançado no modelo pelo motor do MuroCalc.

Oráculo [C] à mão, o T1 do `test_muro_p6c8a` (H = 3,0; t = 0,20; h = 0,30; aterro γ = 18, φ' = 30°, q = 10 kPa,
drenagem eficaz), C30, CA-50, γc = 1,4, γs = 1,15, CAA II, cobrimento no solo 45 mm (NBR 6118, tabela 7.2, nota das
peças junto à fundação):
- fuste no topo da base (2,7 m de aterro), Rankine Ka = 1/3: solo ½·(1/3)·18·2,7² = 21,87 kN/m a 0,9 m; sobrecarga
  (1/3)·10·2,7 = 9 kN/m a 1,35 m: Vk = 30,87; Mk = 19,683 + 12,15 = 31,833 kN·m/m;
- ELU (NBR 6118, tabela 11.1: γ = 1,4 no empuxo e na variável; t = 20 cm ≥ 19 cm → γn = 1): Vd = 43,218;
  Md = 44,5662 kN·m/m;
- flexão (NBR 6118, 17.2.2): σcd = 0,85·30/1,4 = 18,2143 MPa; fyd = 500/1,15 = 434,78 MPa; d = 0,20 − 0,045 − Ø/2;
  y = d − √(d² − 2·Md/σcd); As = Md/(fyd·(d − y/2)); com Ø 12,5: d = 0,14875, y = 0,017475, As = 7,321 cm²/m.
"""
import math

import pytest

from estructo.fundacoes.muros import dimensionamento as dm
from estructo.fundacoes.muros.motor.armadura import area_por_metro
from tests.test_muro_p6c8a import _caso

MD = 1.4 * (0.5 / 3 * 18 * 2.7 ** 2 * 0.9 + 10 / 3 * 2.7 * 1.35)


def _as_mao(md, d):
    sig, fyd = 0.85 * 30 / 1.4 * 1000, 500 / 1.15 * 1000
    y = d - math.sqrt(d * d - 2 * md / sig)
    return md / (fyd * (d - y / 2))


def test_oraculo_auxiliar():
    assert MD == pytest.approx(44.5662, abs=1e-4)
    assert _as_mao(MD, 0.14875) * 1e4 == pytest.approx(7.321, abs=1e-3)


def test_t1_flexao_e_cortante_do_fuste():
    ed, m = _caso()
    r = dm.dimensionar_muro(ed, m, drenagem_eficaz=True)
    assert r.erro is None and len(r.etapas) == 1
    checks = r.etapas[0].checks
    fl = next(c for c in checks if c["elemento"] == "fuste" and c["verificacao"].startswith("Flexão"))
    phi = r.arranjo.fuste_aterro.diametro
    d = 0.20 - 0.045 - phi / 2000
    assert fl["Md"] == pytest.approx(MD, rel=1e-9) and fl["d"] == pytest.approx(d, rel=1e-9)
    assert fl["As_nec"] == pytest.approx(_as_mao(MD, d), rel=1e-6)
    assert area_por_metro(phi, r.arranjo.fuste_aterro.espacamento) / 1e4 >= fl["As_nec"]
    v = next(c for c in checks if c["elemento"] == "fuste" and c["verificacao"].startswith("Cortante"))
    assert v["valor"] == pytest.approx(43.218, rel=1e-9) and v["estado"] == dm.ATENDE
    assert r.estado == dm.ATENDE and r.avisos == ()


def test_arranjo_e_envoltoria_das_etapas():
    """A etapa com menos aterro pede menos armadura; o arranjo é o da maior área em cada posição, e cada etapa é
    verificada com ele."""
    from estructo.modelo import muros as mu
    ed, m = _caso(etapas=[mu.EtapaMuro("Antes da laje", travado_pela_laje=False, altura_aterro=1.2, sobrecarga=0.0),
                          mu.EtapaMuro("Obra pronta", altura_aterro=2.7, sobrecarga=10.0)])
    r = dm.dimensionar_muro(ed, m, drenagem_eficaz=True)
    so = dm.dimensionar_muro(*_caso(), drenagem_eficaz=True)
    assert r.arranjo == so.arranjo
    for etapa in r.etapas:
        ra = etapa.trecho["reinforcement"]
        assert (ra["stem_soil"]["diameter"], ra["stem_soil"]["spacing"]) == (r.arranjo.fuste_aterro.diametro,
                                                                            r.arranjo.fuste_aterro.espacamento)
    fl0 = next(c for c in r.etapas[0].checks if c["verificacao"].startswith("Flexão"))
    assert fl0["Md"] < MD


def test_sem_drenagem_pede_mais_armadura():
    """D-279: aterro saturado aumenta o empuxo no fuste e a armadura da face do aterro."""
    ed, m = _caso(gama_sat=20.0, drenagem_eficaz=False)
    seco = dm.dimensionar_muro(ed, m, drenagem_eficaz=True).arranjo.fuste_aterro
    sat = dm.dimensionar_muro(ed, m).arranjo.fuste_aterro
    assert area_por_metro(sat.diametro, sat.espacamento) > area_por_metro(seco.diametro, seco.espacamento)


def test_cobrimento_e_fck_do_muro():
    ed, m = _caso(cobrimento=0.05, fck=35.0)
    s = dm.dimensionar_muro(ed, m, drenagem_eficaz=True).etapas[0].trecho["materials"]
    assert (s["cover_soil"], s["fck"], s["cover_free"], s["exposure_class"]) == (0.05, 35.0, 0.03, "II")


def test_bitolas_do_escritorio_restringem_o_arranjo():
    """Sem a Ø escolhida na lista do escritório, o arranjo usa outra, que ainda atende (As,ef ≥ As,nec à mão)."""
    from estructo.modelo import Criterio, Projeto
    ed, m = _caso()
    phi = dm.dimensionar_muro(ed, m, drenagem_eficaz=True).arranjo.fuste_aterro.diametro
    lista = tuple(b for b in (5.0, 6.3, 8.0, 10.0, 12.5, 16.0, 20.0, 25.0) if b != phi)
    pr = Projeto(edificios=[ed], criterios=[Criterio("bitolas_disponiveis", lista)])
    r = dm.dimensionar_muro(ed, m, pr, drenagem_eficaz=True)
    fa = r.arranjo.fuste_aterro
    assert fa.diametro != phi and fa.diametro in lista and r.avisos == ()
    d = 0.20 - 0.045 - fa.diametro / 2000
    assert area_por_metro(fa.diametro, fa.espacamento) / 1e4 >= _as_mao(MD, d)


def test_erro_sem_dados():
    ed, m = _caso()
    m.tensao_admissivel = None
    r = dm.dimensionar_muro(ed, m)
    assert r.erro and r.arranjo is None and r.estado == dm.NAO_VERIFICADO


@pytest.mark.parametrize("dado, trecho_msg", [
    (dict(fck=15.0), "C20 a C90"), (dict(fck=100.0), "C20 a C90"), (dict(fck=20.0), "C25"),
    (dict(cobrimento=0.02), "Tab. 7.2"), (dict(cobrimento=0.19), "não cabem na espessura"),
    (dict(cobrimento=0.16, espessura_topo=0.40, espessura_base=0.40), "não cabem na altura da base")])
def test_materiais_fora_das_regras_do_app(dado, trecho_msg):
    """Domínio C20–C90 (NBR 6118, 8.2.1), fck mínimo da CAA II (tabela 7.1: C25), cobrimento mínimo (tabela 7.2: 30 mm)
    e cobrimentos que cabem no fuste (0,19 + 0,03 ≥ 0,20) e na base (2·0,16 ≥ 0,30): erro, sem exceção."""
    ed, m = _caso(**dado)
    r = dm.dimensionar_muro(ed, m, drenagem_eficaz=True)
    assert r.erro and trecho_msg in r.erro and r.estado == dm.NAO_VERIFICADO


def test_cobrimento_do_edificio_acima_de_45mm():
    """CAA IV: 50 mm em contato com o solo (tabela 7.2) passa os 45 mm; C40 (tabela 7.1)."""
    ed, m = _caso(fck=40.0)
    ed.caa = "IV"
    s = dm.dimensionar_muro(ed, m, drenagem_eficaz=True).etapas[0].trecho["materials"]
    assert s["cover_soil"] == pytest.approx(0.05) and s["exposure_class"] == "IV"


def test_lista_sem_bitolas_que_atendem_avisa():
    """Só Ø 5 no escritório (fora das candidatas do app, 6,3 a 25): nenhuma posição tem candidata e o aviso sai."""
    from estructo.modelo import Criterio, Projeto
    ed, m = _caso()
    pr = Projeto(edificios=[ed], criterios=[Criterio("bitolas_disponiveis", (5.0,))])
    r = dm.dimensionar_muro(ed, m, pr, drenagem_eficaz=True)
    assert r.erro is None and any("nenhuma bitola" in a or "fora das bitolas" in a for a in r.avisos)
