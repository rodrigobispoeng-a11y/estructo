"""FR.3a: balancim, gancho de fachada e impacto de veículo na borda da viga ou da laje (procedimento França 9074,
D-1064, D-1163).

Oráculo: estática e flexão simples à mão, passo a passo, sem chamar o motor de flexão. O procedimento (e as tabelas
dele) só serviu de conferência (D-1061): o «m_k» que ele dá sai aqui como Md/1,4.

1 tf = 9,80665 kN (`estructo.unidades`).

Momentos por metro de borda:
- balancim: P = 1,5 tf = 14,70998 kN a 1,00 m da face, apoios a cada 1,50 m, γ = 1,2:
  m_d = 1,2·14,70998·1,00/1,50 = 11,76798 kN·m/m; m_d/1,4 = 8,40570 kN·m/m = 0,857 tf·m/m (o 0,86 do procedimento).
- impacto: F = 2,5 tf = 24,51663 kN a y do piso, espraiado a 45° (largura 2·y), γ = 1,2:
  m_d = 1,2·24,51663·y/(2·y) = 14,70998 kN·m/m; /1,4 = 1,071 tf·m/m (o 1,07 do procedimento).
- gancho: F = 1,5 tf no topo da inversão L, largura 2·L ≤ 1,50 m, γ = 1,0:
  L = 0,50 m: m_d = 14,70998·0,50/1,00 = 7,35499 kN·m/m; /1,4 = 0,536 tf·m/m (o «≥ 0,54» do procedimento);
  L = 1,00 m: 2·L = 2,00 > 1,50 → m_d = 14,70998·1,00/1,50 = 9,80665 kN·m/m.

Flexão simples da faixa b = 100 cm (17.2.2, fck ≤ 50: λ = 0,8, αc = 0,85; fyd = 50/1,15 = 43,478 kN/cm²):
0,85·fcd·b·0,8·x·(d − 0,4·x) = Md → x; As = Md/(fyd·(d − 0,4·x)). Mínima (17.3.5.2.1): As para Md,mín = 0,8·W0·fctk,sup,
W0 = b·h²/6, fctk,sup = 1,3·0,3·fck^(2/3), e nunca menos que 0,15 %·b·h.
- viga bw = 14 cm, C30, c = 3,0 cm, φt = 6,3 mm: d = 14 − 3 − 0,315 = 10,685 cm; fcd = 2,1429 kN/cm²;
  balancim Md = 1176,8 kN·cm → x = 0,7785 cm, As = 2,609 cm²/m; impacto Md = 1471,0 → x = 0,9808, As = 3,287 cm²/m;
  mínima: W0 = 3266,7 cm³, fctk,sup = 0,37655 kN/cm², Md,mín = 984,1 kN·cm → 2,171 cm²/m (> 0,15 %·1400 = 2,10).
- laje h = 11 cm, C30, c = 2,5 cm, φ8: d = 11 − 2,5 − 0,4 = 8,1 cm; balancim → x = 1,0517 cm, As = 3,525 cm²/m;
  mínima 1,771 cm²/m.
- viga bw = 19 cm, C35, c = 3,0, φt = 6,3, gancho L = 1,00 m: d = 15,685 cm, As = 1,452 cm²/m < mínima 3,004 cm²/m.
"""

import pytest

from estructo.modelo.elementos import Viga, validar_viga
from estructo.vigas import acao_local as al
from estructo.vigas import armacao as am
from estructo.vigas import cortante as ct
from estructo.vigas import dimensionamento as dm
from estructo.vigas import flexao as fx
from estructo.vigas import torcao as tc
from estructo.vigas.esforcos import DIGITADO, EsforcoViga
from tests.test_vigas_v6_armacao import _biapoiada, _par, _viga

TF = 9.80665


def test_momentos_por_metro_pela_estatica_a_mao():
    assert al.momento(al.BALANCIM) == pytest.approx(1.2 * 1.5 * TF * 1.00 / 1.50) == pytest.approx(11.76798, abs=1e-5)
    assert al.momento(al.IMPACTO) == pytest.approx(14.70998, abs=1e-5)
    assert al.momento(al.GANCHO, 0.50) == pytest.approx(7.35499, abs=1e-5)
    assert al.momento(al.GANCHO, 0.0) == pytest.approx(7.35499, abs=1e-5)          # laje: F/2 por metro
    assert al.momento(al.GANCHO, 1.00) == pytest.approx(9.80665, abs=1e-5)
    assert al.momento(al.NENHUMA) == 0.0
    # conferência com o procedimento (m_k em tf·m/m): 0,86, ≥ 0,54 e 1,07
    assert al.momento(al.BALANCIM) / 1.4 / TF == pytest.approx(0.857, abs=1e-3)
    assert al.momento(al.GANCHO, 0.5) / 1.4 / TF == pytest.approx(0.536, abs=1e-3)
    assert al.momento(al.IMPACTO) / 1.4 / TF == pytest.approx(1.071, abs=1e-3)
    with pytest.raises(ValueError):
        al.momento("Guindaste")


def test_armadura_por_metro_da_viga_e_da_laje_a_mao():
    r = al.calcular(al.BALANCIM, 0.14, 0.03, 6.3, 30.0)
    assert r.d == pytest.approx(0.10685)
    assert r.as_calc == pytest.approx(2.609, abs=2e-3)
    assert r.as_min == pytest.approx(2.171, abs=2e-3)
    assert r.area == pytest.approx(2.609, abs=2e-3) and r.por_cm == pytest.approx(0.02609, abs=2e-5)
    assert r.mk == pytest.approx(8.4057, abs=1e-3)
    assert al.calcular(al.IMPACTO, 0.14, 0.03, 6.3, 30.0).area == pytest.approx(3.287, abs=2e-3)
    laje = al.calcular(al.BALANCIM, 0.11, 0.025, 8.0, 30.0, viga=False)
    assert laje.d == pytest.approx(0.081) and laje.area == pytest.approx(3.525, abs=2e-3)
    assert laje.as_min == pytest.approx(1.771, abs=2e-3)
    g = al.calcular(al.GANCHO, 0.19, 0.03, 6.3, 35.0, inversao=1.0)
    assert g.as_calc == pytest.approx(1.452, abs=2e-3) and g.area == pytest.approx(3.004, abs=2e-3)   # vale a mínima
    assert any("75 cm" in a for a in g.avisos)                                     # fora do campo do procedimento
    assert al.calcular(al.NENHUMA, 0.14, 0.03, 6.3, 30.0) is None


def test_gancho_com_inversao_pequena_fica_so_com_a_minima_e_dimensoes_minimas_avisam():
    assert any("não informada" in a for a in al.calcular(al.GANCHO, 0.14, 0.03, 6.3, 30.0).avisos)
    assert al.momento(al.GANCHO, 1.0, viga=False) == pytest.approx(7.35499, abs=1e-5)   # laje: F/2
    g = al.calcular(al.GANCHO, 0.14, 0.03, 6.3, 30.0, inversao=0.20)
    assert g.so_minima and g.area == pytest.approx(g.as_min) == pytest.approx(2.171, abs=2e-3)
    assert not al.calcular(al.GANCHO, 0.11, 0.025, 8.0, 30.0, viga=False).so_minima     # na laje calcula
    assert any("bw = 12 cm" in a for a in al.calcular(al.BALANCIM, 0.12, 0.03, 6.3, 30.0).avisos)
    assert any("h = 10 cm" in a for a in al.calcular(al.BALANCIM, 0.10, 0.025, 8.0, 30.0, viga=False).avisos)


def test_ramo_soma_a_cortante_sem_a_minima_e_nunca_fica_abaixo_dela():
    conc = fx.concreto(25.0)
    # cortante pequena: Asw,calc = 0, vale a mínima 0,2·fctm/fywk·bw = 0,2·0,2565/50·20 = 0,02052 cm²/cm
    cort = ct.dimensionar(20.0, 46.6, conc, 30.0, ct.MODELO_I, 45.0, 90.0, 500.0)
    assert cort.asw_calc == 0.0 and cort.asw_min == pytest.approx(0.2 * 0.3 * 25 ** (2 / 3) / 500 * 20, rel=1e-3)
    sem = tc.estribos(cort, None, 6.3, 2, 2.5)
    assert sem.por_ramo == pytest.approx(cort.asw_min / 2)
    com = tc.estribos(cort, None, 6.3, 2, 2.5, local=0.030)
    assert com.por_ramo == pytest.approx(0.030)                 # 0 + 0,030 > 0,01026: sem somar a mínima
    pouco = tc.estribos(cort, None, 6.3, 2, 2.5, local=0.004)
    assert pouco.por_ramo == pytest.approx(cort.asw_min / 2)    # 0,004 < 0,01026: fica a mínima
    # à mão: s = Aφ6,3/0,030 = 0,31172/0,030 = 10,39 → 10,0 cm (múltiplo de 0,5 para baixo)
    assert com.s == 10.0


def _viga_balancim():
    ent = _viga([0.0, 5.0])
    import dataclasses
    return dataclasses.replace(ent, acao_local=(al.BALANCIM, 0.0))


def test_viga_com_balancim_sobe_a_bitola_do_estribo_e_fecha_o_estribo():
    """Viga 20/50 biapoiada, 5 m, q = 24 kN/m, C25, c = 2,5 cm (o caso do teste de torção). VSd = 60 kN < Vc: a
    cortante só pede a mínima. Balancim: faixa 100 × 20 cm. Com φ5: d = 17,25 cm, As,calc = 1,590 < mínima 3,00
    (0,15 %·2000, maior que a do Md,mín) → 0,030 cm²/cm num ramo → s = 0,19635/0,030 = 6,5 cm < 10 cm: sobe para φ6,3
    (d = 17,185 cm, ainda vale a mínima 3,00) → s = 10,0 cm. Sem o balancim: φ5 c/(2·0,19635/0,02052 = 19,1 → 19)."""
    esf = EsforcoViga("V1", DIGITADO, (_biapoiada(24.0, 5.0),))
    res = dm.dimensionar_viga(_viga_balancim(), esf, _par())
    (t,) = res.cortante
    assert t.acao_local is not None and t.acao_local.area == pytest.approx(3.00, abs=1e-6)
    assert t.estribos.phi == 6.3 and t.estribos.ramos == 2 and t.estribos.s == 10.0
    base = dm.dimensionar_viga(_viga([0.0, 5.0]), esf, _par())
    assert base.cortante[0].acao_local is None and base.cortante[0].estribos.phi == 5.0
    assert base.cortante[0].estribos.s == 19.0
    arm = am.armar_viga(res, am.ParametrosArmacao(estribo_aberto=True))
    assert all(e.fechado and not e.aberto for e in arm.estribos)
    assert any("balancim na borda" in a for a in arm.avisos)


def test_memorial_mostra_a_acao_local():
    from estructo.vigas import memoria_viga as mv
    esf = EsforcoViga("V1", DIGITADO, (_biapoiada(24.0, 5.0),))
    res = dm.dimensionar_viga(_viga_balancim(), esf, _par())
    sec = mv._cortante(res.cortante[0], "Vão 1")
    textos = repr(sec)
    assert "Balancim" in textos and "D-1163" in textos


def test_modelo_valida_a_acao_e_a_inversao_e_os_criterios_existem():
    v = Viga(acao_local="Balancim")
    assert not [p for p in validar_viga(v, "v") if "acao_local" in p.caminho]
    assert any("acao_local" in p.caminho for p in validar_viga(Viga(acao_local="Guindaste"), "v"))
    assert any("acao_local_inversao" in p.caminho for p in validar_viga(Viga(acao_local_inversao=-1.0), "v"))
    from estructo import criterios as cr
    chaves = {d.chave for d in cr.CATALOGO}
    assert set(al.CRITERIOS) <= chaves
    par = al.parametros(lambda k: next(d.padrao for d in cr.CATALOGO if d.chave == k))
    assert par == al.PADRAO
