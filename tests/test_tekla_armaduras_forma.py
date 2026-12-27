"""TK.4d (D-3651 a D-3653): a forma, as faixas e as armaduras feitas no Tekla no detalhe. Oráculo: a mudança feita à mão nas barras lidas, com as
medidas e as quantidades contadas no próprio teste."""
import copy
import math
from collections import Counter

import pytest

from estructo.aplicacoes import detalhar as dt
from estructo.desenho import comandos_documento as cd
from estructo.desenho import relacao_ferros as rf
from estructo.modelo import arquivo, comandos
from estructo.tekla.armaduras import armaduras_do_edificio
from estructo.tekla.armaduras_novas import do_envio
from estructo.tekla.atualizar import planejar
from test_fatia_viga_grelha import caso
from test_tekla_armaduras_volta import EXEMPLO, _aplicar, _base, _enviado, _id, _rebars, _resultado, _tabela, _textos  # noqa: F401

NADA = [("Resultado", "nada mudou no Tekla")]


@pytest.fixture(scope="module")
def _viga():
    feitas = {}

    def de(q):
        if q not in feitas:
            p, e, _t, _v = caso(q=q)
            comandos.aplicar(e, dt.detalhar(p, e, ("vigas",)).diferenca)
            feitas[q] = (e, *_enviado(e))
        return copy.deepcopy(feitas[q])
    return de


def _barras(lido, nome):
    return [r for r in lido["armaduras"] if r["nome"] == nome]


def _mudar(rebars, f):
    for r in rebars:
        r["barras"] = [f([list(p) for p in b]) for b in r["barras"]]


def _abas(b):
    b[0][2] += 100.0
    b[-1][2] += 100.0
    return b


def _comprimento(doc, marca):
    (p,) = [p for p in rf.posicoes(doc) if p.marca == marca]
    return p.comprimento_cm


def _ferro(doc, marca):
    return next(o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.marca == marca)


def _no_3d(e, nome):
    return sorted([round(1000 * c) for c in q] for b in armaduras_do_edificio(e)[0] if b.posicao == nome for q in b.pontos)


def _de_la(*rebars):
    return sorted([round(c) for c in q] for r in rebars for b in r["barras"] for q in b)


def _iguais(a, b, tol=3.0):
    return len(a) == len(b) and all(math.dist(p, q) <= tol for p, q in zip(a, b))


def _nova(lido, modelo, barras, nome="REFORCO", guid="novo", **outros):
    r = {**copy.deepcopy(modelo), "guid": guid, "id": "", "base": "", "nome": nome, "bitola": "10", "aco": "CA-50", "barras": barras, **outros}
    lido["armaduras"].append(r)
    return r


def _cantos(modelo, n=5, passo=200.0):
    """`n` barras em L, 90 cm deitadas e 20 cm para baixo, a cada `passo`, dentro da sapata."""
    x, y, z = modelo["barras"][0][0]
    return [[[x + k * passo, y, z + 250.0], [x + k * passo, y + 900.0, z + 250.0], [x + k * passo, y + 900.0, z + 50.0]] for k in range(n)]


# --- a forma e o comprimento ------------------------------------------------------------------------------------------
def test_abas_mais_longas_na_sapata(_base):
    e, _a, lido = _base("S3")
    original = copy.deepcopy(e.documentos[0])
    r = _rebars(lido, _id(e, "S3"), "N1")
    _mudar(r, _abas)
    plano = _aplicar(e, lido)
    d = e.documentos[0]
    assert _resultado(plano) == {"Resultado": 1, "Muda": 1, "Confira": 1}
    assert (_comprimento(original, 1), _comprimento(d, 1)) == (702, 722) and _tabela(d) == _tabela(original)
    assert Counter(_textos(d))["34"] == 2 and Counter(_textos(original))["24"] == Counter(_textos(d))["24"] + 2 and "654" in _textos(d)
    deu = [(q.primitiva.pontos, o.primitiva.pontos) for q, o in zip(original.objetos, d.objetos) if q.primitiva is not None and q != o]
    assert len(deu) == 1                                                        # a mesma barra no corte A-A
    (antes, depois), = deu
    assert [round(100 * (b[1] - a[1])) for a, b in zip(antes, depois)] == [10, 0, 0, 10]
    assert _iguais(_no_3d(e, "N1"), _de_la(*r)) and planejar(e, lido).linhas == NADA
    comandos.aplicar(e, plano.diferenca.inversa())
    assert e.documentos[0] == original


def test_barra_perde_uma_aba(_base):
    e, _a, lido = _base("S3")
    _mudar(_rebars(lido, _id(e, "S3"), "N2"), lambda b: b[:-1])
    antes = _comprimento(e.documentos[0], 2)
    _aplicar(e, lido)
    d = e.documentos[0]
    assert len(_ferro(d, 2).pontos) == 3 and Counter(_textos(d))["22"] == 1
    assert antes - _comprimento(d, 2) == pytest.approx(22, abs=1.01) and planejar(e, lido).linhas == NADA


def test_barra_reta_ganha_gancho_com_a_medida_dele(_viga):
    e, _a, lido = _viga(20.0)
    d = e.documentos[0]
    antes = _comprimento(d, 4)
    assert len(_ferro(d, 4).pontos) == 2

    def dobra(b):
        k = max((0, -1), key=lambda j: b[j][0])
        ponta = [b[k][0], b[k][1], b[k][2] + 200.0]
        return [*b, ponta] if k == -1 else [ponta, *b]
    _mudar(_barras(lido, "N4"), dobra)
    _aplicar(e, lido)
    (x0, y0), (x1, y1), (x2, y2) = _ferro(d := e.documentos[0], 4).pontos
    assert y0 == y1 and x1 == x2 and y2 - y1 == pytest.approx(0.20, abs=0.011) and x1 > x0      # para cima, na ponta da direita
    assert _comprimento(d, 4) - antes == pytest.approx(20, abs=2) and planejar(e, lido).linhas == NADA


def test_viga_barra_mais_longa_nas_duas_pontas_do_vao(_viga):
    e, _a, lido = _viga(20.0)

    def cresce(b):
        k = max((0, -1), key=lambda j: b[j][2])                                 # a ponta sem o gancho
        b[k][0] += 250.0 if b[k][0] < 2500.0 else -250.0
        return b
    _mudar(_barras(lido, "N1"), cresce)
    antes = copy.deepcopy(e.documentos[0])
    _aplicar(e, lido)
    d = e.documentos[0]
    assert (Counter(_textos(antes))["151"], Counter(_textos(d))["176"], _comprimento(antes, 1), _comprimento(d, 1)) == (2, 2, 170, 195)
    assert Counter(_textos(d))["C=195"] == 2 and "151" not in _textos(d)
    for o in d.objetos:
        if o.ferro is not None and o.ferro.marca == 1:
            a, b = max(zip(o.ferro.pontos, o.ferro.pontos[1:]), key=lambda t: math.dist(*t))
            assert a[1] == b[1]                                                 # continua deitada, e a chamada no meio dela
            perto = [q.anotacao.pontos[0][0] for q in d.objetos if q.anotacao is not None and q.anotacao.texto == "N1"]
            assert min(abs(x - (a[0] + b[0]) / 2) for x in perto) < 0.30
    assert planejar(e, lido).linhas == NADA


def test_cota_da_ponta_acompanha_a_barra(_viga):
    e, _a, lido = _viga(20.0)
    assert {"102", "C=277"} <= set(_textos(e.documentos[0]))
    _mudar(_barras(lido, "N4"), lambda b: [[x - (200.0 if x < 2500.0 else 0.0), y, z] for x, y, z in b])
    _aplicar(e, lido)
    assert {"82", "C=297"} <= set(_textos(e.documentos[0])) and "102" not in _textos(e.documentos[0])


def test_forma_de_estribo_nao_vem(_viga):
    e, _a, lido = _viga(20.0)
    _mudar(_barras(lido, "N5"), lambda b: [[x, y, z + (50.0 if z > sum(q[2] for q in b) / len(b) else 0.0)] for x, y, z in b])
    antes = copy.deepcopy(e.documentos)
    plano = _aplicar(e, lido)
    assert e.documentos == antes and _resultado(plano) == {"Resultado": 1, "Não veio": 1} and any("estribo" in t for _r, t in plano.linhas)


# --- as faixas --------------------------------------------------------------------------------------------------------
def _refazer(r, eixo, ini, fim, passo):
    """As barras com o começo entre `ini` e `fim` refeitas com outro espaçamento, na mesma extensão. Devolve quantas ficaram."""
    dentro = sorted({round(b[0][eixo]): b for b in r["barras"] if ini <= b[0][eixo] <= fim}.values(), key=lambda b: b[0][eixo])
    fora = [b for b in r["barras"] if not any(b is q for q in dentro)]         # com a repetida na junção de duas faixas
    total = dentro[-1][0][eixo] - dentro[0][0][eixo]
    n = round(total / passo)
    r["barras"] = fora + [[[c + (total * k / n if j == eixo else 0.0) for j, c in enumerate(q)] for q in dentro[0]] for k in range(n + 1)]
    return n + 1


def _faixas(doc, marca):
    return [o.ferro.faixa[3] for o in sorted((o for o in doc.objetos if o.ferro is not None and o.ferro.marca == marca and o.ferro.faixa),
                                             key=lambda o: min(p[0] for p in o.ferro.faixa[:2]))]


def test_so_a_faixa_do_meio_da_viga(_viga):
    e, _a, lido = _viga(45.0)
    d = e.documentos[0]
    antes, total = _faixas(d, 4), _tabela(d)[4][1]
    assert len(antes) == 3
    _refazer(_barras(lido, "N4")[0], 0, 1300.0, 3700.0, 200.0)
    _aplicar(e, lido)
    d = e.documentos[0]
    depois = _faixas(d, 4)
    assert depois[0] == antes[0] and depois[2] == antes[2] and depois[1] != antes[1]
    assert _tabela(d)[4][1] == sum(depois) == total + depois[1] - antes[1]
    assert antes[1] == 10 and depois[1] == round(2.386 / 0.20) + 1             # 238,6 cm entre a primeira e a última, a cada 20
    assert [t for t in _textos(d) if t == str(depois[1])] and str(sum(depois)) in _textos(d)
    assert planejar(e, lido).linhas == NADA


def test_estribos_do_pilar_em_todos_os_lances(_base):
    e, _a, lido = _base("P2")
    antes = [_tabela(d) for d in e.documentos]
    conta = Counter()
    for r in _rebars(lido, _id(e, "P2"), "N2", "N3"):
        z = [b[0][2] for b in r["barras"]]
        conta[r["nome"]] += _refazer(r, 2, min(z), max(z), 100.0) if max(z) - min(z) > 2000.0 else len(z)
    plano = _aplicar(e, lido)
    assert _resultado(plano) == {"Resultado": 1, "Muda": 2}
    for m in (2, 3):
        assert sum(_tabela(d)[m][1] for d in e.documentos) == conta[f"N{m}"] > sum(t[m][1] for t in antes)
    assert all(_tabela(d)[m] == t[m] for d, t in zip(e.documentos, antes) for m in t if m not in (2, 3))
    assert planejar(e, lido).linhas == NADA


def test_estribo_com_a_chamada_de_outro_so_vem_com_ele(_base):
    e, _a, lido = _base("P2")
    for r in _rebars(lido, _id(e, "P2"), "N2"):
        z = [b[0][2] for b in r["barras"]]
        if max(z) - min(z) > 2000.0:
            _refazer(r, 2, min(z), max(z), 100.0)
    plano = planejar(e, lido)
    assert plano.diferenca.vazia and any("também é de N3" in t for _r, t in plano.linhas)


# --- as feitas no Tekla -----------------------------------------------------------------------------------------------
def test_feita_no_tekla_vira_posicao_nova(_base, tmp_path):
    e, _a, lido = _base("S3")
    original = copy.deepcopy(e.documentos[0])
    (m,) = _rebars(lido, _id(e, "S3"), "N2")
    r = _nova(lido, m, _cantos(m))
    plano = _aplicar(e, lido)
    d = e.documentos[0]
    f = _ferro(d, 3)
    assert _resultado(plano) == {"Resultado": 1, "Nova": 1} and any("5 barras ø10 c/20" in t and "REFORCO" in t for _r, t in plano.linhas)
    assert _tabela(d) == {**_tabela(original), 3: (10.0, 5)} and f.espacamento_chamada == pytest.approx(0.20)
    assert sorted(round(100 * math.dist(a, b)) for a, b in zip(f.pontos, f.pontos[1:])) == [20, 90]
    assert max(y for _x, y in f.pontos) < min(y for o in original.objetos if o.ferro is not None for _x, y in o.ferro.pontos)
    assert _iguais(_no_3d(e, "N3"), _de_la(r)) and planejar(e, lido).linhas == NADA
    projeto = arquivo.abrir(EXEMPLO)
    projeto.edificios[0] = e
    arquivo.salvar(projeto, tmp_path / "a.estr")
    novo = arquivo.abrir(tmp_path / "a.estr").edificios[0]
    assert novo.documentos[0] == d and _iguais(_no_3d(novo, "N3"), _de_la(r)) and planejar(novo, lido).linhas == NADA
    comandos.aplicar(e, plano.diferenca.inversa())
    assert e.documentos[0] == original


def test_a_que_veio_muda_e_some_no_tekla(_base):
    e, _a, lido = _base("S3")
    (m,) = _rebars(lido, _id(e, "S3"), "N2")
    r = _nova(lido, m, _cantos(m))
    _aplicar(e, lido)
    r["bitola"], r["barras"] = "12.5", _cantos(m, 7, 150.0)
    _aplicar(e, lido)
    assert _tabela(e.documentos[0])[3] == (12.5, 7) and _ferro(e.documentos[0], 3).espacamento_chamada == pytest.approx(0.15)
    assert _iguais(_no_3d(e, "N3"), _de_la(r)) and planejar(e, lido).linhas == NADA
    r["barras"] = [[[x + 300.0, y, z] for x, y, z in _cantos(m, 1)[0]]]         # uma só, noutro lugar
    _aplicar(e, lido)
    assert _tabela(e.documentos[0])[3] == (12.5, 1) and _ferro(e.documentos[0], 3).espacamento_chamada is None
    r["barras"] = [[[x + 300.0, y, z] for x, y, z in b] for b in r["barras"]]
    _aplicar(e, lido)
    assert _iguais(_no_3d(e, "N3"), _de_la(r)) and planejar(e, lido).linhas == NADA
    lido["armaduras"].remove(r)
    plano = planejar(e, lido)
    assert plano.diferenca.vazia and _resultado(plano) == {"Resultado": 1, "Não veio": 1}


def test_o_envio_nao_repete_a_feita_no_tekla(_base):
    e, _a, lido = _base("S3")
    (m,) = _rebars(lido, _id(e, "S3"), "N2")
    r = _nova(lido, m, _cantos(m))
    _aplicar(e, lido)
    donos: list = []
    barras, _ = armaduras_do_edificio(e, donos)

    def vai(de, conhecidas, substituir):
        ficam, avisos = do_envio(e, barras, donos, de, conhecidas, substituir)
        return sum(b.posicao == "N3" for b in ficam), len(barras) - len(ficam), bool(avisos)
    assert vai(lido, {"x": 1}, False) == (0, 5, True) and vai(lido, {"x": 1}, True) == (0, 5, True)
    sem = {**lido, "armaduras": [q for q in lido["armaduras"] if q is not r]}
    assert vai(sem, {"x": 1}, False) == (0, 5, True)                            # apagada lá: não volta sozinha
    assert vai(sem, {"x": 1}, True) == (5, 0, False) and vai({}, {}, False) == (5, 0, False)      # pedida, ou noutro modelo


def test_a_nova_segue_o_editor(_base):
    e, _a, lido = _base("S3")
    (m,) = _rebars(lido, _id(e, "S3"), "N2")
    r = _nova(lido, m, _cantos(m))
    _aplicar(e, lido)
    d = e.documentos[0]
    o = next(o for o in d.objetos if o.ferro is not None and o.ferro.marca == 3)
    cd.HistoricoDocumento(d).executar(cd.editar_ferro(d, o.id, marca=8))
    assert _iguais(_no_3d(e, "N8"), _de_la(r)) and planejar(e, lido).linhas == NADA      # outra numeração, a mesma armadura
    cd.HistoricoDocumento(d).executar(cd.apagar(d, [o.id]))
    assert not _no_3d(e, "N8") and any(q == "Nova" for q, _t in planejar(e, lido).linhas)


def test_detalhe_de_varios_pilares_so_com_a_armadura_em_todos(_base):
    e, _a, lido = _base("P1=P4=P9")
    ids = [_id(e, n) for n in ("P1", "P4", "P9")]
    p0 = next(p for p in e.pilares if p.id == ids[0])

    def reta(ident, k):
        p = next(p for p in e.pilares if p.id == ident)
        c, s = math.cos(p.angulo - p0.angulo), math.sin(p.angulo - p0.angulo)
        (r,) = [r for r in lido["armaduras"] if r["peca"].startswith(ident) and r["nome"] == "N2" and min(b[0][2] for b in r["barras"]) > 0][:1]
        x, y = 1000.0 * p.x + 20.0 * c, 1000.0 * p.y + 20.0 * s
        return _nova(lido, r, [[[x, y, 500.0], [x, y, 2500.0]]], guid=f"n{k}")
    reta(ids[0], 0)
    plano = planejar(e, lido)
    assert plano.diferenca.vazia and any("mais de um lugar" in t for _r, t in plano.linhas)
    reta(ids[1], 1)
    reta(ids[2], 2)
    plano = _aplicar(e, lido)
    assert _resultado(plano) == {"Resultado": 1, "Nova": 1}, plano.linhas
    (texto,) = [t for r, t in plano.linhas if r == "Nova"]
    assert len(_no_3d(e, texto.split(":")[0].split()[-1])) == 6                 # uma barra de dois pontos em cada pilar
    assert planejar(e, lido).linhas == NADA


@pytest.mark.parametrize("barras,motivo", [
    (lambda m: [[[0.0, 0.0, 0.0], [900.0, 0.0, 0.0], [900.0, 300.0, 0.0], [900.0, 300.0, 400.0]]], "mais de um plano"),
    (lambda m: [[[0.0, 100.0 * k, 0.0], [900.0 + 50.0 * k, 100.0 * k, 0.0]] for k in range(9)], "comprimento variável"),
])
def test_a_que_o_desenho_nao_mostra_e_listada(_base, barras, motivo):
    e, _a, lido = _base("S3")
    (m,) = _rebars(lido, _id(e, "S3"), "N2")
    _nova(lido, m, barras(m))
    plano = planejar(e, lido)
    assert plano.diferenca.vazia and any(r == "Só no Tekla" and motivo in t for r, t in plano.linhas), plano.linhas


def test_elemento_sem_detalhe_e_listado(_base):
    e, _a, lido = _base("S3")
    (m,) = _rebars(lido, _id(e, "S3"), "N2")
    outra = next(p["guid"] for p in lido["pecas"] if str(p.get("id", "")).startswith(_id(e, "S4")))
    _nova(lido, m, _cantos(m), peca=outra)
    plano = planejar(e, lido)
    assert plano.diferenca.vazia and any("ainda não tem detalhe" in t for _r, t in plano.linhas), plano.linhas
