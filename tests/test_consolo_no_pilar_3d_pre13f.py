"""PRE.13f (D-3625): a armadura dos consolos junto da do pilar pré-moldado em «Ferros em 3D», no IFC e no Tekla."""
import copy
import json
import math
from collections import Counter
from types import SimpleNamespace

import pytest

from estructo.aplicacoes import consolo_desenho as cd
from estructo.aplicacoes import consolos_do_modelo as cdm
from estructo.aplicacoes import detalhar
from estructo.colisao import colocacao as co
from estructo.colisao import consolo_no_pilar as cnp
from estructo.colisao import pilar_pre_3d as pp3
from estructo.colisao import propostas as pr
from estructo.concreto import consolo as cc
from estructo.concreto import pino_consolo as pn
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.pilares import processamento as pp
from tests.test_consolo_global_p12e1c2 import pre_moldado_continuo


@pytest.fixture(scope="module")
def modelo():
    """Três pilares 40 × 40 de 8,60 m, consolos de 40 × 40 com a base a 3,59 e a 7,59 m do pé; no P2, dos dois lados."""
    p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, ((0, 0), (1, 180), (1, 0), (2, 180)), repeticoes=2)
    docs, _a = detalhar.gerar(p, e, ("pilares",), pilares=pp.processar(p, e))
    return p, e, {d.nome: d for d in docs}


def _classes(c) -> set:
    s = pr.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos))
    return {getattr(i[0] if isinstance(i, tuple) else i.ocorrencia, "classe", "nó") for i in s.itens}


def _tem_oposto(consolos, k: int) -> bool:
    (graus, larg, fg, *desce) = consolos[k]
    return any((g - graus) % 360 == 180 and (larg_, fg_, d) == (larg, fg, desce) for g, larg_, fg_, *d in consolos)


def _peca(consolos, *, b=0.40, h=0.40, arranjo=(3, 3), bitola=20.0, grampos=((3, 35.0, 134),)):
    """Um pilar de 8 m com os consolos (direção em graus, largura, reação em kN e, se houver, a descida do tirante em m) no topo 4,00, sem o modelo do edifício."""
    lista, armados = [], {}
    for k, (graus, larg, fg, *desce) in enumerate(consolos):
        lista.append((4.0, math.radians(graus), 0.0, larg, 0.40, 0.20, 0.20))
        r = cc.calcular(cc.DadosConsolo(f"C{k + 1}", larg, 0.40, 0.20, 0.20, 0.21, h if graus % 180 else b, 0.025, 40.0, fg, 0.0, 0.0, 0.0,
                                        almofada=None, pino=pn.DadosPino(20.0, 0.21, 0.35, 0.01, (0.35, larg - 0.05), 40.0), desce=desce[0] if desce else 0.0,
                                        cobrimento_no_estribo=True, oposto=_tem_oposto(consolos, k)))
        armados[f"id{k}"] = (f"C{k + 1}", r)
    n = len(lista)
    peca = pc.Peca(pc.PILAR, "x", "pav", "P1", (pc.TrechoPeca(0.0, 8.0, 0.0, b, 0.0, h, b * h, ((0, 0), (b, 0), (b, h), (0, h))),),
                   consolos=tuple(lista), nomes_consolos=("CS",) * n, pinos=(None,) * n, ids_consolos=tuple(armados))
    d = {"nome": "P1", "b": b, "h": h, "comprimento": 8.0, "cobrimento": 0.025, "arranjo": list(arranjo), "bitola": bitola, "estribo_mm": 6.3,
         "aco_estribo": "50A", "barras": [[1, 0.025, 795]], "faixas": [[0.025, 3.0, 20, None], [3.0, 5.0, 26, None], [5.0, 7.975, 21, None]],
         "marca_estribo": 2, "grampos": [list(g) for g in grampos], "em_toda_barra": bool(grampos), "bainhas": [],
         "consolos": {"x": cnp.dados(peca, armados)}}
    assert json.loads(json.dumps(d)) == d
    return SimpleNamespace(nome="P1", objetos=[], aplicacao={"tipo": "pilar_lance", "modelo_3d": d})


def test_as_barras_sao_as_do_detalhe_do_consolo(modelo):
    """As quantidades de cada posição do detalhe dos dois opostos, uma vez por andar, e o tirante passante no lugar: as pontas a 20 + 40 − 2,5 = 57,5 cm do eixo do pilar e o
    eixo na altura útil. Com ø12,5 por baixo do estribo ø8 (D-3700), a 40 − 2,5 − 0,8 − 1,25/2 = 36,08 cm da base: 3,951 e 7,951 m do pé."""
    p, e, docs = modelo
    calculados = {x.consolo.nome: x.resultado for x in cdm.calcular(p, e)}
    c = co.do_documento(docs["P2"])
    esperado = Counter()
    for n, i in enumerate(cd.itens(calculados["C2"]), 1):
        esperado[n] += 2 * i.n
    dos_dois = [b for b in c.barras if b.elemento.partition(" (")[0] in ("C2", "C3")]
    assert Counter(b.marca for b in dos_dois) == esperado
    tirantes = [b for b in dos_dois if b.marca == 1]
    assert {tuple(sorted(round(q[0], 4) for q in b.pontos)) for b in tirantes} == {(-0.575, 0.575)}
    assert {round(q[2], 3) for b in tirantes for q in b.pontos} == {3.951, 7.951}
    assert len({b.id for b in c.barras}) == len(c.barras)
    assert sorted(h.id for h in c.hospedeiros) == ["Consolo C2", "Consolo C2 (2)", "Consolo C3", "Consolo C3 (2)", "P2"]


def test_sem_colisao_no_modelo(modelo):
    """Um consolo só ou os dois opostos: nada se atravessa, e com o tirante passante (D-3702) não há dobras juntas."""
    _p, _e, docs = modelo
    assert _classes(co.do_documento(docs["P1"])) <= {"C3"} and _classes(co.do_documento(docs["P2"])) <= {"C3"}


def test_o_estribo_do_pilar_desvia_sem_mudar_a_quantidade(modelo):
    _p, _e, docs = modelo
    andou = []
    quatro = _peca(((0, 0.40, 200.0), (180, 0.40, 200.0), (90, 0.40, 200.0, 0.02), (270, 0.40, 200.0, 0.02)))
    for nome, doc in (("P1", docs["P1"]), ("P2", docs["P2"]), ("P1", quatro)):
        d = doc.aplicacao["modelo_3d"]
        com, sem = (sorted(b.pontos[0][2] for b in pp3.colocar(x)[0] if b.marca == d["marca_estribo"] and b.elemento == nome)
                    for x in (d, {k: v for k, v in d.items() if k != "consolos"}))
        assert len(com) == len(sem) == sum(f[2] for f in d["faixas"])
        assert all(abs(a - b) <= cnp.NO_ESTRIBO + 1e-9 for a, b in zip(com, sem))
        andou.append(com != sem)
    assert any(andou)
    assert all(b - a > 0.0063 for a, b in zip(com, com[1:]))


def test_consolos_em_faces_vizinhas_cruzam_em_camadas():
    """Os dois tirantes ø16 na mesma altura: o cálculo põe o segundo 2 cm mais baixo (D-3627), mais que o diâmetro com as nervuras (18,4 mm), e
    o 3D usa essa altura."""
    doc = _peca(((0, 0.40, 200.0), (90, 0.40, 200.0, 0.02)))
    c = co.do_documento(doc)
    z = {n: {round(b.pontos[-1][2], 4) for b in c.barras if b.elemento == n and b.marca == 1} for n in ("C1", "C2")}
    [z1], [z2] = z["C1"], z["C2"]
    assert {b.bitola for b in c.barras if b.elemento == "C1" and b.marca == 1} == {16.0}
    assert z1 - z2 == pytest.approx(0.02)
    assert not {"C1", "C5", "nó"} & _classes(c)


@pytest.mark.parametrize("campos", [
    {"consolos": ((0, 0.40, 200.0), (180, 0.40, 200.0)), "h": 0.60, "grampos": ((3, 55.0, 67), (4, 35.0, 67))},      # mais estreito que o pilar
    {"consolos": ((0, 0.60, 300.0),), "b": 0.50, "h": 0.60, "grampos": ((3, 55.0, 67), (4, 45.0, 67))},
])
def test_consolo_com_grampos_no_pilar_sem_colisao(campos):
    assert not {"C1", "C5", "nó"} & _classes(co.do_documento(_peca(**campos)))


def test_no_congestionado_mostra_a_colisao():
    """Quatro consolos num pilar de 40 com tirantes ø16: não cabe, e o programa não esconde; nenhuma barra sai do concreto."""
    c = _classes(co.do_documento(_peca([(g, 0.40, 200.0) for g in (0, 90, 180, 270)])))
    assert "C1" in c or "nó" in c
    assert "C5" not in c


def test_pilares_do_mesmo_desenho_com_consolos_diferentes():
    doc = _peca(((0, 0.40, 80.0),))
    outro = _peca(((0, 0.40, 200.0),))
    doc.aplicacao["modelo_3d"]["consolos"]["y"] = outro.aplicacao["modelo_3d"]["consolos"]["x"]
    phi = {k: {b.bitola for b in co.do_documento(doc, pilar=k).barras if b.elemento == "C1" and b.marca == 1} for k in ("x", "y", "z", None)}
    assert phi["x"] != phi["y"] and phi[None] == phi["x"] and phi["z"] == set()


def test_ifc_e_tekla_com_a_posicao_do_consolo(modelo, tmp_path):
    """A N1 do consolo C1 sai «C1 N1», no pilar dele. O pé do cálice fica a −0,60: o tirante do primeiro andar a 3,951 − 0,60 = 3,351."""
    import ifcopenshell

    from estructo.bim import posicao_detalhe as pd
    from estructo.bim.exportar_ifc import barras_do_edificio, exportar_edificio
    from estructo.geometria.solidos_pecas import solidos_do_edificio
    from estructo.tekla.armaduras import armaduras_do_edificio, armaduras_para_tekla
    from estructo.tekla.enviar import edificio_para_tekla
    p, e, docs = modelo
    e = copy.deepcopy(e)
    e.documentos = list(docs.values())
    solidos = [x for lista in solidos_do_edificio(e).values() for x in lista]
    barras, avisos = barras_do_edificio(e, solidos, {q.id: q.nome for q in e.pilares})
    p1 = next(q for q in e.pilares if q.nome == "P1")
    tirantes = [b for b in barras if b.posicao == "C1 N1"]
    assert not avisos and {b.elemento_id for b in tirantes} == {p1.id}
    assert {round(b.pontos[-1][2], 3) for b in tirantes} == {3.351, 7.351}
    exportar_edificio(e, tmp_path / "p.ifc", p, armaduras=True)
    assert len(ifcopenshell.open(str(tmp_path / "p.ifc")).by_type("IfcReinforcingBar")) == len(barras)
    grupos, avisos = armaduras_para_tekla(armaduras_do_edificio(e)[0], edificio_para_tekla(e))
    assert not avisos and grupos
    # o consolo que muda de lugar pede o detalhe de novo
    assert not pd.mudou(docs["P1"].posicao_modelo, pd.posicao_analitica(e, docs["P1"]))
    next(c for c in e.pavimentos[1].consolos if c.nome == "C1").rebaixo += 0.05
    assert pd.mudou(docs["P1"].posicao_modelo, pd.posicao_analitica(e, docs["P1"]))
    assert not pd.mudou(docs["P3"].posicao_modelo, pd.posicao_analitica(e, docs["P3"]))


def test_o_grampo_do_meio_abraca_pelo_outro_lado_da_alca(modelo):
    """D-4539: no P2 o grampo da barra do meio corria dentro do gancho das duas alças; passa para o outro lado da barra, à mesma distância dela."""
    _p, _e, docs = modelo
    d = docs["P2"].aplicacao["modelo_3d"]
    com, sem = ({b.id: b for b in pp3.colocar(x)[0] if b.elemento == "P2" and len(b.pontos) == 2 and b.uso == "estribo"}
                for x in (d, {k: v for k, v in d.items() if k != "alca"}))
    mudaram = [i for i in com if com[i].pontos != sem[i].pontos]
    assert com.keys() == sem.keys() and mudaram
    assert any(com[i].pontos[0][1] == pytest.approx(-sem[i].pontos[0][1]) and com[i].pontos[0][2] == sem[i].pontos[0][2] for i in mudaram)
