"""PRE.23u (D-4212): as barras que saem da mesa do painel π sem capa e passam a força da junta para a cinta. Oráculos: contas à mão nas docstrings."""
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
    lb = 33,4 cm (C30): gancho de 8 + 3 = 11 cm. Com ele, 0,7 · 33,4 · 0,309/0,785 = 9,2 cm, e valem os 10 cm do mínimo. Na mesa, C40: fbd = 2,25 · 0,21 · 40^(2/3)/1,4 = 3,95 MPa e
    lb = 1/4 · 434,8/3,95 = 27,5, que vai a 30 cm. Corte: 30 + 25 + 11 − 0,43 · 3 = 64,7, que vai a 65."""
    projeto, e, _pav, lista = de_traves
    assert max(d.junta for d in lista) == pytest.approx(6.45, abs=0.005)
    x = pp.do_edificio(projeto, e, lista)["LP1"]
    assert x.necessaria == pytest.approx(0.618, abs=1e-3) and x.n == 2 and not x.motivo
    assert (x.na_mesa, x.na_cinta, x.dobra, x.comprimento) == pytest.approx((0.30, 0.25, 0.11, 0.65))


def test_mais_barras_longe_das_nervuras(de_traves):
    """40 kN/m · 2,50 = 100 kN: 3,83 cm², 5 ø10 (3,93). Simétricas, a 15 cm ou mais, fora das nervuras de 17 cm com os 4 cm de desvio e 3 de folga."""
    projeto, e, _pav, lista = de_traves
    x = pp.do_edificio(projeto, e, _forte(lista, 40.0))["LP1"]
    assert x.necessaria == pytest.approx(3.833, abs=2e-3) and x.n == 5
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
        assert cinta.covers(fora) and fora.length == pytest.approx(b.na_cinta + (0.11 if b.gancho else 0.0), abs=5e-3)
        assert linha.distance(pilares) >= da.COBRIMENTO - 1e-6
        assert dg.Piso(e, pav, 1).tudo.exterior.distance(LineString(b.pontos[1:]) if b.gancho else linha) >= da.COBRIMENTO - 3e-3
    assert min(p.distance(q) for i, p in enumerate(linhas) for q in linhas[:i]) >= 0.05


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
    dela = [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.comprimento_cm == 65]
    assert [(f.quantidade, f.bitola) for f in dela] == [(4, 10.0)]
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert "ESPERAS DAS PONTAS DA MESA (PLANTA)" in textos and any(t.startswith("Esperas em cada ponta: 2 ø 10") for t in textos)
    (planta,), _avisos = dgd.documentos(projeto, e, lista)
    (arm,) = da.do_edificio(projeto, e, lista)
    assert sum(o.ferro.quantidade for o in planta.objetos if o.ferro is not None) == sum(b.n for b in arm.bordas) + sum(x.n for x in arm.ligacoes)
    assert any(o.anotacao is not None and o.anotacao.texto.startswith("PONTA DO DUPLO T: LP1") for o in planta.objetos)


def test_na_emissao(ao_longo):
    projeto, e, _pav, _lista = ao_longo
    docs, _avisos = detalhar.gerar(projeto, e, ("pecas",))
    assert any(o.anotacao is not None and o.anotacao.texto.startswith("Esperas em cada ponta") for d in docs if d.nome == "LP1" for o in d.objetos)
