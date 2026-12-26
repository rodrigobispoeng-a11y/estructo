"""SE.4d (D-2852): o reforço em volta dos furos do radier. Contas à mão em cada teste (NBR 6118:2023, 13.2.5.2, 17.4.2.2 e 20.2)."""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

from estructo.fundacoes import radier as ra
from estructo.fundacoes import radier_armacao as rar
from estructo.fundacoes import radier_furos as rf
from estructo.lajes.dimensionamento import ParametrosLaje

A16 = math.pi * 1.6 ** 2 / 4.0
PAR = ParametrosLaje(fck=30.0, cobrimento=0.03, bitolas=ra.BITOLAS)


def _ret(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _laje(*furos, h=0.60):
    return SimpleNamespace(contorno=_ret(0.0, 0.0, 10.0, 8.0), furos=list(furos), espessura=h)


def _malha(direcao="x", bitola=16.0, s=0.20):
    return ra.Malha(ra.INFERIOR, direcao, d=0.56, as_min=9.0, bitola=bitola, espacamento=s, m_resistente=200.0)


def _momento(s, t, quantidade, zona, furos, bitola=16.0, esp=0.20, ganchos=(False, False)):
    return ra.Reforco(ra.INFERIOR, "x", s, t, 300.0, 15.0, bitola, esp, quantidade, ganchos, zona=zona, furos=tuple(rf.caixa(f) for f in furos))


def test_furo_no_meio_a_mao():
    """Radier 10 × 8 m, ø 16 c/20, c = 3 cm: 7,94 m / 0,20 → 41 barras em x a 19,85 cm, y = 0,03 + 0,1985·k. Furo de y = 3 a 4: as de 2,97 a 4,03 são k
    = 15 a 20, seis barras, 6 × 2,011 = 12,06 cm². De cada lado 6,03 cm² = 3 ø 16, uma por vão da malha (2 × 20 + 1,6 = 41,6 cm ≤ h = 60).
    Comprimento: al = d = 56 cm e ℓb = 53,4 cm (acima dos 50 do critério): 1,20 + 2 × (0,56 + 0,534) = 3,388 m, reta. A primeira barra encosta no
    cobrimento da face: de y = 2,97 para baixo e de 4,03 para cima."""
    baixo, cima = rf.reforcar(_laje(_ret(4.0, 3.0, 5.2, 4.0)), [_malha()], [], PAR, 0.50)
    for z in (baixo, cima):
        assert z.interrompida == pytest.approx(6 * A16) and z.as_total == pytest.approx(3 * A16)
        assert (z.bitola, z.quantidade, z.espacamento, z.ganchos) == (16.0, 3, 0.20, (False, False))
        assert z.comprimento == pytest.approx(3.388, abs=0.003)
        assert sum(z.s) / 2.0 == pytest.approx(4.6)
    assert baixo.t == pytest.approx((2.97 - 0.416, 2.97)) and cima.t == pytest.approx((4.03, 4.03 + 0.416))
    # critério de 80 cm além da face: 1,20 + 2 × (0,56 + 0,80)
    assert rf.reforcar(_laje(_ret(4.0, 3.0, 5.2, 4.0)), [_malha()], [], PAR, 0.80)[0].comprimento == pytest.approx(3.92)


def test_furo_grande_junta_as_barras():
    """Furo de y = 2 a 6 (4 m): de 1,97 a 6,03, k = 10 a 30, 21 barras = 42,2 cm², 21,1 de cada lado: 11 ø 16. Uma por vão tomaria 2 m e duas, 1 m, acima
    de h = 60 cm; três por vão deixam 20/4 − 1,6 = 3,4 cm livres e ocupam 10 × 6,67 + 1,6 = 68 cm. Com ø 20, 21,1/3,14 → 7 barras: a duas por
    vão, 6 × 10 + 2 = 62 cm; a três, 20/4 − 2 = 3 cm livres e 6 × 6,67 + 2 = 42 cm: serve."""
    z = rf.reforcar(_laje(_ret(4.0, 2.0, 5.0, 6.0)), [_malha()], [], PAR, 0.50)[0]
    assert (z.bitola, z.quantidade) == (20.0, 7) and z.espacamento == pytest.approx(0.20 / 3.0)
    assert z.as_adotada >= z.as_total == pytest.approx(21 * A16 / 2.0)


def test_barra_do_reforco_cortada_tambem_e_reposta():
    """Além das 6 barras da malha, 5 ø 16 de um reforço de momento entre y = 3 e 4 (3,1; 3,3; ... 3,9), todas no furo: 11 × 2,011 = 22,1 cm²."""
    furo = _ret(4.0, 3.0, 5.2, 4.0)
    r = _momento((2.0, 8.0), (3.0, 4.0), 5, (3.0, 7.0), [furo])
    zs = rf.reforcar(_laje(furo), [_malha()], [r], PAR, 0.50)
    assert [z.interrompida for z in zs] == pytest.approx([11 * A16] * 2)
    # as cinco viram dois trechos, até a face do furo menos o cobrimento, com gancho nela
    esq, dir_ = rf.partes(r, 0.03)
    assert esq.s == pytest.approx((2.0, 3.97)) and dir_.s == pytest.approx((5.23, 8.0))
    assert (esq.quantidade, dir_.quantidade, esq.ganchos, dir_.ganchos) == (5, 5, (False, True), (True, False))


def test_reforco_maior_que_o_furo_fica_inteiro_dos_lados():
    """Reforço de y = 2 a 5 a cada 20 cm (2,1 a 4,9, 15 barras) e furo de 3 a 4: cortadas as de 2,97 a 4,03 (3,1 a 3,9), cinco; as cinco de cada
    lado seguem inteiras. O trecho fora da zona do momento (s < 4,5) só ancorava e sai."""
    r = _momento((3.0, 8.0), (2.0, 5.0), 15, (4.5, 7.0), [_ret(4.2, 3.0, 5.2, 4.0)])
    ps = rf.partes(r, 0.03)
    assert [(p.quantidade, p.s) for p in ps] == [(5, (3.0, 8.0)), (5, (pytest.approx(5.23), 8.0)), (5, (3.0, 8.0))]


def test_furo_junto_da_borda_leva_tudo_para_o_outro_lado():
    """Furo de y = 0,10 a 1,10: até a borda sobram 10 − 2·3 = 4 cm, e duas barras não cabem. De 0,07 a 1,13 são k = 1 a 5, cinco barras: 10,05 cm² de
    cima, 5 ø 16, em 2 por vão (4 × 10 + 1,6 = 41,6 cm). Em y, as barras chegam à borda antes de d + ℓb: gancho embaixo."""
    furo = _ret(4.0, 0.10, 5.2, 1.10)
    (z,) = rf.reforcar(_laje(furo), [_malha()], [], PAR, 0.50)
    assert z.lado == 1.0 and z.quantidade == 5 and z.espacamento == pytest.approx(0.10) and z.t[0] == pytest.approx(1.13)
    ys = rf.reforcar(_laje(furo), [_malha("y")], [], PAR, 0.50)
    assert [z.ganchos for z in ys] == [(True, False)] * 2 and all(z.s[0] == pytest.approx(0.03) for z in ys)
    # aberto na borda: as mesmas regras, e nenhuma barra no ar
    zs = rf.reforcar(_laje(_ret(4.0, -0.5, 5.2, 1.0)), [_malha("x"), _malha("y")], [], PAR, 0.50)
    assert [(z.direcao, z.lado) for z in zs] == [("x", 1.0), ("y", -1.0), ("y", 1.0)] and all(z.s[0] >= 0.03 - 1e-9 and z.t[0] >= 0.03 for z in zs)


def test_furos_proximos_contam_como_um():
    """Dois furos de 0,8 m a 25 cm um do outro (< 60 cm): em x um conjunto só, de x = 4 a 5,85, e as barras passam pelos dois. A 1,50 m, cada um tem o seu."""
    perto = rf.reforcar(_laje(_ret(4.0, 3.0, 4.8, 4.0), _ret(5.05, 3.0, 5.85, 4.0)), [_malha()], [], PAR, 0.50)
    assert len(perto) == 2 and perto[0].furo == (4.0, 3.0, 5.85, 4.0) and perto[0].comprimento == pytest.approx(1.85 + 2 * 1.094, abs=0.003)
    longe = rf.reforcar(_laje(_ret(2.0, 3.0, 2.8, 4.0), _ret(4.3, 3.0, 5.1, 4.0)), [_malha()], [], PAR, 0.50)
    assert len(longe) == 4 and len({z.furo for z in longe}) == 2


def test_barras_de_dois_furos_na_mesma_faixa():
    """Dois furos de 1 m a 70 cm (> 60): 3 ø 16 a cada 20 cm de cada um passam juntas entre eles: por vão, 20/3 − 1,6 = 5,1 cm livres, cabem. Com 4 m
    cada, 7 ø 20 de três em três por vão deixariam (20 − 1,6 − 6 × 2)/7 = 0,9 cm: os furos passam a contar como um, de x = 4 a 6,7."""
    pequenos = rf.reforcar(_laje(_ret(4.0, 3.0, 5.0, 4.0), _ret(5.7, 3.0, 6.7, 4.0)), [_malha()], [], PAR, 0.50)
    assert len({z.furo for z in pequenos}) == 2 and [z.quantidade for z in pequenos] == [3] * 4
    altos = rf.reforcar(_laje(_ret(4.0, 2.0, 5.0, 6.0), _ret(5.7, 2.0, 6.7, 6.0)), [_malha()], [], PAR, 0.50)
    assert [(z.furo, z.bitola, z.quantidade) for z in altos] == [((4.0, 2.0, 6.7, 6.0), 20.0, 7)] * 2


def test_furo_redondo_pequeno_corta_pelo_retangulo_em_volta():
    """Poço ø 80 com centro em (5; 4): y = 3,6 a 4,4, cortadas de 3,57 a 4,43 (k = 18 a 22), cinco barras: 10,05 cm²; todas param em x = 4,6 − 0,03 e
    5,4 + 0,03: retos de 4,54 m. De cada lado 5,03 cm² = 3 ø 16."""
    furo = [(5.0 + 0.4 * math.cos(math.pi * k / 12), 4.0 + 0.4 * math.sin(math.pi * k / 12)) for k in range(24)]
    zs = rf.reforcar(_laje(furo), [_malha()], [], PAR, 0.50)
    assert [z.interrompida for z in zs] == pytest.approx([5 * A16] * 2) and [z.quantidade for z in zs] == [3, 3]
    pos, _avisos = rar.posicoes([_malha()], [], [_ret(0.0, 0.0, 10.0, 8.0), furo], 0.60, PAR, furos=[furo])
    assert {p.trechos[1]: sum(f.quantidade for f in p.faixas) for p in pos} == {454: 10, 994: 36}


def test_sem_lugar_dos_dois_lados_avisa():
    """Furo de y = 0,1 a 7,9 num radier de 8 m: nenhum lado tem concreto para as barras."""
    (z,) = rf.reforcar(_laje(_ret(4.0, 0.1, 5.0, 7.9)), [_malha()], [], PAR, 0.50)
    assert z.quantidade == 0 and "não cabe" in z.avisos[0]


def test_malha_cortada_a_um_cobrimento_do_furo():
    """O furo de y = 3 a 4,01: a barra em y = 0,03 + 0,1985 × 20 = 4,00 atravessa; a de k = 15 (3,0075) também; a face de cima em 3,985 deixa a de 4,00
    a 1,5 cm dela, menos que o cobrimento: cortada. Seis barras cortadas nos dois casos, e as demais inteiras.
    Retos: 4,00 − 2 × 0,03 = 3,94; 10 − 5,2 − 0,06 = 4,74; 9,94 m."""
    for y1 in (4.01, 3.985):
        furo = _ret(4.0, 3.0, 5.2, y1)
        contornos = [_ret(0.0, 0.0, 10.0, 8.0), furo]
        pos, avisos = rar.posicoes([_malha()], [], contornos, 0.60, PAR, furos=[furo])
        assert avisos == []
        por = {p.trechos[1]: sum(f.quantidade for f in p.faixas) for p in pos}
        assert por == {394: 6, 474: 6, 994: 35}


def test_reforco_de_momento_cruza_o_furo_sem_recusar():
    """Antes, a zona de momento cortada por um furo reprovava o radier («detalhe à parte»)."""
    furo = _ret(4.5, 3.4, 5.1, 4.0)
    linhas = [ra.Trecho("x", 0.25 + 0.5 * k, 0.5 * i, 0.5 * i + 0.5, 0.5, {ra.INFERIOR: 500.0 if 5 <= k <= 9 and 6 <= i <= 13 else 20.0, ra.SUPERIOR: 0.0})
              for k in range(16) for i in range(20)]
    laje = _laje(furo)
    malhas, reforcos = ra.armar(linhas, laje, PAR)
    cortados = [r for r in reforcos if r.furos]
    assert cortados and not any(r.avisos for r in reforcos)
    zs = rf.reforcar(laje, malhas, reforcos, PAR, 0.50)
    pos, _avisos = rar.posicoes(malhas, reforcos, [laje.contorno, furo], 0.60, PAR, furos=[furo], dos_furos=zs)
    papeis = {p.papel for p in pos}
    assert rar.REFORCO_DO_FURO in papeis
    # nenhuma barra dentro do furo
    for p in pos:
        for f in p.faixas:
            (xa, ya), (xb, yb) = f.eixo
            assert not any(4.5 < xa + k * (xb - xa) / 200 < 5.1 and 3.4 < ya + k * (yb - ya) / 200 < 4.0 for k in range(201))


def test_planta_com_furos_sem_textos_encostados():
    """SE.4e: planta 1:50 com três furos. Entre dois textos sobra folga (0,8 mm no papel, metade em cada um) e quase nenhum é cortado por linha
    (eram 9 encontros entre textos e 20 cortes na face inferior, 7 e 14 na superior)."""
    import numpy as np

    from estructo.aplicacoes import laje_desenho as ld
    from estructo.aplicacoes import radier_desenho as rd
    from tools.bench import capturar_radier as cap
    proj = cap.projeto(0.8, 1.0, furos=True)
    ed = proj.edificios[0]
    r = ra.do_edificio(proj, ed)[0]
    for face in ra.FACES:
        e = rd._Encontros(rd.planta(ed, ed.pavimentos[0], r, face).objetos, 50)
        linhas = np.concatenate([g[0] for g in e.prontas.values()])
        textos = np.concatenate([g[1] for g in e.prontas.values()] + [e.nomes])
        folgados = textos + np.array([-1.0, -1.0, 1.0, 1.0]) * 0.4 * e.mm
        assert not np.triu(ld._toques_matriz(folgados, folgados), 1).any()
        assert int(ld._cortes_matriz(linhas, textos).sum()) <= 4
