"""MET.29o: a chapa de nó em múltiplos de 5 mm. Oráculos: contas à mão e a chapa exata, que tem de caber na redonda."""
from __future__ import annotations

import random
from dataclasses import replace

import numpy as np
import pytest
from shapely.geometry import MultiPoint, Polygon
from test_no_de_trelica_duas_pecas_met29j import aprovada, conferir, em_banzo, importar, leitura, macro, tesoura
from test_no_de_trelica_no_3d_met29h import NO_PLANO, com_pilar, nos

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_tipos as lt
from estructo.aco.ligacao_mef import LigacaoInvalida
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import medidas_redondas as mr


def _na_malha(v, passo=5.0) -> bool:
    return all(abs(c / passo - round(c / passo)) < 1e-6 for q in v for c in q)


def test_chapa_do_exemplo():
    """A de 564,3 × 155,6 mm: 72,8 à direita do bico e 57,1 abaixo da borda soldada viram 80 e 60; a borda de 450 não muda, e a chapa fica 570 × 160."""
    r = mr.em_multiplos([(0, 450), (0, 0), (82.8, -57.1), (155.6, 15.7), (155.6, 434.3), (82.8, 507.1)], 5)
    assert r == [(0, 450), (0, 0), (80, -60), (160, 20), (160, 430), (80, 510)]


def test_no_simetrico_da_chapa_simetrica():
    """Sem isso, dois cantos iguais iam para 195 e 190, porque a chapa torta tem um pouco menos de área."""
    r = mr.em_multiplos([(0, 300), (0, 0), (61.3, -43.2), (118.2, 16.4), (118.2, 283.6), (61.3, 343.2)], 5)
    assert sorted(r) == sorted((x, 300 - y) for x, y in r) and _na_malha(r) and Polygon(r).covers(Polygon([(61.3, -43.2), (118.2, 16.4), (118.2, 283.6), (61.3, 343.2)]))


def test_lado_que_quase_some():
    """A borda da direita quebrava 1,5 mm em 215: vira uma reta só, em 180."""
    r = mr.em_multiplos([(0, 0), (129.6, -73.7), (174.5, -28.8), (176, 172.4), (176, 235.9), (174.5, 451.2), (129.6, 528), (0, 480)], 5)
    assert len(r) == 6 and sorted(x for x, _ in r) == [0, 0, 130, 130, 180, 180] and _na_malha(r)


@pytest.mark.parametrize("passo", (1.0, 5.0, 10.0))
def test_contem_a_exata_e_pelas_costas_a_area_e_a_mesma(passo):
    sorte = random.Random(29)
    for _ in range(60):
        h = sorte.choice((200, 300, 450))
        q = [(0, 0), (0, h)] + [(sorte.uniform(6, 300), sorte.uniform(-100, h + 100)) for _ in range(6)]
        exata, r = MultiPoint(q).convex_hull, mr.em_multiplos(q, passo)
        assert _na_malha(r, passo) and Polygon(r).buffer(0.05).contains(exata) and Polygon(r).hausdorff_distance(exata) < 6 * passo
        assert [c for c in r if c[0] < 1e-6] == [(0, h), (0, 0)]                  # a borda soldada não muda
        assert Polygon(mr.em_multiplos([(x, h - y) for x, y in q], passo)).area == pytest.approx(Polygon(r).area)


def test_o_que_ja_esta_na_medida_nao_anda():
    q = [(0, 200), (0, 0), (100, -20), (150.004, 30), (150, 170), (100, 220)]
    assert mr.em_multiplos(q, 5) == [(0, 200), (0, 0), (100, -20), (150, 30), (150, 170), (100, 220)]
    assert mr.arredondar(2.5, 5) == mr.arredondar(-2.5, 5) == 0 and mr.arredondar(7.6, 5) == 10 and mr.arredondar(7.6, 0) == 7.6


def _no(perfil="TC 73,00 × 3,75", angulos=(45, -45), pilar="W 250 × 73,0", pecas=1):
    aco = "ASTM A36"
    p = lt.sugerir(lt.TRELICA, None, gd.barra("Pilar", pilar, aco), diagonais=[lt.Diagonal(gd.barra(f"D{k}", perfil, aco), a, pecas=pecas) for k, a in enumerate(angulos)])
    p.casos = {"ELU 1": (30.0,) * len(angulos)}
    return p


@pytest.mark.parametrize("perfil, pilar, pecas", (("TC 73,00 × 3,75", "W 250 × 73,0", 1), ("TR 100 × 50 × 3,00", "TQ 100 × 4,75", 1),
                                                  ('L 2.1/2" × 1/4"', "W 250 × 73,0", 2), ('L 2.1/2" × 1/4"', 'L 3" × 5/16"', 2)))
@pytest.mark.parametrize("angulos", ((45, -45), (33, -52), (60, 0, -38)))
def test_a_conta_usa_a_chapa_redonda(perfil, pilar, pecas, angulos):
    """Nova: cantos, começo das barras e rasgos em múltiplos de 5, com a chapa cobrindo a exata das mesmas barras. O peso e o contorno são os da análise."""
    p = _no(perfil, angulos, pilar, pecas)
    assert p.passo_chapa == 5.0 and gd.ler(gd.guardar(p)).passo_chapa == 5.0
    g = lt.montar(p)
    c = 1000 * g.peca(lt.CHAPA_DE_NO).poligonos[0][:, [0, 2]]
    assert _na_malha(c - [c[:, 0].min(), 0.0]) and _na_malha([lt.comeco_das_barras(p)])
    assert all(t.rasgo % 5 < 1e-6 or t.rasgo % 5 > 5 - 1e-6 for t in g.tubos)
    face = lt._costas_do_banzo(p.pilar.secao)[1] if lt.banzo_parafusado(p) else lt._face(p)  # noqa: SLF001
    for q in lt._barras_na_chapa(p, face):  # noqa: SLF001
        assert Polygon(c).buffer(0.05).contains(Polygon(1000 * np.array(q.contorno(borda=lt._borda(p)).exterior.coords)))  # noqa: SLF001


def test_a_guardada_nao_muda():
    """A entrada de antes não tem o critério: é lida com as medidas exatas, e guardada de novo sai igual, para o resultado dela continuar valendo."""
    d = gd.guardar(_no())
    antes = {k: v for k, v in d.items() if k != "passo_chapa"}
    p = gd.ler(antes)
    assert p.passo_chapa == 0 and gd.guardar(p) == antes
    c = 1000 * lt.montar(p).peca(lt.CHAPA_DE_NO).poligonos[0][:, [0, 2]]
    assert np.ptp(c, axis=0) == pytest.approx([155.6, 564.3], abs=0.06)                  # as medidas de antes


def test_no_3d_a_chapa_e_a_da_conta():
    """O nó do modelo gira até 1° dentro do mesmo detalhe: a chapa do 3D é a calculada, e não outra arredondada com o ângulo dele."""
    g = tesoura()
    lida = leitura(g)
    for x in em_banzo(g)[:4]:
        aprovada(g, lj.nova(lida, [x], nomes=[q.nome for q in g.e.ligacoes_projeto]))
    assert not importar(g).fora
    for y in g.e.ligacoes_projeto:
        conferir(g, y)
        dela = macro(g, y).parametros
        da_marca, cantos = mr.ler_cantos(dela["cantos"])
        assert dela["medidas"] == 5.0 and len(cantos) >= 4 and da_marca == mr.marca(dela)


def _chapa_do_3d(g, m, **mudar):
    f = gl.gerar(g.e, replace(m, parametros={**m.parametros, **mudar}))
    return Polygon(next(iter(f.chapas.values())).contorno)


def test_mudar_o_3d_a_mao_refaz_a_chapa():
    """Os cantos da conta só valem com o que ela supôs: outro comprimento soldado, outra borda ou outro apoio pedem outra chapa."""
    g = com_pilar(NO_PLANO, banzo="W 250 × 32,7")
    x = aprovada(g, lj.nova(leitura(g), [min(nos(g), key=lambda q: abs(q.ponto[2] - 3.0))]))
    assert not importar(g).fora
    m = macro(g, next(y for y in g.e.ligacoes_projeto if y.id == x.id))
    antes = _chapa_do_3d(g, m)
    pe = m.parametros["pe"]
    for mudar in ({"pe": pe + 40}, {"pe": pe - 40}, {"medidas": 10.0}, {"borda": m.parametros["borda"] - 10}):
        nova = _chapa_do_3d(g, m, **mudar)
        assert nova.equals_exact(_chapa_do_3d(g, m, **mudar, cantos=""), 2e-5) and nova.symmetric_difference(antes).area > 5e-5                    # m, m²
    apoio = next(b for b in g.e.barras_metalicas if b.id == m.pecas[0])
    apoio.perfil = "W 200 × 15,0"
    assert _chapa_do_3d(g, m).equals_exact(_chapa_do_3d(g, m, cantos=""), 2e-5)


def test_a_chapa_que_nao_cobre_mais_as_barras_e_refeita():
    exata = Polygon([(0, 0), (100, 0), (100, 200), (0, 200)])
    cantos = [(0, 0), (105, 0), (105, 200), (0, 200)]
    assert mr.da_conta(cantos, [(100, 0), (100, 200)], exata, 5) is not None
    assert mr.da_conta(cantos, [(120, 0)], exata, 5) is None and mr.da_conta([], [(1, 1)], exata, 5) is None
    assert mr.da_conta([(x + 20, y) for x, y in cantos], [(100, 0)], exata, 5) is None          # fora da face do apoio
    assert mr.da_conta([(0, 20), (105, 0), (105, 200), (0, 200)], [(100, 100)], exata, 5) is None         # outra borda soldada
    assert mr.ler_cantos("ab: 0; 2,5; 105; 0; 105; 200") == ("ab", [(0, 2.5), (105, 0), (105, 200)])
    with pytest.raises(ValueError):
        mr.ler_cantos("1; 2; 3")


def test_criterio_na_calculadora(qtbot):
    from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
    c = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    assert c.dados().passo_chapa == 0 and c.passo_chapa.isHidden()
    c.tipo.setCurrentIndex(c.tipo.findData(lt.TRELICA))
    assert c.dados().passo_chapa == 5.0 and not c.passo_chapa.isHidden()
    c.passo_chapa.setValue(0)
    assert c.dados().passo_chapa == 0 and c.passo_chapa.text() == "exatas"


def test_passo_grande_demais_diz_o_motivo():
    """Com 25 mm a chapa ainda fecha ou a mensagem explica; nunca um erro solto na tela."""
    for passo in (20.0, 25.0, 50.0):
        for angulos in ((41.7, 18), (45, -45), (70, 30)):
            p = _no(angulos=angulos)
            p.passo_chapa = passo
            try:
                c = 1000 * lt.montar(p).peca(lt.CHAPA_DE_NO).poligonos[0][:, [0, 2]]
            except LigacaoInvalida as erro:
                assert "medidas redondas" in str(erro) or "não cabe" in str(erro) or "sai do trecho" in str(erro)
            else:
                assert _na_malha([[c[0, 0] - c[:, 0].min()]], passo)
