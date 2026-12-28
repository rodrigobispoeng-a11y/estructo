"""BP.2b: cantoneira de abas desiguais do escritório. Oráculos: a tabela da ArcelorMittal (Orange Book) e a conta à mão de 5.3.5.4 da NBR 8800."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aco import barras as ba
from estructo.aco import biblioteca as bb
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import perfil_malha as pm
from estructo.aco import secoes as sc
from estructo.aco.materiais import aco
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import perfis_metalicos as pf
from estructo.tekla import perfis as tp
from estructo.tekla.enviar import edificio_para_tekla
from estructo.tekla.receber import tekla_para_edificio
from tekla_de_mentira import edificio_metalico, leitura

A36 = aco("ASTM A36")
# h, b, t, raio | área cm², do canto ao centroide na altura e na largura (cm), Ix, Iy, Iu, Iv cm⁴
TABELA = {
    "L 150 × 100 × 10": ((150, 100, 10, 12), (24.2, 4.81, 2.34, 553, 199, 637, 114)),
    "L 120 × 80 × 10": ((120, 80, 10, 11), (19.1, 3.92, 1.95, 276, 98.1, 317, 56.8)),
    "L 200 × 100 × 10": ((200, 100, 10, 15), (29.2, 6.93, 2.01, 1220, 210, 1290, 135)),
}


def _definicao(nome: str, **mudar) -> bb.PerfilProprio:
    h, b, t, r = TABELA[nome][0]
    return bb.PerfilProprio(nome, bb.L_LAMINADO, **{"h": h, "b": b, "tw": t, "raio": r, **mudar})


@pytest.fixture
def biblioteca():
    b = bb.Biblioteca()
    for nome in TABELA:
        bb.guardar_perfil(b, _definicao(nome))
    bb.usar(b)
    yield b
    bb.usar(bb.Biblioteca())


@pytest.mark.parametrize("nome", TABELA)
def test_propriedades_contra_a_tabela(nome):
    s = sc.de_perfil(bb.perfil(_definicao(nome)))
    achado = (s.area * 1e4, s.yg * 100, s.xg * 100, s.ix * 1e8, s.iy * 1e8, (s.ix + s.iy - s.i2) * 1e8, s.i2 * 1e8)
    assert achado == pytest.approx(TABELA[nome][1], rel=0.01)


def test_compressao_por_uma_aba_a_mao():
    """L 120 × 80 × 10 com 2 m, pela tabela publicada. Pela aba de 80: rx = 3,80 e L/rx = 52,6, logo 72·rx + 0,75·L, mais 4·(1,5² − 1)·rx; ou
    0,95·L·rx/rmín. Pela de 120: ry = 2,27 e L/ry = 88, logo 32·ry + 1,25·L."""
    a, ix, iy, iv = 19.1, 276, 98.1, 56.8
    rx, ry, rmin = (math.sqrt(i / a) for i in (ix, iy, iv))
    pela_menor = max(72 * rx + 0.75 * 200 + 4 * (1.5 ** 2 - 1) * rx, 0.95 * 200 * rx / rmin)
    pela_maior = 32 * ry + 1.25 * 200

    def rd(r, leq):
        ne = math.pi ** 2 * 20000 / (leq / r) ** 2 * a
        lambda0 = math.sqrt(a * 25 / ne)
        return 0.658 ** lambda0 ** 2 * a * 25 / 1.10
    esperado = min(rd(rx, pela_menor), rd(ry, pela_maior))
    s = sc.de_perfil(bb.perfil(_definicao("L 120 × 80 × 10")))
    x = ba.compressao_por_uma_aba(s, A36, 2.0)
    assert x.rd == pytest.approx(esperado, rel=0.01)
    assert x.rd < ba.compressao(s, A36, 2.0, 2.0).rd                                   # a excentricidade não some
    # deitada ou em pé, a mesma resistência
    virada = sc.de_perfil(bb.perfil(_definicao("L 120 × 80 × 10", h=80, b=120)))
    assert ba.compressao_por_uma_aba(virada, A36, 2.0).rd == pytest.approx(x.rd)


def test_o_acrescimo_da_menor_aba_e_o_minimo_pelo_rmin():
    s = sc.de_perfil(bb.perfil(_definicao("L 120 × 80 × 10")))
    r = math.sqrt(s.ix / s.area)
    k = 4 * (1.5 ** 2 - 1)
    assert ba._por_uma_aba(s, A36, s.ix, 1.0, False, 1.5).passo("Lx1,eq") == pytest.approx((72 + k) * r + 0.75)
    assert ba._por_uma_aba(s, A36, s.ix, 1.0, True, 1.5).passo("Lx1,eq") == pytest.approx((60 + 1.5 * k) * r + 0.80)
    assert ba._por_uma_aba(s, A36, s.ix, 2.9, False, 1.5).passo("Lx1,eq") == pytest.approx(max((72 + k) * r + 0.75 * 2.9, 0.95 * 2.9 * r / s.rmin))


def test_fora_dos_limites_da_norma_diz_o_motivo():
    s = sc.de_perfil(bb.perfil(_definicao("L 200 × 100 × 10")))
    with pytest.raises(ba.NaoPrevisto, match="1,7"):
        ba.compressao_por_uma_aba(s, A36, 2.0)
    fina = sc.de_perfil(bb.perfil(_definicao("L 150 × 100 × 10", tw=6, raio=0)))
    with pytest.raises(ba.NaoPrevisto, match="flexo-torção"):
        ba.compressao_por_uma_aba(fina, A36, 2.0)


def test_abas_iguais_ficam_como_estavam_e_o_arquivo_antigo_abre():
    [d] = bb.ler_perfis([{"nome": "L 80", "tipo": bb.L_LAMINADO, "b": 80.0, "tw": 8.0}])
    assert (bb.perfil(d).h, bb.perfil(d).b) == (80, 80)
    assert bb.de_catalogo(pf.perfil('L 3" × 1/4"'), "Cópia").h == 0
    assert bb.de_catalogo(bb.perfil(_definicao("L 150 × 100 × 10")), "Cópia").h == 150


@pytest.mark.parametrize(("mudar", "motivo"), [({"h": 18.0}, "não cabe na aba"), ({"h": -5.0}, "inválido"), ({"area": 30.0}, "área publicada")])
def test_medida_que_nao_serve(mudar, motivo):
    with pytest.raises(ValueError, match=motivo):
        bb.perfil(_definicao("L 150 × 100 × 10", **mudar))


def test_dupla_cantoneira_encosta_a_aba_em_pe(biblioteca):
    """Duas de 150 × 100 × 10 com as abas de 150 costas com costas e chapa de 8 mm: Iy = 2·(199 + 24,2·(2,34 + 0,4)²)."""
    p = next(p for p in pf.catalogo().values() if p.forma == "2L" and pf.nome_do_componente(p) == "L 150 × 100 × 10" and p.folga == 8)
    s = sc.de_perfil(p)
    assert (p.h, p.b) == (150, 208)
    assert s.ix * 1e8 == pytest.approx(2 * 553, rel=0.02) and s.iy * 1e8 == pytest.approx(2 * (199 + 24.2 * 2.74 ** 2), rel=0.02)
    esquerda, direita = pf.contornos(p)
    assert max(x for x, _ in esquerda.contorno) == pytest.approx(-0.004) and min(x for x, _ in direita.contorno) == pytest.approx(0.004)


def test_malha_de_elementos_finitos(biblioteca):
    m = pm.gerar(pm.contorno(sc.secao("L 150 × 100 × 10")), 2.0)
    a = m.larguras * m.t
    p, q = m.sec[m.tiras[:, 0]], m.sec[m.tiras[:, 1]]
    iy, ix = (a[:, None] * (((p + q) / 2 - pm.centroide(m)) ** 2 + (q - p) ** 2 / 12)).sum(axis=0)
    assert (a.sum() * 1e4, ix * 1e8, iy * 1e8) == pytest.approx((24.2, 553, 199), rel=0.05)


@pytest.mark.parametrize("nome", TABELA)
def test_trelica_parafusada_encosta_a_aba_em_pe(biblioteca, nome):
    """No banzo e na diagonal, a aba em pé vai na chapa e a deitada fica livre, com o centroide no eixo da barra."""
    s = sc.secao(nome)
    p = lt.sugerir(lt.TRELICA, None, lt.Barra("Banzo", s, A36), diagonais=[lt.Diagonal(lt.Barra("D1", s, A36), 0.0)])
    p.casos = {"A": (60.0,)}
    g = lt.montar(p)
    for barra, direcao in (("Banzo", lt.X), ("D1", lt.Z)):
        pecas = [q for q in g.pecas if q.barra == barra]
        larguras = sorted(max(float(np.ptp(q.poligonos[0] @ d)) for d in (direcao, lt.Y)) for q in pecas)
        assert larguras == pytest.approx(sorted([s.h - s.tw / 2] * 2 + [s.b - s.tw / 2] * 2))
        area = [q.t * w for q, w in ((q, max(float(np.ptp(q.poligonos[0] @ d)) for d in (direcao, lt.Y))) for q in pecas)]
        meio = [float((q.poligonos[0] @ direcao).min() + (q.poligonos[0] @ direcao).max()) / 2 for q in pecas]
        assert sum(a * x for a, x in zip(area, meio)) / sum(area) == pytest.approx(0.0, abs=0.0015)
    lm.malhar(g)
    assert [v.elemento for v in lm._disposicao(g) if not v.conferencia.ok] == []


def test_tekla_recebe_a_altura_ao_longo_da_aba_deitada_e_volta_igual(biblioteca):
    nome = "L 150 × 100 × 10"
    assert tp.parametrico(pf.perfil(nome)) == "L100*150*10"
    assert tp.nome_no_tekla(nome, {"perfis": [{"nome": "L150*100*10", "tipo": "L"}]}) == "L100*150*10"
    assert tp.perfil_do_estructo({"perfil": "L100*150*10", "tipo_perfil": "L"}) == (nome, True)
    assert tp.nome_no_tekla('L 3" × 1/4"', None) == "L76.2*76.2*6.35"


def test_o_mais_parecido_do_tekla_aceita_as_abas_trocadas(biblioteca):
    """A seção certa vem, com o aviso de perfil trocado: falta conferir o lado."""
    assert tp.perfil_do_estructo({"perfil": "L150*100*10", "tipo_perfil": "L"}) == ("L 150 × 100 × 10", False)


def _cantos(b, perfil):
    _eixo, x, y = bm.eixos_locais(b.inicio, b.fim, b.angulo)
    return {tuple(round(o + u * p + v * q, 3) + 0.0 for o, p, q in zip(b.inicio, x, y)) for u, v in pf.contorno(pf.perfil(perfil))}


@pytest.mark.parametrize("identificada", (True, False))
def test_ida_e_volta_do_tekla_com_as_abas_no_lugar(biblioteca, identificada):
    nome = "L 150 × 100 × 10"
    e = edificio_metalico()
    barras = [b for b in e.barras_metalicas if pf.perfil(b.perfil).forma == "L"]
    assert barras
    for b in barras:
        b.perfil = nome
    e.pilares[0].lances[0].perfil = nome
    dados = leitura(edificio_para_tekla(e), identificada)
    novo, avisos = tekla_para_edificio(dados)
    voltam = {b.nome: b for b in novo.barras_metalicas}
    for b in barras:
        c = voltam[b.nome]
        assert c.perfil == nome
        assert _cantos(c, nome) == _cantos(b, nome)
    pilar = next(p for p in novo.pilares if p.nome == e.pilares[0].nome)
    assert pilar.lances[0].perfil == nome and math.isclose(math.cos(pilar.angulo - e.pilares[0].angulo), 1.0, abs_tol=1e-6)
    assert not any("abas trocadas" in a or "trocados" in a for a in avisos)
    # o mesmo pilar, lançado de cima para baixo no Tekla: espelhado
    for d in dados["pecas"]:
        if d["nome"] == pilar.nome:
            d["linha"] = d["linha"][::-1]
            d["inicio"], d["fim"], d["eixo_x"] = d["fim"], d["inicio"], [-v for v in d["eixo_x"]]
    _novo, avisos = tekla_para_edificio(dados)
    assert sum("abas trocadas" in a for a in avisos) == 1


def test_peca_unica_na_chapa_leva_a_excentricidade_da_aba_livre(biblioteca):
    """A força corre no centroide, a t/2 + 1,95 cm (tabela) do plano da chapa, e não a 3,92."""
    s = sc.secao("L 120 × 80 × 10")
    p = lt.sugerir(lt.TRELICA, None, lt.Barra("Banzo", s, A36), diagonais=[lt.Diagonal(lt.Barra("D1", s, A36), 0.0, pecas=1)])
    p.casos = {"A": (60.0,)}
    ponta = next(x for x in lt.montar(p).extremos if x.barra == "D1")
    assert abs(ponta.origem[1]) == pytest.approx(p.t_chapa / 2000 + 0.0195, abs=3e-4)


def test_janela_pede_as_duas_abas(qapp):
    from estructo_ui.janelas import central_perfis as cp
    d = _definicao("L 150 × 100 × 10")
    j = cp.JanelaPerfil(d, ["Cantoneiras"], "Editar", lambda _d: "")
    assert j.definicao() == bb.PerfilProprio(**{**vars(d), "categoria": d.categoria}) and j.salvar.isEnabled()
    assert j.form.labelForField(j.medidas["h"]).text() == "Aba em pé"
    j.medidas["h"].setValue(0)
    assert j.salvar.isEnabled() and j.medidas["h"].text() == "igual à deitada"
