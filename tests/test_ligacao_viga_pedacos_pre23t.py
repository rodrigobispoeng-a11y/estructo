"""PRE.23t (28/12/2026, D-4211): a ligação da viga que passa por um vazio entre os pedaços da laje de painéis. Oráculos: contas à mão nas docstrings."""
import copy
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from shapely.geometry import LineString, Polygon
from test_diafragma_pre23i import galpao

from estructo.aplicacoes import diafragma_desenho as dgd
from estructo.desenho import documento as dd
from estructo.geometria.solidos import solidos_do_pilar
from estructo.lajes import diafragma_armadura as da
from estructo.lajes import diafragma_pre as dg
from estructo.lajes import diafragma_viga as dv
from estructo.modelo import alveolares as al
from estructo.modelo.comandos import Historico

sys.path.append(str(Path(__file__).resolve().parents[1] / "tools" / "bench"))
from capturar_pre23j import montar  # noqa: E402

FYD = 500.0 / 1.15                                           # MPa


def _galpao_partido(vao=1, capa=0.05):
    projeto, e, pav = galpao()
    for v in pav.vigas:
        v.capa_h = capa
    del pav.lajes[vao]
    return projeto, e, pav


def _armar(projeto, e, ocupadas=None):
    lista = dg.verificar(projeto, e)
    return lista, da.do_edificio(projeto, e, lista, ocupadas)


@pytest.fixture(scope="module")
def dois_pisos():
    """23,55 × 9 m, pilares de 50 (a primeira linha, paredes de 80), sem a laje do meio nos dois pisos."""
    projeto, e = montar(parede=0.80)
    for pav in e.pavimentos[1:]:
        del pav.lajes[1]
    return (projeto, e, *_armar(projeto, e))


def test_forca_e_barras_da_cobertura():
    """N é o binário das duas vigas do `test_vao_do_meio_sem_laje`: F/2 · 4,80/15,20/2 · 10/8, vezes 1,4. As = N/43,478 cm²; bastam 2 ø10.
    No pedaço: traspasse do ø10 (C30: lb = 333,5 mm, vezes 2, de 5 em 5 cm) 0,70 m, mais a distância de través. As duas da borda ficam a 44 e 49 cm da
    borda, 24 e 29 cm do eixo; da face da capa do outro lado, a −20, são 49 cm: 1,19, que arredonda para 1,20 m. De 9,80 − 1,20 a 20,20 + 1,20 são 12,80 m:
    11,50 + 2,00 com 0,70 de emenda. Os pilares acabam no fundo da capa: as barras passam por cima, sem bainha."""
    projeto, e, _pav = _galpao_partido()
    lista, (arm,) = _armar(projeto, e)
    n = max(d.viga_kn for d in lista)
    forca = next(d for d in dg.verificar(*galpao()[:2]) if d.graus == 90).forca
    assert n == pytest.approx(1.4 * forca / 2 * 4.80 / 15.20 / 2 * 10 / 8, rel=0.01)
    assert [x.nome for x in arm.vigas] == ["V1", "V2"] or [x.nome for x in arm.vigas] == ["V2", "V1"]
    for x in arm.vigas:
        assert not x.motivo and x.n_kn == pytest.approx(n, rel=1e-3) and x.v_kn == pytest.approx(0.0, abs=1e-6)
        assert x.necessaria == pytest.approx(x.n_kn / (FYD / 10.0)) and (x.n, x.phi) == (2, 10.0)
        assert x.nos_pedacos == pytest.approx((1.20, 1.20)) and x.traspasse == pytest.approx(0.70)
        assert (x.a[0], x.b[0]) == pytest.approx((8.60, 21.40))
        assert x.pecas == ((0.0, 11.5), (10.8, 2.0)) and not x.bainhas and x.bainha == 0.0
        assert x.largura == pytest.approx(0.40)
    assert not any("vigas que ligam" in a for a in arm.avisos)


def test_bainhas_no_piso_que_segue(dois_pisos):
    """P2 e P3 de 50 × 50 seguem acima do Piso 1. A viga de 60 é centrada neles: barras a 10 cm das faces do pilar, a 15 e 45 da face da viga. Bainhas no meio da
    capa: 4,50 − 0,025."""
    _p, e, _l, (piso, cob) = dois_pisos
    assert len(piso.vigas) == 2 and all(x.bainhas for x in piso.vigas) and not any(x.bainhas for x in cob.vigas)
    v1 = next(x for x in piso.vigas if x.nome == "V1")
    assert v1.pilares == ("P2", "P3") and v1.posicoes == pytest.approx((0.15, 0.45))
    assert all(b.cota == pytest.approx(4.475) and b.cabe and b.eixo == "u" for b in v1.bainhas)
    assert sorted(b.posicao for b in v1.bainhas) == pytest.approx([0.10, 0.10, 0.40, 0.40])
    por_id = {q.id: q for q in e.pilares}
    todas = da.bainhas([piso])
    for ident, bainhas in todas.items():                     # com as da ligação do pilar: 2,5 cm de concreto entre duas do mesmo eixo, e nenhuma cruza outra
        assert len({b.eixo for b in bainhas}) == 1
        ps = sorted(b.posicao for b in bainhas)
        assert all(q - p >= 0.038 + 0.025 - 1e-3 for p, q in zip(ps, ps[1:]))
        assert por_id[ident].nome in {x.nome for x in piso.ligacoes}
    assert sum(len(v) for v in todas.values()) == sum(x.n for x in piso.ligacoes) + 8


def test_barras_dentro_do_concreto_do_local(dois_pisos):
    _p, e, _l, armaduras = dois_pisos
    for arm in armaduras:
        pav = next(p for p in e.pavimentos if p.id == arm.pavimento_id)
        tudo = dg.Piso(e, pav, 1).tudo
        for x in arm.vigas:
            v = next(v for v in pav.vigas if v.id == x.viga_id)
            faixa = LineString(v.pontos).buffer(0.30, cap_style=2)
            pilares = [Polygon(p.contorno) for q in e.pilares for p in solidos_do_pilar(e, q)[:1]]
            for q in x.posicoes:
                y = v.pontos[0][1] - 0.30 + q
                barra = LineString([(x.a[0], y), (x.b[0], y)]).buffer(0.005 + da.COBRIMENTO - 1e-3)
                assert faixa.contains(barra.difference(tudo)) and any(barra.intersects(p) for p in pilares)


def test_viga_que_acaba_num_pilar_longe_da_laje():
    """Sem a última laje, a V1 leva a força da laje ao P4: as barras entram na laje e acabam a 3 cm da face de fora do P4, em 23,55 + 0,25 − 0,03 = 23,77.
    Na cobertura ele termina no piso e não há onde pôr a bainha."""
    projeto, e = montar(parede=0.80)
    for pav in e.pavimentos[1:]:
        del pav.lajes[2]
    _l, (piso, cob) = _armar(projeto, e)
    for x in piso.vigas:
        assert not x.motivo and x.nos_pedacos[1] == 0.0 and x.b[0] == pytest.approx(23.77)
        assert x.pilares in (("P3", "P4"), ("P7", "P8"))
    assert {x.motivo for x in cob.vigas} == {dv.NO_FIM.format("P4"), dv.NO_FIM.format("P8")}
    assert sum("ligação delas não detalhada" in a for a in cob.avisos) == 2


def test_viga_sem_concreto_no_local():
    projeto, e, _pav = _galpao_partido(capa=0.0)
    _l, (arm,) = _armar(projeto, e)
    assert all("tem de ter os 5 cm da capa da laje" in x.motivo and not x.n for x in arm.vigas) and len(arm.vigas) == 2
    assert sum("(V1, V2)" in a or "(V2, V1)" in a for a in arm.avisos) == 1


def test_desvia_das_bainhas_da_capa_da_viga(dois_pisos):
    """Com uma bainha da armadura da viga a 10 cm do canto do P2, onde iria uma das barras, elas saem de lá: 6,3 cm ou mais entre eixos."""
    projeto, e, lista, _a = dois_pisos
    p2 = next(q for q in e.pilares if q.nome == "P2").id
    da_viga = da.BainhaDaCapa(p2, 4.475, "u", 0.10, 0.038, 16.0, "V1", 0.10, 1.0, 4.5)
    piso = da.do_edificio(projeto, e, lista, {p2: [da_viga]})[0]
    v1 = next(x for x in piso.vigas if x.nome == "V1")
    assert v1.n == 2 and all(abs(b.posicao - 0.10) >= 0.063 - 1e-6 for b in v1.bainhas if b.pilar_id == p2)


def test_longe_da_borda_a_capa_leva_a_forca():
    """Sem barra da borda perto, C30 com capa de 5 cm: 0,15 · 1,448 · 50 = 10,86 kN/m. Para 43,44 kN, 4,00 m; para 2 kN manda lb = 33,4 cm, que vai a 35."""
    piso, ponto = SimpleNamespace(fck=30.0), lambda s, q: (s, q)

    def entra(n):
        return dv._no_pedaco(10.0, -1.0, piso, 0.05, (), (-0.3, 0.3), 10.0, n, ponto, (1.0, 0.0), (0.0, 1.0), False)
    assert entra(43.40) == pytest.approx(4.00) and entra(2.0) == pytest.approx(0.35)


def test_emendas_fora_dos_pilares():
    """20 m com pilar de 11,00 a 11,50: a primeira barra, de 12, emendaria de 11,30 a 12,00, dentro dele com o cobrimento; recua até acabar antes de 10,97."""
    pecas = dv._dividir(0.0, 20.0, 0.70, [(11.0, 11.5)])
    assert pecas[0][0] == 0.0 and 10.90 <= pecas[0][1] <= 10.97
    assert pecas[1][0] == pytest.approx(pecas[0][1] - 0.70) and sum(pecas[-1]) == pytest.approx(20.0, abs=0.011)
    assert all(c <= 12.0 for _s, c in pecas) and dv._dividir(0.0, 9.0, 0.7, []) == ((0.0, 9.0),)


def test_forca_soma_vento_e_desaprumo():
    """Os casos somados de um grupo entram juntos na força da viga: 10 + 4 = 14 kN ao longo de x, com γ = 1,4, e não o maior deles."""
    barra = ((10.0, 0.0), (20.0, 0.0))
    nos = [dg.NoPiso("", 0.0, 10.0, 0.0, f, viga="V", barra=barra) for f in (10.0, 4.0)]
    projeto, e, _pav = _galpao_partido()
    piso = dg.Piso(e, e.pavimentos[1], 1).so(1)
    s0, s1 = piso.girado(0.0)[0].bounds[0::2]
    vento = [dg.NoPiso("P", (s0 + s1) / 2, 10.0, 0.0, -14.0)]
    original = dg.nos_do_piso
    dg.nos_do_piso = lambda *a: [dg.replace(n, s=(s0 + s1) / 2) for n in (*nos, *vento)]
    try:
        d = dg._da_direcao(piso, piso.trechos({}), SimpleNamespace(nomes={}), {"a": None}, [(0.0, ("a",))], 1.4, 1.0, None, dg.Diafragma("Piso", 1, "0°"), None)
    finally:
        dg.nos_do_piso = original
    assert not d.motivo and d.viga_kn == pytest.approx(19.6)
    (viga, onde, ((fx, fy),)), = d.por_viga
    assert (viga, onde) == ("V", barra) and (fx, fy) == pytest.approx((19.6, 0.0))


def test_na_cinta_e_na_prancha():
    """Laje alveolar sem capa: as barras vão no meio dos 20 cm, na alma de 20 cm do concreto sobre a viga, e a planta traz o quadro e o corte."""
    projeto, e = montar(v0=35.0, parede=0.80)
    secao = al.secao_por_medidas("LA20", 1.20, 0.20, 6, 0.15, 0.15)
    for pav in e.pavimentos[1:]:
        Historico(projeto).executar(al.distribuir_nas_lajes(e, [x.id for x in pav.lajes], secao, 0.0, 0.0, al.CriteriosPaineis(ate=al.ENTRADA, apoio=0.18)))
        del pav.lajes[1]
    lista, (piso, _cob) = _armar(projeto, e)
    assert piso.cinta and all(not x.motivo and x.largura == pytest.approx(0.20) for x in piso.vigas)
    assert all(b.cota == pytest.approx(4.40) for x in piso.vigas for b in x.bainhas)
    doc = dgd.documentos(projeto, e, lista)[0][0]
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert "Ligação das vigas com a laje, no vazio" in textos and any(t.startswith("VIGA N") for t in textos)
    assert len(doc.aplicacao["vigas"]) == 2 and dd.DocumentoDesenho is type(doc)


def test_detalhes_em_filas_antes_de_a_planta_diminuir(dois_pisos):
    projeto, e, lista, _a = dois_pisos
    docs, _avisos = dgd.documentos(projeto, e, lista)
    assert [d.escala for d in docs] == [50, 50]
    ferros = [o.ferro for o in docs[0].objetos if o.ferro is not None]
    assert sum(f.quantidade for f in ferros if math.dist(*f.pontos[:2]) == pytest.approx(11.35)) == 4


def test_piso_inteiro_nao_muda():
    projeto, e = montar()
    _l, armaduras = _armar(projeto, copy.deepcopy(e))
    assert all(a.vigas == () for a in armaduras)
