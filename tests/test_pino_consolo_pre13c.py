"""PRE.13c (25/12/2026, D-2976): cálculo do pino dos consolos, a barra dele na armadura do consolo e o furo na viga.

Oráculos à mão. Resistência: o equilíbrio da barra, resolvido por bissecção, sem a fórmula fechada. Barra: h = 40 cm com mísula de 20 cm em
40, pino a 21 cm da face: a base ali está a 20·21/40 = 10,5 cm; 40 − 10,5 − 3 (cobrimento) − 0,8 (estribo) = 25,7, ou seja, 25 cm dentro e
35 fora. Furo: a ponta da viga fica a 2 cm da face, e o pino a 21 − 2 = 19 cm da ponta, no meio dos 20 cm da largura.
"""
import math
from dataclasses import replace

import pytest

from estructo.aplicacoes import consolo_desenho as cd
from estructo.aplicacoes import consolos_do_modelo as cm
from estructo.aplicacoes import peca_pre_moldada_desenho as pd
from estructo.colisao import consolo_3d as c3
from estructo.concreto import consolo as cc
from estructo.concreto import pino_consolo as pn
from estructo.modelo import pecas_pre_moldadas as pc
from tests.test_consolo_global_p12e1c2 import pre_moldado_continuo

PONTAS = ((0, 0), (1, 180), (1, 0), (2, 180))


@pytest.mark.parametrize("phi, fck, t", ((20.0, 40.0, 0.01), (25.0, 30.0, 0.02), (16.0, 50.0, 0.0)))
def test_resistencia_pelo_equilibrio_da_barra(phi, fck, t):
    d, q = phi / 1000, 3 * fck / 1.4 * 1000 * phi / 1000                       # kN/m
    mpl = 500.0 / 1.15 * 1000 * d ** 3 / 6                                     # kN·m
    baixo, alto = 0.0, 1000.0
    for _ in range(80):
        f = (baixo + alto) / 2
        z = f / q                                                              # onde a cortante se anula
        baixo, alto = (f, alto) if f * (t / 2 + z) - q * z * z / 2 < mpl else (baixo, f)
    assert pn.resistencia(phi, fck, t) == pytest.approx(baixo, rel=1e-6)


def test_valor_e_borda():
    """ø20, C40, almofada de 1 cm: 36,8 kN. A 5φ da ponta, 5/6 disso; a menos de 4φ, nada."""
    r = pn.resistencia(20.0, 40.0, 0.01)
    assert r == pytest.approx(36.8, abs=0.1)
    assert pn.resistencia(20.0, 40.0, 0.01, 5.0) == pytest.approx(r * 5 / 6) and pn.resistencia(20.0, 40.0, 0.01, 3.9) == 0.0


def dados(**k):
    base = dict(fck=40.0, hq=0.0, almofada=None, pino=pn.DadosPino(x=0.21, lados=(0.30, 0.35)))
    return cc.DadosConsolo(**{**base, **k})


def test_basta_o_pino_ou_o_atrito():
    """Fk = 200 kN, toda permanente: Hd = 1,2 · 1,4 · 0,165 · 200 = 55,4 kN, mais que o pino. Almofada de 30 × 35: σ = 200/0,105 = 1,905 MPa,
    acima de 1 + 30/35 = 1,857, e o atrito dá (0,1 + 0,6/1,905)·200 = 83 kN, mais que os 33 kN característicos. Com 190 kN permanentes, 1,810 MPa:
    a almofada desliza e não ajuda."""
    r = cc.calcular(dados(fg=200.0, fq=0.0)).pino
    assert r.hd == pytest.approx(55.44) and not r.resiste
    assert r.atrito == pytest.approx(83.0, abs=0.1) and r.ok
    sem = cc.calcular(dados(fg=190.0, fq=10.0))
    assert sem.pino.atrito == 0.0 and not sem.pino.ok and any(a.startswith("Pino ø20") for a in sem.avisos)
    assert sem.ok                                          # avisa, não recusa o consolo


def test_atrito_so_quando_a_almofada_nao_desliza():
    """A mesma almofada na verificação dela e na do pino, com a tensão permanente dos dois lados do limite."""
    a = cc.DadosAlmofada()
    for fg in (90.0, 99.0, 101.0, 150.0):
        r = cc.calcular(cc.DadosConsolo(fg=fg, fq=0.0, hq=0.0, almofada=a, pino=pn.DadosPino(lados=(a.a, a.b))))
        v, = (v for v in r.almofada.verificacoes if v.nome.startswith("Tensão mínima permanente"))
        assert (r.pino.atrito > 0.0) == v.ok


def test_o_fck_da_viga_vale_se_for_menor():
    assert cc.calcular(dados(pino=pn.DadosPino(x=0.21, fck=25.0))).pino.rd == pytest.approx(pn.resistencia(20.0, 25.0, 0.01))


@pytest.mark.parametrize("campos", ({"x": 0.395}, {"x": 0.005}, {"phi": 0.0}, {"altura": 0.0}))
def test_pino_fora_do_consolo_e_recusado(campos):
    with pytest.raises(ValueError, match="pino"):
        cc.calcular(dados(pino=replace(pn.DadosPino(x=0.21), **campos)))


def test_barra_em_l_por_ultimo_e_as_outras_iguais():
    com, sem = cc.calcular(dados()), cc.calcular(dados(pino=None))
    assert com.phi_transv == 8.0
    assert cd.itens(com)[:-1] == cd.itens(sem) and cd.itens(com)[-1] == cd.Item("pino", 20.0, 1, 80, (60, 20))
    textos = [o.anotacao.texto for o in cd.documento(com).objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert "(pino)" in textos and "80" in textos


@pytest.mark.parametrize("b, n", ((0.40, 4), (0.30, 3)))
def test_pino_em_3d_livre_das_outras_barras(b, n):
    r = cc.calcular(dados(b=b, h_misula=0.0, h_ponta=0.40))
    barras, _h, _c = c3.barras_consolo(r)
    pino, = (x for x in barras if x.papel == "longitudinal" and x.bitola == 20.0 and x.id.startswith(f"N{len(cd.itens(r))}#"))
    assert max(p[2] for p in pino.pontos) == pytest.approx(0.75)
    for x in barras:                                       # nada passa por dentro do trecho em pé dele
        if x is pino or "tirante" not in x.id and "estribo" not in x.id:
            continue
        for p, q in zip(x.pontos, x.pontos[1:]):
            for k in range(101):
                a, y = (p[i] + (q[i] - p[i]) * k / 100 for i in (0, 1))
                assert math.hypot(a - 0.21, y) >= (x.bitola + 20.0) / 2000 - 1e-6 or p[2] != q[2]


def test_no_modelo_o_pino_vem_da_familia():
    p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, PONTAS)
    for x in cm.calcular(p, e, {}):
        assert x.dados.pino == pn.DadosPino(20.0, 0.21, 0.35, 0.01, pytest.approx((0.35, 0.35)), 40.0) and x.resultado.pino.ok
    docs, avisos = cm.documentos(p, e, {})
    doc, dos_opostos = sorted(docs, key=lambda d: d.nome)
    assert (doc.nome, dos_opostos.nome) == ("C1=C4", "C2=C3") and ["50A", 20.0, 2, 81] in dos_opostos.aplicacao["aco"]
    assert x.dados.cobrimento == 0.025                     # do pilar pré-moldado: 40 − 10,5 − 2,5 − 0,8 = 26,2, ou seja, 26 + 35 + 20
    assert ["50A", 20.0, 1, 81] in doc.aplicacao["aco"] and not avisos
    e.familias_consolo = [replace(f, pino=0.0) for f in e.familias_consolo]
    assert all(x.dados.pino is None for x in cm.calcular(p, e, {}))


def vigas(e):
    return [p for p in pc.pecas(e) if p.elemento == pc.VIGA]


def test_furo_nas_duas_pontas_da_viga():
    _p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, PONTAS)
    for v in vigas(e):
        assert v.comprimento == pytest.approx(7.56)
        assert v.furos_pino == (pytest.approx((0.19, 0.10, 0.02)), pytest.approx((7.37, 0.10, 0.02)))
    antes = vigas(e)[0].forma
    e.familias_consolo = [replace(f, pino=0.0) for f in e.familias_consolo]
    assert all(v.furos_pino == () for v in vigas(e)) and vigas(e)[0].forma != antes


def test_furo_segue_o_afastamento_do_consolo():
    """Consolo do P1 4 cm para a esquerda da direção (a da viga): furo a 14 cm da borda direita. A 11 cm ele sai da viga: aviso."""
    _p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, PONTAS)
    e.pavimentos[1].consolos[0].afastamento = 0.04
    assert vigas(e)[0].furos_pino[0] == pytest.approx((0.19, 0.14, 0.02))
    e.pavimentos[1].consolos[0].afastamento = 0.11
    assert len(vigas(e)[0].furos_pino) == 1
    assert "PRE-21" in {c for c, _m in pc.avisos(e)}


@pytest.mark.parametrize("campos, excentricidade, junto", (({}, 0.0, False), ({}, 0.058, True), ({"pino_face": 0.06}, 0.0, True),
                                                           ({"pino_face": 0.07}, 0.0, False), ({"pino_face": 0.02}, 0.0, True)))
def test_furo_junto_da_face(campos, excentricidade, junto):
    """O furo tem raio de 1,9 cm e pede 2,5 cm de concreto: 4,4 cm do eixo à face. Com o consolo 5,8 cm fora do eixo da
    viga de 20, o furo fica a 10 − 5,8 = 4,2 cm da lateral; a 6 cm da face do pilar, ele fica a 4 cm da ponta, e a 7, a 5."""
    _p, e = pre_moldado_continuo((0.0, 8.0), 8.0, ((0, 0), (1, 180)))
    e.familias_consolo = [replace(f, **campos) for f in e.familias_consolo]
    if excentricidade:
        for c, s in zip(e.pavimentos[1].consolos, (1, -1)):
            c.afastamento = s * excentricidade
    assert ("PRE-22" in {c for c, _m in pc.avisos(e)}) == junto


@pytest.mark.parametrize("secao, alma, macico, fora, junto", (("I", 0.12, 0.0, 0.0, False), ("I", 0.12, 0.0, 0.03, True), ("I", 0.12, 0.0, 0.05, True),
                                                              ("I", 0.08, 0.0, 0.0, True), ("I", 0.12, 0.6, 0.05, False), ("T", 0.12, 0.0, 0.05, True)))
def test_furo_conta_o_concreto_da_alma(secao, alma, macico, fora, junto):
    """Alma de 12 com o furo no meio: 6 − 1,9 = 4,1 cm de cada lado; 3 cm fora do eixo, 1,1. Na de 8, 2,1. Com o maciço na ponta, a largura toda."""
    _p, e = pre_moldado_continuo((0.0, 8.0), 8.0, ((0, 0), (1, 180)))
    v = e.pavimentos[1].vigas[0]
    v.secao_peca, v.b, v.h, v.peca_alma, v.peca_macico = secao, 0.40, 0.80, alma, macico
    for c, s in zip(e.pavimentos[1].consolos, (1, -1)):
        c.rebaixo, c.afastamento = 0.81, s * fora
    assert all(len(x.furos_pino) == 2 for x in vigas(e))
    assert ("PRE-22" in {c for c, _m in pc.avisos(e)}) == junto


def test_chamada_longe_da_letra_do_corte():
    """Viga I com maciço nas pontas, cortes A e B: a letra, à direita da seta, não cai na chamada do furo."""
    _p, e = pre_moldado_continuo((0.0, 8.0), 8.0, ((0, 0), (1, 180)))
    v = e.pavimentos[1].vigas[0]
    v.secao_peca, v.b, v.h, v.peca_alma, v.peca_macico = "I", 0.40, 0.80, 0.12, 0.6
    for c in e.pavimentos[1].consolos:
        c.rebaixo = 0.81
    doc = _doc(e)
    f = pd.sd._Folha(doc.escala)
    caixas = {o.id: (o.anotacao.texto, f.caixa([o])) for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"}
    dos_furos = [c for t, c in caixas.values() if "FURO ø" in t or t.startswith("Bainha")]
    letras = [c for t, c in caixas.values() if t in ("A", "B")]
    assert dos_furos and letras
    for a in dos_furos:
        for b in letras:
            assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]


def _doc(e, criterios=()):
    return next(d for d in pd.documentos(e, criterios) if d.nome.startswith("V"))


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


def _cotas(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Cota alinhada"]


def test_forma_da_viga_com_os_furos():
    _p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, PONTAS)
    doc = _doc(e)
    textos, cotas = _textos(doc), _cotas(doc)
    assert textos.count("1x FURO ø38") == 2 and textos.count("Bainha metálica corrugada") == 2
    assert {"FUROS INICIAIS", "FUROS FINAIS"} <= set(textos) and textos.count("(38 mm)") == 2
    assert cotas.count("19") == 2 and cotas.count("10") == 4
    circulos = [o.primitiva for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Círculo" and o.nivel == pd.N_AUXILIAR]
    raios = sorted(round(c.raio, 4) for c in circulos)
    assert raios[:2] == [0.019, 0.019] and raios[2:4] == [0.038, 0.038]           # planta 1:50 e detalhe 1:25
    e.familias_consolo = [replace(f, pino=0.0) for f in e.familias_consolo]
    assert not any("FURO" in x for x in _textos(_doc(e)))


@pytest.mark.parametrize("vao", (1.6, 2.4, 3.5))
def test_viga_curta_com_uma_chamada(vao):
    _p, e = pre_moldado_continuo((0.0, vao), vao, ((0, 0), (1, 180)))
    textos = _textos(_doc(e))
    assert sum(int(x[0]) for x in textos if "x FURO" in x) == 2


def test_pino_grosso_alarga_o_furo():
    _p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, PONTAS)
    e.familias_consolo = [replace(f, pino=0.032) for f in e.familias_consolo]
    assert "1x FURO ø42" in _textos(_doc(e))


def test_calculadora_com_pino(qtbot):
    from estructo_ui.janelas.calculadora_consolo import CalculadoraConsolo
    j = CalculadoraConsolo()
    qtbot.addWidget(j)
    assert j.dados().pino is None and not j.pino_phi.isEnabled()
    j.usar_pino.setChecked(True)
    assert j.pino_phi.isEnabled() and j.estado.estado == "desatualizado"
    assert j.calcular() and "Pino ø20: resiste a" in j.resumo.text()
    assert j.dados().pino == pn.DadosPino(20.0, 0.20, 0.35, 0.01, (0.20, 0.30))
    assert cd.itens(j.resultado)[-1].peca == "pino"
    j.croqui.grab()
    j.abrir_3d().close()
