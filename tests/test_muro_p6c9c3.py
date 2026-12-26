"""P.6c9c3: peças apoiadas no topo do muro não integrado no fuste e na base do motor e na Central (D-381).

Muro do `test_muro_estabilidade_s7f` (H = 3,0; h = 0,4; B = 2,0; a = 0,3; t = 0,2; talão 1,5; Rankine γ = 18 kN/m³,
φ' = 30°, Ka·γ = 6 kN/m³; sem sobrecarga e sem água; Hf = 2,6 m). Oráculos à mão, por metro:
1. Fuste, ELU (γg = 1,4 desfavorável e 1,0 favorável; γe = 1,4): engaste M = 1,4·6·2,6³/6 = 24,6064 kN·m/m.
   - binário permanente no topo M = +2 (traciona o aterro, mesmo lado do empuxo): + 1,4·2 = 27,4064;
   - M = −2 (traciona a face livre, favorável): + 1,0·(−2) = 22,6064;
   - variável M = +2: + γq·2 = 1,4·2 → 27,4064.
2. Base, combinação rara (todos os fatores 1; Das, cap. 8; S.7f: N = 103,2 kN e ΣW·x = 112,95 kN·m em torno da ponta,
   E = 27,0 kN a 1,0 m). Ponta de 0 a a = 0,3, engaste em x = 0,3; peso da ponta 25·0,4·0,3 = 3 kN em x = 0,15
   (M = 0,45); M da reação = ∫₀^0,3 σ(x)·(0,3 − x) dx = σ₀·0,045 − k·0,0045 para σ(x) = σ₀ − k·x:
   - sem carga no topo: e = 1,0 − 85,95/103,2 = 0,167151; σ = 51,6·(1 ± 0,501453) = 77,475 e 25,725; k = 25,875;
     M = 3,486375 − 0,116438 − 0,45 = 2,919938 kN·m/m;
   - com N = 10 kN/m permanente em x_c = 0,4: ΣV = 113,2; M = 112,95 + 4,0 − 27,0 = 89,95; e = 1,0 − 89,95/113,2 =
     0,205389; σ = 56,6·(1 ± 0,616166) = 91,475 e 21,725; k = 34,875; M = 4,116375 − 0,156938 − 0,45 = 3,509438.
"""
from __future__ import annotations

import pytest

from estructo.fundacoes.muros import estabilidade as es
from estructo.fundacoes.muros.motor import esforcos as mes
from estructo.modelo import muros as mu

from tests.test_muro_estabilidade_s7f import _projeto


def _seg(*cargas):
    proj, ed, m, _snap = _projeto()
    s = es.trecho_do_muro(ed, m, mu.etapas_efetivas(ed, m)[-1], proj)
    s["cargas_topo"] = list(cargas)
    return s


def _m_engaste(s):
    return mes.fuste(s)["combinacoes"]["ELU"]["M_base"]


def test_fuste_sem_carga():
    assert _m_engaste(_seg()) == pytest.approx(24.6064, rel=1e-6)


@pytest.mark.parametrize("perm, M, esperado", [(True, 2.0, 27.4064), (True, -2.0, 22.6064), (False, 2.0, 27.4064)])
def test_fuste_com_binario_no_topo(perm, M, esperado):
    s = _seg(dict(nome="topo", N=10.0, M=M, N_max=10.0, M_max=M, M_min=M, permanente=perm))
    assert _m_engaste(s) == pytest.approx(esperado, rel=1e-6)
    am = mes.fuste(s)["combinacoes"]["ELU"]["amostras"]
    assert am[-1]["M"] == pytest.approx(esperado - 24.6064, rel=1e-6)          # no topo, só o binário


@pytest.mark.parametrize("cargas, esperado", [((), 2.919938), ((dict(N=10.0, M=0.0, permanente=True),), 3.509438)])
def test_ponta_combinacao_rara(cargas, esperado):
    b = mes.esforcos_base(_seg(*cargas))
    assert b["combinacoes"]["RARA"]["ponta"]["M_max"] == pytest.approx(esperado, rel=1e-5)


def _livre(s):
    return mes.fuste(s)["combinacoes"]["ELU"]["amostras_2"]


@pytest.mark.parametrize("perm", [True, False])
def test_fuste_face_livre_com_o_menor_m(perm):
    """M_max = 0 e M_min = −20 (traciona a face livre): na segunda carga do fuste, fator desfavorável 1,4 (γg ou γq):
    no topo −28,0; no engaste 24,6064 − 28,0 = −3,3936 kN·m/m. A primeira carga fica com o empuxo só (24,6064)."""
    s = _seg(dict(nome="topo", N=0.0, M=-10.0, N_max=0.0, M_max=0.0, M_min=-20.0, permanente=perm))
    am2 = _livre(s)
    assert am2[-1]["M"] == pytest.approx(-28.0, rel=1e-6) and am2[0]["M"] == pytest.approx(-3.3936, rel=1e-6)
    assert _m_engaste(s) == pytest.approx(24.6064, rel=1e-6)


def test_fuste_casos_de_sinais_opostos_nao_se_anulam():
    """q1 com M = +10 e q2 com M = −10 (variáveis): na carga do aterro q1 com 1,4 e q2 fora: 24,6064 + 14,0 = 38,6064;
    na da face livre q2 com 1,4 e q1 fora: no topo −14,0."""
    s = _seg(dict(nome="q1", N=0.0, M=10.0, permanente=False), dict(nome="q2", N=0.0, M=-10.0, permanente=False))
    assert _m_engaste(s) == pytest.approx(38.6064, rel=1e-6)
    assert _livre(s)[-1]["M"] == pytest.approx(-14.0, rel=1e-6)


def test_base_com_o_menor_n_nao_alivia_o_talao():
    """Peça permanente com N_max = 10 e N_min = 0 (onde a carga não chega): o talão (tração em cima, M_min) da
    combinação rara é o pior das duas situações, a do muro sem carga e a do N = 10."""
    sem = mes.esforcos_base(_seg())["combinacoes"]["RARA"]["talao"]["M_min"]
    com10 = mes.esforcos_base(_seg(dict(N=10.0, M=0.0, permanente=True)))["combinacoes"]["RARA"]["talao"]["M_min"]
    env = mes.esforcos_base(_seg(dict(N=10.0, M=0.0, N_max=10.0, N_min=0.0, M_max=0.0, M_min=0.0,
                                      permanente=True)))["combinacoes"]["RARA"]["talao"]["M_min"]
    assert env == pytest.approx(min(sem, com10), rel=1e-9)


def _predio_com_pilar_no_topo():
    """O muro do S.7f, não integrado, no prédio do S.7e2 (Subsolo e Térreo), com o pilar P3 0,20 × 0,20 nascendo no
    topo em (2,0; −0,05) e subindo 3 m (peso 3 kN, S.7e2)."""
    import math

    from estructo.modelo import Projeto
    from estructo.modelo.empuxo import Empuxo
    from tests.test_muro_isolado_s7e2 import _edificio, _pilar
    ed = _edificio()
    ed.empuxo = Empuxo(metodo="Rankine", gama=18.0, gama_sat=20.0, phi=math.radians(30.0), coesao=0.0,
                       delta=math.radians(20.0), sobrecarga=0.0, nivel_agua=None)
    m = mu.Muro(nome="M1", id="M1", pontos=[(0.0, 0.0), (4.0, 0.0)], altura=3.0, altura_base=0.4, largura_base=2.0,
                ponta=0.3, espessura_topo=0.2, espessura_base=0.2, integrado=False, drenagem_eficaz=True,
                tensao_admissivel=200.0, atrito_base=math.radians(30.0), lado_aterro="Direito")
    ed.pavimentos[0].muros.append(m)
    _pilar(ed, "P3", 2.0, -0.05)
    return Projeto(edificios=[ed]), ed, m


def test_central_leva_o_pilar_do_topo_ao_calculo_isolado():
    """Pilar de 3 kN espraiado no muro todo (4 m): N = 0,75 kN/m, M = 3·0,05/4 = 0,0375 kN·m/m (P.6c9c1). Tombamento
    (S.7f + carga): ΣM_estab = 112,95 + 0,75·0,4 − 0,0375 = 113,2125; FS = 113,2125/27,0 = 4,193056 (sem o pilar,
    112,95/27,0 = 4,183333)."""
    from estructo.fundacoes.muros import central as mc
    proj, ed, m = _predio_com_pilar_no_topo()
    r = mc.calcular_muro(proj, ed, m)
    assert r.erro is None, r.erro
    (et,) = r.estabilidade.etapas
    (c,) = et.trecho["cargas_topo"]
    assert c["permanente"] and c["N"] == pytest.approx(0.75, rel=1e-6) and c["M"] == pytest.approx(0.0375, rel=1e-6)
    tomb = next(k for k in et.checks if k["verificacao"] == "FS tombamento")
    assert tomb["valor"] == pytest.approx(113.2125 / 27.0, rel=1e-6)
    assert any("D-381" in h for h in r.dimensionamento.hipoteses)
