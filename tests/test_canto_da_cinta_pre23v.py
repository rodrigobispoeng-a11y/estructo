"""PRE.23v (D-4213): as barras da cinta que seguem depois do canto reentrante e a ligação do pilar dele nas duas direções. Oráculos: contas à mão nas docstrings."""
from dataclasses import replace
from types import SimpleNamespace

import pytest
from shapely.geometry import LineString, Polygon, box
from test_diafragma_pre23i import galpao

from estructo.aplicacoes import diafragma_desenho as dgd
from estructo.lajes import diafragma_armadura as da
from estructo.lajes import diafragma_cinta as dc
from estructo.lajes import diafragma_pre as dg
from estructo.modelo import alveolares as al
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el

FYD = 434.7826


def planta_em_l(angulo=90.0, altura=0.20):
    """O galpão de 30 × 8 m com mais um vão, de 10 × 6 m, em cima do primeiro: canto reentrante no P6, em (10,20; 8,20). Vigas de 40 com os painéis 12 cm dentro delas."""
    projeto, e, pav = galpao()
    fund = e.pavimentos[0]
    for i, x in ((9, 0.0), (10, 10.0)):
        q = el.Pilar(f"P{i}", x=x, y=14.0, nasce_pavimento_id=fund.id, morre_pavimento_id=pav.id, insercao=el.INSERCOES_PILAR[0], altura_fundacao=0.60)
        el.sincronizar_lances(e, q)
        for lance in q.lances:
            lance.b = lance.h = 0.40
        e.pilares.append(q)
    pav.vigas += [el.Viga(f"V{i}", pontos=p, b=0.40, h=0.90) for i, p in enumerate(([(0, 8), (0, 14)], [(10, 8), (10, 14)], [(0, 14), (10, 14)]), 7)]
    pav.lajes.append(el.Laje("L4", contorno=[(0, 8), (10, 8), (10, 14), (0, 14)], espessura=0.12))
    secao = al.secao_por_medidas("LA", 1.20, altura, 6, *((0.15, 0.15) if altura > 0.15 else (0.10, 0.10)))
    cm.Historico(projeto).executar(al.distribuir_nas_lajes(e, [x.id for x in pav.lajes], secao, 0.0, angulo, al.CriteriosPaineis(ate=al.ENTRADA, apoio=0.12)))
    return projeto, e, pav, dg.verificar(projeto, e)


@pytest.fixture(scope="module")
def em_l():
    projeto, e, pav, lista = planta_em_l()
    (arm,) = da.do_edificio(projeto, e, lista)
    return projeto, e, pav, lista, arm


def _dentro(arm, deitada: bool):
    (b,) = [x for x in arm.bordas if x.por_dentro and (abs(x.a[1] - x.b[1]) < 1e-6) is deitada]
    return b


def _p6(arm):
    return [x for x in arm.ligacoes if x.nome == "P6"]


def test_barras_seguem_na_cinta_de_dentro(em_l):
    """Borda de y = 8,20. Na viga de dentro a cinta fica entre as pontas dos painéis, de 7,92 a 8,08: a primeira barra só cabe a 3 cm da ponta, em 8,05, 15 cm da borda. Depois do
    canto: traspasse de 0,70 (2 · 33,4 cm), o recuo de 0,15 e os 6,00 m até a fila vizinha, 6,85: vai até 10,20 − 6,85 = 3,35. Começa a 3 cm do pilar, em 9,77."""
    b = _dentro(em_l[-1], True)
    assert sorted((b.a[0], b.b[0])) == pytest.approx([3.35, 9.77]) and b.a[1] == pytest.approx(8.05)
    assert (b.recuo, b.largura, b.antes) == pytest.approx((0.15, 0.16, 0.12), abs=3e-3)
    na_borda = [x for x in em_l[-1].bordas if not x.por_dentro and x.a[1] == pytest.approx(8.05) and x.b[1] == pytest.approx(8.05)]
    assert len(na_borda) == 2 and all((x.n, x.phi) == (b.n, b.phi) for x in na_borda)


def test_piso_mais_curto_que_a_fila_vizinha(em_l):
    """Borda de x = 10,20: a fila vizinha está a 20 m, e o piso acaba antes. As barras vão até o pilar do outro lado, em y = 0,23, porque isso basta: a força, T, passa às juntas em
    T/(folga delas), menos que o comprimento que há."""
    _p, _e, _pav, lista, arm = em_l
    b = _dentro(arm, False)
    assert sorted((b.a[1], b.b[1])) == pytest.approx([0.23, 7.77]) and b.a[0] == pytest.approx(10.16)
    folga = min(d.biela - d.junta for d in lista)
    assert folga == pytest.approx(16.5 - 6.3, abs=0.1)
    assert 0.70 + b.recuo + b.necessaria * FYD / 10.0 / folga < 8.20 - 0.23


def test_pilar_do_canto_leva_bainhas_nas_duas_direcoes(em_l):
    """A cinta de 20 cm: as da primeira direção no meio, a 10 do topo, e as da outra a 14. As da segunda levam só a borda. Traspasse: 0,70, mais 23 cm entre a barra em x = 9,88 e a da
    borda em 10,11, mais os 4 cm de altura: 0,97, que vai a 1,00."""
    _p, e, pav, _l, arm = em_l
    primeira, segunda = _p6(arm)
    assert {primeira.eixo, segunda.eixo} == {"u", "v"} and not (primeira.motivo or segunda.motivo or primeira.cruza or segunda.cruza)
    cota = e.instancias_de(pav.id)[0].cota
    assert {round(cota - b.cota, 3) for b in primeira.bainhas} == {0.10} and {round(cota - b.cota, 3) for b in segunda.bainhas} == {0.14}
    assert (segunda.n_kn, segunda.v_kn) == (0.0, 0.0) and segunda.necessaria == pytest.approx(_dentro(arm, False).necessaria)
    assert segunda.ancoragem == pytest.approx(1.00) and segunda.comprimento == pytest.approx(2.40)
    assert len(da.bainhas([arm])[primeira.pilar_id]) == primeira.n + segunda.n


def test_cinta_baixa_nao_leva_as_duas():
    """Painel de 15 cm: 7,5 − 4 − 1,9 = 1,6 cm de concreto embaixo da bainha, menos que 2,5."""
    projeto, e, _pav, lista = planta_em_l(altura=0.15)
    (arm,) = da.do_edificio(projeto, e, lista)
    assert "duas direções" in _p6(arm)[1].motivo and any("duas direções" in a for a in arm.avisos)


def test_sem_folga_nas_juntas_avisa(em_l):
    projeto, e, _pav, lista, _arm = em_l
    (arm,) = da.do_edificio(projeto, e, [replace(d, junta=d.biela) for d in lista])
    assert not any(b.por_dentro for b in arm.bordas) and len(arm.bordas) == 10
    assert sum("não passa do canto reentrante, porque as juntas não têm folga" in a for a in arm.avisos) == 2


def test_laje_curta_depois_do_canto_avisa(em_l):
    """2,2 cm²: 95,7 kN; com 10,2 kN/m de folga, 9,4 m de junta. Depois do canto há 8,4 m num sentido, que não bastam; no outro, 10,4, menos que 9,4 + 0,70 + 0,15 = 10,2 + o que o braço
    menor acrescenta."""
    projeto, e, _pav, lista, _arm = em_l
    forte = [replace(d, borda=2.2, md=2.2 * FYD / 10.0 * 5.0) for d in lista]
    (arm,) = da.do_edificio(projeto, e, forte)
    assert any("borda da esquerda" in a and "a laje depois dele é curta" in a for a in arm.avisos)


def test_sem_viga_em_linha_avisa():
    """Só uma cinta de 40 cm em volta do piso: do outro lado do canto as barras dariam nos painéis."""
    l_ = Polygon([(0, 0), (30, 0), (30, 8), (10, 8), (10, 14), (0, 14)])
    d = dg.Diafragma("Piso", 1, "90°", graus=90, md=100.0, borda=0.5, junta=2.0, biela=16.5)
    bordas, _passam, avisos = dc._bordas(l_, l_.difference(l_.buffer(-0.40, join_style=2)), {}, [d], 30.0)
    assert len(bordas) == 3 and [a for a in avisos if "não há cinta em linha" in a] and not any(b.por_dentro for b in bordas)


def test_pilar_no_fim_da_cinta_de_dentro():
    """Sem pilar no canto, a barra é uma só: de 29,97 a 10 − 0,70 − 0,04 − 6,00 = 3,26. Com um de 3,0 a 3,4, para na face dele, em 3,43, porque 6,57 m bastam. Com as juntas quase
    cheias (3 kN/m de folga), 0,5 cm² pedem 21,7/3 = 7,25 m ou um pouco mais: a barra não pode parar no pilar de 2,1 a 2,5. Passa por ele e vai pelo menos um traspasse adiante."""
    l_ = Polygon([(0, 0), (30, 0), (30, 8), (10, 8), (10, 14), (0, 14)])
    cinta = l_.difference(l_.buffer(-0.40, join_style=2)).union(box(0.0, 7.6, 10.0, 8.0))

    def em_y8(pilares, junta):
        d = dg.Diafragma("Piso", 1, "90°", graus=90, md=100.0, borda=0.5, junta=junta, biela=16.5)
        bordas, passam, avisos = dc._bordas(l_, cinta, pilares, [d], 30.0)
        assert not avisos
        return sorted(sorted((b.a[0], b.b[0])) for b in bordas if 7.5 < b.a[1] < 8.0), list(passam)
    assert em_y8({}, 2.0) == ([pytest.approx([3.26, 29.97])], [])
    assert em_y8({"P": box(3.0, 7.6, 3.4, 8.0)}, 2.0) == ([pytest.approx([3.43, 29.97])], [])
    (curta, longa), passam = em_y8({"P": box(2.1, 7.6, 2.5, 8.0)}, 13.5)
    assert curta[1] == pytest.approx(2.07) and curta[1] - curta[0] >= 0.70 - 1e-6 and longa == pytest.approx([2.53, 29.97]) and passam == ["P"]


def test_nada_fora_do_piso_nem_nos_paineis(em_l):
    _p, e, pav, _l, arm = em_l
    cinta = dc._cinta(dg.Piso(e, pav, 1)).buffer(1e-3)
    for b in arm.bordas:
        for i in range(b.n):
            d = i * da.ENTRE_BARRAS
            assert cinta.covers(LineString([(p[0] + b.dentro[0] * d, p[1] + b.dentro[1] * d) for p in (b.a, b.b)]))


def test_prancha(em_l):
    projeto, e, _pav, lista, arm = em_l
    (doc,), avisos = dgd.documentos(projeto, e, lista)
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert sum(t.startswith("CINTA DE DENTRO") for t in textos) == 2 and any("nas duas direções" in t for t in textos)
    assert not any("reentrante" in a for a in avisos)
    assert sum(o.ferro.quantidade for o in doc.objetos if o.ferro is not None) == len(arm.pontas) + sum(b.n for b in arm.bordas) + sum(x.n for x in arm.ligacoes)


def test_sem_canto_nada_muda():
    """No retângulo, `_NoCanto` não entra: as mesmas barras de vão a vão."""
    assert dc._NoCanto([None, 6.0], 10.0, None).comprimentos(30.0, 0.70, 0.04) == [None, pytest.approx((6.74, 3.74))]
    piso = SimpleNamespace(tudo=Polygon([(0, 0), (20, 0), (20, 8), (0, 8)]))
    d = dg.Diafragma("Piso", 1, "90°", graus=90, md=100.0, borda=0.5, junta=2.0, biela=16.5)
    bordas, passam, avisos = dc._bordas(piso.tudo, piso.tudo.difference(piso.tudo.buffer(-0.40, join_style=2)), {}, [d], 30.0)
    assert len(bordas) == 2 and not passam and not avisos and not any(b.por_dentro for b in bordas)
