"""S.3c-2: mola G7 de viga inclinada em pilar retangular, pela regra medida na V5 curva da Cobertura do Mod-Padrão
(D-183, hipótese medida; .GRE na pasta privada): vigas a 5° e 175° do lado maior de um pilar 35 × 14 têm as molas da
viga alinhada divididas por cos⁴ φ (giro em torno da viga) e por cos³ φ (flexão), e o Z igual. Leitura: o TQS usa as
dimensões do pilar divididas por cos φ (as cordas pelo centroide).

Conta à mão (C30 granito, Ecs = (0,8 + 0,2·30/80)·5600·√30 MPa, NBR 6118:2023 8.2.8): P1 20 (X) × 40 (Y), lance de
baixo 3,00 m, nenhum acima; V1 de (0; 0) a (4; 0,35), φ = atan(0,35/4) ≈ 5,0°, bw = 0,20; P5 20 × 20 em (4; 0,35).
- d_t = 0,20/cos φ, d_n = 0,40/cos φ;
- giro em torno da viga: 4·E·(d_t·d_n³/12)/3/4; flexão: 4·E·(1,0·0,20)·d_t³/12/3/4; Z: E·0,20·0,40/3;
- eixos globais: K = k_t·t·tᵀ + k_n·n·nᵀ, t = (cos φ, sen φ), n = (−sen φ, cos φ).
"""
import math

import numpy as np
import pytest

from estructo.analitico import cargas
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import elementos as el
from test_grelha_pavimento import _caso, _gerar, _pilar

pytestmark = pytest.mark.usefixtures("pp_viga_pelo_volume_antes_d2329")   # D-2329: oráculos pelo volume

ECS = (0.8 + 0.2 * 30 / 80) * 5600 * math.sqrt(30) * 1000      # kN/m²


def _modelo():
    proj, ed, cob, _laje = _caso(plastifica=False, vigas=())
    cob.lajes.clear()
    for lc in ed.pilares[0].lances:
        lc.b, lc.h = 0.20, 0.40
    _pilar(ed, "P5", 4.0, 0.35, ed.pavimentos[0], ed.pavimentos[0])
    cob.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.35)]))
    return proj, ed, cob


def test_g7_viga_a_5_graus_conta_a_mao():
    proj, ed, cob = _modelo()
    s = _gerar(proj, ed, cob)
    assert s.erros == [] and not any(d.codigo == "K3-G7-INCLINADA" for d in s.diagnosticos)
    assert not any(d.codigo == "K3-G7-EXTRAPOLADA" for d in s.diagnosticos)     # 5,0°: o ângulo medido
    (v,) = [v for v in s.vinculos if v.origem[0].elemento_id == ed.pilares[0].id]
    e = ss.modulos(next(m.fck for m in s.materiais if m.id == v.mola_regra.material_id))[0]
    k = {(a, b): e * c for a, b, c in v.mola_regra.coeficientes}
    phi = math.atan2(0.35, 4.0)
    c, s_ = math.cos(phi), math.sin(phi)
    d_t, d_n = 0.20 / c, 0.40 / c
    k_t = 4 * ECS * (d_t * d_n ** 3 / 12) / 3.0 / 4
    k_n = 4 * ECS * (1.0 * 0.20) * d_t ** 3 / 12 / 3.0 / 4
    assert k[("RX", "RX")] == pytest.approx(k_t * c * c + k_n * s_ * s_, rel=1e-9)
    assert k[("RY", "RY")] == pytest.approx(k_t * s_ * s_ + k_n * c * c, rel=1e-9)
    assert k[("RX", "RY")] == pytest.approx((k_t - k_n) * c * s_, rel=1e-9)
    assert k[("UZ", "UZ")] == pytest.approx(ECS * 0.20 * 0.40 / 3.0, rel=1e-9)
    # a razão da viga alinhada que o .GRE mostra: 1/cos⁴ φ e 1/cos³ φ
    assert k_t / (4 * ECS * (0.20 * 0.40 ** 3 / 12) / 3.0 / 4) == pytest.approx(1 / c ** 4, rel=1e-12)


def test_g7_viga_a_5_graus_resolve():
    proj, ed, cob = _modelo()
    g = cargas.carregar_grelha(proj, ed, _gerar(proj, ed, cob), cob.id)
    assert ss.capacidades(g, "PP")[0] == []
    r = ss.resolver_snapshot(g, "PP")
    peso = 25 * 0.20 * 0.50 * (math.hypot(4.0, 0.35) - 0.10 / math.cos(math.atan2(0.35, 4.0)) * 2)
    # equilíbrio, não valor de mola: o peso à mão usa o vão livre ao longo do eixo (0,10/cos φ em cada face); o gerador
    # recorta o sólido da viga pelos pilares com o corte oblíquo nas faces, 0,06 % a mais
    assert sum(x[2] for x in r.reacoes.values()) == pytest.approx(peso, rel=1e-3)


def test_g7_viga_a_32_graus_em_pilar_quadrado_sem_aviso():
    """Viga a 32° em pilar 20 × 20: as cordas saem pelos lados opostos (tan 32° < 1) e a regra vale; S.2b2b
    (30/11/2026): a regra foi medida no TQS V26 de 0° a 90°, sem o aviso de extrapolação."""
    proj, ed, cob, _laje = _caso(plastifica=False, vigas=())
    cob.lajes.clear()
    cob.vigas.append(el.Viga("VD", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 2.5)]))
    s = _gerar(proj, ed, cob)
    assert all(v.mola_regra.coeficientes for v in s.vinculos)
    assert not any(d.codigo == "K3-G7-EXTRAPOLADA" for d in s.diagnosticos)


def test_g7_viga_a_60_graus_cordas_pelos_lados_vizinhos_conta_a_mao():
    """S.2b2b: pilar 50 (X) × 20 e viga bw 0,19 a 60° do lado longo, como a estação de 60° medida pela ponte no TQS V26
    (EST-TESTE-MOLA-G7-ANG, pacote privado). Cordas pelo centroide (D-794): ao longo da viga a reta sai pelos lados
    longos, Capo = mín(0,50/cos 60°; 0,20/sen 60°) = 0,2309; através dela, Lapo = mín(0,20/cos 60°; 0,50/sen 60°) =
    0,40; Leqv = mín(1,0·0,19; 0,40) = 0,19. Molas (REDMOL 4, Σ = 1/3,00): giro em torno da viga 4·E·(Capo·Lapo³/12)·Σ/4,
    flexão 4·E·Leqv·Capo³/12·Σ/4, Z = E·0,50·0,20/3,00; aos eixos globais por K = k_t·t·tᵀ + k_n·n·nᵀ."""
    proj, ed, cob, _laje = _caso(plastifica=False, vigas=())
    cob.lajes.clear()
    for lc in ed.pilares[0].lances:
        lc.b, lc.h = 0.50, 0.20
    phi = math.radians(60.0)
    fim = (3.0 * math.cos(phi), 3.0 * math.sin(phi))
    _pilar(ed, "P5", fim[0], fim[1], ed.pavimentos[0], ed.pavimentos[0])
    cob.vigas.append(el.Viga("V60", b=0.19, h=0.50, pontos=[(0.0, 0.0), fim]))
    s = _gerar(proj, ed, cob)
    assert not any(d.codigo in ("K3-G7-EXTRAPOLADA", "K3-G7-INCLINADA") for d in s.diagnosticos)
    (v,) = [v for v in s.vinculos if v.origem[0].elemento_id == ed.pilares[0].id]
    e = ss.modulos(next(m.fck for m in s.materiais if m.id == v.mola_regra.material_id))[0]
    k = {(a, b): e * c for a, b, c in v.mola_regra.coeficientes}
    c, s_ = math.cos(phi), math.sin(phi)
    capo, lapo, leqv = min(0.50 / c, 0.20 / s_), min(0.20 / c, 0.50 / s_), 0.19
    assert (capo, lapo) == pytest.approx((0.230940, 0.40), abs=1e-6)
    k_t = 4 * ECS * (capo * lapo ** 3 / 12) / 3.0 / 4
    k_n = 4 * ECS * leqv * capo ** 3 / 12 / 3.0 / 4
    assert k[("RX", "RX")] == pytest.approx(k_t * c * c + k_n * s_ * s_, rel=1e-9)
    assert k[("RY", "RY")] == pytest.approx(k_t * s_ * s_ + k_n * c * c, rel=1e-9)
    assert k[("RX", "RY")] == pytest.approx((k_t - k_n) * c * s_, rel=1e-9)
    assert k[("UZ", "UZ")] == pytest.approx(ECS * 0.50 * 0.20 / 3.0, rel=1e-9)
