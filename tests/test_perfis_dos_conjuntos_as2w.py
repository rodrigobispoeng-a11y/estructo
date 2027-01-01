"""AS.2w: cada perfil do conjunto soldado como sai do corte, com a conta das direitas e das espelhadas feita à mão."""
from __future__ import annotations

import math
from collections import Counter
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.aco import pecas_exatas as px
from estructo.aplicacoes import metalica_conjuntos as mj
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_perfis_dos_conjuntos as mpc
from estructo.modelo import pecas_detalhadas as pd

ABA, T, L = 50.0, 5.0, 1000.0
SECAO = ((0.0, 0.0), (ABA, 0.0), (ABA, T), (T, T), (T, ABA), (0.0, ABA))


def _cantoneira(marca: str, graus: float, origem=(0.0, 0.0, 0.0), espelho: bool = False, furo: float | None = None) -> pd.ParteDetalhada:
    """L 50 × 50 × 5 de 1000 mm na aba de baixo, girada no plano s–v: uma ponta a 45° (50 mm em 50) e a outra no esquadro."""
    c, s = math.cos(math.radians(graus)), math.sin(math.radians(graus))

    def em(x, y, z):
        y = -y if espelho else y
        return tuple(np.array(origem) + (c * x - s * z, y, s * x + c * z))
    a, b = [em(z, y, z) for y, z in SECAO], [em(L, y, z) for y, z in SECAO]
    n = len(SECAO)
    faces = [a[::-1], b, *([a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]] for i in range(n))]
    furos = [] if furo is None else [(*em(furo, 30.0, 0.0), *(np.array(em(0, 0, 1)) - em(0, 0, 0)), 14.0, 0.0, T)]
    return pd.ParteDetalhada(pd.PERFIL, "L 50 × 50 × 5,00", marca, "ASTM A36", faces, furos)


def _obra(*pecas):
    marcas = []
    for nome, quantas, partes in pecas:
        e = px.Exata(px.Geometria(pd.PecaDetalhada(nome, pd.AVULSA, partes)), pd.LugarDaPeca(), nome, pd.AVULSA)
        marcas.append(fb.Marca(nome, e, [e] * quantas))
    return SimpleNamespace(f=SimpleNamespace(marcas=marcas, chapas={}, conjuntos={}, esticadas={}), cena=None, interrupcoes={}, localizacao_na_folha=False, escala=lambda _n, padrao: padrao)


@pytest.fixture(scope="module")
def perfis():
    o = _obra(("V1", 2, [_cantoneira("PF1", 0), _cantoneira("PF1", 30, (0, 80, 0)), _cantoneira("PF1", -50, (0, -9, 0), espelho=True), _cantoneira("PF2", 90, furo=700.0)]),
              ("V2", 3, [_cantoneira("PF1", 140, espelho=True), _cantoneira("PF2", 10, furo=705.0)]),
              ("V3", 9, [_cantoneira("PF3", 0)]))             # de um perfil só: a folha dela já é o desenho do corte
    return o, {m.marca: m for m in mpc.marcas(o)}


def test_as_iguais_giradas_sao_uma_e_as_espelhadas_se_contam(perfis):
    _o, por = perfis
    assert por["PF1"].quantidade == 2 * 3 + 3 * 1
    assert por["PF1"].notas == ("NOS CONJUNTOS: V1 (3X), V2 (1X)", "4X COMO NO DESENHO E 5X ESPELHADAS")     # 2 · 2 e 2 · 1 + 3 · 1
    assert mpc.conjuntos_de(por["PF1"]) == ["V1", "V2"]
    assert "PF3" not in por


def test_o_furo_em_outro_lugar_e_outra_forma(perfis):
    _o, por = perfis
    assert Counter({k: m.quantidade for k, m in por.items() if k.startswith("PF2")}) == {"PF2 (1)": 2, "PF2 (2)": 3}


def test_o_desenho_cota_o_corte_da_ponta(perfis):
    o, por = perfis
    doc = mj.conjunto(o, por["PF1"], mpc.PRIMEIRO, md._cabecalho, {"pilar": 10, "viga": 10})
    textos = [x.anotacao.texto for x in doc.objetos if x.anotacao is not None]
    assert {"0", "50", "1000"} <= set(textos) or {"0", "950", "1000"} <= set(textos)                      # as acumuladas do corte a 45°
    assert "NOS CONJUNTOS: V1 (3X), V2 (1X)" in textos
    (_parte, q), = por["PF1"].peca.geometria.perfis
    area = 2 * ABA * T - T * T
    # a ponta a 45° tira em média a altura do centro de gravidade: volume = A · (L − z)
    z = (ABA * T * T / 2 + (ABA - T) * T * (T + (ABA - T) / 2)) / area
    faces = por["PF1"].peca.geometria.peca.partes[0].faces
    volume = sum(float(np.dot(f[0], np.cross(f[i], f[i + 1]))) / 6 for f in map(np.array, faces) for i in range(1, len(f) - 1))
    assert abs(volume) == pytest.approx(area * (L - z), rel=1e-6)
    assert q.comprimento == pytest.approx(L)


def test_o_banzo_inclinado_nao_e_vizinho_do_no_so_pela_caixa():
    """O nó a 500 mm do banzo a 45°, dentro da caixa dele: vale a barra que passa perto."""
    from estructo.aplicacoes import metalica_ligacoes_lidas as ll
    from estructo.geometria import vista_de_solidos as vs
    longe = vs.corpo([np.array(f) for f in _cantoneira("PF1", 45).faces], pd.PERFIL, dados=_cantoneira("PF1", 45))
    perto = vs.corpo([np.array(f) for f in _cantoneira("PF2", 0, (100.0, 0.0, 30.0)).faces], pd.PERFIL, dados=_cantoneira("PF2", 0))
    no = np.array([600.0, 0.0, 0.0])
    assert ll._ate(longe, no) == pytest.approx(600 / math.sqrt(2), abs=1.0)
    assert ll._ate(perto, no) == pytest.approx(30.0)
    n = SimpleNamespace(ponto=no)
    assert ll._principal(n, SimpleNamespace(corpos=[longe, perto], perfil="L 50 × 50 × 5,00")) is perto
