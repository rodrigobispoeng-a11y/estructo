"""BP.2a: U próprio de mesas paralelas (UPE) e o de inclinação da DIN (UPN), contra as tabelas publicadas: UPN e torção, ArcelorMittal
(Orange Book); centroide da UPN, amesweb.info; UPE, STAD."""
from __future__ import annotations

import math

import pytest

from estructo.aco import biblioteca as bb
from estructo.aco import secoes as sc
from estructo.modelo import perfis_metalicos as pf

# h, b, tw, tf, raio | área cm², Ix, Iy cm⁴, Wy cm³
UPE = {
    100: ((100, 55, 4.5, 7.5, 10), (12.5, 207, 38, 10.6)), 200: ((200, 80, 6, 11, 13), (29.0, 1909, 187, 34.4)),
    300: ((300, 100, 9.5, 15, 15), (56.6, 7823, 538, 75.6)), 400: ((400, 115, 13.5, 18, 18), (91.9, 20980, 1045, 122.6)),
}
# h, b, tw, tf | área cm², Ix, Iy cm⁴, centroide cm
UPN = {
    80: ((80, 45, 6, 8), (11.0, 106, 19.4, 1.45)), 100: ((100, 50, 6, 8.5), (13.5, 206, 29.3, 1.55)),
    200: ((200, 75, 8.5, 11.5), (32.2, 1910, 148, 2.01)), 300: ((300, 100, 10, 16), (58.8, 8030, 495, 2.70)),
    320: ((320, 100, 14, 17.5), (75.8, 10870, 597, 2.60)), 400: ((400, 110, 14, 18), (91.5, 20350, 846, 2.65)),
}
# Zx, Zy cm³, J cm⁴, Cw cm⁶ e a distância do centro de cisalhamento ao eixo da alma, cm. O Zy da UPE 400 publicado (191) não fecha com as
# medidas, que dão 221: ficou fora.
PLASTICO_E_TORCAO = {
    ("UPN", 100): (49.0, 16.2, 2.81, 410, 1.68), ("UPN", 200): (228, 51.8, 11.9, 9070, 2.36), ("UPN", 300): (632, 130, 37.4, 69100, 3.21),
    ("UPN", 400): (1240, 190, 81.6, 221000, 3.16), ("UPE", 200): (220, 63.3, 8.89, 11000, 3.05), ("UPE", 300): (613, 137, 31.5, 72700, 3.53),
    ("UPE", 400): (1260, None, 79.1, 259000, 3.67),
}


def _definicao(serie: str, h: int) -> bb.PerfilProprio:
    medidas = (UPE if serie == "UPE" else UPN)[h][0]
    return bb.PerfilProprio(f"{serie} {h}", bb.U_LAMINADO, mesa=serie, **dict(zip(("h", "b", "tw", "tf", "raio"), map(float, medidas))))


@pytest.mark.parametrize("h", UPE)
def test_upe_contra_a_tabela(h):
    s = sc.de_perfil(bb.perfil(_definicao("UPE", h)))
    assert (s.area * 1e4, s.ix * 1e8, s.iy * 1e8, s.wy * 1e6) == pytest.approx(UPE[h][1], rel=0.007)


@pytest.mark.parametrize("h", UPN)
def test_upn_contra_a_tabela(h):
    s = sc.de_perfil(bb.perfil(_definicao("UPN", h)))
    assert (s.area * 1e4, s.ix * 1e8, s.iy * 1e8, s.xg * 100) == pytest.approx(UPN[h][1], rel=0.011)


@pytest.mark.parametrize("chave", PLASTICO_E_TORCAO)
def test_modulos_plasticos_e_torcao_contra_a_tabela(chave):
    """J sai até 8 % abaixo do publicado, que conta os raios; Cw e o centro de cisalhamento são os da linha média (D-3571)."""
    zx, zy, j, cw, centro = PLASTICO_E_TORCAO[chave]
    s = sc.de_perfil(bb.perfil(_definicao(*chave)))
    assert s.zx * 1e6 == pytest.approx(zx, rel=0.005)
    assert zy is None or s.zy * 1e6 == pytest.approx(zy, rel=0.018)
    assert 0.915 < s.j * 1e8 / j < 1
    assert 0.99 < s.cw * 1e12 / cw < 1.055
    assert (s.tw / 2 - s.xg - s.x0) * 100 == pytest.approx(centro, rel=0.056)


def test_modulo_plastico_do_retangulo_e_do_l():
    ret = [(0, 0), (4, 0), (4, 10), (0, 10)]
    assert sc._plastico_do_contorno(ret) == pytest.approx(10 * 4 ** 2 / 4)
    # L de 10 × 1 embaixo e 1 × 9 em cima: área 19, linha em x = 1 + 0,5/1; o que falta sai de cada lado, à mão
    ele = [(0, 0), (10, 0), (10, 1), (1, 1), (1, 10), (0, 10)]
    linha = 0.95                                             # 10 · x = 9,5
    esperado = 10 * linha ** 2 / 2 + 10 * 0.05 ** 2 / 2 + 9 * (5.5 - linha)
    assert sc._plastico_do_contorno(ele) == pytest.approx(esperado)


def test_a_face_de_dentro_da_mesa_tem_a_inclinacao_e_a_espessura_da_norma():
    upn, alta, upe = (bb.perfil(_definicao(*c)) for c in (("UPN", 200), ("UPN", 400), ("UPE", 200)))
    assert [pf.inclinacao_da_mesa(p) for p in (upn, alta, upe)] == [0.08, 0.05, 0]
    assert pf.espessura_da_mesa(upn, 0.0375) == pytest.approx(0.0115)                 # metade da largura
    assert pf.espessura_da_mesa(alta, (0.110 + 0.014) / 2) == pytest.approx(0.018)    # meio do trecho livre
    assert pf.espessura_da_mesa(upn, 0.0085) - pf.espessura_da_mesa(upn, 0.075) == pytest.approx(0.08 * 0.0665)
    assert pf.raios(upn) == pytest.approx((0.0115, 0.00575)) and pf.raios(upe) == (0.013, 0)
    assert pf.distancia_k(upe) == pytest.approx(0.011 + 0.013)
    # a ponta da mesa da UPE é viva: as duas quinas dela viram linha no 3D
    ponta = [k for k, (x, _y) in enumerate(pf.contorno(upe)) if abs(x - 0.04) < 1e-9]
    assert len(ponta) == 4 and set(ponta) <= pf.geratrizes(upe)


def test_mesa_no_arquivo_na_copia_e_no_ifc():
    import ifcopenshell

    from estructo.bim.exportar_ifc import _perfil_do_catalogo
    b = bb.Biblioteca()
    for c in (("UPN", 200), ("UPE", 200)):
        bb.guardar_perfil(b, _definicao(*c))
    try:
        bb.usar(bb.copia(b))
        assert bb.do_escritorio().perfis == b.perfis
        assert bb.de_catalogo(pf.perfil("UPE 200"), "Cópia").mesa == "UPE"
        f = ifcopenshell.file(schema="IFC4")
        for nome in ("UPN 200", "UPE 200"):
            _perfil_do_catalogo(f, nome, {}, {})
        assert [math.tan(u.FlangeSlope) for u in f.by_type("IfcUShapeProfileDef")] == pytest.approx([0.08, 0])
    finally:
        bb.usar(bb.Biblioteca())


@pytest.mark.parametrize(("serie", "h"), [("UPN", 200), ("UPN", 400), ("UPE", 200), ("UPE", 400)])
def test_a_malha_de_elementos_finitos_segue_a_mesa(serie, h):
    """A seção da malha contra a tabela publicada; o centro de cisalhamento é o publicado, do eixo da alma."""
    from estructo.aco import perfil_malha as pm
    d = _definicao(serie, h)
    b = bb.Biblioteca()
    bb.guardar_perfil(b, d)
    try:
        bb.usar(b)
        c = pm.contorno(sc.de_perfil(pf.perfil(d.nome)))
        m = pm.gerar(c, 2.0)
        a = m.larguras * m.t
        p, q = m.sec[m.tiras[:, 0]], m.sec[m.tiras[:, 1]]
        iy, ix = (a[:, None] * (((p + q) / 2 - pm.centroide(m)) ** 2 + (q - p) ** 2 / 12)).sum(axis=0)
        publicado = (UPE if serie == "UPE" else UPN)[h][1]
        assert (a.sum() * 1e4, ix * 1e8, iy * 1e8) == pytest.approx(publicado[:3], rel=0.045)
        assert -pm.centro_de_cisalhamento(c)[0] * 100 == pytest.approx(PLASTICO_E_TORCAO[serie, h][4], rel=0.056)
        raiz, ponta = c.chapas[1].t + c.chapas[1].afina / 2, c.chapas[1].t - c.chapas[1].afina / 2
        assert ponta == pytest.approx(pf.espessura_da_mesa(pf.perfil(d.nome), d.b / 1000))
        assert raiz == pytest.approx(pf.espessura_da_mesa(pf.perfil(d.nome), d.tw / 2000))
    finally:
        bb.usar(bb.Biblioteca())


def _com_o_proprio(d: bb.PerfilProprio):
    """O catálogo com só este perfil próprio; quem chama devolve o vazio no fim."""
    pf.definir_proprios([bb.perfil(d)])


@pytest.mark.parametrize("serie,h,inclinacao", [("UPE", 200, 0.0), ("UPN", 200, 0.08), ("UPN", 400, 0.05)])
def test_curvas_da_ligacao_e_encosto_da_tesoura_seguem_a_mesa(serie, h, inclinacao):
    """O que a main trouxe com o U de 1/6. Encosto na mão: UPN 200, tf = 11,5 em b/2 = 37,5 mm; o raio, igual a tf, acaba a 20 mm da face de
    fora: 11,5 + 0,08 × 17,5 = 12,9 mm."""
    from estructo.aco import concordancia
    from estructo.modelo import trelicas_cobertura as tc
    try:
        _com_o_proprio(d := _definicao(serie, h))
        assert concordancia.da_secao(sc.secao(d.nome)).inclina == inclinacao
        if serie == "UPE":
            assert tc._mesa_no_raio(pf.perfil(d.nome)) == pytest.approx(11.0)
        elif h == 200:
            assert tc._mesa_no_raio(pf.perfil(d.nome)) == pytest.approx(12.9)
    finally:
        pf.definir_proprios(())


def test_com_perfil_proprio_o_catalogo_ainda_acha_a_altura_variavel():
    try:
        _com_o_proprio(_definicao("UPE", 200))
        assert "IV 300/600 × 200 × 8 × 12,5" in pf.catalogo() and "UPE 200" in pf.catalogo()
        assert pf.perfil("IV 300/600 × 200 × 8 × 12,5").alturas == (300.0, 600.0)
    finally:
        pf.definir_proprios(())


def test_arquivo_antigo_sem_a_mesa_continua_no_padrao_americano():
    [d] = bb.ler_perfis([{"nome": "U 200", "tipo": bb.U_LAMINADO, "h": 203.2, "b": 57.4, "tw": 5.6, "tf": 9.9}])
    p = bb.perfil(d)
    assert d.mesa == "" and pf.inclinacao_da_mesa(p) == pytest.approx(1 / 6)


@pytest.mark.parametrize(("mudar", "motivo"), [
    ({"mesa": "UPE", "raio": 0.0}, "informe o raio"), ({"mesa": "outra"}, "mesa"), ({"tipo": bb.U_DOBRADO, "mesa": "UPE"}, "mesa"),
    ({"mesa": "UPE", "raio": 90.0}, "seção"), ({"mesa": []}, "mesa"),
])
def test_mesa_que_nao_serve(mudar, motivo):
    from dataclasses import replace
    with pytest.raises(ValueError, match=motivo):
        bb.perfil(replace(_definicao("UPE", 200), **mudar))


def test_janela_mostra_a_mesa_so_no_u_laminado_e_refaz_a_area(qapp):
    from estructo_ui.janelas import central_perfis as cp
    d = _definicao("UPE", 200)
    d.area, d.massa = 29.0, 22.8
    j = cp.JanelaPerfil(d, ["Vigas"], "Editar", lambda _d: "")
    assert j.form.isRowVisible(j.mesa) and j.definicao() == d
    j.mesa.setCurrentIndex(j.mesa.findData("UPN"))
    assert j.definicao().mesa == "UPN" and j.medidas["area"].value() == 0 and j.salvar.isEnabled()
    j.mesa.setCurrentIndex(j.mesa.findData("UPE"))
    j.medidas["raio"].setValue(0)
    assert not j.salvar.isEnabled() and "raio" in j.motivo.text()
    j.tipo.setCurrentText(bb.I_SOLDADO)
    assert not j.form.isRowVisible(j.mesa) and j.definicao().mesa == ""
