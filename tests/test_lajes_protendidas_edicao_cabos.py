"""LP.5b: edição dos cabos em planta das lajes protendidas (inserir cabo avulso, pontos, ancoragem intermediária,
desvio em furos e pilares, interferências e cabos cruzando nas 2 direções). Oráculos à mão pela NBR 6118:2023,
20.3.2.3 a 20.3.2.6."""
from __future__ import annotations

import math

import pytest

from estructo.lajes import edicao_cabos as ec
from estructo.modelo import protensao_lajes as pl


def _cabo(pontos, **k):
    base = dict(nome="Cabo 5", numero=5, pontos=[tuple(p) for p in pontos], cordoalhas=2, bitola=12.7)
    base.update(k)
    return pl.CaboLaje(**base)


# --- alinhamento -----------------------------------------------------------------------------------------------------
def test_inserir_e_remover_ponto_e_grip():
    c = _cabo([(0, 0), (10, 0)])
    campos = ec.com_ponto_inserido(c, (4.0, 0.3))                     # pé da perpendicular: (4, 0)
    assert campos["pontos"] == [(0, 0), (4.0, 0.0), (10, 0)] and campos["alinhamento_editado"]
    assert ec.com_ponto_inserido(c, (0.0, 0.2)) == {}                 # na ponta: nada
    c.pontos = campos["pontos"]
    c.pontos = ec.com_vertice_movido(c, 1, (4.0, 0.5))["pontos"]
    assert c.pontos[1] == (4.0, 0.5)
    assert ec.sem_ponto(c, (3.9, 0.4))["pontos"] == [(0, 0), (10, 0)]
    assert ec.sem_ponto(_cabo([(0, 0), (10, 0)]), (5, 0)) == {}        # só as pontas: fica


def test_ancoragem_intermediaria():
    c = _cabo([(0, 0), (20, 0)])
    assert ec.com_intermediaria(c, (8.0, 0.4)) == {"intermediarias": [8.0]}
    assert ec.com_intermediaria(c, (0.1, 0.0)) == {}                  # colada na ponta
    c.intermediarias = [8.0, 14.0]
    assert ec.com_intermediaria(c, (8.2, 0.0)) == {}                  # colada noutra
    assert ec.sem_intermediaria(c, (13.0, 0.0)) == {"intermediarias": [8.0]}
    assert "Interm 2" in pl.dica_do_cabo(c)


def test_cabo_avulso_com_os_dados_do_proximo():
    modelo = pl.CaboLaje(cordoalhas=4, bitola=15.2, forca_p0=300.0)
    c = ec.cabo_avulso([(1.0, 1.0), (1.2, 9.0), (1.0, 15.0)], modelo, 9)
    assert c.rpu_id == "" and c.numero == 9 and c.nome == "Cabo 9" and c.direcao == "Secundária"
    assert c.cordoalhas == 4 and c.bitola == 15.2 and c.forca_p0 == 300.0 and c.id != modelo.id
    assert "Avulso" in pl.dica_do_cabo(c)
    assert not pl.validar_cabo(c, "c")


# --- desvio (20.3.2.4, 20.3.2.5) -------------------------------------------------------------------------------------
def _furo(x0, y0, x1, y1, tipo="furo", nome="F1"):
    return ec.Obstaculo(tipo, nome, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])


def test_desvio_de_um_cabo_no_furo_a_mao():
    """Cabo reto em y = 0, de 0 a 20 m, 2 cordoalhas Ø12,7 (meia largura do feixe = 2·(12,7 + 3)/2 = 15,7 mm). Furo de
    x 9 a 11 e y −0,30 a +0,10: o centro do furo (y = −0,10) fica abaixo do cabo, então ele sai para cima.
    À mão: eixo final = 0,10 + 0,075 (20.3.2.4) + 0,0157 = 0,1907 m; d = 0,1907. Patamar de 9 − 0,075 = 8,925 a
    11,075; transições de d/0,10 = 1,907 m (corda 1/10, 20.3.2.5): começa em 7,018 e termina em 12,982; no meio da
    transição (ξ = 1/2) a parábola dá d/2."""
    c = _cabo([(0, 0), (20, 0)])
    d = ec.desviar([c], [_furo(9, -0.30, 11, 0.10)])
    assert not d.avisos
    pts = d.campos[c.id]["pontos"]
    assert pts[0] == (0, 0) and pts[-1] == (20, 0)
    dd = 0.10 + 0.075 + 0.0157
    assert max(y for _x, y in pts) == pytest.approx(dd, abs=1e-4)
    assert min(x for x, y in pts if y > 1e-6) > 7.018 - 1e-3
    assert max(x for x, y in pts if y > 1e-6) < 12.982 + 1e-3
    import numpy as np
    assert float(np.interp(7.018 + 1.907 / 2, [x for x, _ in pts], [y for _, y in pts])) == pytest.approx(dd / 2, abs=3e-4)
    # corda de cada transição: d / Lt = 1/10
    assert dd / (8.925 - 7.018) == pytest.approx(0.10, abs=1e-3)


def test_cabos_do_feixe_se_empilham_a_5_cm():
    """3 cabos a 0,20 m (y = −0,20, 0, +0,20) e um furo de y −0,05 a +0,25 (centro +0,10) entre x 9 e 11. Os cabos 0 e
    +0,20 batem no furo: o de y = 0 fica abaixo do centro e vai para baixo; o de +0,20 sobe. À mão (meia largura
    0,0157 m, 20.3.2.4 e 20.3.2.5):
    - para cima: +0,25 + 0,075 + 0,0157 = 0,3407;
    - para baixo: −0,05 − 0,075 − 0,0157 = −0,1407 para o de y = 0; o de −0,20 já está a 0,20 − 0,1407 = 0,0593 m
      do outro eixo, e precisa de 2·0,0157 + 0,05 = 0,0814: desce para −0,1407 − 0,0814 = −0,2221."""
    cabos = [_cabo([(0, y), (20, y)], id=f"c{i}", rpu_id="r", indice=i) for i, y in enumerate((-0.20, 0.0, 0.20))]
    d = ec.desviar(cabos, [_furo(9, -0.05, 11, 0.25)])
    ext = {k: (min(y for _x, y in v["pontos"]), max(y for _x, y in v["pontos"])) for k, v in d.campos.items()}
    assert ext["c2"][1] == pytest.approx(0.3407, abs=1e-4)
    assert ext["c1"][0] == pytest.approx(-0.1407, abs=1e-4)
    assert ext["c0"][0] == pytest.approx(-0.2221, abs=1e-4)


def test_pilar_deixa_dois_cabos_por_dentro():
    """Pilar 40×40 centrado em (10, 0); 4 cabos a y = −0,15, −0,05, +0,05, +0,15, todos dentro do pilar. Pela 20.3.2.6
    os dois mais perto do centro (±0,05) passam por dentro; os de ±0,15 desviam para fora: 0,20 + 0,075 + 0,0157 =
    0,2907 m do centro."""
    cabos = [_cabo([(0, y), (20, y)], id=f"c{i}", rpu_id="r", indice=i)
             for i, y in enumerate((-0.15, -0.05, 0.05, 0.15))]
    d = ec.desviar(cabos, [_furo(9.8, -0.2, 10.2, 0.2, tipo="pilar", nome="P1")])
    assert set(d.campos) == {"c0", "c3"}
    assert max(y for _x, y in d.campos["c3"]["pontos"]) == pytest.approx(0.2907, abs=1e-4)
    assert min(y for _x, y in d.campos["c0"]["pontos"]) == pytest.approx(-0.2907, abs=1e-4)
    assert set(ec.desviar(cabos, [_furo(9.8, -0.2, 10.2, 0.2, tipo="pilar")], cabos_no_pilar=0).campos) == \
        {"c0", "c1", "c2", "c3"}
    # só um cabo atravessa um pilar estreito (y −0,06 a −0,04): ele fica, e o aviso cita a 20.3.2.6
    d = ec.desviar(cabos, [_furo(9.9, -0.06, 10.1, -0.04, tipo="pilar", nome="P2")])
    assert "c1" not in d.campos and any("20.3.2.6" in a and "P2" in a for a in d.avisos)


def test_desvio_que_nao_cabe_antes_da_ponta_avisa():
    c = _cabo([(0, 0), (4, 0)])
    d = ec.desviar([c], [_furo(0.5, -0.5, 1.0, 0.1)])           # d ≈ 0,1907 → transição 1,9 m antes de x = 0,425
    assert any("não cabe" in a for a in d.avisos)
    assert d.campos[c.id]["pontos"][0][0] == pytest.approx(0.0)


# --- interferência e 2 direções ----------------------------------------------------------------------------------------
def test_cruzamento_nas_duas_direcoes_com_alturas():
    """Cabo x (y = 5, de 0 a 10) com altura 15 cm no meio e cabo y (x = 5, de 0 a 10) com altura 14 cm: diferença 1 cm,
    menor que a soma dos raios com a capa (2·(1,27/2 + 0,15) = 1,57 cm): interferência. Com 17 cm: 2 cm ≥ 1,57: só
    cruzamento."""
    cx = _cabo([(0, 5), (10, 5)], id="x", alturas=[(0.0, 15.0), (1.0, 15.0)])
    cy = _cabo([(5, 0), (5, 10)], id="y", nome="Cabo 7", direcao="Secundária", alturas=[(0.0, 14.0), (1.0, 14.0)])
    (i,) = ec.interferencias([cx, cy])
    assert i.tipo == ec.INTERFERENCIA and i.ponto == pytest.approx((5.0, 5.0)) and i.alturas == (15.0, 14.0)
    cy.alturas = [(0.0, 17.0), (1.0, 17.0)]
    (i,) = ec.interferencias([cx, cy])
    assert i.tipo == ec.CRUZAMENTO
    cy.alturas = []
    assert ec.interferencias([cx, cy])[0].tipo == ec.SEM_ALTURA


def test_altura_interpolada_pela_fracao_do_comprimento():
    c = _cabo([(0, 0), (10, 0)], alturas=[(0.0, 10.0), (0.5, 4.0), (1.0, 16.0)])
    assert ec.altura_em(c, 0.25) == pytest.approx(7.0) and ec.altura_em(c, 0.75) == pytest.approx(10.0)


def test_sobreposicao_na_mesma_direcao():
    """Dois feixes paralelos a 8 cm de eixo: livre = 0,08 − 2·0,0157 = 4,86 cm < 5 cm (20.3.2.3): sobreposição.
    A 9 cm: 5,86 cm, sem aviso."""
    a = _cabo([(0, 0), (10, 0)], id="a")
    b = _cabo([(0, 0.08), (10, 0.08)], id="b", nome="Cabo 6")
    (i,) = ec.interferencias([a, b])
    assert i.tipo == ec.SOBREPOSICAO and "4.9 cm" in i.texto
    b.pontos = [(0, 0.09), (10, 0.09)]
    assert ec.interferencias([a, b]) == []


def test_consistencia_acusa_interferencia_e_ignora_linha_editada():
    from estructo.modelo import Pavimento
    r = pl.RegiaoProtensaoUniforme(nome="RPU 5", pontos=[(0.0, 0.0), (20.0, 0.0)], largura=2.0, numero_cabos=2)
    cabos = pl.cabos_da_rpu(r, 2)
    pav = Pavimento(nome="P")
    pav.rpus, pav.cabos_laje = [r], cabos
    assert pl.consistencia_dos_cabos(pav) == []
    cabos[0].pontos = [cabos[0].pontos[0], (10.0, cabos[0].pontos[0][1] + 0.3), cabos[0].pontos[1]]
    assert pl.consistencia_dos_cabos(pav)                       # linha mudou sem marca: «Gerar todos»
    cabos[0].alinhamento_editado = True
    assert pl.consistencia_dos_cabos(pav) == []
    cabos[1].pontos = [(0.0, cabos[0].pontos[0][1] + 0.03), (20.0, cabos[0].pontos[0][1] + 0.03)]
    cabos[1].alinhamento_editado = True
    assert any("20.3.2.3" in m for _g, _i, m in pl.consistencia_dos_cabos(pav))


def test_arquivo_guarda_intermediarias_e_alturas():
    from estructo.modelo import arquivo_provisorio as ap
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    pav = proj.edificios[0].pavimentos[0]
    c = _cabo([(0, 0), (10, 0)], intermediarias=[4.0], alturas=[(0.0, 10.0), (1.0, 12.0)], alinhamento_editado=True)
    pav.cabos_laje = [c]
    lido = ap.de_dicionario(ap.para_dicionario(proj)).edificios[0].pavimentos[0].cabos_laje[0]
    assert lido.intermediarias == [4.0] and lido.alturas == [(0.0, 10.0), (1.0, 12.0)] and lido.alinhamento_editado
    assert math.isclose(pl.comprimento_do_cabo(lido), 10.0)
