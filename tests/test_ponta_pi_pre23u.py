"""PRE.23u (D-4212): as barras que saem da mesa do painel π sem capa e passam a força da junta para a cinta. Oráculos: contas à mão nas docstrings."""
import copy

import pytest
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union
from test_diafragma_pre23i import galpao

from estructo.aplicacoes import detalhar
from estructo.aplicacoes import diafragma_desenho as dgd
from estructo.aplicacoes import painel_pi_desenho as pid
from estructo.lajes import diafragma_armadura as da
from estructo.lajes import diafragma_cinta as dc
from estructo.lajes import diafragma_pre as dg
from estructo.lajes import junta_pi as jp
from estructo.lajes import paineis_pi as lpi
from estructo.lajes import ponta_pi as pp
from estructo.modelo import alveolares as al
from estructo.modelo.comandos import Historico


def _piso(angulo=0.0, capa=0.0, apoio=0.12):
    projeto, e, pav = galpao()
    secao = next(s for s in al.secoes_pi_genericas() if abs(s.altura - 0.5) < 1e-6)
    Historico(projeto).executar(al.distribuir_nas_lajes(e, [x.id for x in pav.lajes], secao, capa, angulo, al.CriteriosPaineis(ate=al.ENTRADA, apoio=apoio)))
    return projeto, e, pav, dg.verificar(projeto, e)


@pytest.fixture(scope="module")
def ao_longo():
    return _piso()


@pytest.fixture(scope="module")
def de_traves():
    return _piso(90.0)


def _forte(lista, junta):
    return [dg.replace(d, junta=junta) for d in lista]


def test_conta_da_ponta(de_traves):
    """Junta mais carregada com 6,45 kN/m e painel de 2,50 m: 16,1 kN; 16,1/(0,6 · 43,478) = 0,618 cm²: bastam 2 ø10. A cinta tem 40 − 12 = 28 cm; menos 3, sobram 25, menos que
    lb = 33,4 cm (C30). Reta, com 0,309 dos 0,785 cm² da barra: 33,4 · 0,309/0,785 = 13,1 cm. Cabe. Na mesa, C40: fbd = 2,25 · 0,21 · 40^(2/3)/1,4 = 3,95 MPa e
    lb = 1/4 · 434,8/3,95 = 27,5, que vai a 30 cm. Corte: 30 + 25 = 55."""
    projeto, e, _pav, lista = de_traves
    assert max(d.junta for d in lista) == pytest.approx(6.45, abs=0.005)
    x = pp.do_edificio(projeto, e, lista)["LP1"]
    assert x.necessaria == pytest.approx(0.618, abs=1e-3) and x.n == 2 and not x.motivo
    assert (x.na_mesa, x.na_cinta, x.comprimento) == pytest.approx((0.30, 0.25, 0.55))


def test_mais_barras_longe_das_nervuras(de_traves):
    """40 kN/m · 2,50 = 100 kN: 3,83 cm², 5 ø10 (3,93). Mas 33,4 · 3,83/3,93 = 32,6 cm não cabem nos 25 da cinta: com 7 (5,50), 23,3. Simétricas, a 15 cm ou mais, fora das nervuras de 17 cm com os 4 cm de desvio e 3 de folga."""
    projeto, e, _pav, lista = de_traves
    x = pp.do_edificio(projeto, e, _forte(lista, 40.0))["LP1"]
    assert x.necessaria == pytest.approx(3.833, abs=2e-3) and x.n == 7
    assert all(a + b == pytest.approx(2.50) for a, b in zip(x.lugares, x.lugares[::-1]))
    assert min(b - a for a, b in zip(x.lugares, x.lugares[1:])) >= 0.15 - 1e-9
    for y in x.lugares:
        for nervura in (0.625, 1.875):
            assert all(abs(y + s * pp.DESVIO - nervura) >= 0.085 + 0.03 + 0.005 - 1e-9 for s in (-1, 1))


def test_forca_que_nao_cabe_sai_com_motivo(de_traves):
    projeto, e, _pav, lista = de_traves
    forte = _forte(lista, 200.0)
    assert all(x.motivo and not x.n for x in pp.do_edificio(projeto, e, forte).values())
    (arm,) = da.do_edificio(projeto, e, forte)
    assert not arm.pontas and any("mais que 10 ø 10" in a for a in arm.avisos)


@pytest.mark.parametrize("qual", ["ao_longo", "de_traves"])
def test_barras_na_mesa_e_na_cinta(qual, request):
    """Cada painel leva as barras nas duas pontas; a parte de fora fica na cinta, com 3 cm até a borda e o pilar, e nenhuma encosta em outra, nem nas do painel em frente."""
    projeto, e, pav, lista = request.getfixturevalue(qual)
    (arm,) = da.do_edificio(projeto, e, lista)
    paineis = [Polygon(q.contorno) for x in pav.lajes for q in x.nervura.paineis]
    assert len(arm.pontas) == sum(2 * b.n for b in {(b.peca, b.n): b for b in arm.pontas}.values() for x in pav.lajes for q in _nomes(e, pav)[x.id] if q == b.peca)
    cinta = dc._cinta(dg.Piso(e, pav, 1)).buffer(2e-3)
    pilares = unary_union(list(dg.secoes_dos_pilares(e, [i.cota for i in e.instancias_de(pav.id)]).values()))
    linhas = [LineString(b.pontos) for b in arm.pontas]
    for b, linha in zip(arm.pontas, linhas):
        fora = linha.difference(unary_union(paineis).buffer(2e-3))
        assert cinta.covers(fora) and fora.length == pytest.approx(b.na_cinta, abs=5e-3) and not b.gancho
        assert linha.distance(pilares) >= da.COBRIMENTO - 1e-6
        assert dg.Piso(e, pav, 1).tudo.exterior.distance(linha) >= da.COBRIMENTO - 3e-3
    assert min(p.distance(q) for i, p in enumerate(linhas) for q in linhas[:i]) >= 0.05


def _menor_distancia(arm):
    linhas = [LineString(b.pontos) for b in arm.pontas]
    return min(p.distance(q) for i, p in enumerate(linhas) for q in linhas[:i])


@pytest.mark.parametrize("apoio", [0.08, 0.10, 0.12])
def test_paineis_desencontrados_nao_se_batem(apoio):
    """O painel cortado de uma laje fica no começo e o da vizinha no fim: as pontas em frente saem do alinhamento. Entre os eixos, 3 cm (2 de concreto) ou mais."""
    projeto, e, pav = galpao()
    secao = next(s for s in al.secoes_pi_genericas() if abs(s.altura - 0.5) < 1e-6)
    for i, x in enumerate(pav.lajes):
        criterios = al.CriteriosPaineis(ate=al.ENTRADA, apoio=apoio, lado=("No início", "No fim")[i % 2])
        Historico(projeto).executar(al.distribuir_nas_lajes(e, [x.id], secao, 0.0, 0.0, criterios))
    (arm,) = da.do_edificio(projeto, e, dg.verificar(projeto, e))
    assert arm.pontas and _menor_distancia(arm) >= 0.03 - 1e-6


@pytest.mark.parametrize("junta", [20.0, 30.0, 40.0])
def test_muitas_barras_sobre_a_viga_do_meio(ao_longo, junta):
    """Cinta de 16 cm entre as pontas, 13 livres: cada barra leva 13/33,4 do que pode. 20 kN/m pedem 1,92 cm²: 1,92/0,785 · 33,4/13 = 6,3, 7 barras. Com 30 seriam 9,4; com 40, 12,5,
    mais que as 10: sai aviso."""
    projeto, e, _pav, lista = ao_longo
    forte = _forte(lista, junta)
    x = pp.do_edificio(projeto, e, forte)["LP1"]
    (arm,) = da.do_edificio(projeto, e, forte)
    if junta == 40.0:
        assert not x.n and any("não ancora na cinta" in a for a in arm.avisos)
        return
    if junta == 30.0:                                          # 10 barras não cabem entre as nervuras
        assert not x.n and any("não cabem na mesa" in a for a in arm.avisos)
        return
    assert x.n == 7 and _menor_distancia(arm) >= 0.03 - 1e-6


def test_barra_longe_do_conector(ao_longo):
    """A perna do conector anda 35 · cos 45° = 24,7 cm da borda para dentro: 3 cm entre os eixos dela e da barra."""
    projeto, e, _pav, lista = ao_longo
    esperas = pp.do_edificio(projeto, e, _forte(lista, 20.0))
    conferidas = 0
    for q in lpi.pecas(e, projeto.criterios):
        x = esperas[q.nome]
        pernas = [LineString(s) for a, b, d in q.conectores.lugares for s in jp.pernas(a, b, d, q.armado.conector.ancoragem)]
        for ponta, dentro, y in [(p, s, y + s * pp.DESVIO) for y in x.lugares for p, s in ((0.0, 1.0), (q.posicao.comprimento, -1.0))]:
            barra = LineString([(ponta, y), (ponta + dentro * x.na_mesa, y)])
            assert min(barra.distance(s) for s in pernas) >= 0.03 - 1e-6
            conferidas += 1
    assert conferidas


def test_peca_em_dois_pisos(ao_longo):
    """A mesma peça num piso sem força: as barras vão junto, e a cinta estreita de lá também manda. Com os painéis do vão do meio de
    lá 2 cm para o lado, sobram 16 − 2 − 3 = 11 cm: 33,4/11 · 0,618/0,785 = 2,4, 3 barras."""
    projeto, e, pav, lista = ao_longo
    so_uma = pp.do_edificio(projeto, e, lista)["LP1"]
    assert so_uma.na_cinta == pytest.approx(0.13)
    p2, e2 = copy.deepcopy((projeto, e))
    outro = next(q for q in e2.pavimentos if q.id == pav.id)
    novo = copy.deepcopy(outro)
    novo.id, novo.nome = "outro", "Outro"
    for i, x in enumerate(novo.lajes):
        x.id = f"o{i}"
    e2.pavimentos.append(novo)
    assert pp.do_edificio(p2, e2, lista)["LP1"] == so_uma
    for q in novo.lajes[1].nervura.paineis:
        q.contorno = [(a - 0.02, b) for a, b in q.contorno]
    x = pp.do_edificio(p2, e2, lista)["LP1"]
    assert (x.n, x.na_cinta) == (3, pytest.approx(0.11))


def _nomes(e, pav):
    from estructo.modelo import pecas_alveolares as pal
    return pal.nomes(e, pav.id)


def test_cinta_estreita_avisa():
    """Painéis com 17 cm de cada lado da viga do meio, de 40: sobram 6 cm, menos 3 de cobrimento. Não ancora."""
    projeto, e, _pav, lista = _piso(apoio=0.17)
    (arm,) = da.do_edificio(projeto, e, lista)
    assert not arm.pontas and any("não ancora na cinta" in a for a in arm.avisos)


def test_com_capa_nao_tem():
    projeto, e, _pav, lista = _piso(capa=0.05)
    assert pp.do_edificio(projeto, e, lista) == {}


def test_pranchas(de_traves):
    """A barra conta uma vez: na tabela do painel, com as das duas pontas, e só em linha na planta do diafragma."""
    projeto, e, _pav, lista = de_traves
    esperas = pp.do_edificio(projeto, e, lista)
    doc = next(d for d in pid.documentos(e, projeto.criterios, esperas) if d.nome == "LP1")
    dela = [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.comprimento_cm == 55]
    assert [(f.quantidade, f.bitola) for f in dela] == [(4, 10.0)]
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert "ESPERAS DAS PONTAS DA MESA (PLANTA)" in textos and any(t.startswith("Esperas em cada ponta: 2 ø 10") for t in textos)
    (planta,), _avisos = dgd.documentos(projeto, e, lista)
    (arm,) = da.do_edificio(projeto, e, lista)
    assert sum(o.ferro.quantidade for o in planta.objetos if o.ferro is not None) == sum(b.n for b in arm.bordas) + sum(x.n for x in arm.ligacoes)
    assert any(o.anotacao is not None and o.anotacao.texto.startswith("PONTA DO DUPLO T: LP1") for o in planta.objetos)


def test_corte_da_ponta_com_a_viga_de_verdade(ao_longo):
    """Viga da borda, de 40, com o painel 12 cm dentro: a cinta tem 28. O corte da ponta mostra os dois, e não o que a barra sugere (13 + 3 = 16)."""
    projeto, e, pav, lista = ao_longo
    (arm,) = da.do_edificio(projeto, e, lista)
    d = object.__new__(dgd._Desenho)
    d.pav = pav
    medidas = {tuple(None if v is None else round(v, 2) for v in d._em_volta_da_ponta(b, dgd._direcao(b.a, b.b))) for b in arm.pontas}
    assert medidas == {(0.12, 0.28, None), (0.12, 0.16, 0.12)}


def test_na_emissao(ao_longo):
    projeto, e, _pav, _lista = ao_longo
    docs, _avisos = detalhar.gerar(projeto, e, ("pecas",))
    assert any(o.anotacao is not None and o.anotacao.texto.startswith("Esperas em cada ponta") for d in docs if d.nome == "LP1" for o in d.objetos)
