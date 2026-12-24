"""K.9d6 (D-2803): as barras das escadas em L, em U e helicoidal em 3D e no IFC.

Escada em L do teste: b = 1,20, h = 0,15, c = 0,025, 8 + 8 espelhos de 18 cm, pisos de 28 cm: L1 = 2,24 m, patamar em 1,44 m,
tg = 18/28, 1/cos = 1,188808. O lance 2 parte de (2,84; 0,60) para +y. Helicoidal: 16 pisos em meia volta, R = 16 · 0,28 / π = 1,426 m,
h = 0,18: em planta o ponto a um ângulo φ do pé, no raio r, é (r·sen φ; R − r·cos φ), e a linha dos cantos sobe c·φ, com c = 2,88 / π.
"""
import math
from collections import Counter
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.aplicacoes import detalhar as dtl
from estructo.bim import posicao_detalhe as pd
from estructo.colisao import colocacao as co
from estructo.colisao import escada_especial_3d as ee
from estructo.colisao import hospedeiro as hp
from estructo.colisao import ocorrencias as oc
from tools.bench.capturar_k9d5 import edificio

TG, U = 18 / 28, math.hypot(1.0, 18 / 28)
R, C_HELI = 16 * 0.28 / math.pi, 2.88 / math.pi


@pytest.fixture(scope="module")
def casos():
    """{caso: (edifício, documento, colocação)}; o edifício guarda o detalhe, como depois do «Gerar detalhamento»."""
    prontos = {}

    def de(caso):
        if caso not in prontos:
            proj, ed = edificio(caso)
            (doc,), _avisos = dtl.gerar(proj, ed, ("escadas",))
            pd.gravar_posicoes(ed, [doc])
            ed.documentos.append(doc)
            prontos[caso] = (ed, doc, co.do_documento(doc))
        return prontos[caso]
    return de


def _peca(doc, **k):
    return next(p for p in doc.aplicacao["pecas"] if all(p[c] == v for c, v in k.items()))


@pytest.mark.parametrize("caso", ["L", "U", "Helicoidal"])
def test_quantidades_e_ligacao_com_o_desenho(casos, caso):
    _ed, doc, c = casos(caso)
    assert Counter(b.marca for b in c.barras) == {p["marca"]: p["quantidade"] for p in doc.aplicacao["pecas"]}
    assert {b.marca: b.bitola for b in c.barras} == {p["marca"]: p["bitola"] for p in doc.aplicacao["pecas"]}
    assert not c.editavel and c.objetos_de([c.barras[0].id])


@pytest.mark.parametrize("caso", ["L", "U"])
def test_sem_choque_e_dentro_do_concreto(casos, caso):
    """A verificação da tela, com o concreto de prismas: nada fora dele, cobrimento de 1,5 cm ou mais e nenhuma barra em cima de outra."""
    _ed, _doc, c = casos(caso)
    assert oc.verificar(c.barras, c.hospedeiros, c.contatos) == []
    assert all(isinstance(h, hp.Prisma) and h.convexo for h in c.hospedeiros)


def test_barras_da_escada_em_l_a_mao(casos):
    """A barra de baixo do 1º lance, no meio da largura: z = s·tg − (h − a)·U, com a = c + øt + ø/2. A do 2º lance é a mesma conta a partir
    de (2,84; 0,60) para +y, 1,44 m acima, com a esquerda da subida em −x."""
    _ed, doc, c = casos("L")
    for vista, ponto in (("Lance 1", lambda q: (q[0], q[2])), ("Lance 2", lambda q: (q[1] - 0.60, q[2] - 1.44))):
        p, est = _peca(doc, vista=vista, familia="inferior"), _peca(doc, vista=vista, familia="estribo")
        a = 0.025 + (est["bitola"] + p["bitola"] / 2) / 1000
        barras = [b for b in c.barras if b.marca == p["marca"]]
        for b in barras:
            linha = [ponto(q) for q in b.pontos]
            (s0, z0), (s1, z1) = max(zip(linha, linha[1:]), key=lambda t: math.dist(*t))
            assert z0 - s0 * TG == pytest.approx(-(0.15 - a) * U, abs=2e-6) == z1 - s1 * TG
        # simétricas na largura do lance, a menos de 5 cm do lugar do detalhe
        lado = [b.pontos[0][1] if vista == "Lance 1" else 2.84 - b.pontos[0][0] for b in barras]
        assert sorted(lado) == pytest.approx(sorted(p["posicoes"]), abs=ee.DESVIO)
        assert max(map(abs, lado)) <= 0.60 - a + 1e-9


def test_estribos_do_lance_a_mao(casos):
    """Retângulo na perpendicular da rampa: 1,15 × 0,10 m por fora, do primeiro ao último a passo igual."""
    _ed, doc, c = casos("L")
    p = _peca(doc, vista="Lance 1", familia="estribo")
    pts = np.array([b.pontos for b in c.barras if b.marca == p["marca"]])
    fi = p["bitola"] / 1000
    assert np.linalg.norm(pts[:, 1] - pts[:, 0], axis=1) == pytest.approx(1.15 - fi, abs=1e-5)
    assert np.linalg.norm(pts[:, 2] - pts[:, 1], axis=1) == pytest.approx(0.10 - fi, abs=1e-5)
    n = (pts[0, 2] - pts[0, 1]) / np.linalg.norm(pts[0, 2] - pts[0, 1])
    assert n == pytest.approx(np.array([-TG / U, 0.0, 1 / U]), abs=1e-6)
    passo = np.linalg.norm(np.diff(pts[:, 0], axis=0), axis=1)
    assert passo == pytest.approx(passo[0]) and passo[0] <= p["espacamento"] + 1e-6


def test_concreto_da_escada_em_l(casos):
    """No meio dos lances e do patamar há concreto na espessura toda; ao lado dos lances, não."""
    _ed, _doc, c = casos("L")

    def tem(x, y, z):
        return any(h.contem((x, y, z)) for h in c.hospedeiros)
    fundo = 1.12 * TG - 0.15 * U                           # no 4º espelho do 1º lance, s = 4 × 0,28
    assert tem(1.121, 0.0, fundo + 0.002) and not tem(1.121, 0.0, fundo - 0.002)
    assert tem(1.121, 0.0, 0.899) and not tem(1.121, 0.0, 0.901)                       # 5 espelhos
    assert tem(2.9, 0.5, 1.291) and not tem(2.9, 0.5, 1.289) and tem(2.9, 0.5, 1.439) and not tem(2.9, 0.5, 1.441)
    assert tem(2.3, 0.60 + 1.121, 1.44 + fundo + 0.002) and not tem(1.121, 1.7, 1.0)


def test_helicoidal_a_distancia_constante_da_face(casos):
    """No raio r a rampa tem tg = c/r: a barra de baixo fica em z = c·φ − (h − a)·√(1 + (c/r)²), e a de cima em c·φ − a·√(1 + (c/r)²)."""
    _ed, doc, c = casos("Helicoidal")
    ft = _peca(doc, familia="estribo")["bitola"]
    for face in ("inferior", "superior"):
        for p in (x for x in doc.aplicacao["pecas"] if x["face"] == face):
            a = 0.025 + (ft + p["bitola"] / 2) / 1000
            prof = 0.18 - a if face == "inferior" else a
            for b in (x for x in c.barras if x.marca == p["marca"]):
                meio = np.array(b.pontos)[6:-6]
                r = np.hypot(meio[:, 0], meio[:, 1] - R)
                assert np.ptp(r) < 1e-9 and 1.426 - 0.6 + a < r[0] < 1.426 + 0.6 - a + 1e-3
                fi = np.arctan2(meio[:, 0], R - meio[:, 1])
                assert meio[:, 2] == pytest.approx(C_HELI * fi - prof * math.hypot(1.0, C_HELI / r[0]), abs=2e-6)


def test_helicoidal_barra_de_baixo_so_larga_a_rampa_dentro_da_viga(casos):
    """A viga entra 10 cm no lance e a face dela é reta: x = 0,10 em qualquer raio. Até lá a barra fica a 2,5 cm + ø do estribo do fundo,
    z = c·φ − h·√(1 + (c/r)²), medidos na perpendicular da rampa."""
    _ed, doc, c = casos("Helicoidal")
    ft = _peca(doc, familia="estribo")["bitola"]
    p = _peca(doc, familia="inferior")
    for b in (x for x in c.barras if x.marca == p["marca"]):
        pts = np.array(b.pontos)
        pts = np.vstack([a + (q - a) * np.linspace(0, 1, 50)[:, None] for a, q in zip(pts, pts[1:])])
        pts = pts[pts[:, 0] > 0.10]
        r = np.hypot(pts[:, 0], pts[:, 1] - R)
        incl = np.hypot(1.0, C_HELI / r)
        livre = (pts[:, 2] - C_HELI * np.arctan2(pts[:, 0], R - pts[:, 1]) + 0.18 * incl) / incl - b.bitola / 2000
        assert livre.min() > 0.025 + ft / 1000 - 2e-3                    # a corda de 3° passa a menos de 1 mm do arco


@pytest.mark.parametrize("h, encostos", [(0.12, 18), (0.18, 4), (0.20, 12)])
def test_escada_em_l_de_outras_espessuras_com_as_paralelas_lado_a_lado(h, encostos):
    """Os choques que sobram são só entre barras das duas direções, no patamar (D-2803): nunca uma barra em cima da paralela dela."""
    proj, ed = edificio("L")
    ed.pavimentos[1].escadas[0].espessura = h
    (doc,), _avisos = dtl.gerar(proj, ed, ("escadas",))
    c = co.do_documento(doc)
    direcao = {b.id: np.subtract(*np.array(b.pontos)[[-1, 0], :2]) for b in c.barras if b.uso != "estribo"}
    achados = oc.verificar(c.barras, c.hospedeiros, c.contatos)
    assert len(achados) <= encostos
    for o in achados:
        a, b = (direcao[i] / np.linalg.norm(direcao[i]) for i in o.ids)
        assert abs(a @ b) < 1e-6


def test_helicoidal_comprimentos_e_vista(casos):
    """A barra que corre mede em média o que o detalhe diz (os trechos dele são arredondados para cima). Nas bordas a conta do detalhe tem os
    trechos dentro dos apoios, 24 cm somados, iguais em todos os raios: na de dentro (r/R = 0,6) eles encurtam uns 10 cm."""
    _ed, doc, c = casos("Helicoidal")
    p = _peca(doc, familia="inferior")
    comp = [sum(map(math.dist, b.pontos, b.pontos[1:])) for b in c.barras if b.marca == p["marca"]]
    assert sum(comp) / len(comp) == pytest.approx(p["comprimento_cm"] / 100, abs=0.05)
    assert [min(comp), max(comp)] == pytest.approx([v / 100 for v in p["faixa_cm"]], abs=0.12)
    laje, *apoios = c.hospedeiros
    assert isinstance(laje, hp.MalhaDeVista) and len(apoios) == 2 and hp.prismas(c.hospedeiros) == apoios
    assert oc.verificar(c.barras, c.hospedeiros, c.contatos) == []


def test_barra_curta_da_helicoidal_passa_do_corte_o_mesmo_em_todos_os_raios():
    """Barra de cima do pé, cortada a 1/4 do lance e com 0,50 m além dele, medidos na rampa: em todo raio ela anda 0,50 m depois do corte."""
    from estructo.aplicacoes import escada_especial_armacao as ea
    ln = ea.Lance("Lance", 16, 0.28, 0.18, 0.18)
    arm = SimpleNamespace(escada=SimpleNamespace(raio=1.4))
    b0 = -0.035 * ln.u
    fim = ln.L / 4 + 0.50 / ln.u
    peca = ea.Barra(1, "superior pé", "Lance", "superior", 1, 10.0, 0.15, 1, 0, ((0.0, b0 - 0.2), (0.0, b0), (fim, b0 + fim * ln.tg)))
    for r in (0.85, 1.4, 1.95):
        s = ee._no_raio(peca, r, arm, ln, 0.50)[-1][0]
        assert (s - ln.L / 4) / ln.L * math.hypot(ln.L * r / 1.4, ln.H) == pytest.approx(0.50)


# ----------------------------------------------------------------------------------------------------- no modelo e no IFC
def _no_edificio(ed):
    from estructo.bim.dxf_3d import nomes_dos_elementos
    from estructo.bim.exportar_ifc import barras_do_edificio
    from estructo.cena3d import Cena3D
    cena = Cena3D()
    cena.carregar(ed)
    return barras_do_edificio(ed, list(cena.exibidos.values()), nomes_dos_elementos(ed))


def test_posicao_da_escada_a_mao(casos):
    """Pé em (5,00; 1,20), partindo para +x, 2,88 m abaixo do Superior."""
    ed, doc, _c = casos("U")
    (p,) = doc.posicao_modelo["elementos"]
    assert (p["x"], p["y"], p["angulo"], p["z"]) == pytest.approx((5.0, 1.2, 0.0, -2.88))


@pytest.mark.parametrize("caso, pe", [("L", (0.0, 1.0)), ("U", (5.0, 1.2)), ("Helicoidal", (11.0, 1.0))])
def test_barras_no_edificio(casos, caso, pe):
    ed, doc, c = casos(caso)
    barras, avisos = _no_edificio(ed)
    assert not avisos and len(barras) == len(c.barras) and {b.elemento_id for b in barras} == {ed.pavimentos[1].escadas[0].id}
    # o pé da escada está no Térreo, na cota 3,00
    assert np.array(barras[0].pontos[0]) - np.array(c.barras[0].pontos[0]) == pytest.approx(np.array([*pe, 3.0]))


def test_giro_a_direita_e_o_espelho_do_giro_a_esquerda(casos):
    """O edifício refletido em y, com a escada virando à direita: as barras são as mesmas, refletidas."""
    esq, dir_ = (_no_edificio(casos(x)[0])[0] for x in ("L", "Direita"))
    assert len(esq) == len(dir_)
    for a, b in zip(esq, dir_):
        assert a.posicao == b.posicao and np.array(b.pontos) == pytest.approx(np.array(a.pontos) * [1, -1, 1], abs=1e-6)


def test_ifc_com_as_barras(casos, tmp_path):
    import ifcopenshell
    from estructo.bim.exportar_ifc import exportar_edificio
    ed, _doc, c = casos("Helicoidal")
    avisos = []
    exportar_edificio(ed, tmp_path / "e.ifc", armaduras=True, avisos=avisos)
    assert not avisos and len(ifcopenshell.open(str(tmp_path / "e.ifc")).by_type("IfcReinforcingBar")) == len(c.barras)


def test_escada_que_mudou_de_forma_fica_sem_as_barras():
    """O detalhe de uma escada não serve a outra forma: sem barras, com aviso, até refazer o detalhe."""
    proj, ed = edificio("L")
    (doc,), _avisos = dtl.gerar(proj, ed, ("escadas",))
    ed.documentos.append(doc)
    ed.pavimentos[1].escadas[0].largura = 1.10
    barras, avisos = _no_edificio(ed)
    assert not barras and len(avisos) == 1 and "geometria do detalhe" in avisos[0]


def test_escada_com_viga_recusa_com_mensagem():
    from estructo.desenho import documento as dd
    doc = dd.DocumentoDesenho(nome="E9", aplicacao={"tipo": "escada_especial", "pecas": [{}], "dados": {"escada": dict(
        tipo="Balanço", largura=1.2, espessura=0.12, piso=0.28, espelho=0.17, degraus=16)}})
    with pytest.raises(ValueError, match="ainda não têm a vista em 3D"):
        co.do_documento(doc)
    doc.aplicacao = {"tipo": "escada_especial"}
    with pytest.raises(ValueError, match="refaça o detalhe"):
        co.do_documento(doc)


def test_patamar_em_l_calculado_com_a_altura_util_sobre_as_barras_do_lance_2(monkeypatch):
    """12 + 4 espelhos: a direção 1 do patamar, embaixo, assenta sobre as do 2º lance: d = h − c − ø(lance 2) − ø/2. Com quase só flexão,
    As cresce como o inverso de d."""
    from estructo.escadas_especiais import dimensionamento as di
    original, vistos = di._escolher, []

    def escolher(e, par, r, trecho, direcao, faixas, fi_fora, *a, **k):
        saida = original(e, par, r, trecho, direcao, faixas, fi_fora, *a, **k)
        if trecho == "Patamar" and direcao == 1:
            lance2 = max(max(x.bitola, x.bitola_extra if any(x.extras) else 0.0) for x in r.malhas if x.trecho == "Lance 2" and x.direcao == 1)
            assert a[-1] == lance2
            sem = original(e, par, r, trecho, direcao, faixas, fi_fora, *a[:-1], 0.0, **k)
            vistos.append((e, par, fi_fora, lance2, sem[0], saida[0]))
        return saida
    monkeypatch.setattr(di, "_escolher", escolher)
    proj, ed = edificio("L")
    ed.pavimentos[1].escadas[0].degraus_lance1 = 12
    dtl.gerar(proj, ed, ("escadas",))
    e, par, fora, lance2, sem, com = vistos[-1]
    assert lance2 > fora and sem.bitola == com.bitola
    d0, d1 = (e.espessura - par.cobrimento - (f + com.bitola / 2) / 1000 for f in (fora, lance2))
    assert max(com.as_bordas) / max(sem.as_bordas) == pytest.approx(d0 / d1, abs=0.01) and max(com.as_bordas) > max(sem.as_bordas)


def test_helicoidal_de_raio_interno_pequeno_tem_lugar_para_as_dobras():
    """R = 1,0 e largura 1,3: 35 cm de raio na borda de dentro, onde 3 cm no eixo são 1 cm na barra."""
    proj, ed = edificio("Helicoidal")
    e = ed.pavimentos[1].escadas[0]
    e.raio, e.largura = 1.0, 1.3
    (doc,), _avisos = dtl.gerar(proj, ed, ("escadas",))
    c = co.do_documento(doc)
    assert len(oc.verificar(c.barras, c.hospedeiros, c.contatos)) <= 6
