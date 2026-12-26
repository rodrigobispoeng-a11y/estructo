"""PRE.23g (26/12/2026, D-4100): a alça de içamento dimensionada na viga e no pilar pré-moldados. Oráculos: contas à mão, com a barra lisa A36
(fyd = 250/1,15 = 217,4 MPa), 1,3 × 3,0 do peso e o cabo a 60°, e o verificador de colisões do 3D."""
import json
import math
from dataclasses import replace
from types import SimpleNamespace

import pytest
from test_consolo_no_pilar_3d_pre13f import _peca as _com_consolo
from test_peca_armadura_pre16b import _edificio as _edificio_dos_pilares
from test_peca_armadura_pre16b import _pecas as _pilares
from test_peca_armadura_pre16b import _textos
from test_viga_capa_negativa_pre11b import _engastada
from test_viga_peca_armadura_pre16c import DENTES, _sem_forma
from test_viga_peca_armadura_pre16c import _edificio as _edificio_da_viga
from test_viga_peca_armadura_pre16c import _pecas as _vigas
from test_viga_peca_unica_pre16c import _dados

from estructo import memoria as me
from estructo.aplicacoes import alca_da_peca as al
from estructo.aplicacoes import detalhar, memorias
from estructo.aplicacoes import peca_pre_moldada_armadura as pa
from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.colisao import colocacao as co
from estructo.colisao import pilar_pre_3d as pp3
from estructo.colisao import propostas as pr
from estructo.colisao import realista as rl
from estructo.concreto import alca_icamento as ai
from estructo.geometria import secoes_pecas as sp
from estructo.pilares import memoria_pilar as mp
from estructo.pilares import processamento as pp
from estructo.pilares.arranjos import ArranjoRetangular
from estructo.vigas import peca_unica as pv

SEM_DENTES = {k: 0.0 for k in DENTES}


def _fases(furo=2.30):
    """Alças a 90 cm das pontas, no concreto de 12 MPa, e o furo de levantamento a `furo` do topo."""
    return SimpleNamespace(apoio=0.90, fck=12.0), SimpleNamespace(apoio=furo)


# --- cálculo ----------------------------------------------------------------------------------------
def test_alca_da_viga():
    """20 × 70 com 5,55 m e dentes de 25 × 35: 0,742 m³, 18,55 kN; 9,275 em cada alça; × 3,9 / sen 60° = 41,77 kN. ø10: 2 × 0,785 × 21,74 = 34,1, não
    basta; ø12,5: 53,36. No C15: fctd = 0,15 × 15^(2/3) = 0,912 MPa; lb = 12,5/4 × 217,4/0,912 = 745 mm; × 41,77/53,36 = 583. As barras ø16 a 3,93 cm acabam em
    4,73: a perna desce 70 − 4,73 − 3 − 1,25 = 61,02 cm, em inteiros 61, que já basta, e deita os 10 mínimos."""
    _p, e = _edificio_da_viga()
    a, motivo = al.da_viga(_vigas(e)[0], pv.armar(_dados()), 60.0)
    assert motivo == "" and a.phi == 12.5 and a.carga == pytest.approx(9.275) and a.fd == pytest.approx(41.77, abs=0.01)
    assert a.frd == pytest.approx(53.36, abs=0.01) and a.ancoragem == pytest.approx(0.583, abs=5e-4)
    assert a.desce == pytest.approx(0.61) and a.perna == pytest.approx(0.10)


def test_alca_do_pilar():
    """40 × 40 com 4,60 m: 18,4 kN; 9,2 × 3,9 / sen 60° = 41,43 kN. No C12: fctd = 0,786 MPa; lb = 864 mm; × 41,43/53,36 = 671. A perna desce 40 − (2,5 + 0,63 + 1,6) −
    3 − 1,25 = 31,02 cm, em inteiros 31; faltam 36,1, deitados em passos de 5: 40."""
    _p, e = _edificio_dos_pilares()
    peca = _pilares(e)[0]
    a, motivo, _fora = al.do_pilar(peca, *_fases(), 0.025, ArranjoRetangular(3, 3, 16.0), 6.3, 60.0)
    assert motivo == "" and a.phi == 12.5 and a.fd == pytest.approx(41.43, abs=0.01) and a.ancoragem == pytest.approx(0.671, abs=5e-4)
    assert a.desce == pytest.approx(0.31) and a.perna == pytest.approx(0.40)


def test_a_alca_mais_perto_do_centro_leva_mais():
    """100 kN em 10 m, alças a 2 m das pontas: com o centro a 5,5 m, momentos na outra: 100 × 3,5/6 = 58,3 kN; no meio, 50."""
    assert ai.carga_da_alca(100.0, 10.0, 2.0, 5.5) == pytest.approx(58.333, abs=1e-3) == pytest.approx(ai.carga_da_alca(100.0, 10.0, 2.0, 4.5), abs=1e-3)
    assert ai.carga_da_alca(100.0, 10.0, 2.0, 5.0) == pytest.approx(50.0)


def test_a_perna_deitada_foge_do_grampo():
    """40 × 40 com 6 ø16 na face lateral: a segunda barra fica a 3,93 + 6,43 = 10,36 cm da face oposta, e a perna cairia a 9. O grampo pode chegar a
    10,36 + 1,5 × 1,6 + 0,63 = 13,39: a perna sobe para 13,39 + 1,25 + 0,2 = 14,84, ou 25 da face de cima."""
    _p, e = _edificio_dos_pilares()
    a, _m, _fora = al.do_pilar(_pilares(e)[0], *_fases(), 0.025, ArranjoRetangular(2, 6, 16.0), 6.3, 60.0)
    assert a.desce == pytest.approx(0.25) and a.desce + a.perna >= a.ancoragem


def test_as_alcas_passam_ao_lado_do_furo_de_levantamento():
    """O furo ø5 atravessa o meio da face, a 20 cm da alça, no caminho da perna: 2,5 + 2 de concreto + 0,625 = 5,125 cm, em passos de 5 mm: 5,5. Com 4 ø16
    na face, há barra a 32,14/6 = 5,36 do meio: depois dela, 5,36 + 0,8 + 0,625 + 0,2 = 6,98, ou 7. No pilar de 20 não há largura."""
    _p, e = _edificio_dos_pilares()
    peca, resto = _pilares(e)[0], (6.3, 60.0)
    a, _m, fora = al.do_pilar(peca, *_fases(1.10), 0.025, ArranjoRetangular(3, 3, 16.0), *resto)
    assert fora == pytest.approx(0.055) and a.medidas == (12.5, 0.31, 0.40)
    assert al.do_pilar(peca, *_fases(), 0.025, ArranjoRetangular(3, 3, 16.0), *resto)[2] == 0.0
    fora = al.do_pilar(peca, *_fases(1.10), 0.025, ArranjoRetangular(4, 2, 16.0), *resto)[2]
    assert fora == pytest.approx(0.07)
    _p, e = _edificio_dos_pilares(b=0.20, h=0.60)
    assert "furo de levantamento" in al.do_pilar(_pilares(e)[0], *_fases(1.10), 0.025, ArranjoRetangular(2, 3, 16.0), *resto)[1]


def test_as_alcas_passam_ao_lado_das_bainhas_da_capa():
    """Bainha ø38 de face a face, a 40 cm da alça de cima (u = −fora) e a 2 cm do meio: 1,9 + 2 + 0,625 = 4,525 entre os eixos. Com +u para a de baixo, a de cima
    fica em −3: distância 5. A 2,5 seriam 4,5. No outro sentido da seção, a bainha a 31 cm da face, na altura da perna
    deitada, pede perna mais curta e barra mais grossa (a 40 cm: até 40 − 1,9 − 2 = 36,1) ou não deixa lugar (a 20 cm)."""
    _p, e = _edificio_dos_pilares()
    peca, resto = _pilares(e)[0], (*_fases(), 0.025, ArranjoRetangular(2, 2, 12.5), 6.3, 60.0)
    com = replace(peca, bainhas=((3.70 - 0.40, "v", 0.22, 0.038),))
    assert al.do_pilar(com, *resto)[2] == pytest.approx(0.03)
    na_altura = replace(peca, bainhas=((3.70 - 0.40, "u", 0.31, 0.038),))
    a = al.do_pilar(na_altura, *resto)[0]
    assert a.phi == 16.0 and a.alcance <= 0.361
    junto = replace(peca, bainhas=((3.70 - 0.20, "u", 0.31, 0.038),))
    assert "bainhas" in al.do_pilar(junto, *resto)[1]
    longe = replace(peca, bainhas=((3.70 - 0.40, "u", 0.20, 0.038),))
    assert al.do_pilar(longe, *resto)[0] is not None


def test_pilar_com_as_bainhas_da_viga_no_caminho():
    """O pilar que passa 1 m da viga engastada tem as bainhas da capa junto da alça de cima: ou ela passa a 2 cm delas, ou sai o motivo."""
    p, e = _engastada()
    for q in e.pilares:
        q.desnivel_topo = -1.0
    docs, avisos = detalhar.gerar(p, e, ("pilares",), pilares=pp.processar(p, e))
    vistos = 0
    for d in docs:
        m = d.aplicacao.get("modelo_3d", {})
        if not m.get("bainhas"):
            continue
        vistos += 1
        if "alca" not in m:
            assert any("sem alça" in a and d.nome.partition("=")[0] in a for a in avisos)
            continue
        c = co.do_documento(d)
        for x in (b for b in c.barras if b.aco == "A36"):
            for t in c.bainhas:
                assert min(_entre_segmentos(*i, *t.pontos) for i in zip(x.pontos, x.pontos[1:])) >= (x.bitola + t.bitola) / 2000.0
    assert vistos


@pytest.mark.parametrize("desnivel, barra", [(-1.0, ""), (-1.8, "20")])
def test_o_memorial_do_pilar_ve_as_mesmas_bainhas_da_prancha(desnivel, barra):
    """Pelo caminho do programa: a um metro acima da viga não há lugar; a 1,80 m, a perna curta da ø20 cabe antes das bainhas."""
    p, e = _engastada()
    for q in e.pilares:
        q.desnivel_topo = desnivel
    pil, vigas = pp.processar(p, e), {}
    docs, _avisos = detalhar.gerar(p, e, ("pilares", "vigas"), pilares=pil, grelhas=vigas)
    na_prancha = [" ".join(_textos(d)) for d in docs if d.aplicacao["tipo"] == pa.APLICACAO]
    memorial = repr(memorias.memorias_de_pilares(e, {"pilares": pil, "vigas": vigas}, None, p))
    assert na_prancha and all((f"ø {barra} em aço liso" if barra else "bainhas da armadura da capa") in t for t in na_prancha)
    assert ("Barra da alça" in memorial) == bool(barra)
    assert (f"ø {barra} em aço liso" if barra else "bainhas da armadura da capa") in memorial


def _entre_segmentos(a, b, c, d, n=60) -> float:
    """m, a menor distância entre pontos dos dois segmentos."""
    def em(p, q):
        return [tuple(i + (j - i) * k / n for i, j in zip(p, q)) for k in range(n + 1)]
    return min(math.dist(p, q) for p in em(a, b) for q in em(c, d))


def test_o_gancho_para_antes_do_furo_do_pino_na_viga():
    """O furo ø38 do pino a 30 cm da alça deixa 30 − 1,9 − 2 = 26,1 cm; a 10 cm, 6,1, e a perna mínima não cabe."""
    _p, e = _edificio_da_viga()
    peca, armada = _vigas(e)[0], pv.armar(_dados())
    a, _m = al.da_viga(replace(peca, furos_pino=((1.11 - 0.30, 0.10, 0.038),)), armada, 60.0)
    assert a.alcance <= 0.261
    assert "não cabe" in al.da_viga(replace(peca, furos_pino=((1.11 - 0.10, 0.10, 0.038),)), armada, 60.0)[1]


def test_peca_pesada_pede_o_dispositivo_do_fabricante():
    """30 × 110 com 14,96 m: 0,33 × 25 × 14,96 = 123 kN, menos os dentes; acima de 2 × 47,4 kN não há barra."""
    p, e = _edificio_da_viga((0.0, 15.4), 0.30, 1.10)
    (doc,), avisos = detalhar.gerar(p, e, ("vigas",))
    assert any("sem alça de barra lisa" in a and "fabricante" in a for a in avisos)
    assert any(t.startswith("Alça NÃO DIMENSIONADA") for t in _textos(doc)) and "ALÇA 2X" not in _textos(doc)
    assert "alca" not in doc.aplicacao["modelo_3d"]


def test_alma_estreita_e_calha_nao_levam_alca():
    """A peça mais estreita que a barra e os dois cobrimentos embaixo da alça, e a calha, que não tem altura no meio."""
    _p, e = _edificio_da_viga((0.0, 8.0), 0.40, 0.80, secao_peca="I", **SEM_DENTES)
    peca = _vigas(e)[0]
    armada = pv.armar(_dados(pv.secao_da_peca(peca.trechos[0].poligono, "I"), q=40.0, vao=8.0, dentes=(None, None), peso=4.15))
    assert al.da_viga(peca, armada, 60.0)[0] is not None
    armada.dados = replace(armada.dados, cobrimento=0.055)          # 12 cm de alma − 11 de cobrimentos: não passa a ø16
    assert "mais estreita" in al.da_viga(peca, armada, 60.0)[1]
    calha = replace(peca, trechos=tuple(replace(t, secao=sp.CALHA) for t in peca.trechos))
    assert "calha" in al.da_viga(calha, armada, 60.0)[1]


@pytest.mark.parametrize("graus, topo, tem", [(270.0, 1.0, False), (90.0, 1.0, True), (0.0, 1.0, True), (270.0, 2.8, True)])
def test_consolo_no_lugar_da_alca(graus, topo, tem):
    """Consolo de 20 cm de largura e 40 de altura no pilar de 4,60 m com as alças a 90 cm: só o da face das alças (270°, para −v) e na altura delas atrapalha."""
    _p, e = _edificio_dos_pilares()
    peca = replace(_pilares(e)[0], consolos=((topo, math.radians(graus), 0.0, 0.20, 0.30, 0.20, 0.20),))
    a, motivo, _fora = al.do_pilar(peca, *_fases(), 0.025, ArranjoRetangular(3, 3, 16.0), 6.3, 60.0)
    assert (a is not None) == tem and ("consolo" in motivo) != tem


# --- prancha e memória ------------------------------------------------------------------------------
def test_prancha_memoria_e_criterio_da_viga():
    p, e = _edificio_da_viga()
    _sem_forma(p)
    grelhas = {}
    (doc,), _avisos = detalhar.gerar(p, e, ("vigas",), grelhas=grelhas)
    textos = " | ".join(_textos(doc))
    assert "ALÇA 2X" in textos and "ø 12.5 A36 C=" in textos and "não usar CA-25, CA-50 ou CA-60" in textos and "cabos a 60° ou mais" in textos
    assert pdt.sobreposicoes(doc) == []
    (m,) = [x for x in memorias.memorias_de_vigas(e, {"vigas": grelhas}) if "V1" in x.elemento]
    (s,) = [s for s in m.secoes if "alças" in s.titulo]
    (v,) = [b for b in s.blocos if isinstance(b, me.Verificacao) and b.nome == "Barra da alça"]
    assert v.situacao == me.ATENDE
    next(c for c in p.criterios if c.chave == "pre_moldados_angulo_do_cabo").valor = 90.0
    (doc,), _avisos = detalhar.gerar(p, e, ("vigas",))
    assert "cabos a 90° ou mais" in " ".join(_textos(doc)) and doc.aplicacao["modelo_3d"]["alca"]["phi"] == 12.5       # 36,2 kN


def test_viga_que_tomba_pede_o_cabo_na_vertical():
    """L invertido: as alças ficam fora do centro de gravidade, e a conta do tombamento é com os cabos na vertical (D-2970)."""
    p, e = _edificio_da_viga((0.0, 8.0), 0.50, 0.60, secao_peca="L invertido", **SEM_DENTES)
    (doc,), _avisos = detalhar.gerar(p, e, ("vigas",))
    assert any("cabos na vertical, com balancim" in t for t in _textos(doc))


@pytest.fixture(scope="module")
def pilares():
    p, e = _edificio_dos_pilares(altura=8.0, b=0.30, h=0.80)
    _res, esf, _a = pm.dimensionar(p, e)
    return p, e, esf, pa.documentos(e, esf)[0]


def test_prancha_e_memoria_do_pilar(pilares):
    _p, e, esf, docs = pilares
    for doc in docs:
        textos = " | ".join(_textos(doc))
        assert "ALÇA 2X" in textos and "com o laço ao longo do pilar" in textos and pdt.sobreposicoes(doc) == []
        assert json.loads(json.dumps(doc.aplicacao)) == doc.aplicacao
    armada = next(iter(pa.pecas_da_memoria(e, esf).values()))[0]
    s = mp.secao_da_peca(armada)
    assert any(isinstance(b, me.Verificacao) and b.nome == "Barra da alça" and b.situacao == me.ATENDE for b in s.blocos)


# --- 3D ---------------------------------------------------------------------------------------------
def _das_alcas(c) -> tuple[list, list]:
    """(alças, ocorrências graves com elas)."""
    alcas = [b for b in c.barras if b.aco == "A36"]
    barras = rl.realista(c.barras, local=True, livrar=True, contatos=c.contatos, so_livres=True)
    itens = [i[0] if isinstance(i, tuple) else i.ocorrencia for i in pr.SessaoColisao(list(barras), list(c.hospedeiros), tuple(c.contatos)).itens]
    ids = {b.id for b in alcas}
    return alcas, [i for i in itens if ids & set(i.ids)]


@pytest.mark.parametrize("vao, forma, b, h, macico", [(5.99, "Retangular", 0.20, 0.70, None), (8.0, "I", 0.40, 0.80, 1.5), (6.0, "T", 0.60, 0.60, None),
                                                      (8.0, "T invertido", 0.60, 0.60, None), (13.0, "Retangular", 0.30, 0.90, None)])
def test_alcas_da_viga_no_3d(vao, forma, b, h, macico):
    """As duas saem 10 cm acima da face de cima, com as pernas na altura da prancha, sem encontrar barra nem sair do concreto."""
    p, e = _edificio_da_viga((0.0, vao), b, h, secao_peca=forma, **SEM_DENTES, **({"peca_macico": macico} if macico else {}))
    (doc,), _avisos = detalhar.gerar(p, e, ("vigas",))
    a, L = doc.aplicacao["modelo_3d"]["alca"], doc.aplicacao["comprimento"]
    alcas, encontros = _das_alcas(co.do_documento(doc))
    assert encontros == [] and len(alcas) == 2 and all(x.marca is None for x in alcas)
    for x, lugar in zip(alcas, (a["lugar"], L - a["lugar"])):
        zs, xs = [q[2] for q in x.pontos], [q[0] for q in x.pontos]
        assert (min(zs), max(zs)) == pytest.approx((h - a["desce"], h + 0.10)) and (min(xs) + max(xs)) / 2 == pytest.approx(lugar, abs=0.04 + 1e-9)


def test_alcas_do_pilar_no_3d(pilares):
    """Pilar 30 × 80 de 8,60 m: as duas na face −y, com o laço ao longo do pilar, que sai 10 cm dela."""
    doc = pilares[3][0]
    a = doc.aplicacao["modelo_3d"]["alca"]
    alcas, encontros = _das_alcas(co.do_documento(doc))
    assert encontros == [] and len(alcas) == 2
    for x, lugar in zip(alcas, (a["lugar"], 8.60 - a["lugar"])):
        ys, zs = [q[1] for q in x.pontos], [q[2] for q in x.pontos]
        assert (min(ys), max(ys)) == pytest.approx((-0.50, a["desce"] - 0.40)) and (min(zs) + max(zs)) / 2 == pytest.approx(lugar, abs=0.04 + 1e-9)
    assert [round(x.pontos[0][0], 4) for x in alcas] == [a["fora"], -a["fora"]] and a["fora"] >= 0.05          # uma de cada lado do furo


def test_alca_que_sai_por_outra_face_e_apontada():
    """O verificador só perdoa a face por onde a alça sai: virada para o lado, o laço conta como barra fora do concreto."""
    d = _com_consolo([]).aplicacao["modelo_3d"] | {"alca": {"lugar": 1.6, "phi": 12.5, "desce": 0.30, "perna": 0.40, "fora": 0.0}}
    barras, concreto, _c, _v, _b = pp3.colocar(d)
    alca = next(b for b in barras if b.aco == "A36")

    def fora(b):
        return [i for i in pr.SessaoColisao([b], concreto, ()).itens if (i[0] if isinstance(i, tuple) else i.ocorrencia).classe == "C5"]
    assert not fora(alca) and fora(replace(alca, sai_por=(1.0, 0.0, 0.0, 0.20)))
