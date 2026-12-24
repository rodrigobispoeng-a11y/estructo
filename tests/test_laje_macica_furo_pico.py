"""L.7c6 (06/12/2026, D-1142): o pico de momento junto do furo não decide a bitola da camada inteira; o que as faixas
da zona do furo pedem além da camada vai para o reforço. Oráculos à mão, sem o código do Estructo.

Painel: laje 4,0 × 5,0 m, vigas 20 cm, h = 10 cm, c = 2,5 cm, furo de (1,70; 2,20) a (2,30; 2,80) (o CT-25d).

Zona do furo nas barras em x (D-1142): faixas com a coordenada y a menos de 1,0 × 0,60 = 0,60 m das faces
(1,60 < y < 3,40) e com o pico a até 0,50 m das faces em x (1,20 ≤ x ≤ 2,80).

Faixas em x (y; m kN·m/m; b m; ponto do pico):
  1,00   8,0  0,35  (2,00; 1,00)   fora (y < 1,60)
  1,75  11,0  0,35  (2,45; 1,75)   zona, antes do furo (y ≤ 2,20)
  2,50   6,0  0,35  (1,00; 2,50)   fora (o pico em x = 1,00 < 1,20)
  2,80  18,0  0,175 (1,75; 2,80)   zona, depois do furo (y ≥ 2,80)
  3,60   9,0  0,35  (2,00; 3,60)   fora (y > 3,40)
Camada: Md = 9,0 (o maior de fora), não 18,0.

Excesso (17.2.2, retângulo de 0,8x com 0,85·fcd; C30, CA-50; d = 0,071 m, b = 1 m):
  fcd = 30/1,4 = 21,429 MPa; 0,85·fcd·0,8 = 14,571 MPa; fyd = 500/1,15 = 434,78 MPa.
  14,571·x·(d − 0,4x) = Md (MN·m/m) → 5,8286x² − 1,03457x + Md = 0.
  m = 11,0: x = (1,03457 − √(1,07034 − 0,25646))/11,657 = 0,011360 m; As = 14,571·x/434,78 = 3,807 cm²/m.
  m = 18,0: x = (1,03457 − √(1,07034 − 0,41966))/11,657 = 0,019552 m; As = 6,553 cm²/m.
  Camada ø 8 c/15: As,ef = 0,5027/0,15 = 3,351 cm²/m.
  antes: (3,807 − 3,351)·0,35 = 0,160 cm²; depois: (6,553 − 3,351)·0,175 = 0,560 cm².

Reforço (D-508 + D-1142), 4 ø 8 cortadas: As,int = 4·0,5027 = 2,011 cm², metade 1,005 cm² por lado.
  antes: (1,005 + 0,160)/0,5027 = 2,32 → 3 ø 8; depois: (1,005 + 0,560)/0,5027 = 3,11 → 4 ø 8; sem o excesso: 2 e 2.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import pytest

from estructo.lajes import dimensionamento as dm
from estructo.lajes import esforcos as es
from estructo.lajes import faixas as fx
from estructo.lajes import furos as fu
from estructo.lajes import painel as pn

# D-1396: oráculos escritos com o %M1/%M2 antigo (0,90/0,05)
pytestmark = pytest.mark.usefixtures("padroes_antes_da_d2240_modulo", "faixas_d444")


FURO = (1.70, 2.20, 2.30, 2.80)


def _painel():
    apoios = {lado: pn.Apoio(lado, "v", "V", 0.20, 0.03) for lado in pn.LADOS}
    return pn.Painel("L", "L1", 0.0, 0.0, 4.0, 5.0, 0.10, apoios, 2.0, (FURO,))


def _momentos():
    fs = [fx.Faixa("x", 1.00, 0.35, 8.0, "ELU1", "a", (2.00, 1.00)),
          fx.Faixa("x", 1.75, 0.35, 11.0, "ELU1", "b", (2.45, 1.75)),
          fx.Faixa("x", 2.50, 0.35, 6.0, "ELU1", "c", (1.00, 2.50)),
          fx.Faixa("x", 2.80, 0.175, 18.0, "ELU2", "d", (1.75, 2.80)),
          fx.Faixa("x", 3.60, 0.35, 9.0, "ELU3", "e", (2.00, 3.60))]
    fy = [fx.Faixa("y", 0.70, 0.35, 5.0, "ELU1", "f", (0.70, 2.50))]
    m = es.MomentosLaje(positivo={"x": 18.0, "y": 5.0}, negativo={}, origem={"x": "ELU2", "y": "ELU1"},
                        faixas={"x": fs, "y": fy})
    m.agrupamentos = {"x": fx.agrupar(fs), "y": fx.agrupar(fy)}
    return m


def _as_mao(md_knm: float) -> float:
    """cm²/m pelo retângulo da 17.2.2 (C30, CA-50, d = 0,071 m, b = 1 m)."""
    k = 0.85 * 30 / 1.4 * 0.8
    a, b, c = 0.4 * k, -k * 0.071, md_knm / 1000.0
    x = (-b - math.sqrt(b * b - 4 * a * c)) / (2 * a)
    return k * x / (500 / 1.15) * 1e4


@dataclass
class _Dim:
    painel: object
    parametros: dm.ParametrosLaje
    camadas: list = field(default_factory=list)


def test_camada_pelo_maior_de_fora_da_zona():
    m = _momentos()
    avisos = fu.tirar_pico_do_furo(m, _painel(), zona=1.0, alem=0.50)
    assert m.positivo["x"] == pytest.approx(9.0)
    assert m.origem["x"] == "ELU3"
    assert m.positivo["y"] == pytest.approx(5.0) and "y" not in m.pico_do_furo
    pico, zona = m.pico_do_furo["x"]
    assert pico == pytest.approx(18.0)
    assert sorted((f.coord, lado) for _furo, lado, f in zona) == [(1.75, -1.0), (2.80, 1.0)]
    # o agrupamento %M1/%M2 com as faixas da zona limitadas a 9,0: Mmáx = 9,0
    assert m.agrupamentos["x"].m_max == pytest.approx(9.0)
    assert any("D-1142" in a for a in avisos)


def test_zona_zero_mantem_o_pico():
    m = _momentos()
    assert fu.tirar_pico_do_furo(m, _painel(), zona=0.0) == []
    assert m.positivo["x"] == pytest.approx(18.0) and not m.pico_do_furo


def test_excesso_a_mao():
    assert _as_mao(11.0) == pytest.approx(3.807, abs=2e-3)
    assert _as_mao(18.0) == pytest.approx(6.553, abs=2e-3)
    m = _momentos()
    pa = _painel()
    fu.tirar_pico_do_furo(m, pa, zona=1.0, alem=0.50)
    cam = dm.Camada(dm.POSITIVA_2D, "x", dm.INFERIOR, md=9.0, d=0.071, bitola=8.0, espacamento=0.15)
    dim = _Dim(pa, dm.ParametrosLaje(fck=30.0, cobrimento=0.025), [cam])
    ext = fu.deficit(m, dim, FURO)
    as_ef = math.pi * 0.8 ** 2 / 4 / 0.15
    assert as_ef == pytest.approx(3.351, abs=1e-3)
    assert ext[(dm.INFERIOR, "x", -1.0)] == pytest.approx((3.807 - 3.351) * 0.35, abs=2e-3)      # 0,160
    assert ext[(dm.INFERIOR, "x", 1.0)] == pytest.approx((6.553 - 3.351) * 0.175, abs=2e-3)      # 0,560


def test_reforco_soma_o_excesso():
    pa = _painel()
    cortadas = {(dm.INFERIOR, "x"): [(4, 8.0, 0.0, 4.0)]}
    sem, _ = fu.reforcar(cortadas, pa, FURO, 0.025, 30.0)
    com, avisos = fu.reforcar(cortadas, pa, FURO, 0.025, 30.0,
                              extra={(dm.INFERIOR, "x", -1.0): 0.160, (dm.INFERIOR, "x", 1.0): 0.560})
    assert sorted((f.lado_do_furo, f.quantidade) for p in sem for f in p.faixas) == [(-1.0, 2), (1.0, 2)]
    assert sorted((f.lado_do_furo, f.quantidade) for p in com for f in p.faixas) == [(-1.0, 3), (1.0, 4)]
    assert any("D-1142" in a for a in avisos)


def test_pico_junto_do_furo_que_nao_corta_barra_tambem_vai_para_o_reforco():
    """Furo de 0,10 m com as barras a cada 0,20 m, uma de cada lado a 0,10 m do eixo dele: nenhuma cai a menos de c = 2,5 cm das faces.
    O pico (18 kN·m/m numa linha de 0,175 m) sai da camada de ø 8 c/20 (As,ef = 0,5027/0,20 = 2,513 cm²/m) e tem de aparecer no reforço:
    (6,553 − 2,513)·0,175 = 0,707 cm² → 2 ø 8 (1,005 cm²). Antes sumia, sem aviso."""
    from types import SimpleNamespace

    from estructo.lajes import armacao as am
    furo = (1.95, 2.45, 2.05, 2.55)
    apoios = {lado: pn.Apoio(lado, "v", "V", 0.20, 0.03) for lado in pn.LADOS}
    pa = pn.Painel("L", "L1", 0.0, 0.0, 4.0, 5.0, 0.10, apoios, 2.0, (furo,))
    m = es.MomentosLaje(positivo={"x": 18.0, "y": 5.0}, negativo={}, origem={"x": "ELU2", "y": "ELU1"},
                        faixas={"x": [fx.Faixa("x", 1.00, 0.35, 9.0, "ELU1", "a", (2.00, 1.00)),
                                      fx.Faixa("x", 2.60, 0.175, 18.0, "ELU2", "d", (1.90, 2.60))], "y": []})
    assert fu.tirar_pico_do_furo(m, pa) and m.positivo["x"] == pytest.approx(9.0)
    cam = dm.Camada(dm.POSITIVA_2D, "x", dm.INFERIOR, md=9.0, d=0.071, bitola=8.0, espacamento=0.20)
    par = dm.ParametrosLaje(fck=30.0, cobrimento=0.025)
    barras = am.Faixa([(-0.07, 2.5), (4.07, 2.5)], (2.0, 0.20), (2.0, 4.80), 24, "", "x", "x")
    pos = am.PosicaoLaje(1, dm.POSITIVA_2D, dm.INFERIOR, "x", 8.0, 0.20, [5, 414, 5], [barras])
    lp = SimpleNamespace(painel=pa, momentos=m, dimensionamento=_Dim(pa, par, [cam]),
                         armacao=SimpleNamespace(posicoes=[pos]))
    res = fu.armar(lp, 0.025, 30.0, faces_borda=False)
    assert barras.quantidade == 24 and not res.interrompidas
    reforco = [f for p in lp.armacao.posicoes if p.papel == fu.PAPEL_REFORCO for f in p.faixas]
    depois = next(f for f in reforco if f.lado_do_furo == 1.0)
    assert depois.quantidade * 0.5027 >= 0.707
    assert any("0,71 cm² do pico" in a and "interrompidos" not in a for a in res.avisos)


# ---- CT-25d pela grelha -------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def ct25d(padroes_antes_da_d2240_modulo):
    from estructo.lajes import processamento as lpr
    from tests.test_laje_macica_furo import _ct25d
    proj, ed, cob = _ct25d()
    return proj, ed, cob, lpr.processar_pavimento(proj, ed, cob.id)


def test_ct25d_bitola_fora_do_furo_e_reforco_cobre_o_pico(ct25d):
    """Antes da L.7c6 o pico no canto do furo levava o positivo em x a ø 10 (e o em y a ø 8). Agora a camada vem de
    fora da zona e, em cada faixa da zona, camada (na largura dela) + reforço do lado ≥ As do pico da faixa."""
    lp = next(iter(ct25d[3].lajes.values()))
    pos = {c.direcao: c for c in lp.dimensionamento.camadas if c.face == dm.INFERIOR}
    assert pos["x"].bitola < 10.0 and pos["y"].bitola < 8.0
    assert set(lp.momentos.pico_do_furo) == {"x", "y"}
    reforcos = [p for p in lp.armacao.posicoes if p.papel == fu.PAPEL_REFORCO and p.face == dm.INFERIOR]
    par = lp.dimensionamento.parametros
    for d, (_pk, zona) in lp.momentos.pico_do_furo.items():
        cam = pos[d]
        as_ef = dm.area_barra(cam.bitola) / cam.espacamento
        for sinal in (-1.0, 1.0):
            pede = sum(max(0.0, dm.as_flexao(f.m, lp.painel.h, cam.d, par.fck, par.fyk) - as_ef) * f.largura
                       * (0.5 if lado == 0 else 1.0) for _furo, lado, f in zona if lado in (0, sinal))
            tem = sum(f.quantidade * dm.area_barra(r.bitola) for r in reforcos if r.direcao == d
                      for f in r.faixas if f.lado_do_furo == sinal)
            assert tem >= pede - 1e-9 and tem >= 2 * dm.area_barra(cam.bitola) - 1e-9, (d, sinal, tem, pede)
    assert any("D-1142" in a for a in lp.avisos)


def _encostados(doc):
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import ferro_desenho as fd
    mm = doc.escala / 1000.0
    caixas = []
    for o in doc.objetos:
        if o.anotacao is not None and o.anotacao.tipo == "Texto":
            q = ld._caixa_texto(o.anotacao, mm, False)
            caixas.append((o.anotacao.texto, min(c[0] for c in q), min(c[1] for c in q), max(c[0] for c in q),
                           max(c[1] for c in q)))
        if o.ferro is None or o.ferro.so_relacao:
            continue
        for t in fd.representacao(o.ferro, doc.escala, formato=fd.FORMATO_LAJE).textos:
            q = ld._caixa_texto(t, mm, True)
            caixas.append((t.texto, min(c[0] for c in q), min(c[1] for c in q), max(c[0] for c in q),
                           max(c[1] for c in q)))
    return [(a[0], b[0]) for i, a in enumerate(caixas) for b in caixas[i + 1:]
            if a[1] < b[3] and b[1] < a[3] and a[2] < b[4] and b[2] < a[4]]


@pytest.mark.parametrize("face", [dm.SUPERIOR, dm.INFERIOR])
def test_ct25d_nenhum_texto_encostado(ct25d, face):
    """O limite da L.7c5: com o furo, as chamadas dos cantos encostavam nas dos negativos cortados. Nas duas plantas
    do CT-25d nenhum texto (chamadas, larguras, comprimentos, títulos da fôrma) toca outro."""
    from estructo.aplicacoes import laje_desenho as ld
    _proj, ed, cob, res = ct25d
    doc = ld.documento(ed, cob, list(res.lajes.values()), face)
    assert _encostados(doc) == []
