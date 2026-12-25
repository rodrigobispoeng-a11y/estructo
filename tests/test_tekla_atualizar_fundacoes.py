"""TK.3d: as fundações no «Atualizar pelo Tekla». Oráculo: a mudança feita à mão nas peças lidas."""
import copy

import pytest

from estructo.modelo import Obra, Projeto, adicionar_edificio, comandos, validar
from estructo.modelo.blocos import contorno_na_planta, estacas_na_planta
from estructo.tekla.atualizar import planejar
from estructo.tekla.receber import tekla_para_edificio
from test_tekla_atualizar import _exemplo, _mover, exemplo  # noqa: F401


@pytest.fixture(params=("do Estructo", "feito no Tekla"))
def caso(request, exemplo):  # noqa: F811
    """(edifício, leitura, peças de um elemento) da obra enviada e da importada."""
    e, lido, nativo = exemplo
    if request.param == "feito no Tekla":
        lido = nativo
        e = tekla_para_edificio(copy.deepcopy(lido))[0]
    fundacao = e.pavimentos[0]
    return e, lido, fundacao


def _peca(lido, nome):
    return next(p for p in lido["pecas"] if p["nome"] == nome)


def _aplicar(e, lido):
    antes = {p.id for p in e.pilares}
    plano = planejar(e, lido)
    comandos.aplicar(e, plano.diferenca)
    e.ponte_tekla = plano.registro()
    assert {p.id for p in e.pilares} == antes and planejar(e, lido).diferenca.vazia
    projeto = Projeto(obra=Obra(nome="OBRA-1"))
    adicionar_edificio(projeto, copy.deepcopy(e))
    assert not [p for p in validar(projeto) if p.severidade == "erro" and any(k in p.caminho for k in ("sapatas", "blocos", "tubuloes"))]
    return [q for q in plano.linhas if q[0] != "Resultado"]


def _caixa(f):
    xs, ys = zip(*contorno_na_planta(f))
    return pytest.approx((min(xs), max(xs), min(ys), max(ys)), abs=1e-3)


def _por_nome(lista, nome):
    return next(x for x in lista if x.nome == nome)


def test_sapata_maior(caso):
    """20 cm a mais para a direita na S4; o resto dela fica: pilar, borda, dados do solo."""
    e, lido, f = caso
    s = _por_nome(f.sapatas, "S4")
    s.tensao_admissivel = 250.0
    p = _peca(lido, "S4")
    x1 = max(q["p"][0] for q in p["contorno"])
    area = 1.2 * 1.5
    for q in p["contorno"]:
        if q["p"][0] == x1:
            q["p"][0] += 200.0
    p["volume"] = p["volume"] * 1.4 * 1.5 / area
    linhas = _aplicar(e, lido)
    s = _por_nome(f.sapatas, "S4")
    assert ("Muda", "S4: base 120×150 → 140×150") in linhas and (-0.6, 0.8, 4.25, 5.75) == _caixa(s)
    assert (s.tensao_admissivel, len(s.pilares), s.altura) == (250.0, 1, 0.6)


def test_sapata_mais_alta(caso):
    e, lido, f = caso
    p = _peca(lido, "S6")
    p["height"] += 100.0
    p["perfil"] = f"{p['height']:g}"
    p["minimo"][2] -= 100.0
    p["volume"] += 1.3 * 1.6 * 0.1 * 1e9                               # mais 10 cm na borda, o mesmo tronco em cima
    assert ("Muda", "S6: altura 60 cm → 70 cm") in _aplicar(e, lido)
    s = _por_nome(f.sapatas, "S6")
    assert (s.altura, s.altura_borda) == pytest.approx((0.7, 0.35), abs=2e-3)


def test_sapata_levada_para_longe_se_solta_do_pilar(caso):
    e, lido, f = caso
    _mover(_peca(lido, "S5"), 0.0, 3000.0, 0.0)
    linhas = _aplicar(e, lido)
    s = _por_nome(f.sapatas, "S5")
    assert any("se solta" in t for _r, t in linhas) and s.pilares == [] and s.plataforma_solta and s.altura_borda == pytest.approx(0.25)
    assert (-0.6, 0.6, 12.8, 14.2) == _caixa(s)


def test_pilar_e_sapata_movidos_juntos(caso):
    e, lido, f = caso
    pilar = next(p for p in e.pilares if p.id == _por_nome(f.sapatas, "S4").pilares[0])
    for p in lido["pecas"]:
        if p["nome"] in (pilar.nome, "S4"):
            _mover(p, 300.0, 0.0, 0.0)
    linhas = _aplicar(e, lido)
    s = _por_nome(f.sapatas, "S4")
    assert len(linhas) == 2 and s.pilares == [pilar.id] and (-0.3, 0.9, 4.25, 5.75) == _caixa(s)


def test_estaca_que_anda_uma_que_sai_e_outra_que_entra(caso):
    e, lido, f = caso
    b = _por_nome(f.blocos, "B2")
    b.estacas = [type(s)(**{**vars(s), "adm_compressao": 500.0}) for s in b.estacas]
    dela = sorted((p for p in lido["pecas"] if p["nome"] == "ESTACA" and 12000 < p["linha"][0][0] < 16000 and 4000 < p["linha"][0][1] < 6000),
                  key=lambda p: p["linha"][0][:2])
    _mover(dela[0], -50.0, 0.0, 0.0)
    lido["pecas"].remove(dela[2])
    nova = copy.deepcopy(dela[3])
    _mover(nova, 0.0, -600.0, 0.0)                                     # entre as duas do meio
    nova.update(id="", tipo="", base=None, pavimento="", guid="nova")
    lido["pecas"].append(nova)
    linhas = _aplicar(e, lido)
    assert [t for _r, t in linhas] == ["B2: estacas 6 Ø40 → 6 Ø40"]
    b = _por_nome(f.blocos, "B2")
    x = {(round(q[0], 2), round(q[1], 2)): s.adm_compressao for s, q in estacas_na_planta(b)}
    assert x == {(12.75, 4.4): 500.0, (12.8, 5.6): 500.0, (14.0, 5.6): 500.0, (14.0, 5.0): 500.0, (15.2, 4.4): 500.0, (15.2, 5.6): 500.0}
    assert [s.id for s in b.estacas] == [f"E{k}" for k in range(1, 7)] and len(b.pilares) == 1


def test_bloco_movido_inteiro_leva_as_estacas(caso):
    e, lido, f = caso
    b = _por_nome(f.blocos, "B3")
    locais = [(s.x, s.y) for s in b.estacas]
    for p in lido["pecas"]:
        if p["nome"] == "B3" or p["nome"] == "ESTACA" and p["linha"][0][1] == pytest.approx(10500.0, abs=1.0):
            _mover(p, 100.0, 0.0, 0.0)
    linhas = _aplicar(e, lido)
    b = _por_nome(f.blocos, "B3")
    assert [t.split(":")[0] for _r, t in linhas] == ["B3"] and (13.75, 14.45, 10.15, 10.85) == _caixa(b)
    assert [v for s in b.estacas for v in (s.x, s.y)] == pytest.approx([v for q in locais for v in q], abs=1e-6)


def test_sapata_nova_e_sapata_apagada(caso):
    e, lido, f = caso
    p = copy.deepcopy(_peca(lido, "S6"))
    _mover(p, 0.0, 20000.0, 0.0)
    p.update(id="", tipo="", base=None, pavimento="", guid="nova", nome="FOOTING")
    lido["pecas"].append(p)
    n = len(f.sapatas)
    linhas = _aplicar(e, lido)
    assert sorted(r for r, _t in linhas) == ["Cria", "Não veio"] and len(f.sapatas) == n + 1 and f.sapatas[-1].pilares == []
    e.ponte_tekla = planejar(e, lido).registro()                       # a primeira comparação ligou as peças
    lido["pecas"] = [q for q in lido["pecas"] if q["nome"] != "S8"]
    plano = planejar(e, lido)
    assert [t for r, t in plano.linhas if r == "Apagado no Tekla"] == ["sapata S8 (Fundação)"]


def test_viga_alavanca_mais_larga(exemplo):  # noqa: F811
    e, lido, _ = exemplo
    p = _peca(lido, "VA1")
    p.update(width=300.0, perfil="700*300")
    assert _aplicar(e, lido) == [("Muda", "VA1: seção 25×70 → 30×70")] and e.pavimentos[0].vigas_alavanca[0].b == 0.3


def test_copia_de_fundacoes_feita_no_tekla(exemplo):  # noqa: F811
    """A cópia leva o nome e a identificação da original e não tem pilar em cima: é fundação do mesmo tipo, com o mesmo chanfro."""
    e, lido, _ = exemplo
    f = e.pavimentos[0]
    s6 = _por_nome(f.sapatas, "S6")
    borda, altura = s6.altura_borda, s6.altura
    estacas = [p for p in lido["pecas"] if p["nome"] == "ESTACA" and p["linha"][0][1] == pytest.approx(10500.0, abs=1.0)]
    for k, p in enumerate([_peca(lido, "S6"), _peca(lido, "B3"), *estacas]):
        nova = copy.deepcopy(p)
        _mover(nova, 0.0, 20000.0, 0.0)
        nova["guid"] = f"copia{k}"
        lido["pecas"].append(nova)
    sapatas, blocos = len(f.sapatas), len(f.blocos)
    assert sorted(t.split()[0] for _r, t in _aplicar(e, lido)) == ["bloco", "sapata"]
    assert (len(f.sapatas), len(f.blocos)) == (sapatas + 1, blocos + 1)
    s, b = f.sapatas[-1], f.blocos[-1]
    assert (s.altura, s.altura_borda, s.pilares) == (altura, borda, []) and s.plataforma_solta and len(b.estacas) == len(estacas)
    assert (3.85, 5.15, 24.2, 25.8) == _caixa(s)


def test_copia_de_escada_continua_fora(exemplo):  # noqa: F811
    e, lido, _ = exemplo
    p = copy.deepcopy(next(q for q in lido["pecas"] if q["tipo"] == "Escada"))
    _mover(p, 0.0, 20000.0, 0.0)
    p["guid"] = "copia"
    lido["pecas"].append(p)
    assert _aplicar(e, lido) == []
