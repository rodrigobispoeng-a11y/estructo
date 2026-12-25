"""Ponte com o Tekla (TK.3c): pilar inclinado e escada helicoidal na ida, na volta e no «Atualizar pelo Tekla».

Oráculos: a geometria analítica do prisma oblíquo (D-576) e do helicoide, e os próprios elementos lançados."""
import copy
import math

import numpy as np
import pytest
from shapely.geometry import Polygon

from estructo.geometria.solidos import contorno_do_pilar, solidos_do_edificio
from estructo.modelo import Edificio, Pavimento
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from estructo.modelo import escadas_giro as eg
from estructo.modelo import pilar_inclinado
from estructo.tekla import helicoidal
from estructo.tekla.atualizar import planejar
from estructo.tekla.casar import casar
from estructo.tekla.enviar import edificio_para_tekla
from estructo.tekla.marca import iguais, marca
from estructo.tekla.receber import ler_modelo, tekla_para_edificio
from tekla_de_mentira import leitura


def _edificio():
    return Edificio(nome="OBRA-1", pavimentos=[Pavimento(n, id=n, cota=c, pe_direito=h, tipo=t) for n, c, h, t in (
        ("Fundação", 0.0, 0.0, "Fundação"), ("Térreo", 3.0, 3.0, "Térreo"), ("Cobertura", 7.0, 4.0, "Cobertura"))])


def _inclinado(e, base=(1.0, 2.0), topo=(2.4, 2.9), de="Fundação", ate="Cobertura", **campos):
    perfil = campos.pop("perfil", "")
    b, h = campos.pop("b", 0.25), campos.pop("h", 0.50)
    p = el.Pilar(campos.pop("nome", "P1"), lances=[el.LancePilar(i, b, h, perfil=perfil) for i in ("Térreo", "Cobertura")], **campos)
    if perfil:
        from estructo.modelo.perfis_metalicos import perfil as do_catalogo
        q = do_catalogo(perfil)
        for lance in p.lances:
            lance.b, lance.h = q.b / 1000.0, q.h / 1000.0
    cmd.aplicar(e, cmd.lancar_pilar_inclinado(e, p, de, ate, base, topo))
    return e.pilares[-1]


def _corte_horizontal(d, z):
    """A seção da barra enviada, cortada na cota z (m), pelas arestas dela no espaço."""
    a, b = (np.array(d[k]) / 1000.0 for k in ("inicio", "fim"))
    x = (b - a) / np.linalg.norm(b - a)
    y = np.array(d["altura"])
    assert abs(x @ y) < 1e-6 and np.linalg.norm(y) == pytest.approx(1.0)
    w = np.cross(y, x)
    h, b_ = (float(q) / 1000.0 for q in d["perfil"].split("*"))
    pontos = []
    for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        q = a + s * b_ / 2 * w + t * h / 2 * y
        pontos.append(tuple((q + x * (z - q[2]) / x[2])[:2]))
    return Polygon(pontos)


# --- pilar inclinado --------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("angulo", (0.0, 0.7, math.pi / 2, -2.0))
def test_pilar_inclinado_vai_como_pilar_cortado_nos_niveis(angulo):
    e = _edificio()
    p = _inclinado(e, angulo=angulo)
    pecas = edificio_para_tekla(e)["pecas"]
    assert [(d["classe"], d["perfil"], d["tipo"]) for d in pecas] == [("Pilar", "500*250", "Pilar")] * 2
    for d, (z0, z1), lance in zip(pecas, ((0.0, 3.0), (3.0, 7.0)), p.lances):
        assert [q[0][2] for q in d["planos"]] == [z0 * 1000, z1 * 1000] and [q[1][2] for q in d["planos"]] == [-1.0, 1.0]
        for z, topo in ((z0, False), (z1, True)):
            aqui = Polygon(contorno_do_pilar(p, lance, topo))
            assert _corte_horizontal(d, z).symmetric_difference(aqui).area < 1e-5 * 0.125
        # a peça passa dos dois níveis em toda a seção, para o corte ser horizontal
        x = np.subtract(d["fim"], d["inicio"]) / math.dist(d["inicio"], d["fim"])
        tomba = 250 * abs(d["altura"][2]) + 125 * abs(np.cross(d["altura"], x)[2])
        assert d["inicio"][2] + tomba < z0 * 1000 and d["fim"][2] - tomba > z1 * 1000
        # prisma oblíquo: área do corte horizontal × altura
        assert d["volume"] / 1e9 == pytest.approx(0.125 * math.hypot(7.0, math.hypot(1.4, 0.9)) / 7.0 * (z1 - z0), rel=1e-6)


CASOS = {"retangular": {}, "girado": {"angulo": 0.6}, "circular": {"forma": "Circular", "b": 0.40, "h": 0.40},
         "de canto": {"insercao": "Canto 2", "angulo": 0.3}, "aço": {"perfil": "W 200 × 35,9", "angulo": 0.4}}


@pytest.mark.parametrize("caso", CASOS)
def test_pilar_inclinado_volta_igual(caso):
    e = _edificio()
    p = _inclinado(e, **CASOS[caso])
    novo, _avisos = tekla_para_edificio(leitura(edificio_para_tekla(e)))
    (q,) = novo.pilares
    assert q.inclinado and not q.eixo_por_lance and len(q.lances) == 2
    assert (q.topo_dx, q.topo_dy) == pytest.approx((1.4, 0.9), abs=2e-5)
    for a, b in zip(p.lances, q.lances):
        assert (a.perfil, a.b, a.h) == (b.perfil, pytest.approx(b.b), pytest.approx(b.h))
        for topo in (False, True):
            u, v = Polygon(contorno_do_pilar(p, a, topo)), Polygon(contorno_do_pilar(q, b, topo))
            assert u.symmetric_difference(v).area < 2e-3 * u.area


def test_eixo_quebrado_por_lance():
    e = _edificio()
    p = _inclinado(e)
    p.eixo_por_lance = True
    (p.lances[0].dx_topo, p.lances[0].dy_topo), (p.lances[1].dx_topo, p.lances[1].dy_topo) = (0.5, 0.0), (0.5, 0.8)
    from estructo.modelo import pilar_inclinado
    pilar_inclinado.atualizar(e, p)
    (q,) = tekla_para_edificio(leitura(edificio_para_tekla(e)))[0].pilares
    assert q.eixo_por_lance and [(round(v.dx_topo, 4), round(v.dy_topo, 4)) for v in q.lances] == [(0.5, 0.0), (0.5, 0.8)]


def _feito_no_tekla(inicio, fim, **mais):
    dados = leitura(edificio_para_tekla(_com_viga()), identificada=False)
    (d,) = leitura({"malha": {k: "" for k in ("x", "y", "z", "rotulo_x", "rotulo_y", "rotulo_z")}, "pecas": [
        {"classe": "Viga", "perfil": "500*250", "material": "C30", "nome": "COLUNA", "inicio": inicio, "fim": fim, "altura": [1.0, 0.0, 0.0], "id": "x", **mais}]},
        identificada=False)["pecas"]
    dados["pecas"].append(d)
    return dados


def _com_viga():
    e = _edificio()
    for pav in e.pavimentos[1:]:
        pav.vigas = [el.Viga("V1", pontos=[(10.0, 0.0), (15.0, 0.0)], b=0.2, h=0.5)]
    e.pilares = [el.Pilar(f"P{k}", x=x, y=0.0, nasce_pavimento_id="Fundação", morre_pavimento_id="Cobertura",
                          lances=[el.LancePilar(i, 0.2, 0.4) for i in ("Térreo", "Cobertura")]) for k, x in ((8, 10.0), (9, 15.0))]
    return e


def test_coluna_inclinada_feita_no_tekla():
    novo = ler_modelo(_feito_no_tekla([0.0, 0.0, 0.0], [1500.0, 0.0, 7000.0])).e
    p = next(q for q in novo.pilares if abs(q.x) < 1)
    assert p.inclinado and (p.topo_dx, p.topo_dy) == pytest.approx((1.5, 0.0), abs=1e-6) and len(p.lances) == 2
    assert (p.rebaixo_base, p.desnivel_topo) == (0.0, 0.0)
    # a que anda mais do que sobe é viga inclinada, como antes
    e = ler_modelo(_feito_no_tekla([0.0, 0.0, 3000.0], [5000.0, 0.0, 7000.0])).e
    assert len(e.pilares) == 2 and any(v.dfs_fim is not None for pav in e.pavimentos for v in pav.vigas)


def test_viga_chega_ao_eixo_do_pilar_inclinado():
    e = _com_viga()
    p = _inclinado(e, base=(5.0, 0.0), topo=(6.4, 0.0), nome="P3")
    e.pavimentos[1].vigas.append(el.Viga("V2", pontos=[(5.6, 0.0), (10.0, 0.0)], b=0.2, h=0.5))
    novo = tekla_para_edificio(leitura(edificio_para_tekla(e)))[0]
    v = next(v for v in novo.pavimentos[1].vigas if v.nome == "V2")
    assert p.lances[0].dx_topo == pytest.approx(0.6)
    assert [pytest.approx(q, abs=0.02) for q in v.pontos] == [(5.6, 0.0), (10.0, 0.0)]


# --- escada helicoidal --------------------------------------------------------------------------------------------------
def _escada(**campos):
    return el.Escada("E1", id="E1", tipo="Helicoidal", **{"pontos": [(2.0, 1.0), (3.0, 2.0)], "desnivel_inicio": 2.8, **campos})


def _com_escada(**campos):
    e = _com_viga()
    e.pavimentos[1].escadas = [_escada(**campos)]
    return e


def _altura_da_placa(d, ponto):
    """Do fundo ao topo da placa no ponto da planta (mm)."""
    z = d["contorno"][0][2]
    baixo = max([z - float(d["perfil"]) / 2] + [o[2] - (n[0] * (ponto[0] - o[0]) + n[1] * (ponto[1] - o[1])) / n[2] for o, n in d["planos"]])
    return baixo, z + float(d["perfil"]) / 2


@pytest.mark.parametrize("campos", ({}, {"giro": "Direita", "raio": 1.0}, {"raio": 3.0, "largura": 1.5, "espessura": 0.15}))
def test_helicoidal_vai_em_fatias_sem_ressalto(campos):
    r = _escada(**campos)
    pecas = [d for d in edificio_para_tekla(_com_escada(**campos))["pecas"] if d["nome"] == "E1"]
    assert {d["conjunto"] for d in pecas} == {pecas[0]["id"]} and {d["tipo"] for d in pecas} == {helicoidal.TIPO}
    volume = 0.0
    for d in pecas:                                                       # os dois triângulos do fundo, por pontos de Gauss (o fundo é linear em cada um)
        q = [c[:2] for c in d["contorno"]]
        divisas = ((0, 1, 2), (0, 2, 3)), ((0, 1, 3), (1, 2, 3))
        somas = []
        for tris in divisas:
            s = 0.0
            for t in tris:
                a = [q[k] for k in t]
                c = [sum(p[k] for p in a) / 3 for k in (0, 1)]
                baixo, topo = _altura_da_placa(d, c)
                s += Polygon(a).area * (topo - baixo)
            somas.append(s)
        volume += min(somas)                                              # na diagonal certa a média é exata; na outra, o volume sai maior
        assert d["volume"] == pytest.approx(min(somas), rel=1e-3)
    assert volume / 1e9 == pytest.approx(eg.volume(r), rel=1e-3)
    for a, b in zip(pecas, pecas[1:]):
        for canto, vizinho in ((1, 0), (2, 3)):                           # a mesma cota do fundo na divisa, de fora e de dentro
            assert a["contorno"][canto][:2] == b["contorno"][vizinho][:2]
            assert _altura_da_placa(a, a["contorno"][canto])[0] == pytest.approx(_altura_da_placa(b, a["contorno"][canto])[0], abs=0.02)
    # os degraus nas cotas deles: o pé 2,80 m abaixo do Térreo (+3,00)
    topos = sorted({round(_altura_da_placa(d, d["contorno"][0])[1]) for d in pecas})
    assert topos == [round(200 + 175 * k) for k in range(1, 17)]


@pytest.mark.parametrize("campos", ({}, {"giro": "Direita", "raio": 1.0}, {"raio": 3.0, "largura": 1.5, "espessura": 0.15, "desnivel_fim": 0.0}))
def test_helicoidal_volta_igual(campos):
    r = _escada(**campos)
    dados = _lida(_com_escada(**campos))
    novo, _avisos = tekla_para_edificio(dados)
    (s,) = novo.pavimentos[1].escadas
    assert (s.tipo, s.giro, s.nome) == ("Helicoidal", r.giro, "E1")
    assert [getattr(s, c) for c in ("raio", "largura", "espessura", "espelho", "piso", "desnivel_inicio", "desnivel_fim")] == pytest.approx(
        [getattr(r, c) for c in ("raio", "largura", "espessura", "espelho", "piso", "desnivel_inicio", "desnivel_fim")], abs=1e-3)
    assert Polygon(eg.contorno(s)).symmetric_difference(Polygon(eg.contorno(r))).area < 0.005


def _lida(e):
    return leitura(edificio_para_tekla(e))


@pytest.mark.parametrize("quais", ("uma do meio", "o último degrau"))
def test_helicoidal_incompleta_nao_e_inventada(quais):
    dados = _lida(_com_escada())
    placas = [p for p in dados["pecas"] if p["tipo"] == helicoidal.TIPO]
    topo = max(p["maximo"][2] for p in placas)
    for p in [placas[7]] if quais == "uma do meio" else [p for p in placas if p["maximo"][2] > topo - 1.0]:
        dados["pecas"].remove(p)
    novo, avisos = tekla_para_edificio(dados)
    assert not novo.pavimentos[1].escadas and any("escada helicoidal" in a for a in avisos)


# --- atualizar pelo Tekla -----------------------------------------------------------------------------------------------
def test_sem_mudanca_nada_vem_e_o_reenvio_atualiza():
    e = _com_escada()
    _inclinado(e, nome="P1")
    envio = edificio_para_tekla(e)
    lido = _lida(e)
    assert all(iguais(marca(p), p["base"]) for p in lido["pecas"])
    r = planejar(e, lido)
    assert r.diferenca.vazia and not r.conflitos, r.linhas
    pronto = casar(envio, envio, lido)
    assert len(pronto["pecas"]) == len(envio["pecas"]) and not pronto["manter"]


def _mover(p, d, pontas=("inicio", "fim")):
    for k in pontas:
        p[k] = [a + b for a, b in zip(p[k], d)]
    p["linha"] = [p["inicio"], p["fim"]]


@pytest.mark.parametrize("insercao", ("Centro", "Canto 1"))
def test_pilar_inclinado_movido_no_tekla(insercao):
    e = _com_viga()
    p = _inclinado(e, insercao=insercao)
    lido = leitura(edificio_para_tekla(e))
    for d in lido["pecas"]:
        if d["nome"] == "P1":
            _mover(d, (300.0, -200.0, 0.0))
    r = planejar(e, lido)
    assert [q for q in r.linhas if q[0] in ("Conflito", "Não veio")] == []
    antes = copy.deepcopy(p)
    cmd.aplicar(e, r.diferenca)
    depois = next(q for q in e.pilares if q.nome == "P1")
    assert (depois.x - antes.x, depois.y - antes.y) == pytest.approx((0.3, -0.2), abs=1e-5)
    assert (depois.topo_dx, depois.topo_dy) == pytest.approx((antes.topo_dx, antes.topo_dy), abs=1e-5)


def test_topo_do_pilar_movido_e_pilar_posto_a_prumo():
    e = _com_viga()
    _inclinado(e, base=(1.0, 2.0), topo=(2.4, 2.0))
    lido = leitura(edificio_para_tekla(e))
    lances = sorted((d for d in lido["pecas"] if d["nome"] == "P1"), key=lambda d: d["minimo"][2])
    for d in lances:                                                      # a prumo sobre a base
        for k in ("inicio", "fim"):
            d[k] = [1000.0, 2000.0, d[k][2]]
        d["linha"], d["eixo_y"] = [d["inicio"], d["fim"]], [0.0, 1.0, 0.0]
    r = planejar(e, lido)
    cmd.aplicar(e, r.diferenca)
    p = next(q for q in e.pilares if q.nome == "P1")
    assert not p.inclinado and (p.x, p.y, p.topo_dx, p.topo_dy) == pytest.approx((1.0, 2.0, 0.0, 0.0), abs=1e-5)


@pytest.mark.parametrize("sai", (0, 1))
def test_lance_do_inclinado_apagado_no_tekla_nao_muda_a_inclinacao(sai):
    """Sem um dos lances, a base ou o topo lidos são os de outro nível, e não os do pilar daqui."""
    e = _com_viga()
    p = _inclinado(e)
    lido = _lida(e)
    e.ponte_tekla = {"envios": [], "pecas": {d["guid"]: {"ids": [d["id"]], "envio": "", "marca": None} for d in lido["pecas"]}}
    lances = sorted((d for d in lido["pecas"] if d["nome"] == "P1"), key=lambda d: d["minimo"][2])
    lido["pecas"].remove(lances[sai])
    _mover(lances[1 - sai], (300.0, 0.0, 0.0))
    antes = (p.x, p.y, p.topo_dx, p.topo_dy)
    r = planejar(e, lido)
    assert any(q == "Não veio" and "a posição e a inclinação" in t for q, t in r.linhas), r.linhas
    cmd.aplicar(e, r.diferenca)
    p = next(q for q in e.pilares if q.nome == "P1")
    assert (p.x, p.y, p.topo_dx, p.topo_dy) == antes


def test_topo_movido_com_insercao_de_canto_e_secoes_diferentes():
    """O topo anda 0,30 m só em x: o eixo anda isso em cima e fica igual no nível do meio (3/7 da reta) e na base."""
    e = _com_viga()
    p = _inclinado(e, insercao="Canto 1")
    p.lances[1].h = 0.30
    pilar_inclinado.atualizar(e, p)
    lido = _lida(e)
    antes = [s.vertices for s in solidos_do_edificio(e)[p.id]]
    d = max((d for d in lido["pecas"] if d["nome"] == "P1"), key=lambda d: d["minimo"][2])
    for k in ("inicio", "fim"):
        x, y, z = d[k]
        d[k] = [x + 300.0 * (z - 3000.0) / 4000.0, y, z]
    d["linha"] = [d["inicio"], d["fim"]]
    r = planejar(e, lido)
    assert [t for q, t in r.linhas if q == "Muda"] and "(1,40; 0,90) → (1,70; 0,90)" in " ".join(t for _q, t in r.linhas), r.linhas
    cmd.aplicar(e, r.diferenca)
    p = next(q for q in e.pilares if q.nome == "P1")
    depois = [s.vertices for s in solidos_do_edificio(e)[p.id]]
    assert (p.x, p.y) == (1.0, 2.0)
    for z, d in ((0.0, (0.0, 0.0)), (3.0, (1.4 * 3 / 7, 0.9 * 3 / 7)), (7.0, (1.7, 0.9))):
        assert pilar_inclinado.deslocamento_em(e, p, z) == pytest.approx(d, abs=1e-5)
    for v, w in zip(antes[1], depois[1]):
        if abs(v[2] - 7.0) < 1e-6:                                 # o corte horizontal estica com a inclinação: menos de 1 cm
            assert w == pytest.approx((v[0] + 0.30, v[1], v[2]), abs=0.01)


def test_helicoidal_movida_e_desnivelada():
    e = _com_escada()
    lido = _lida(e)
    for d in lido["pecas"]:
        if d["tipo"] == helicoidal.TIPO:
            for q in d["contorno"]:
                q["p"] = [q["p"][0] + 500.0, q["p"][1], q["p"][2] - 100.0]
            d["minimo"][2], d["maximo"][2] = d["minimo"][2] - 100.0, d["maximo"][2] - 100.0
    r = planejar(e, lido)
    assert sorted(q[1].split(": ")[1].split(" ")[0] for q in r.linhas if q[0] == "Muda") == ["posição", "pé"], r.linhas
    cmd.aplicar(e, r.diferenca)
    s = e.pavimentos[1].escadas[0]
    assert s.pontos == [pytest.approx((2.5, 1.0), abs=1e-4), pytest.approx((3.5, 2.0), abs=1e-4)]
    assert (s.desnivel_inicio, s.desnivel_fim, s.espessura) == pytest.approx((2.9, 0.1, 0.12), abs=1e-3)


def test_placa_da_helicoidal_apagada_no_tekla_nao_apaga_a_escada():
    e = _com_escada()
    lido = _lida(e)
    e.ponte_tekla = {"envios": [], "pecas": {p["guid"]: {"ids": [p["id"]], "envio": "", "marca": None} for p in lido["pecas"]}}
    lido["pecas"].remove(next(p for p in lido["pecas"] if "~9-" in p["id"]))
    r = planejar(e, lido)
    assert not r.apagados and r.diferenca.vazia and any("placas a menos" in t for _q, t in r.linhas)


def test_solidos_nao_mudam_na_ida():
    e = _com_escada()
    antes = {i: [p.volume for p in ps] for i, ps in solidos_do_edificio(e).items()}
    edificio_para_tekla(e)
    assert antes == {i: [p.volume for p in ps] for i, ps in solidos_do_edificio(e).items()}
