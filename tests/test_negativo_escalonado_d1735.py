"""D-1735 (CAL.2, calibração do detalhamento contra o TQS, 11/12/2026): negativo longo escalonado.

Achado na OBRA-3: a V114 levava 2 ø25 de negativo longo até o P10 (toda a zona de Md < 0); o TQS para a bitola grossa
no meio do vão e segue com 2 ø16 até o apoio. Regra: a barra grossa fica só onde a envoltória decalada (18.3.2.3.1)
passa do MRd do mesmo número de barras de bitola menor; as pontas seguem com a menor, emendadas por traspasse
ℓ0t = α0t·ℓb (9.5.2.2.1, α0t = 2, todas na mesma seção; ℓb básico sem redução: HIPÓTESE CONSERVADORA da D-1735).

Caso (o de `_dois_vaos` da V.6): contínua de dois vãos de 6 m, 20/50, fck 25, CA-50, c = 2,5 cm, φt = 5 mm,
q = 30 kN/m, bitolas de flexão 10/12,5/16/20, `phi_long` = 16. Oráculo à mão:
- Momento no vão esquerdo: RA = 3qL/8 = 67,5 kN, M(u) = 67,5·u − 15·u² (u em m a partir do P1).
- aℓ (18.3.2.3.1, modelo I, α = 90°): VSd no apoio ≈ 5qL/8 = 112,5 kN; Vc0 = 0,6·fctd·bw·d = 0,6·1282,5·0,20·0,462
  = 71,1 kN; aℓ = d·VSd/(2·(VSd − Vc)) = d·112,5/82,8 = 1,36·d > d, então aℓ = d = 50 − 2,5 − 0,5 − 0,8 = 46,2 cm.
- Capacidade de 2 ø10 em cima como a conferência a enxerga (D-726: barras de outra bitola contadas pela área em
  barras ø16, MRd interpolado entre 0 e 1 barra; 1 barra = metade do MRd de 2): MRd(2 ø16) com As = 4,021 cm²,
  d = 46,2, Rs = 4,021·43,48 = 174,8 kN, x = 174,8/(0,85·1,786·20·0,8) = 7,20 cm, MRd = 174,8·(46,2 − 0,4·7,20)/100 =
  75,73 kN·m; 2 ø10 = 1,571/2,011 = 0,781 barra ø16 → 0,781·75,73/2 = 29,57 kN·m. (O arranjo real de 2 ø10, d = 46,5,
  dá 30,99 kN·m: vale o menor.)
- Ponto A (à esquerda do P2) onde a decalada chega a 29,57: |M(xa + aℓ)| = 29,57 → 15u² − 67,5u − 29,57 = 0 →
  u = (67,5 + √(67,5² + 60·29,57))/30 = 4,902 m → xa = 4,902 − 0,462 = 4,440 m (simétrico à direita: 12 − 4,440).
- ℓb do ø10 em cima (má aderência: 47 cm da face de baixo, h < 60, 9.3.1): fbd = 2,25·0,7·1,2825 = 2,020 MPa,
  ℓb = 10/4·434,8/2,020 = 538 mm (≥ 25φ); ℓ0t = 2·538 = 1 076 mm ≥ máx(15φ; 200 mm) → 110 cm (de 5 em 5 cm).
Esperado: 2 ø16 de 4,440 a 7,560 m; pontas 2 ø10 da ponta original do longo até 4,440 + 1,10 = 5,540 m e de
7,560 − 1,10 = 6,460 m até a outra ponta (± o passo de 1/64 m da amostragem da envoltória).
"""
from __future__ import annotations

import math

import pytest

from estructo.desenho import ferros
from estructo.vigas import armacao as am
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, EsforcoViga

from test_vigas_v6_armacao import PASSO, _dois_vaos, _viga  # noqa: F401

FCD, FYD = 2.5 / 1.4, 50 / 1.15
BITOLAS = (10.0, 12.5, 16.0, 20.0)


@pytest.fixture(autouse=True)
def _sem_abertura_do_vibrador(monkeypatch):
    monkeypatch.setattr(am.ParametrosArmacao, "vibrador_na", lambda self, face: 0.0)


def _res():
    par = dm.ParametrosViga(fck=25.0, cobrimento=0.025, phi_estribo=5.0, phi_long=16.0)
    return dm.dimensionar_viga(_viga([0.0, 6.0, 12.0]), EsforcoViga("V1", DIGITADO, (_dois_vaos(30.0, 6.0),)), par)


def _arm(escalonar: bool):
    return am.armar_viga(_res(), am.ParametrosArmacao(bitolas_flexao=BITOLAS, negativo_escalonado=escalonar))


def _oraculo():
    a_l = 0.462
    as16 = 2 * math.pi * 1.6 ** 2 / 4
    rs = as16 * FYD
    x = rs / (0.85 * FCD * 20 * 0.8)
    mrd2 = rs * (46.2 - 0.4 * x) / 100
    cap = (2 * math.pi * 1.0 ** 2 / 4) / as16 * 2 * mrd2 / 2
    u = (67.5 + math.sqrt(67.5 ** 2 + 4 * 15 * cap)) / 30
    fbd = 2.25 * 0.7 * 0.7 * 0.3 * 25 ** (2 / 3) / 1.4
    l0 = math.ceil(2 * max(10 / 4 * FYD * 10 / fbd, 250) / 50 - 1e-9) * 50 / 1000      # m, de 5 em 5 cm
    return cap, u - a_l, l0


def test_oraculo_a_mao():
    cap, xa, l0 = _oraculo()
    assert cap == pytest.approx(29.57, abs=0.02)
    assert xa == pytest.approx(4.440, abs=0.002)
    assert l0 == pytest.approx(1.10)


def test_sem_o_criterio_o_longo_vai_de_ponta_a_ponta():
    longos = [b for b in _arm(False).barras if b.face == am.SUPERIOR and b.descricao.endswith("(longo)")]
    assert [(b.qtd, b.phi) for b in longos] == [(2, 16.0)]


def test_bitola_grossa_so_onde_a_fina_nao_cabe():
    _cap, xa, l0 = _oraculo()
    antes = next(b for b in _arm(False).barras if b.descricao == "negativo de P2 (longo)")
    barras = _arm(True).barras
    grossa = next(b for b in barras if b.descricao == "negativo de P2 (longo)")
    esq = next(b for b in barras if b.descricao == "negativo de P2, ponta esquerda (longo)")
    dir_ = next(b for b in barras if b.descricao == "negativo de P2, ponta direita (longo)")
    assert (grossa.qtd, grossa.phi) == (2, 16.0)
    assert xa - 1e-3 <= grossa.s0 <= xa + PASSO + 1e-3
    assert 12.0 - xa - PASSO - 1e-3 <= grossa.s1 <= 12.0 - xa + 1e-3
    assert (esq.qtd, esq.phi, dir_.qtd, dir_.phi) == (2, 10.0, 2, 10.0)
    assert esq.s0 == pytest.approx(antes.s0) and dir_.s1 == pytest.approx(antes.s1)
    assert esq.s1 == pytest.approx(grossa.s0 + l0, abs=1e-6)
    assert dir_.s0 == pytest.approx(grossa.s1 - l0, abs=1e-6)
    assert grossa.gancho_e == grossa.gancho_d == 0.0


def test_cobertura_continua_e_massa_cai():
    res = _res()
    par = am.ParametrosArmacao(bitolas_flexao=BITOLAS, negativo_escalonado=True)
    arm = am.armar_viga(res, par)
    assert not [d for d in am.descobertos(arm.barras, res, par) if d[0] == am.SUPERIOR]
    assert not [a for a in arm.avisos if "insuficiente" in a]

    def kg(a):
        return sum(p.quantidade * p.grupos * p.comprimento_cm / 100 * ferros.massa_linear(p.bitola_mm)
                   for p in a.posicoes())
    # à mão: 2 ø16 de 5,65 m (2·5,65·1,578 = 17,8 kg) → 2 ø16 de 3,12 m + 2·2 ø10 de 2,37 m
    # (2·3,12·1,578 + 4·2,37·0,617 = 9,85 + 5,85 = 15,7 kg): −2,1 kg
    assert kg(_arm(False)) - kg(arm) == pytest.approx(2.1, abs=0.3)


def test_criterio_ligado_no_catalogo():
    from estructo import criterios as cr
    assert cr.valor_efetivo("vigas_negativo_escalonado", (), "NBR 6118:2023").valor is True


def test_pontas_iguais_sobrepostas_viram_uma_barra():
    """Pedido do Eng. Rodrigo (11/12/2026, V315 da OBRA-3 no P6): 2 ø10 de cada lado da barra grossa, sobrepostos,
    viram uma barra só de 2 ø10, da ponta mais à esquerda à mais à direita; a grossa e as de outra bitola ficam."""
    def b(qtd, phi, s0, s1, desc, ge=0.0, gd=0.0):
        return am.BarraViga(am.SUPERIOR, qtd, phi, s0, s1, ge, gd, desc, 10.0, am.PRINCIPAL)
    barras = [b(2, 16.0, 5.0, 6.9, "negativo de P6 (longo)"),
              b(2, 10.0, 3.0, 6.1, "negativo de P6, ponta esquerda (longo)", ge=12.0),
              b(2, 10.0, 5.8, 8.2, "negativo de P6, ponta direita (longo)", gd=15.0),
              b(2, 10.0, 9.0, 11.0, "negativo de P4 (longo)"),           # não encosta: fica
              b(3, 10.0, 4.0, 5.0, "negativo de P5 (longo)")]            # outra quantidade: fica
    am._juntar_longos(barras, [])
    dez2 = sorted((x.s0, x.s1, x.gancho_e, x.gancho_d) for x in barras if (x.qtd, x.phi) == (2, 10.0))
    assert dez2 == [(3.0, 8.2, 12.0, 15.0), (9.0, 11.0, 0.0, 0.0)]
    assert len(barras) == 4
    assert all(x.descricao.endswith("(longo)") for x in barras)
