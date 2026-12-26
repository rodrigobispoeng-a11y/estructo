"""PRE.13n (D-3706): a armadura da capa da viga pré-moldada em «Ferros em 3D», no IFC e no Viewer.

Oráculo: contas à mão. Peça 30 × 50 com capa de 15 cm e cobrimento de 2,5; vãos de 6 m, pilares de 40; a primeira peça começa em 22 cm, com o fundo a
4,00 − 0,65 = 3,35."""
import copy
import json
import math
from collections import Counter

import pytest
from test_capa_vaos_curtos_pre11f import RIGIDEZ_DA_CONTA, _modelo
from test_ligacoes_do_pilar_pre13b import com_bainhas  # noqa: F401
from test_viga_capa_negativa_pre11b import _capas, _engastada

from estructo.aplicacoes import detalhar
from estructo.bim import posicao_detalhe as pd
from estructo.bim.exportar_ifc import barras_do_edificio
from estructo.colisao import colocacao as co
from estructo.colisao import propostas as pr


def _solidos(e):
    from estructo.geometria.solidos_pecas import solidos_do_edificio
    return [x for lista in solidos_do_edificio(e).values() for x in lista]


def _graves(c):
    itens = [i[0] if isinstance(i, tuple) else i.ocorrencia for i in pr.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos)).itens]
    return [i.mensagem for i in itens if i.severidade == "grave"]


@pytest.fixture(scope="module")
def engastada():
    p, e = _engastada()
    e.documentos = detalhar.gerar(p, e, ("vigas",))[0]
    return e, _capas(e.documentos)[0]


def test_barras_da_prancha_dentro_da_capa(engastada):
    _e, doc = engastada
    d = doc.aplicacao["modelo_3d"]
    assert json.loads(json.dumps(d)) == d
    c = co.do_documento(doc)
    na_prancha = Counter()
    for o in doc.objetos:
        if o.ferro is not None:
            na_prancha[o.ferro.marca] += o.ferro.quantidade
    assert Counter(b.marca for b in c.barras) == na_prancha and all(c.grupos[b.id] for b in c.barras)
    assert not _graves(c)
    for b in c.barras:                                      # acima da junta, a 50 cm do fundo, fora os ganchos
        no_reto = sorted(p[2] for p in b.pontos)[1 if len(b.pontos) > 2 else 0:]
        assert 0.50 < min(no_reto) and max(no_reto) + b.bitola / 2000 <= 0.65 - 0.025 - 0.005


def test_a_barra_de_canto_assenta_na_dobra_do_estribo(engastada):
    """Sobre o P2, 2 ø16 nos cantos do estribo ø10 (pino de 3 cm): 2,5 + 1,0 + 0,8 = 4,3 cm da face mais (1,5 − 0,8)·(1 − 1/√2) = 0,205, 4,505. As
    do meio ficam a 21,4/3 = 7,13 da vizinha."""
    _e, doc = engastada
    c = co.do_documento(doc)
    centro = 6.0 - 0.22
    ys = sorted(b.pontos[0][1] for b in c.barras if b.bitola == 16.0 and b.pontos[0][0] < centro < b.pontos[-1][0])
    assert ys == pytest.approx([0.04505, 0.1143, 0.1857, 0.25495], abs=2e-4)
    assert {round(b.pontos[0][2], 4) for b in c.barras if b.bitola == 16.0} == {round(0.65 - 0.04505, 4)}


@pytest.fixture(scope="module")
def vaos_7_3_7_7():
    return detalhar.gerar(*_engastada(xs=(0.0, 7.0, 10.0, 17.0, 24.0), q=35.0), ("vigas",))[0]


def test_a_barra_fina_do_canto_assenta_na_dobra_com_outra_mais_grossa_no_apoio(vaos_7_3_7_7):
    """Num apoio com barras ø16 e ø12,5, o corte espaça todas pela ø16. A ø12,5 do canto do estribo ø12,5 (pino de 5 ø, 6,25 cm):
    2,5 + 1,25 + 0,625 = 4,375 cm das faces, mais (3,125 − 0,625)·(1 − 1/√2) = 0,732, 5,107."""
    d = _capas(vaos_7_3_7_7)[0].aplicacao["modelo_3d"]
    misto = [b for b in d["barras"] if b["phi"] == 12.5 and min(p[0] for p in b["pontos"]) < 700.0 < max(p[0] for p in b["pontos"])]
    de_canto = sorted((b["pontos"][0][1], max(p[2] for p in b["pontos"])) for b in misto if not 8.0 < b["pontos"][0][1] < 22.0)
    assert [y for y, _z in de_canto] == pytest.approx([5.107, 24.893], abs=2e-3)
    assert all(z == pytest.approx(65.0 - 5.107, abs=2e-3) for _y, z in de_canto)


def test_a_barra_de_canto_bem_mais_fina_que_a_do_apoio():
    """ø12,5 com ø25 no mesmo apoio e estribo ø10 (pino de 3 cm): o corte a deixa a 6,25 mm do canto. 2,5 + 1,0 + 0,625 = 4,125 cm das faces,
    mais (1,5 − 0,625)·(1 − 1/√2) = 0,256, 4,381."""
    d = _capas(detalhar.gerar(*_engastada(xs=(0.0, 9.0, 11.0, 18.0), q=20.0), ("vigas",))[0])[0].aplicacao["modelo_3d"]
    no_meio = [b for b in d["barras"] if any(min(p[0] for p in b["pontos"]) < s < max(p[0] for p in b["pontos"]) for s in (878.0, 1078.0))]
    assert {12.5, 25.0} <= {b["phi"] for b in no_meio}
    finas = [b["pontos"][1][1:] for b in no_meio if b["phi"] == 12.5 and not 8.0 < b["pontos"][1][1] < 22.0]
    assert finas and all((min(y, 30.0 - y), 65.0 - z) == pytest.approx((4.381, 4.381), abs=2e-3) for y, z in finas)


def test_as_barras_da_capa_so_encostam_na_dobra_dos_estribos(vaos_7_3_7_7):
    """Até 1 mm é o encosto (D-3706). Antes, a ø12,5 entrava 3,9 mm em três estribos da ponta da primeira peça."""
    pecas = [doc for doc in vaos_7_3_7_7 if (doc.aplicacao or {}).get("tipo") == "viga_peca"]
    assert len(pecas) == 4 and not [v for doc in pecas for v in _cruzam(doc).values() if v > 0.001]


def test_no_modelo_sobre_a_viga(engastada):
    """De −20 + 2,5 cm a 12,20 − 2,5, sobre o eixo da viga, entre 3,85 e 4,00, fora os ganchos; a N1 da capa não se soma à N1 da peça."""
    e, doc = engastada
    barras, avisos = barras_do_edificio(e, _solidos(e), {})
    capa = [b for b in barras if b.posicao.startswith("capa ")]
    assert not avisos and len(capa) == len(co.do_documento(doc).barras) and {b.elemento_id for b in capa} == {doc.aplicacao["viga_id"]}
    pontos = [p for b in capa for p in b.pontos]
    assert (min(p[0] for p in pontos), max(p[0] for p in pontos)) == pytest.approx((-0.175 + 0.00625, 12.175 - 0.00625), abs=1e-4)
    assert min(p[1] for p in pontos) == pytest.approx(-max(p[1] for p in pontos)) and max(p[2] for p in pontos) < 4.0 - 0.025
    assert {"capa N1", "N1"} <= {b.posicao for b in barras} and len({b.chave for b in barras}) == len(barras)


def test_barras_no_eixo_das_bainhas_do_pilar(com_bainhas):  # noqa: F811
    """O pilar segue acima da capa: cada barra passa a menos de 3 mm do eixo da bainha que está na fôrma dele."""
    p, e, _g, docs, _a = com_bainhas
    e = copy.deepcopy(e)
    e.documentos = [copy.deepcopy(d) for d in docs]
    barras, _avisos = barras_do_edificio(e, _solidos(e), {})
    x2 = next(q.x for q in e.pilares if q.nome == "P2")
    bainhas = [b for b in barras if b.uso == "bainha" and min(p[0] for p in b.pontos) < x2 < max(p[0] for p in b.pontos)]
    capa = [b for b in barras if b.posicao.startswith("capa ") and b.pontos[0][0] < x2 < b.pontos[-1][0]]
    assert len(bainhas) == 4 and capa
    for b in capa:
        assert min(max(abs(b.pontos[0][k] - q.pontos[0][k]) for k in (1, 2)) for q in bainhas) < 0.003


def test_repeticao_do_pavimento_e_viga_mudada(engastada):
    e, _doc = engastada
    outro = copy.deepcopy(e)
    outro.pavimentos[1].repeticoes = 2
    doc = _capas(outro.documentos)[0]
    zs = [p["z"] for p in pd.posicao_analitica(outro, doc)["elementos"]]
    assert len(zs) == len(outro.instancias_de(outro.pavimentos[1].id)) and len(set(zs)) == len(zs)
    outro.pavimentos[1].vigas[0].h = 0.60                  # a peça é outra: o desenho não serve mais
    assert pd.posicao_analitica(outro, doc) == {}
    doc.posicao_modelo = None
    barras, avisos = barras_do_edificio(outro, _solidos(outro), {})
    assert not [b for b in barras if b.posicao.startswith("capa ")] and any("sem lugar no modelo" in a for a in avisos)


@pytest.mark.parametrize("campos", (dict(xs=(0.0, 9.0, 11.0, 18.0), q=35.0), dict(xs=(0.0, 7.0, 14.0), q=45.0, capa_alma_h=0.20), dict(xs=(0.0, 8.0), q=20.0),
                                    dict(xs=(0.0, 6.0, 11.0, 19.0), q=35.0), dict(xs=(0.0, 7.0, 10.0, 17.0, 24.0), q=35.0), dict(xs=(0.0, 3.0, 6.0, 12.0), q=45.0),
                                    dict(xs=(0.0, 5.0, 9.0, 18.0), q=30.0), dict(xs=(0.0, 3.0, 9.0, 16.0), q=50.0), dict(xs=(0.0, 3.5, 6.0), q=50.0)))
def test_sem_barra_atravessada(campos):
    """Vão curto no meio, duas camadas, um vão só, duas emendas na mesma barra fina duas barras que correm só no vão no
    mesmo canto e duas de topo (vãos de 3 m)."""
    docs, _avisos = detalhar.gerar(*_engastada(**campos), ("vigas",))
    c = co.do_documento(_capas(docs)[0])
    assert not _graves(c)
    assert all([p[0] for p in b.pontos] == sorted(p[0] for p in b.pontos) for b in c.barras if b.pontos[0][1] == b.pontos[-1][1])


def test_desenho_antigo_pede_para_refazer(engastada):
    doc = copy.deepcopy(engastada[1])
    del doc.aplicacao["modelo_3d"]
    with pytest.raises(ValueError, match="refaça o detalhe"):
        co.do_documento(doc)


def test_grampo_de_ancoragem_deitado_na_ponta(monkeypatch):
    """U ø10 com a curva a 2,5 cm da face de fora do P1 (−20 + 2,5) e pernas de 40 cm: a curva fica com o eixo 5 mm para dentro, e as pernas a
    2,5 + 1 + 0,575 da face da viga de 30, com o ø envolvente de 1,15 cm: ± 10,925 do eixo."""
    from estructo.aplicacoes import viga_capa_desenho as vcd
    from estructo.colisao import capa_3d
    from estructo.vigas.armacao import GrampoAncoragem
    guardado = {}

    def com_grampo(capa, faixas):
        g = GrampoAncoragem("P1", 1, 10.0, -0.175, 0.225, 1, 40, 25, "superior")
        capa.armacao.grampos_ancoragem.append(g)
        capa.armacao.marcas[id(g)] = 99
        guardado["d"] = original(capa, faixas)
        return guardado["d"]
    original = capa_3d.dados
    monkeypatch.setattr(vcd.capa_3d, "dados", com_grampo)
    detalhar.gerar(*_engastada(), ("vigas",))
    barras, _concreto, _contatos = capa_3d.colocar(guardado["d"], "V1")
    (u,) = [b for b in barras if b.marca == 99]
    ponta, curva, volta, fim = u.pontos
    assert (curva[0], volta[0], ponta[0], fim[0]) == pytest.approx((-0.17 - 0.22, -0.17 - 0.22, 0.225 - 0.22, 0.225 - 0.22))
    assert volta[1] - curva[1] == pytest.approx(0.2185) and (volta[1] + curva[1]) / 2 == pytest.approx(0.15)
    de_cima = [b for b in barras if b.marca != 99 and b.pontos[0][0] < 0.2]
    assert all(p[2] - b.bitola / 2000 >= curva[2] + 0.005 for b in de_cima for p in b.pontos[1:])


# --- PRE.13p (D-3882): os ganchos dos estribos da peça e as barras da capa ------------------------------------------------------
def _cruzam(doc, da_capa=None) -> dict:
    """{(estribo, barra da capa): m que uma entra na outra}, com as da capa nos eixos da peça."""
    from estructo.colisao import capa_3d
    from estructo.colisao import ocorrencias as oc
    capa = capa_3d.sobre_a_peca({"da_capa": da_capa or doc.aplicacao["modelo_3d"]["da_capa"]})
    phi = {b.id: b.bitola / 1000.0 for b in capa}
    barras = [b for b in co.do_documento(doc).barras if b.papel == "estribo"]
    phi |= {b.id: b.bitola / 1000.0 for b in barras}
    return {tuple(sorted(o.ids)): sum(phi[i] for i in o.ids) / 2 - o.distancia for o in oc.interpenetracoes([*barras, *capa], ())
            if sum(i in {b.id for b in capa} for i in o.ids) == 1}


TRES_VAOS = (0.0, 9.0, 11.0, 18.0), 35.0


@pytest.fixture(scope="module")
def tres_vaos():
    """Com a rigidez da época da conta (antes da D-3610): a contagem dos cruzamentos depende das barras que saem no P2 e no P3."""
    return detalhar.gerar(*_modelo(*TRES_VAOS, RIGIDEZ_DA_CONTA), ("vigas",))[0]


def test_as_barras_da_capa_chegam_a_peca_no_lugar_do_modelo(tres_vaos):
    """A segunda peça começa 9,00 m depois da primeira: a barra que na capa vai de x a x' fica nela de x − 9,00 a x' − 9,00, na mesma altura."""
    capa = _capas(tres_vaos)[0]
    segunda = next(p for p in capa.aplicacao["modelo_3d"]["pecas"] if p["ordem"] == 2)
    assert segunda["x"] == pytest.approx(9.0)
    doc = next(d for d in tres_vaos if (d.aplicacao or {}).get("tipo") == "viga_peca" and d.aplicacao["elementos"][0][2] == 2)
    d = doc.aplicacao["modelo_3d"]
    assert json.loads(json.dumps(d)) == d
    esperadas = sorted((b.bitola, *(round(v, 4) for q in b.pontos for v in (q[0] - 9.0, q[1], q[2]))) for b in co.do_documento(capa).barras
                       if min(q[0] for q in b.pontos) < 9.0 + segunda["comprimento"] and max(q[0] for q in b.pontos) > 9.0)
    assert len(esperadas) >= 4
    assert sorted((phi, *(round(v, 4) for q in pontos for v in q)) for phi, _aco, pontos in d["da_capa"]) == [pytest.approx(x, abs=2e-4) for x in esperadas]


def test_os_ganchos_desviam_das_barras_da_capa(tres_vaos):
    """Sem saber da capa, a ponta dos ganchos entra nas barras dela em dezenas de estribos. Sabendo, nenhum; o que fica
    é o encosto de até 1 mm na dobra (D-3706)."""
    sem, com = 0, 0
    for doc in (d for d in tres_vaos if (d.aplicacao or {}).get("tipo") == "viga_peca"):
        com += len({ids for ids, v in _cruzam(doc).items() if v > 0.001})
        cego = copy.deepcopy(doc)
        capa = cego.aplicacao["modelo_3d"].pop("da_capa")
        antes = {b.id: b.pontos for b in co.do_documento(cego).barras}
        barras = co.do_documento(doc).barras
        assert {b.id for b in barras} == set(antes) and not any(b.fechada for b in barras if b.papel == "estribo")      # as mesmas barras, com ganchos
        assert all(b.pontos == antes[b.id] for b in barras if b.papel != "estribo")
        assert set(_graves(co.do_documento(doc))) <= set(_graves(co.do_documento(cego)))                               # nenhum cruzamento novo na peça
        sem += len({ids for ids, v in _cruzam(cego, capa).items() if v > 0.001})
    assert sem > 30 and com == 0


@pytest.mark.parametrize("caso", (TRES_VAOS, ((0.0, 3.0, 9.0, 16.0), 50.0), ((0.0, 7.0, 14.0), 45.0)))
def test_com_a_rigidez_do_pre_moldado_nenhum_gancho_entra_na_capa(caso):
    """PRE.13r: com a D-3610 a capa leva 2 ø25 no meio sobre os pilares internos, e os ganchos dos estribos ø12,5 das pontas entravam até 14 mm nelas.
    A ponta passa entre as duas, e nenhum estribo cruza outra barra da peça por isso."""
    desviados = 0
    for doc in (d for d in detalhar.gerar(*_modelo(*caso, {}), ("vigas",))[0] if (d.aplicacao or {}).get("tipo") == "viga_peca"):
        assert not {ids for ids, v in _cruzam(doc).items() if v > 0.001}
        cego = copy.deepcopy(doc)
        capa = cego.aplicacao["modelo_3d"].pop("da_capa")
        assert set(_graves(co.do_documento(doc))) <= set(_graves(co.do_documento(cego)))
        assert not any(b.fechada for b in co.do_documento(doc).barras if b.papel == "estribo")
        desviados += len({ids for ids, v in _cruzam(cego, capa).items() if v > 0.001})
    assert desviados


def _estribo_e_barras(phi_e, *barras):
    from estructo.colisao.barra3d import Barra3D
    canto = ((0.0, 0.0, 0.0), (0.0, 0.24, 0.0), (0.0, 0.24, 0.60), (0.0, 0.0, 0.60))
    return Barra3D("e", canto, bitola=phi_e, papel="estribo", uso="estribo", fechada=True), [
        Barra3D(f"c{k}", ((-1.0, y, z), (1.0, y, z)), bitola=phi) for k, (phi, y, z) in enumerate(barras)]


def test_a_ponta_do_gancho_desce_rente_a_barra_do_meio():
    """Estribo ø12,5 (pino 5ø: r = (62,5 + 12,5)/2 = 37,5 mm) e ø25 a 84 mm da lateral e 24 mm de cima do canto: u = 60 mm e lim = 18,75 + 1 = 19,75.
    A ponta justa corre em u = √2·37,5 = 53,03, a (60 − 53,03)/√2 = 4,9 mm do eixo. Rente, vai para u = 60 + √2·19,75 = 87,93: abraço de 34,90 mm. A
    outra ø25, 70 mm adiante (u = 130), fica a (130 − 87,93)/√2 = 29,7 mm. Assentada na dobra, como na D-551, iria a 60 + 53,03, a 12 mm dela."""
    from estructo.colisao import realista as rl
    e, barras = _estribo_e_barras(12.5, (25.0, 0.156, 0.576), (25.0, 0.086, 0.576))
    assert rl.b3.raio_dobra(e) == pytest.approx(0.0375)
    ini, fim = rl._abraco(e, 2, barras, rente=True)
    assert (ini, fim) == pytest.approx((0.0, 0.0349), abs=1e-4)
    ganchos = rl.estribo_com_ganchos(e, canto=2, local=True, abraco_ini=ini, abraco_fim=fim, rente=True)
    a, b = ganchos.pontos[-2:]
    assert math.dist(a, b) == pytest.approx(0.0375 * math.tan(math.pi / 8) + 0.0625, abs=1e-5)          # a dobra de 45° e a ponta reta de 5ø
    n = (1 / 2 ** 0.5, -1 / 2 ** 0.5)                                  # normal da ponta no plano y, z
    distancia = [abs((q.pontos[0][1] - a[1]) * n[0] + (q.pontos[0][2] - a[2]) * n[1]) for q in barras]
    assert abs(b[1] - a[1]) == pytest.approx(abs(b[2] - a[2])) and distancia == pytest.approx([0.01975, 0.0297], abs=1e-4)


def test_a_barra_grossa_no_canto_do_estribo_fino():
    """ø6,3 (pino 3ø: r = 12,6 mm) com ø25 no canto, na bissetriz (u = 0): lim = 15,65 + 1 = 16,65 > r, e as duas pontas abrem √2·(16,65 − 12,6) = 5,73 mm."""
    from estructo.colisao import realista as rl
    e, barras = _estribo_e_barras(6.3, (25.0, 0.2125, 0.5725))
    assert rl._abraco(e, 2, barras, rente=True) == pytest.approx((0.00573, 0.00573), abs=3e-5)


def test_desenho_sem_as_barras_da_capa_abre_como_antes(engastada):
    """O desenho emitido antes, sem a lista, abre; a peça de viga sem capa armada não ganha a lista."""
    e, _doc = engastada
    doc = copy.deepcopy(next(d for d in e.documentos if (d.aplicacao or {}).get("tipo") == "viga_peca"))
    n = len(co.do_documento(doc).barras)
    del doc.aplicacao["modelo_3d"]["da_capa"]
    assert len(co.do_documento(doc).barras) == n
