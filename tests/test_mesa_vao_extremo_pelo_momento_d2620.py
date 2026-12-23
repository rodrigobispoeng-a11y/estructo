"""D-2620 (VI.11d2s6, 23/12/2026): a mesa colaborante do vão extremo usa a = 0,60·ℓ (momentos nas duas pontas, NBR
6118:2023, 14.6.2.2) quando o negativo do apoio extremo passa de b·h²/180 (tf, cm) em TODAS as combinações.

Limite à mão: 15 × 50 → 15·50²/180 = 208,3 tf·cm = 2,083 tf·m; 20 × 60 → 400 tf·cm = 4,00 tf·m.
TQS (só leitura, fora do repositório; M MX da VGESFS na ponta e «bf,s» do RELDTFPS), os casos que cercam o limite:
    15 × 50: −2,060 tf·m (TRANS-16, Tipo 2, V1) → 0,75·ℓ; −2,088 (EST-OP-GEOMETRIA, Cobertura, V7) → 0,60·ℓ;
    20 × 60: −3,947 (PROTENDIDAS-19V, Cobertura, V3)     → 0,75·ℓ; −4,068 (PROTENDIDAS-19V, Tipo 3, V2)    → 0,60·ℓ.
Mesa: TRANS-16, Cobertura, V8 vão 2 (ℓ = 5,80 entre eixos efetivos, −2,586 tf·m no P14): bf = 15 + 2·0,06·580 = 84,6 cm,
a do TQS; com 0,75·ℓ, 102,0.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.vigas import dimensionamento as dm
from estructo.vigas import parametros as pm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

TF = 9.80665


def _viga(b, h, mesas=None, um_vao=False):
    ap = (ApoioViga("P4", PILAR, -0.2, 0.2), ApoioViga("P9", PILAR, 5.7, 6.3), ApoioViga("P14", PILAR, 11.8, 12.2))
    vaos = (VaoViga(1, 0.2, 5.7, ap[0], ap[1]), VaoViga(2, 6.3, 11.8, ap[1], ap[2]))
    mesas = mesas or ((0.0, 6.0, 0.435, 0.15, 0.435, 0.15), (6.0, 12.0, 0.435, 0.15, 0.435, 0.15))
    if um_vao:
        return VigaEntrada("V8", "V8", b, h, 6.0, ap[:2], vaos[:1], mesas=mesas[:1])
    return VigaEntrada("V8", "V8", b, h, 12.0, ap, vaos, mesas=mesas)


def _resultado(ent, m_esq, m_dir, liga=True):
    """Duas combinações: a mais negativa (o dobro no apoio extremo) e a menos negativa, que decide. Mk em tf·m."""
    xs = (0.0, 0.05, 3.0, 6.0, 9.0, 11.95, 12.0)
    if len(ent.vaos) == 1:
        xs = (0.0, 0.05, 3.0, 5.85, 6.0)

    def diagrama(nome, k):
        ms = {0.0: m_esq * k, 0.05: m_esq * k, 3.0: 4.0, 5.85: m_dir * k, 6.0: -8.0, 9.0: 4.0, 11.95: m_dir * k,
              12.0: m_dir * k}
        return DiagramaViga(nome, ELU, xs, tuple(1.4 * TF * ms[x] for x in xs), tuple(0.0 for _ in xs))
    par = dm.ParametrosViga(fck=30.0)
    par = replace(par, crit=replace(pm.PADRAO, mesa_extremo_pelo_momento=liga, as_min_t_pela_alma=False))
    return dm.dimensionar_viga(ent, EsforcoViga("V8", DIGITADO, (diagrama("ELU1", 1.0), diagrama("ELU2", 2.0))), par)


def _bf(r, k):
    return 100.0 * (r.entrada.b + r.entrada.mesa_vao(r.entrada.vaos[k])[0])


def test_v8_da_cobertura_como_o_reldtfps():
    r = _resultado(_viga(0.15, 0.50), -1.878, -2.586)
    assert _bf(r, 0) == pytest.approx(102.0) and _bf(r, 1) == pytest.approx(84.6)
    vao2 = next(s for s in r.flexao if s.rotulo == "Vão 2").resultado
    assert vao2.sec.bf == pytest.approx(84.6)
    # 17.3.5.2.1, 0,15 % da área da T: 0,0015·(15·50 + 69,6·15) = 2,69 cm² (RELDTFPS e RELGER); com 102 cm, 3,08
    assert vao2.as_min == pytest.approx(0.0015 * (15 * 50 + 69.6 * 15), abs=0.005) == pytest.approx(2.69, abs=0.005)


@pytest.mark.parametrize("b, h, m, reduz", [(0.15, 0.50, -2.060, False), (0.15, 0.50, -2.088, True),
                                            (0.20, 0.60, -3.947, False), (0.20, 0.60, -4.068, True)])
def test_limite_entre_os_casos_do_tqs(b, h, m, reduz):
    ent = _viga(b, h)
    assert (_resultado(ent, m, -1.0).entrada.mesas[0][2] < 0.4349) is reduz
    assert (_resultado(ent, -1.0, m).entrada.mesas[1][4] < 0.4349) is reduz


def test_desligado_um_vao_so_e_aba_menor_ficam():
    assert _resultado(_viga(0.15, 0.50), -3.0, -3.0, liga=False).entrada.mesas == _viga(0.15, 0.50).mesas
    um = _viga(0.15, 0.50, um_vao=True)
    assert _resultado(um, -3.0, -3.0).entrada.mesas == um.mesas
    curta = ((0.0, 6.0, 0.20, 0.15, 0.0, 0.0), (6.0, 12.0, 0.435, 0.15, 0.435, 0.15))    # limitada pela vizinha; bordo
    m = _resultado(_viga(0.15, 0.50, mesas=curta), -3.0, -1.0).entrada.mesas
    assert m == curta


def test_criterio_padrao():
    from estructo.criterios.catalogo.vigas import CRITERIOS
    assert next(c for c in CRITERIOS if c.chave == "vigas_mesa_extremo_pelo_momento").padrao is True
