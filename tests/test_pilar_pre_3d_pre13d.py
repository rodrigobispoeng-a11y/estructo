"""PRE.13d (D-3621): armadura única do pilar pré-moldado e bainhas da capa em «Ferros em 3D», no IFC e no Viewer."""
import copy
import json
import math

import pytest

from estructo.colisao import colocacao as co
from estructo.colisao import pilar_pre_3d as pp3
from estructo.colisao import propostas as pr
from tests.test_ligacoes_do_pilar_pre13b import com_bainhas  # noqa: F401


@pytest.fixture(scope="module")
def doc(com_bainhas):  # noqa: F811
    return next(d for d in com_bainhas[3] if d.nome == "P2")


def test_barras_estribos_e_bainhas_da_peca(doc):
    """Pilar 40 × 40 de 7,60 m, cobrimento 2,5 cm: 8 ø16 de 7,55 m e um estribo por unidade da prancha, com dois grampos nas barras do
    meio das faces (D-4539: 33 cm entre cantos, mais que os 30 do critério). As bainhas ø38 vão de face a face, a
    9,30 e 16,43 cm das laterais (a conta está em `test_bainhas_no_lugar_das_barras_da_capa`), ou 10,70 e 3,57 cm do eixo."""
    c = co.do_documento(doc)
    longas = [b for b in c.barras if b.uso == "longitudinal" and b.marca]        # as alças não têm número
    estribos = [b for b in c.barras if b.uso == "estribo" and len(b.pontos) > 2]
    grampos = [b for b in c.barras if b.uso == "estribo" and len(b.pontos) == 2]
    assert len(longas) == 8 and {b.bitola for b in longas} == {16.0}
    assert all((b.pontos[0][2], b.pontos[-1][2]) == pytest.approx((0.025, 7.575)) for b in longas)
    assert len(estribos) == sum(f[2] for f in doc.aplicacao["modelo_3d"]["faixas"]) == len(grampos) / 2
    zs = [round(b.pontos[2][2], 4) for b in estribos]
    assert min(zs) > 0.025 and max(zs) < 7.575 and all(b - a > 0.0063 for a, b in zip(sorted(set(zs)), sorted(set(zs))[1:]))
    assert sorted(b.pontos[0][1] for b in c.bainhas) == pytest.approx([-0.1070, -0.0357, 0.0357, 0.1070], abs=2e-4)
    assert all((b.pontos[0][0], b.pontos[1][0]) == pytest.approx((-0.20, 0.20)) and b.bitola == 38.0 for b in c.bainhas)
    assert len(c.pecas) == 4 and not {b.id for b in c.bainhas} & {b.id for b in c.barras}
    assert json.loads(json.dumps(doc.aplicacao)) == doc.aplicacao


def _classes(barras, hospedeiros, contatos) -> set:
    s = pr.SessaoColisao(list(barras), list(hospedeiros), tuple(contatos))
    return {(i[0] if isinstance(i, tuple) else i.ocorrencia).classe for i in s.itens}


def test_sem_colisao_entre_as_barras(doc):
    """Só o cobrimento com a nervura do estribo (ø envolvente), o mesmo aviso leve do pilar moldado no local."""
    c = co.do_documento(doc)
    assert _classes(c.barras, c.hospedeiros, c.contatos) <= {"C3"}


def _dados(**k):
    return {"nome": "P1", "b": 0.40, "h": 0.60, "comprimento": 14.0, "cobrimento": 0.025, "arranjo": [2, 5], "bitola": 16.0, "estribo_mm": 5.0,
            "aco_estribo": "60A", "barras": [[1, 0.025, 1150], [2, 10.975, 300]], "faixas": [[0.025, 13.5, 90, None], [13.5, 13.975, 11, 6.3]],
            "marca_estribo": 3, "marca_cinta": 5, "aco_cinta": "50A", "grampos": [[4, 35.0, 303]], "bainhas": [[7.0, "v", 0.10, 0.038]], **k}


def test_emenda_ao_lado_grampo_e_cinta_do_topo():
    barras, _h, contatos, _v, tubos = pp3.colocar(_dados())
    por = {n: [b for b in barras if b.marca == n] for n in (1, 2, 3, 4, 5)}
    assert [len(por[n]) for n in (1, 2, 3, 5)] == [10, 10, 90, 11]
    for a, b in zip(por[1], por[2]):
        assert math.dist(a.pontos[0][:2], b.pontos[0][:2]) == pytest.approx(0.016) and frozenset((a.id, b.id)) in contatos
        assert max(abs(b.pontos[0][0]), 0.0) <= 0.20 - 0.025 - 0.005 - 0.008 + 1e-9
    assert {b.bitola for b in por[5]} == {6.3} and min(b.pontos[0][2] for b in por[5]) == pytest.approx(13.5)
    # barras a cada (60 − 2 · 4,0) / 4 = 13 cm, mais que 20 φt = 10 cm: as 3 do meio levam grampo nas 101 camadas
    assert len(por[4]) == 303
    [t] = tubos                                                        # «v»: ao longo de h, a 10 cm do canto em b
    assert t.pontos == ((-0.10, -0.30, 7.0), (-0.10, 0.30, 7.0))


def test_posicao_e_ifc_no_lugar_das_barras_da_capa(com_bainhas, tmp_path):  # noqa: F811
    """A viga fica no nível 4,00 e as barras 4,3 cm abaixo: as bainhas saem a 3,957 no mundo, com o pilar em x = 6,00."""
    import ifcopenshell

    from estructo.bim.exportar_ifc import barras_do_edificio, exportar_edificio
    from estructo.geometria.solidos_pecas import solidos_do_edificio
    p, e, _g, docs, _a = com_bainhas
    e = copy.deepcopy(e)
    e.documentos = [d for d in docs if d.aplicacao["tipo"] == "pilar_lance"]
    solidos = [x for lista in solidos_do_edificio(e).values() for x in lista]
    barras, avisos = barras_do_edificio(e, solidos, {q.id: q.nome for q in e.pilares})
    p2 = next(q for q in e.pilares if q.nome == "P2")
    tubos = [b for b in barras if b.uso == pp3.BAINHA]
    assert not avisos and len(tubos) == 12 and {b.posicao for b in tubos} == {"Bainha ø38"}
    dele = [b for b in tubos if b.elemento_id == p2.id]
    assert {round(z, 4) for b in dele for _x, _y, z in b.pontos} == {3.957}
    assert sorted({round(x, 3) for b in dele for x, _y, _z in b.pontos}) == [5.8, 6.2]
    exportar_edificio(e, tmp_path / "p.ifc", p, armaduras=True)
    m = ifcopenshell.open(str(tmp_path / "p.ifc"))
    assert len(m.by_type("IfcDiscreteAccessory")) == 12 and all(b.NominalDiameter < 0.03 for b in m.by_type("IfcReinforcingBar"))


def test_pilar_movido_avisa(com_bainhas, doc):  # noqa: F811
    from estructo.bim import posicao_detalhe as pd
    e = copy.deepcopy(com_bainhas[1])
    assert not pd.mudou(doc.posicao_modelo, pd.posicao_analitica(e, doc))
    next(q for q in e.pilares if q.nome == "P2").x += 0.10
    assert pd.mudou(doc.posicao_modelo, pd.posicao_analitica(e, doc))


def test_tekla_leva_as_barras_e_nao_as_bainhas(com_bainhas):  # noqa: F811
    from estructo.tekla.armaduras import armaduras_do_edificio, armaduras_para_tekla
    from estructo.tekla.enviar import edificio_para_tekla
    e = copy.deepcopy(com_bainhas[1])
    e.documentos = [d for d in com_bainhas[3] if d.aplicacao["tipo"] == "pilar_lance"]
    barras, _av = armaduras_do_edificio(e)
    grupos, _av = armaduras_para_tekla(barras, edificio_para_tekla(e))
    assert {g["diametro"] for x in grupos for g in x["barras"]} == {6.3, 16.0}


def test_arranque_sem_gancho_abre_em_3d():
    """Pilar do edifício de exemplo, sem fundação: o arranque reto dava «pontos repetidos» e a janela não abria."""
    from estructo.aplicacoes import detalhar
    from estructo.modelo import Obra, Projeto
    from tools.exemplo_3d import edificio_exemplo
    e = edificio_exemplo()
    docs, _a = detalhar.gerar(Projeto(obra=Obra("X", autores=["A"]), edificios=[e]), e, ("pilares",))
    assert co.do_documento(next(d for d in docs if d.nome.startswith("P1"))).barras


@pytest.mark.parametrize("mudanca", [
    {},                                                                # emenda, grampos deitados e cinta de 6,3 sobre estribo de 5
    {"faixas": [[0.025, 13.5, 90, None], [13.5, 13.975, 11, 10.0]]},   # cinta bem mais grossa que o estribo
    {"arranjo": [4, 5], "grampos": [[4, 35.0, 303], [6, 55.0, 202]]},  # grampos nos dois sentidos
])
def test_emenda_grampo_e_cinta_sem_colisao(mudanca):
    d = _dados(**mudanca)
    if "arranjo" in mudanca:                                           # em x: (40 − 2 · 3,9) / 3 = 10,7 cm, também mais que 20 φt
        d["bitola"] = 12.5
    barras, concreto, contatos, _v, _t = pp3.colocar(d)
    assert _classes(barras, concreto, contatos) <= {"C3"}


def test_grampo_em_toda_barra_e_quantidade_da_prancha():
    """2 × 6 barras com estribo ø8: a 10,4 cm uma da outra, só as que passam de 20 φt = 16 cm do canto pediriam grampo; com o critério «em toda
    barra» são as 4 do meio nas 101 camadas. Quantidade diferente da prancha não abre."""
    d = _dados(arranjo=[2, 6], estribo_mm=8.0, aco_estribo="50A", faixas=[[0.025, 13.975, 101, None]], em_toda_barra=True, grampos=[[4, 35.0, 404]])
    barras, *_r = pp3.colocar(d)
    assert sum(b.marca == 4 for b in barras) == 404
    with pytest.raises(ValueError, match="N4: 404 grampos no 3D e 303 na prancha"):
        pp3.colocar(d | {"grampos": [[4, 35.0, 303]]})
