"""MET.42d: aberturas na alma do perfil (pedido do Eng. Rodrigo de 27/12/2026: «ferramentas de recorte de perfis»).

As medidas esperadas são contas de geometria à mão com as seções do catálogo, em mm: W 200 × 15,0 (d 200, bf 100, tw 4,3, tf 5,2) e
W 310 × 38,7 (d 310, bf 165, tw 5,8, tf 9,7). A volta de 32 cordas inscrita no círculo de raio r tem área 16·r²·sen(11,25°).
"""
from __future__ import annotations

import math
from dataclasses import replace

import pytest
from test_macros_de_ligacao_met28 import fazer, g, galpao  # noqa: F401
from test_recorte_no_encontro_met34 import W200, W310, _com, barra, fabricada, fechada, malha

from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.aco import pecas_exatas as px
from estructo.geometria import abertura_na_alma as ab
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria.poligonos import area
from estructo.geometria.solidos import solidos_do_elemento
from estructo.geometria.solidos_metalicos import das_vigas
from estructo.modelo import ajuste_de_pecas as aj
from estructo.modelo import comandos as cm
from estructo.modelo import edicao_especial as es
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import vistas_trabalho as vt
from estructo.modelo.muros import volume_da_malha
from estructo.modelo.perfis_metalicos import contorno, perfil

DA_VOLTA = 16 * math.sin(math.radians(11.25))              # × r²


def solta(g, **k):  # noqa: F811
    return barra(g, "T1", (20.0, 0.0, 10.0), (24.0, 0.0, 10.0), **k)


def _volume(s) -> float:
    centro = [sum(v[k] for v in s.vertices) / len(s.vertices) for k in range(3)]
    return abs(volume_da_malha([tuple(a - c for a, c in zip(v, centro)) for v in s.vertices], list(s.triangulos)))


def _na_alma(g, b, fora=0.0025):  # noqa: F811
    """Os vértices do 3D que estão nas faces da alma e não são da ponta nem da concordância."""
    return [v for v in malha(g, b) if abs(v[1]) < fora and 20.001 < v[0] < 23.999]


# --- o 3D ---------------------------------------------------------------------------------------------------------------
def test_a_redonda_no_meio_da_barra(g):  # noqa: F811
    b = solta(g)
    [inteira] = solidos_do_elemento(g.e, b.id)
    [x] = fazer(g, lgm.ABERTURA, b)
    assert (x.nome, x.pecas) == ("AB1", [b.id]) and not x.criadas and not x.cortes and not x.recortes
    [(i, a, c, v0, v1, raio)] = x.vazios
    assert i == b.id and a == pytest.approx((21.95, 0.0, 10.0)) and c == pytest.approx((22.05, 0.0, 10.0)) and (v0, v1, raio) == pytest.approx((-0.05, 0.05, 0.05))
    [s] = solidos_do_elemento(g.e, b.id)
    # sai um cilindro de ø100 (32 cordas) com a espessura da alma: 7,804 dm² × 4,3 mm
    cheio = area(contorno(perfil(W200))) * 4.0
    assert fechada(s) and s.volume_exato == pytest.approx(cheio - DA_VOLTA * 0.05 ** 2 * 0.0043, rel=1e-9)
    assert _volume(inteira) - _volume(s) == pytest.approx(DA_VOLTA * 0.05 ** 2 * 0.0043, rel=1e-6)
    pts = _na_alma(g, b)
    assert len(pts) == 64 and all(math.hypot(v[0] - 22.0, v[2] - 10.0) == pytest.approx(0.05, abs=1e-6) for v in pts)
    assert {round(1000 * v[1], 3) for v in pts} == {-2.15, 2.15}
    g.h.desfazer()
    assert not g.e.ligacoes_metalicas and len(_na_alma(g, b)) == 0


def test_a_retangular_com_o_raio_e_fora_do_meio(g):  # noqa: F811
    b = solta(g)
    [x] = fazer(g, lgm.ABERTURA, b, forma=lgm.QUADRADA, largura=300.0, altura=80.0, posicao=1000.0, excentricidade=30.0)
    # o raio: duas almas são 8,6; vale 16, de 5 em 5 para cima, 20
    [(_i, a, c, v0, v1, raio)] = x.vazios
    assert (a[0], c[0], v0, v1, raio) == pytest.approx((20.85, 21.15, -0.010, 0.070, 0.020))
    pts = _na_alma(g, b)
    assert [f(v[k] for v in pts) for k in (0, 2) for f in (min, max)] == pytest.approx([20.85, 21.15, 9.99, 10.07])
    [s] = solidos_do_elemento(g.e, b.id)
    # 300 × 80 sem os quatro cantos: (4 − 16·sen 11,25°)·20²
    tirado = 0.3 * 0.08 - (4 - DA_VOLTA) * 0.02 ** 2
    assert fechada(s) and s.volume_exato == pytest.approx(area(contorno(perfil(W200))) * 4.0 - tirado * 0.0043, rel=1e-9)
    # o canto vivo, só quando o usuário diz zero
    g.h.executar(lgm.lancar(g.e, _com(x, raio=0.0)))
    assert len(_na_alma(g, b)) == 8 and fechada(solidos_do_elemento(g.e, b.id)[0])


def test_varias_no_passo(g):  # noqa: F811
    b = solta(g)
    [x] = fazer(g, lgm.ABERTURA, b, quantidade=3, passo=600.0, diametro=80.0)
    assert [round((a[0] + c[0]) / 2, 4) for _i, a, c, *_r in x.vazios] == [21.4, 22.0, 22.6]        # em volta do meio
    [s] = solidos_do_elemento(g.e, b.id)
    assert fechada(s) and s.volume_exato == pytest.approx(area(contorno(perfil(W200))) * 4.0 - 3 * DA_VOLTA * 0.04 ** 2 * 0.0043, rel=1e-9)
    g.h.executar(lgm.lancar(g.e, _com(x, posicao=500.0)))                       # a posição é a da primeira
    assert [round((a[0] + c[0]) / 2, 4) for _i, a, c, *_r in g.e.ligacoes_metalicas[-1].vazios] == [20.5, 21.1, 21.7]


def test_na_barra_inclinada_e_girada_e_no_u(g):  # noqa: F811
    torta = barra(g, "D1", (20.0, 5.0, 10.0), (23.0, 7.0, 12.0), W310, math.radians(30.0))
    u = barra(g, "U1", (20.0, 9.0, 10.0), (24.0, 9.0, 10.0), 'U 8" × 17,10')
    cheias = {b.id: _volume(solidos_do_elemento(g.e, b.id)[0]) for b in (torta, u)}
    fazer(g, lgm.ABERTURA, torta, diametro=150.0, excentricidade=20.0)
    fazer(g, lgm.ABERTURA, u, diametro=60.0)
    for b, d in ((torta, 0.15), (u, 0.06)):
        [s] = solidos_do_elemento(g.e, b.id)
        p = perfil(b.perfil)
        cheio = area(contorno(p)) * math.dist(b.inicio, b.fim)
        assert fechada(s) and s.volume_exato == pytest.approx(cheio - DA_VOLTA * (d / 2) ** 2 * p.tw / 1000, rel=1e-7)
        assert cheias[b.id] - _volume(s) == pytest.approx(DA_VOLTA * (d / 2) ** 2 * p.tw / 1000, rel=1e-4)


def test_na_viga_do_pavimento_junto_do_recorte_da_ponta(g):  # noqa: F811
    antes = das_vigas(g.e, {g.v3.id})[g.v3.id]
    [x] = fazer(g, lgm.ABERTURA, g.v3, diametro=100.0)
    fazer(g, lgm.NA_PONTA, g.v3, recorte_cima=40.0)
    depois = das_vigas(g.e, {g.v3.id})[g.v3.id]
    assert len(x.vazios) == len(antes) == len(depois) and all(fechada(s) for s in depois)
    for s in depois:
        assert _volume(s) == pytest.approx(s.volume_exato, rel=1e-6)
    furadas = sum(len(s.vertices) for s in depois) - sum(len(s.vertices) for s in antes)
    assert furadas >= 64 * len(antes)


def test_mede_da_outra_ponta(g):  # noqa: F811
    b = solta(g)
    [x] = fazer(g, lgm.ABERTURA, b, posicao=500.0, de=lgm.NO_FIM, quantidade=2, passo=300.0)
    assert [round((a[0] + c[0]) / 2, 4) for _i, a, c, *_r in x.vazios] == [23.2, 23.5]


@pytest.mark.parametrize("nome", [W200, 'U 8" × 17,10'])
@pytest.mark.parametrize("plano", [((30.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), ((0.0, 0.0, 5.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))])
def test_a_espelhada_se_refaz_no_mesmo_lugar(g, nome, plano):  # noqa: F811
    b = barra(g, "T1", (20.0, 0.0, 10.0), (24.0, 1.0, 10.5), perfil(nome).nome, angulo=0.2)
    fazer(g, lgm.ABERTURA, b, posicao=900.0, excentricidade=25.0, quantidade=2, passo=400.0, diametro=90.0)
    g.h.executar(aj.espelhar(g.e, [b.id], vt.VistaTrabalho(aj.SCU, *plano)))
    _igual_refeita(g, b)


def test_a_viga_do_pavimento_espelhada_se_refaz_no_mesmo_lugar(g):  # noqa: F811
    g.mez.vigas.append(el.Viga(nome="V9", pontos=[(30.0, 0.0), (30.0, 5.0)], perfil=W200))
    fazer(g, lgm.ABERTURA, g.mez.vigas[-1], posicao=900.0, excentricidade=25.0)
    g.h.executar(cm.espelhar(g.e, [g.mez.vigas[-1].id], (40.0, 0.0), (40.0, 1.0)))
    _igual_refeita(g, None)


def _igual_refeita(g, b):  # noqa: F811
    x = g.e.ligacoes_metalicas[-1]
    assert b is None or x.pecas != [b.id]
    pontos = lambda q: sorted((*(round((m + n) / 2, 5) for m, n in zip(a, c)), round(v0, 5), round(v1, 5)) for _i, a, c, v0, v1, _r in q.vazios)  # noqa: E731
    antes, depois = pontos(x), pontos(gl.gerar(g.e, replace(x)))
    assert len(antes) == len(depois) and all(p == pytest.approx(q, abs=2e-5) for p, q in zip(antes, depois))


def test_segue_a_barra(g):  # noqa: F811
    b = solta(g)
    fazer(g, lgm.ABERTURA, b, posicao=1000.0, excentricidade=30.0)

    def executar(dif):                                       # como a janela executa
        g.h.executar(lgm.ajustar_ligacoes(g.e, dif))
    executar(cm.mover(g.e, [b.id], 0.0, 2.0))
    assert g.e.ligacoes_metalicas[-1].vazios[0][1][1] == pytest.approx(2.0)
    executar(cm.alterar(g.e, b.id, fim=(26.0, 2.0, 10.0)))
    [(_i, a, c, v0, v1, _r)] = g.e.ligacoes_metalicas[-1].vazios
    assert ((a[0] + c[0]) / 2, v0, v1) == pytest.approx((21.0, -0.02, 0.08))


# --- o que não cabe -----------------------------------------------------------------------------------------------------
def test_o_que_nao_se_abre(g):  # noqa: F811
    b = solta(g)
    [x] = gl.candidatas(g.e, lgm.ABERTURA, [b.id])
    for valores, motivo in (({"diametro": 195.0}, "na parte reta da alma de T1 cabem"), ({"excentricidade": 60.0}, "entra na mesa de T1"),
                            ({"posicao": 55.0}, "pega a ponta de T1"), ({"posicao": 4500.0}, "fora de T1"),
                            ({"quantidade": 2, "passo": 105.0}, "pelo menos 110 mm"),
                            ({"forma": lgm.QUADRADA, "raio": 60.0}, "o maior é a metade do menor lado, 50 mm")):
        with pytest.raises(cm.ComandoRecusado, match=motivo):
            lgm.lancar(g.e, _com(x, **valores))
    for i, motivo in ((g.p1.id, "pilar"), (g.d1.id, "não é um perfil I ou U")):
        with pytest.raises(cm.ComandoRecusado, match=motivo):
            lgm.lancar(g.e, gl.candidatas(g.e, lgm.ABERTURA, [i], {"diametro": 20.0}))


def test_nao_pega_o_enrijecedor_nem_outra_abertura(g):  # noqa: F811
    b = solta(g)
    fazer(g, lgm.ENRIJECEDORES, b, posicao=1000.0)           # chapa de 9,5: a borda da abertura de ø100 fica a 10 mm dela a 64,75 do centro
    fazer(g, lgm.ABERTURA, b, posicao=1065.0)
    with pytest.raises(cm.ComandoRecusado, match="pega a chapa EN1"):
        lgm.lancar(g.e, gl.candidatas(g.e, lgm.ABERTURA, [b.id], {"posicao": 936.0}))
    with pytest.raises(cm.ComandoRecusado, match="pega a de AB1"):
        lgm.lancar(g.e, gl.candidatas(g.e, lgm.ABERTURA, [b.id], {"posicao": 1174.0}))
    lgm.lancar(g.e, gl.candidatas(g.e, lgm.ABERTURA, [b.id], {"posicao": 1175.0}))


def test_salvar_e_abrir(g, tmp_path):  # noqa: F811
    from estructo.modelo.arquivo_provisorio import abrir, salvar
    [x] = fazer(g, lgm.ABERTURA, solta(g))
    salvar(g.projeto, tmp_path / "a.estructo")
    [lida] = abrir(tmp_path / "a.estructo").edificios[0].ligacoes_metalicas
    assert lida == x


# --- dividir e unir -----------------------------------------------------------------------------------------------------
def test_dividir_reparte_as_aberturas_e_unir_junta(g):  # noqa: F811
    b = solta(g)
    fazer(g, lgm.ABERTURA, b, quantidade=4, passo=800.0, diametro=80.0)         # em 20,8, 21,6, 22,4 e 23,2
    centros = lambda: sorted(round((a[0] + c[0]) / 2, 4) for x in g.e.ligacoes_metalicas for _i, a, c, *_r in x.vazios)  # noqa: E731
    assert centros() == [20.8, 21.6, 22.4, 23.2]
    with pytest.raises(cm.ComandoRecusado, match="AB1"):
        es.dividir(g.e, [b.id], distancia=1.61)
    g.h.executar(lgm.ajustar_ligacoes(g.e, es.dividir(g.e, [b.id], partes=2)))
    assert len(g.e.ligacoes_metalicas) == 2 and centros() == [20.8, 21.6, 22.4, 23.2]
    assert [x.parametros["quantidade"] for x in g.e.ligacoes_metalicas] == [2, 2]
    for x in g.e.ligacoes_metalicas:                                            # refeitas, ficam onde estão
        assert gl.gerar(g.e, replace(x)).vazios == x.vazios


# --- a peça na fabricação, na prancha, no CNC e no Tekla ----------------------------------------------------------------
def test_na_fabricacao_a_abertura_muda_a_marca_e_nao_o_sentido(g):  # noqa: F811
    lisa, ida, volta, outra = (barra(g, n, (a, y, 10.0), (c, y, 10.0)) for n, y, a, c in
                               (("T1", 0.0, 20.0, 24.0), ("T2", 1.0, 20.0, 24.0), ("T3", 2.0, 24.0, 20.0), ("T4", 3.0, 20.0, 24.0)))
    for b, s in ((ida, 1000.0), (volta, 3000.0), (outra, 1200.0)):
        fazer(g, lgm.ABERTURA, b, posicao=s, excentricidade=20.0)
    p = fabricada(g, ida)
    assert p.aberturas == (pytest.approx((950.0, 1050.0, -30.0, 70.0, 50.0), abs=1e-3),) and not p.recortes
    marcas = {i: m.marca for m in fb.fabricacao(g.e).barras for i in m.elementos}
    # a que tem a abertura a 1,00 m de uma ponta é a mesma lida da outra; a lisa e a de 1,20 m são outras duas
    assert marcas[ida.id] == marcas[volta.id] and len({marcas[b.id] for b in (lisa, ida, outra)}) == 3


def test_na_viga_do_pavimento_e_na_soldada(g):  # noqa: F811
    fazer(g, lgm.ABERTURA, g.v3, diametro=90.0)
    p = fabricada(g, g.v3)
    assert len(p.aberturas) == 1 and p.aberturas[0][1] - p.aberturas[0][0] == pytest.approx(90.0) and p.s0 < p.aberturas[0][0] < p.aberturas[0][1] < p.s1
    fazer(g, lgm.TOPO, g.v3, g.v1)                                              # com a chapa soldada, é um conjunto do modelo
    [x] = [y for m in fb.fabricacao(g.e).vigas for y in m.pecas if y.elemento_id == g.v3.id]
    assert isinstance(x, px.Exata)
    [parte] = [q for q in x.geometria.peca.partes if q.tipo == pd.PERFIL]
    assert len(parte.vazios) == 2 and all(len(v) == 32 for _k, v in parte.vazios)           # um em cada face da alma


def test_no_cnc_a_abertura_e_um_contorno_de_dentro(g):  # noqa: F811
    from estructo.aco import cnc_pecas as cp
    b = solta(g)
    fazer(g, lgm.ABERTURA, b, forma=lgm.QUADRADA, largura=300.0, altura=80.0, posicao=1000.0, excentricidade=30.0)
    faces, vazios = cs.corpo_do_perfil(fabricada(g, b))
    peca, avisos = cp.do_perfil("B1", W200, "ASTM A572 Gr. 50", faces, vazios=vazios)
    assert not avisos
    [dentro] = [c for c in peca.contornos if c.bloco == "IK"]
    xs, ys = [p.x for p in dentro.pontos], [p.y for p in dentro.pontos]
    assert dentro.face == "v" and (min(xs), max(xs)) == pytest.approx((850.0, 1150.0), abs=0.05)
    assert max(ys) - min(ys) == pytest.approx(80.0, abs=0.05)
    # as duas mesas saem sem nada
    assert {c.face for c in peca.contornos if c.bloco == "AK"} >= {"v", "o", "u"}


def test_no_tekla_vai_como_corte_arredondado(g):  # noqa: F811
    from estructo.tekla.enviar import edificio_para_tekla
    b = solta(g)
    fazer(g, lgm.ABERTURA, b, forma=lgm.QUADRADA, largura=300.0, altura=80.0, posicao=1000.0, excentricidade=30.0)
    [d] = [p for p in edificio_para_tekla(g.e)["pecas"] if p["id"].startswith(b.id)]
    [corte] = d["cortes"]
    assert corte["raios"] == [20.0] * 4
    assert [f(p[k] for p in corte["contorno"]) for k in (0, 2) for f in (min, max)] == pytest.approx([20850.0, 21150.0, 9990.0, 10070.0])


def _textos_da_peca(g, b) -> list[str]:  # noqa: F811
    from estructo.aplicacoes import metalica_desenho as md
    com, _a = md.documentos(g.e, (), md.Escolha(inteira=True))
    [marca] = {m.marca for m in (*fb.fabricacao(g.e).barras, *fb.fabricacao(g.e).vigas) if b.id in m.elementos}
    doc = next(d for d in com if d.nome == marca)
    return [linha for o in doc.objetos if o.anotacao is not None for linha in o.anotacao.texto.split("\n")]


def test_na_prancha_a_forma_a_medida_e_o_lugar(g):  # noqa: F811
    b = solta(g)
    fazer(g, lgm.ABERTURA, b, quantidade=2, passo=600.0, excentricidade=20.0)
    fazer(g, lgm.ABERTURA, b, forma=lgm.QUADRADA, posicao=500.0)
    textos = _textos_da_peca(g, b)
    assert "2 × ABERTURA ø100" in textos and "EIXO A 80 DO TOPO" in textos
    assert "ABERTURA 200 × 100" in textos and "R20" in textos and "NO MEIO DA ALTURA" in textos
    # as cotas ao longo: os dois lados da retangular, a 400 e 600, e o centro das redondas, a 1700 e 2300
    assert {"400", "200", "1100", "600", "1700"} <= set(textos)


def test_pelo_controle_por_ia(g):  # noqa: F811
    from estructo.aplicacao import catalogo as ct
    b = solta(g)
    g.h.executar(ct.abrir_na_alma(g.e, [b.id], largura=200.0, altura=80.0, raio=20.0, posicao=1000.0, acima_do_meio=10.0, quantidade=2, espacamento=600.0))
    [x] = g.e.ligacoes_metalicas
    assert [(a[1][0], a[2][0], *a[3:]) for a in x.vazios] == [pytest.approx((c - 0.1, c + 0.1, -0.03, 0.05, 0.02)) for c in (21.0, 21.6)]
    with pytest.raises(cm.ComandoRecusado):
        ct.abrir_na_alma(g.e, [b.id])
    with pytest.raises(cm.ComandoRecusado):
        ct.abrir_na_alma(g.e, [b.id], diametro=50.0, largura=100.0)
    with pytest.raises(cm.ComandoRecusado):
        ct.abrir_na_alma(g.e, [b.id], diametro=50.0, raio=10.0)
    with pytest.raises(cm.ComandoRecusado):
        ct.abrir_na_alma(g.e, [], diametro=50.0)


# --- o que entra depois da abertura -------------------------------------------------------------------------------------
def _fazer_e_ajustar(g, dif) -> None:  # noqa: F811
    g.h.executar(lgm.ajustar_ligacoes(g.e, dif))


@pytest.mark.parametrize("corte", [{"recuo": 150.0}, {"recuo": 200.0}, {"recuo": 95.0}, {"recorte_cima": 60.0, "recorte_comprimento": 150.0}])
def test_o_corte_que_entra_depois_tira_a_abertura_com_o_motivo(g, corte):  # noqa: F811
    b = solta(g)                                             # a abertura vai de 100 a 200 mm da ponta
    [x] = fazer(g, lgm.ABERTURA, b, posicao=150.0)
    novas = gl.candidatas(g.e, lgm.NA_PONTA, [b.id], {**lgm.padroes(lgm.NA_PONTA), "ponta": lgm.NO_INICIO, **corte})
    _fazer_e_ajustar(g, lgm.lancar(g.e, novas))
    [agora] = [y for y in g.e.ligacoes_metalicas if y.id == x.id]
    assert agora.problema and not agora.vazios
    [s] = solidos_do_elemento(g.e, b.id)
    assert fechada(s)
    corte_ = next(y for y in g.e.ligacoes_metalicas if y.tipo == lgm.NA_PONTA)
    _fazer_e_ajustar(g, cm.apagar(g.e, [corte_.id]))         # sem o corte ela volta
    [volta] = g.e.ligacoes_metalicas
    assert not volta.problema and volta.vazios == x.vazios


@pytest.mark.parametrize("cima, cabe", [(39.0, True), (41.0, False)])
def test_embaixo_do_recorte_raso_com_10_mm_de_alma(g, cima, cabe):  # noqa: F811
    b = solta(g)                                             # a abertura sobe até +50 e o W 200 até +100: o recorte de 39 deixa 11 mm, o de 41 deixa 9
    fazer(g, lgm.ABERTURA, b, posicao=150.0)
    novas = gl.candidatas(g.e, lgm.NA_PONTA, [b.id], {**lgm.padroes(lgm.NA_PONTA), "ponta": lgm.NO_INICIO, "recorte_cima": cima, "recorte_comprimento": 300.0})
    _fazer_e_ajustar(g, lgm.lancar(g.e, novas))
    assert bool(g.e.ligacoes_metalicas[0].vazios) is cabe
    [s] = solidos_do_elemento(g.e, b.id)
    assert fechada(s)


def test_o_enrijecedor_que_entra_depois_tambem(g):  # noqa: F811
    b = solta(g)
    [x] = fazer(g, lgm.ABERTURA, b, posicao=1000.0)
    longe = gl.candidatas(g.e, lgm.ENRIJECEDORES, [b.id], {**lgm.padroes(lgm.ENRIJECEDORES), "posicao": 3000.0})
    _fazer_e_ajustar(g, lgm.lancar(g.e, longe))
    assert not g.e.ligacoes_metalicas[0].problema and g.e.ligacoes_metalicas[0].vazios == x.vazios
    em_cima = gl.candidatas(g.e, lgm.ENRIJECEDORES, [b.id], {**lgm.padroes(lgm.ENRIJECEDORES), "posicao": 1000.0})
    _fazer_e_ajustar(g, lgm.lancar(g.e, em_cima))
    assert "chapa" in g.e.ligacoes_metalicas[0].problema
    g.h.desfazer()
    assert not g.e.ligacoes_metalicas[0].problema and g.e.ligacoes_metalicas[0].vazios == x.vazios


def test_a_cena_nao_para_com_a_abertura_que_ja_nao_cabe(g):  # noqa: F811
    b = solta(g)
    fazer(g, lgm.ABERTURA, b, posicao=150.0)
    novas = gl.candidatas(g.e, lgm.NA_PONTA, [b.id], {**lgm.padroes(lgm.NA_PONTA), "ponta": lgm.NO_INICIO, "recuo": 150.0})
    g.h.executar(lgm.lancar(g.e, novas))                     # sem refazer as ligações
    [s] = solidos_do_elemento(g.e, b.id)
    assert fechada(s)


@pytest.mark.parametrize("nome", [W200, W310, 'U 8" × 17,10'])
@pytest.mark.parametrize("raio", [0.0, None])
def test_na_altura_toda_da_parte_reta(g, nome, raio):  # noqa: F811
    b = barra(g, "T1", (20.0, 0.0, 10.0), (24.0, 0.0, 10.0), perfil(nome).nome)
    q = gl._Obra(g.e, lgm.LigacaoMetalica(pecas=[b.id], tipo=lgm.ABERTURA)).de[b.id][0]  # noqa: SLF001
    fundo, topo = ab.alma_reta(q)
    with pytest.raises(cm.ComandoRecusado):
        fazer(g, lgm.ABERTURA, b, forma=lgm.QUADRADA, largura=300.0, altura=topo - fundo, excentricidade=(topo + fundo) / 2, raio=raio)
    fazer(g, lgm.ABERTURA, b, forma=lgm.QUADRADA, largura=300.0, altura=topo - fundo - 0.21, excentricidade=(topo + fundo) / 2, raio=raio)
    [s] = solidos_do_elemento(g.e, b.id)
    assert fechada(s)


# --- as marcas do U -----------------------------------------------------------------------------------------------------
def _u(posicao: float, v: float, lado: int = 1) -> fb.Conjunto:
    return fb.Conjunto(fb.VIGA, "i", "V", perfil('U 8" × 17,10').nome, "ASTM A36", 0.0, 5000.0, lado=lado,
                       aberturas=((posicao - 30, posicao + 30, v - 30, v + 30, 30.0),))


def test_a_marca_da_viga_em_u_conhece_o_lado_das_costas():
    # girada em planta, a de 1000 vira a de 4000 com as costas do outro lado; com as costas do mesmo lado é a imagem no espelho, outra peça
    assert _u(1000.0, 20.0).forma != _u(4000.0, 20.0).forma
    assert _u(1000.0, 20.0).forma == _u(4000.0, 20.0, -1).forma
    assert _u(1000.0, 0.0).forma == _u(4000.0, 0.0).forma      # no meio da altura é a mesma, de cabeça para baixo
    recorte = lambda s0, s1: replace(_u(1000.0, 0.0), aberturas=(), recortes=((s0, s1, 60.0, 101.6, 0.0),))  # noqa: E731
    assert recorte(0.0, 100.0).forma != recorte(4900.0, 5000.0).forma


def test_a_barra_em_u_girada_tem_a_mesma_marca():
    de = lambda s, v: replace(_u(s, v), elemento=fb.BARRA).forma  # noqa: E731
    assert de(1000.0, 0.0) == de(4000.0, 0.0) and de(1000.0, 20.0) == de(4000.0, -20.0)
    assert de(1000.0, 20.0) != de(4000.0, 20.0)


def test_a_leitura_so_do_que_mudou_ve_a_abertura_o_recorte_e_a_divisao(g):  # noqa: F811
    """MT.1: depois de cada comando, a vista e o 3D refazem só as peças tocadas; o que saiu é igual ao edifício lido inteiro."""
    from estructo.aplicacoes import vista_de_trabalho as av
    from estructo.aplicacoes.solidos_prontos import SolidosProntos
    from estructo.modelo import pecas_soldadas as ps
    from estructo.modelo import recorte_de_chapas as rc
    b, c = solta(g), ps.ChapaMetalica("CH1", origem=(30.0, 0.0, 5.0), contorno=[(0.0, 0.0), (0.4, 0.0), (0.4, 0.3), (0.0, 0.3)])
    g.e.chapas_metalicas.append(c)
    lidos, vistos = SolidosProntos(), []

    def ver(diferenca=None) -> None:
        if diferenca is not None:
            lidos.mudou(diferenca)
        novo = repr(lidos.ler(g.e))
        assert novo == repr(av.prontos(g.e))
        vistos.append(novo)
    ver()
    for d in (lambda: lgm.lancar(g.e, gl.candidatas(g.e, lgm.ABERTURA, [b.id], {})),
              lambda: rc.recortar(g.e, c.id, rc.circulo(0.2, 0.15, 0.1)),
              lambda: es.dividir(g.e, [b.id], distancia=1.0)):
        feita = lgm.ajustar_ligacoes(g.e, d())
        ver(g.h.executar(feita) or feita)
    assert len(set(vistos)) == 4
    for k in (2, 1, 0):
        ver(g.h.desfazer())
        assert vistos[-1] == vistos[k]
