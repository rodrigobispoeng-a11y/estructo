"""MET.35: cargas nas barras e em planos da estrutura metálica. Oráculos de estática à mão, nos comentários."""
from __future__ import annotations

import copy
import math

import pytest

from estructo import processamento as prc
from estructo.analitico import cargas_em_planos as cp
from estructo.analitico import combinacoes as comb
from estructo.cargas import somatorios as som
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import cargas_3d as c3
from estructo.modelo import comandos as cm
from estructo.modelo import nos_metalicos as nm
from tests.test_nos_e_barras_met20g import _b, _no, _reacao, _resolver, _vazio
from tests.test_vistas_de_trabalho_met20c import W

L = 6.0


def _viga(cargas, fim=(L, 0.0, 3.0), **campos):
    """Barra biapoiada de 6 m a 3 m do chão, com as pontas articuladas e presas nos nós."""
    p, e = _vazio()
    a = (0.0, 0.0, 3.0)
    b = _b(e, a, fim, perfil=W, articulada_inicio=True, articulada_fim=True, **campos)
    _no(e, a, nm.ENGASTADO)
    _no(e, fim, nm.ENGASTADO)
    b.cargas_3d = [c3.CargaNaBarra(natureza="Variável", **c) for c in cargas]
    return p, e, b


def _maior_momento(snap, casos, caso="Variável"):
    saida = []
    for b in snap.barras:
        if b.tipo != "portico" or b.origem[0].papel != "barra":
            continue
        for e in comb.estacoes(snap, b.id, 8):
            s = comb.esforcos_na_estacao(snap, casos[caso], e)
            saida.append(max(abs(s[4]), abs(s[5])))
    return max(saida)


# --- carga na barra: reações e momento no vão (Marchetti; Beer, Mecânica dos Materiais, apêndice D) -----------------
@pytest.mark.parametrize("carga, ra, rb, m", [
    (dict(valor=5.0), 15.0, 15.0, 22.5),                                                        # qL²/8 = 5·36/8
    (dict(tipo=c3.FAIXA, valor=6.0, inicio=0.0, fim=3.0), 13.5, 4.5, 15.1875),                  # W = 18 no centro 1,5: R²/(2q)
    (dict(tipo=c3.CONCENTRADA, valor=12.0, inicio=2.0), 8.0, 4.0, 16.0),                        # P·a·b/L = 12·2·4/6
    (dict(tipo=c3.TRIANGULAR, valor=6.0), 9.0, 9.0, 18.0),                                      # pico no meio: qL²/12
    (dict(tipo=c3.TRIANGULAR, valor=6.0, pico=6.0, inicio=0.0), 6.0, 12.0, 216.0 / (9 * math.sqrt(3))),        # qL²/(9√3)
    (dict(tipo=c3.TRAPEZOIDAL, valor=2.0, valor_fim=8.0), 12.0, 18.0, None),                    # 2 uniforme e 6 triangular
    (dict(tipo=c3.MOMENTO, valor=30.0, inicio=2.0, direcao=c3.Y), -5.0, 5.0, 20.0),             # M/L = 5; salto 30 = 10 + 20
])
def test_barra_biapoiada(carga, ra, rb, m):
    p, e, _barra = _viga([carga])
    snap, casos = _resolver(p, e)
    r = [_reacao(snap, casos, "Variável", (x, 0.0, 3.0))[2] for x in (0.0, L)]
    assert r == pytest.approx([ra, rb] if carga.get("tipo") != c3.MOMENTO or r[0] < 0 else [-ra, -rb], abs=1e-6)
    if m is not None:
        assert _maior_momento(snap, casos) == pytest.approx(m, rel=1e-2)


def test_sentido_do_momento():
    """Momento positivo em volta de +Y (mão direita) empurra a ponta x = 6 para baixo: ela é apoiada para cima, 30/6 = 5 kN."""
    p, e, _x = _viga([dict(tipo=c3.MOMENTO, valor=30.0, inicio=2.0, direcao=c3.Y)])
    snap, casos = _resolver(p, e)
    assert _reacao(snap, casos, "Variável", (L, 0.0, 3.0))[2] == pytest.approx(5.0)
    assert _reacao(snap, casos, "Variável", (0.0, 0.0, 3.0))[2] == pytest.approx(-5.0)


def test_triangular_conserva_a_forca():
    """Os 12 degraus somam a força exata: 6·6/2 = 18 kN."""
    p, e, _x = _viga([dict(tipo=c3.TRIANGULAR, valor=6.0, pico=1.0)])
    snap, casos = _resolver(p, e)
    assert sum(_reacao(snap, casos, "Variável", (x, 0.0, 3.0))[2] for x in (0.0, L)) == pytest.approx(18.0, abs=1e-6)


def test_direcoes_na_barra_inclinada():
    """Barra 3-4-5 com 2 kN/m: vertical 2·5 = 10 kN; projetada, 2·4 = 8 kN; na altura da seção, 10 kN perpendiculares (6 em X e 8 para baixo);
    no eixo, 10 kN ao longo dela (8 em X e 6 para cima)."""
    esperado = {(c3.VERTICAL, False): (0.0, 0.0, 10.0), (c3.VERTICAL, True): (0.0, 0.0, 8.0), (c3.NA_ALTURA, False): (-6.0, 0.0, 8.0),
                (c3.NO_EIXO, False): (-8.0, 0.0, -6.0), (c3.Y, False): (0.0, -10.0, 0.0), (c3.NA_LARGURA, False): (0.0, -10.0, 0.0)}
    for (direcao, projetada), soma in esperado.items():
        p, e, _x = _viga([dict(valor=2.0, direcao=direcao, projetada=projetada)], fim=(4.0, 0.0, 6.0))
        snap, casos = _resolver(p, e)
        rs = [_reacao(snap, casos, "Variável", q) for q in ((0.0, 0.0, 3.0), (4.0, 0.0, 6.0))]
        assert [sum(r[k] for r in rs) for k in range(3)] == pytest.approx(soma, abs=1e-6), direcao


def test_carga_alem_do_fim_avisa_e_recorta():
    """Faixa de 4 a 8 m numa barra de 6: só 2 m entram, 2·3 = 6 kN."""
    p, e, b = _viga([dict(tipo=c3.FAIXA, valor=3.0, inicio=4.0, fim=8.0)])
    snap, casos = _resolver(p, e)
    assert sum(_reacao(snap, casos, "Variável", (x, 0.0, 3.0))[2] for x in (0.0, L)) == pytest.approx(6.0)
    assert [d.codigo for d in snap.diagnosticos if d.codigo == "K2-CARGA-FORA"]
    assert [q.severidade for q in bm.validar_barra(b, "b")] == ["aviso"]


def test_viga_e_pilar_do_pavimento():
    """A carga lançada na viga e no pilar do piso entra uma vez só, com a resultante e o ponto certos. Pilar de 7 m com 10 kN em X a 3 m
    da base: a soma das reações horizontais é 10 kN; a viga com 4 kN/m leva 4 × o comprimento dela."""
    from tests.test_vistas_de_trabalho_met20c import _galpao
    p, e = _galpao()
    e.vento.v0 = 0.0
    antes = _resolver(p, e)
    pilar, viga = e.pilares[0], next(v for q in e.pavimentos for v in q.vigas)
    caminho = next(c for c in c3.caminhos(e) if c.id == viga.id)
    pilar.cargas_3d = [c3.CargaNaBarra(c3.CONCENTRADA, 10.0, inicio=3.0, direcao=c3.X, natureza="Variável")]
    viga.cargas_3d = [c3.CargaNaBarra(valor=4.0, natureza="Variável")]
    depois = _resolver(p, e)

    def soma(resolvido):
        snap, casos = resolvido
        return [sum(casos["Variável"].reacoes[v.no][k] for v in snap.vinculos) for k in range(3)]
    d = [b - a for a, b in zip(soma(antes), soma(depois))]
    assert d == pytest.approx([-10.0, 0.0, 4.0 * caminho.comprimento], abs=1e-6)
    total = sum(q.total for pav in e.pavimentos for q in som.somar(p, e, pav.id).parcelas if q.parte == "peca")
    assert total == pytest.approx(4.0 * caminho.comprimento)


# --- carga em plano -------------------------------------------------------------------------------------------------
def _grade(e, xs, ys, z=5.0, funcao="Barra"):
    """Barras ao longo de X nas ordenadas `ys`, de xs[0] a xs[1]."""
    return [_b(e, (xs[0], y, z), (xs[1], y, z), funcao=funcao) for y in ys]


def _partes(e, c):
    return cp.repartir(c, c3.caminhos(e))


def _plano(e, pontos, **campos):
    c = c3.CargaDePlano(c3.proximo_nome(e), pontos=c3.orientado(pontos), **campos)
    e.cargas_de_plano.append(c)
    return c


RETANGULO = [(0.0, 0.0, 5.0), (6.0, 0.0, 5.0), (6.0, 4.0, 5.0), (0.0, 4.0, 5.0)]


def test_painel_em_tres_barras():
    """Barras a cada 2 m com 3 kN/m²: as da borda levam 3·1 = 3 kN/m e a do meio 6 kN/m, uniformes nos 6 m."""
    _p, e = _vazio()
    barras = _grade(e, (0.0, 6.0), (0.0, 2.0, 4.0))
    partes, sobra = _partes(e, _plano(e, RETANGULO, valor=3.0))
    assert sobra == 0.0
    for b, w in zip(barras, (3.0, 6.0, 3.0)):
        ((s0, w0, s1, w1),) = partes[(b.id, 0)]
        assert (s0, s1) == pytest.approx((0.0, 6.0)) and (w0, w1) == pytest.approx((w, w))


def test_painel_triangular():
    """Triângulo com base de 6 m numa barra e o vértice noutra a 4 m, com 3 kN/m²: em cada faixa a carga vai do lado inclinado até a base.
    Total 3·12 = 36 kN. O centroide fica a 4/3 m da base, então ela leva 36·(1 − 1/3) = 24 e a outra 12."""
    _p, e = _vazio()
    base, topo = _grade(e, (0.0, 6.0), (0.0, 4.0))
    partes, _s = _partes(e, _plano(e, [(0.0, 0.0, 5.0), (6.0, 0.0, 5.0), (3.0, 4.0, 5.0)], valor=3.0))

    def soma(b):
        return sum((w0 + w1) / 2 * (s1 - s0) for s0, w0, s1, w1 in partes[(b.id, 0)])
    assert soma(base) + soma(topo) == pytest.approx(36.0)
    assert soma(base) == pytest.approx(24.0, rel=1e-2)


def test_mancha_entre_duas_barras():
    """Mancha de 1 m entre 1 e 2 m, num vão de 4 m, com 5 kN/m²: 5 kN/m no centro 1,5: 5·2,5/4 = 3,125 e 1,875 kN/m."""
    _p, e = _vazio()
    a, b = _grade(e, (0.0, 6.0), (0.0, 4.0))
    partes, _s = _partes(e, _plano(e, [(1.0, 1.0, 5.0), (3.0, 1.0, 5.0), (3.0, 2.0, 5.0), (1.0, 2.0, 5.0)], valor=5.0))
    for barra, w in ((a, 3.125), (b, 1.875)):
        assert [x for t in partes[(barra.id, 0)] for x in t[1::2]] == pytest.approx([w] * (2 * len(partes[(barra.id, 0)])))
        assert (partes[(barra.id, 0)][0][0], partes[(barra.id, 0)][-1][2]) == pytest.approx((1.0, 3.0))


def test_balanco_vai_a_ultima_barra():
    """Painel que passa 1 m da última barra: ela leva 1 m do balanço e 1 m da metade do vão, 2·(1 + 1) = 4 kN/m."""
    _p, e = _vazio()
    a, b = _grade(e, (0.0, 6.0), (0.0, 2.0))
    partes, _s = _partes(e, _plano(e, [(0.0, 0.0, 5.0), (6.0, 0.0, 5.0), (6.0, 3.0, 5.0), (0.0, 3.0, 5.0)], valor=2.0))
    assert partes[(a.id, 0)][0][1] == pytest.approx(2.0) and partes[(b.id, 0)][0][1] == pytest.approx(4.0)


def test_reparticao_automatica_e_por_lado():
    """Quadro 6 × 4 só com o contorno: a automática vence o lado curto e carrega as de 6 m; paralela ao 1º lado (o de 6 m), carrega as de 4."""
    _p, e = _vazio()
    longas = _grade(e, (0.0, 6.0), (0.0, 4.0))
    curtas = [_b(e, (x, 0.0, 5.0), (x, 4.0, 5.0)) for x in (0.0, 6.0)]
    c = _plano(e, RETANGULO, valor=1.0)
    assert {i for i, _o in _partes(e, c)[0]} == {b.id for b in longas}
    lado = next(k for k, (a, b) in enumerate(zip(c.pontos, [*c.pontos[1:], c.pontos[0]])) if a[1] == b[1])
    c.reparticao = lado
    partes = _partes(e, c)[0]
    assert {i for i, _o in partes} == {b.id for b in curtas}
    assert partes[(curtas[0].id, 0)][0][1] == pytest.approx(3.0)


def test_so_a_funcao_escolhida_e_nunca_o_contraventamento():
    _p, e = _vazio()
    tercas = _grade(e, (0.0, 6.0), (0.0, 4.0), funcao="Terça")
    _grade(e, (0.0, 6.0), (2.0,))
    _b(e, (0.0, 0.0, 5.0), (6.0, 4.0, 5.0), funcao="Contraventamento")
    c = _plano(e, RETANGULO, valor=1.0, recebem="Terça")
    assert {i for i, _o in _partes(e, c)[0]} == {b.id for b in tercas}
    c.recebem = ""
    assert len(_partes(e, c)[0]) == 3


def test_telhado_inclinado_direcoes():
    """Água 3-4-5 (4 m em planta, 5 m de rampa) com 6 m de largura e 2 kN/m²: por m² de telha, 2·30 = 60 kN para baixo; projetada, 2·24 = 48;
    perpendicular, 60 kN com 48 para baixo e 36 na horizontal."""
    pontos = [(0.0, 0.0, 3.0), (0.0, 6.0, 3.0), (4.0, 6.0, 6.0), (4.0, 0.0, 6.0)]
    esperado = {(c3.VERTICAL, False): (0.0, 60.0), (c3.VERTICAL, True): (0.0, 48.0), (c3.NORMAL, False): (36.0, 48.0)}
    for (direcao, projetada), (h, v) in esperado.items():
        p, e = _vazio()
        for x, z in ((0.0, 3.0), (4.0, 6.0)):
            _b(e, (x, 0.0, z), (x, 6.0, z), perfil=W)
            for y in (0.0, 6.0):
                _no(e, (x, y, z), nm.ENGASTADO)
        _plano(e, pontos, valor=2.0, direcao=direcao, projetada=projetada, natureza="Variável")
        snap, casos = _resolver(p, e)
        soma = [sum(casos["Variável"].reacoes[x.no][k] for x in snap.vinculos) for k in range(3)]
        assert soma == pytest.approx([-h, 0.0, v], abs=1e-6), direcao
        assert sum(q.total for pav in e.pavimentos for q in som.somar(p, e, pav.id).parcelas if q.parte == "plano") == pytest.approx(v)


def test_plano_sem_peca_para_o_processamento():
    from estructo.aplicacoes import pilares_do_modelo as pm
    p, e = _vazio()
    _b(e, (0.0, 0.0, 0.0), (0.0, 0.0, 5.0))
    _plano(e, [(10.0, 10.0, 2.0), (12.0, 10.0, 2.0), (12.0, 12.0, 2.0)], valor=1.0)
    with pytest.raises(Exception, match="CP1") as erro:
        snap = pm.portico_resolvido(p, e)[0]
        if [d for d in snap.diagnosticos if d.codigo == "K2-PLANO-SEM-PECA" and d.gravidade == "erro"]:
            raise RuntimeError("CP1")
    assert "CP1" in str(erro.value)


# --- editar ---------------------------------------------------------------------------------------------------------
def test_definir_desfazer_e_recusas():
    _p, e, b = _viga([])
    carga = c3.CargaNaBarra(valor=3.0)
    dif = c3.acrescentar(e, [b.id], [carga])
    cm.aplicar(e, dif)
    assert bm_de(e, b.id).cargas_3d == [carga]
    cm.reverter(e, dif)
    assert bm_de(e, b.id).cargas_3d == []
    for ruim, texto in ((c3.CargaNaBarra(c3.FAIXA, 1.0, inicio=3.0, fim=2.0), "fim do trecho"),
                        (c3.CargaNaBarra(c3.TRIANGULAR, 1.0, inicio=1.0, fim=2.0, pico=3.0), "pico"), (c3.CargaNaBarra(valor=math.nan), "número")):
        with pytest.raises(cm.ComandoRecusado, match=texto):
            c3.acrescentar(e, [b.id], [ruim])
    with pytest.raises(cm.ComandoRecusado, match="plano só"):
        c3.lancar_no_plano(e, [(0.0, 0.0, 5.0), (6.0, 0.0, 5.0), (6.0, 4.0, 6.0), (0.0, 4.0, 5.0)], valor=1.0)


def bm_de(e, ident):
    return next(b for b in e.barras_metalicas if b.id == ident)


def _espacial():
    """Barra inclinada fora dos planos principais com uma carga de cada direção, e um painel."""
    p, e, b = _viga([], fim=(4.0, 3.0, 5.0), angulo=0.3)
    b.cargas_3d = [c3.CargaNaBarra(t, 2.0, 5.0, 1.0, None if t in c3.PONTUAIS else 3.0, None, d) for t in c3.TIPOS for d in c3.DIRECOES]
    _plano(e, [(0.0, 0.0, 5.0), (6.0, 0.0, 5.0), (6.0, 4.0, 5.0), (1.0, 5.0, 5.0)], valor=1.5, direcao=c3.X, reparticao=1)
    return p, e, b


def _vetores(b):
    """[(ponto, vetor × valor, axial)] de cada carga, no espaço."""
    eixos = bm.eixos_locais(b.inicio, b.fim, b.angulo)
    return [([p + s * x for p, x in zip(b.inicio, eixos[0])], [v * x for x in c3.vetor(c, eixos)], c.tipo == c3.MOMENTO)
            for c in b.cargas_3d for s, v in ((c.inicio, c.valor),)]


@pytest.mark.parametrize("espelho", (False, True))
def test_girar_e_espelhar_levam_o_vetor(espelho):
    """A carga transformada é o vetor transformado: na rotação de 37° e no espelho; o momento, vetor axial, troca de sinal no espelho."""
    _p, e, b = _espacial()
    antes, painel = _vetores(b), copy.deepcopy(e.cargas_de_plano[0])
    t = math.radians(37.0)
    if espelho:
        dif = cm.espelhar(e, [b.id, painel.id], (0.0, 0.0), (math.cos(t), math.sin(t)), apagar_originais=True)
        m = ((math.cos(2 * t), math.sin(2 * t)), (math.sin(2 * t), -math.cos(2 * t)))
    else:
        dif = cm.girar(e, [b.id, painel.id], (0.0, 0.0), t)
        m = ((math.cos(t), -math.sin(t)), (math.sin(t), math.cos(t)))
    cm.aplicar(e, dif)

    def levar(v):
        return [m[0][0] * v[0] + m[0][1] * v[1], m[1][0] * v[0] + m[1][1] * v[1], v[2]]
    for (p0, v0, axial), (p1, v1, _a) in zip(antes, _vetores(bm_de(e, b.id))):
        assert p1 == pytest.approx(levar(p0), abs=1e-9)
        assert v1 == pytest.approx([(-1.0 if axial and espelho else 1.0) * x for x in levar(v0)], abs=1e-9)
    novo = e.cargas_de_plano[0]
    assert [novo.valor * x for x in c3.vetor_do_plano(novo)] == pytest.approx(levar([painel.valor * x for x in c3.vetor_do_plano(painel)]))
    assert c3.normal(novo.pontos) == pytest.approx(levar(c3.normal(painel.pontos)))
    lado = [levar(q) for q in (painel.pontos[1], painel.pontos[2])]
    outro = [list(novo.pontos[(novo.reparticao + k) % 4]) for k in (0, 1)]
    assert sorted(outro) == [pytest.approx(q) for q in sorted(lado)]


def test_viga_espelhada_dividida_e_unida():
    """A viga espelhada passa a começar na outra ponta; dividida e unida de novo, a carga é a mesma em cada ponto."""
    from tests.test_vistas_de_trabalho_met20c import _galpao
    _p, e = _galpao()
    viga = next(v for q in e.pavimentos for v in q.vigas)
    viga.pontos = [viga.pontos[0], viga.pontos[-1]]
    n = math.dist(*viga.pontos)
    viga.cargas_3d = [c3.CargaNaBarra(c3.TRAPEZOIDAL, 1.0, 4.0, 0.5, n - 0.5), c3.CargaNaBarra(c3.CONCENTRADA, 9.0, inicio=0.25 * n),
                      c3.CargaNaBarra(valor=2.0)]

    def w(v, s):
        return sum(w0 + (w1 - w0) * (s - a) / (b - a) for c in v.cargas_3d for a, w0, b, w1 in c3.trechos(c, math.dist(*v.pontos)) if a <= s <= b)
    antes = [w(viga, s) for s in (0.2, 1.0, 2.0, 0.6 * n, n - 0.2)]
    dif = cm.dividir_viga(e, viga.id, 0.4 * n, "V99")
    cm.aplicar(e, dif)
    um, dois = (next(v for q in e.pavimentos for v in q.vigas if v.nome == x) for x in (viga.nome, "V99"))
    assert [c.tipo for c in um.cargas_3d if c.tipo == c3.CONCENTRADA] and not [c for c in dois.cargas_3d if c.tipo == c3.CONCENTRADA]
    assert [w(um, 0.2), w(um, 1.0), w(um, 2.0), w(dois, 0.2 * n), w(dois, 0.6 * n - 0.2)] == pytest.approx(antes)
    cm.aplicar(e, cm.unir_vigas(e, um.id, dois.id))
    uma = next(v for q in e.pavimentos for v in q.vigas if v.nome == viga.nome)
    assert [w(uma, s) for s in (0.2, 1.0, 2.0, 0.6 * n, n - 0.2)] == pytest.approx(antes)
    cm.aplicar(e, cm.espelhar(e, [uma.id], (0.0, 0.0), (0.0, 1.0), apagar_originais=True))
    uma = next(v for q in e.pavimentos for v in q.vigas if v.nome == viga.nome)
    assert [w(uma, n - s) for s in (0.2, 1.0, 2.0, 0.6 * n, n - 0.2)] == pytest.approx(antes)


def test_copiar_e_apagar_levam_o_painel():
    _p, e = _vazio()
    barras = _grade(e, (0.0, 6.0), (0.0, 4.0))
    _plano(e, RETANGULO, valor=1.0)
    cm.aplicar(e, nm.copiar(e, [b.id for b in barras], (0.0, 0.0, 3.0), 2))
    assert sorted((c.nome, c.pontos[0][2]) for c in e.cargas_de_plano) == [("CP1", 5.0), ("CP2", 8.0), ("CP3", 11.0)]
    dif = cm.apagar(e, [barras[0].id])
    assert [x.tipo for x in dif.apagados] == ["BarraMetalica"]
    assert [x.tipo for x in cm.apagar(e, [b.id for b in barras]).apagados] == ["BarraMetalica", "BarraMetalica", "CargaDePlano"]


def test_mover_no_leva_o_vertice():
    _p, e = _vazio()
    _grade(e, (0.0, 6.0), (0.0, 4.0))
    c = _plano(e, RETANGULO, valor=1.0)
    cm.aplicar(e, nm.mover_no(e, (6.0, 4.0, 5.0), (7.0, 4.0, 5.0)))
    assert (7.0, 4.0, 5.0) in next(x for x in e.cargas_de_plano if x.id == c.id).pontos
    with pytest.raises(cm.ComandoRecusado, match="CP1"):
        nm.mover_no(e, (0.0, 0.0, 5.0), (0.0, 0.0, 6.0))


def test_arquivo_e_assinaturas(tmp_path):
    """Sem cargas, a assinatura do edifício é a de antes do campo; com elas, muda. O arquivo volta igual."""
    from estructo.modelo import arquivo_provisorio as ap
    p, e, b = _espacial()
    p.edificios[0] = e
    com = prc.assinatura_edificio(e)
    ap.salvar(p, tmp_path / "x.json")
    lido = ap.abrir(tmp_path / "x.json").edificios[0]
    assert bm_de(lido, b.id).cargas_3d == b.cargas_3d and lido.cargas_de_plano == e.cargas_de_plano
    b.cargas_3d, e.cargas_de_plano = [], []
    assert prc.assinatura_edificio(e) != com
    dados = prc._sem(e)
    from estructo.modelo.pre_moldado import sem_dados_inativos
    limpo = sem_dados_inativos(dados)
    assert "cargas_de_plano" not in limpo and all("cargas_3d" not in x for x in limpo["barras_metalicas"])
    viga = next((v for q in e.pavimentos for v in q.vigas), None)
    assert viga is None or "cargas_3d" not in prc._sem(viga)


def test_cantoneira_com_carga_no_vao_fica_sem_verificacao():
    """D-3591: a carga transversal lançada na cantoneira recusa a verificação; a que segue o eixo dela, não."""
    from estructo.aco import verificacao_edificio as ve
    from tests.test_verificacao_metalica_met21 import _de, _verificar
    recusas = []
    for direcao in (c3.NO_EIXO, c3.VERTICAL):
        p, e, b = _viga([dict(valor=0.1, direcao=direcao)], fim=(2.0, 0.0, 3.0))
        b.perfil = 'L 2.1/2" × 3/8"'
        q, = _de(_verificar(p, e), b)
        recusas.append(q.motivo == ve.SEM_FLEXAO_DE_L)
    assert recusas == [False, True]


def test_ida_ao_tqs_avisa_das_cargas():
    from tests.test_tqs_aco_met21d import edificio, pacote
    e = edificio()
    assert not [a for a in pacote(e)["avisos"] if "não vão ao TQS" in a]
    e.pilares[0].cargas_3d = [c3.CargaNaBarra(valor=1.0)]
    aviso, = (a for a in pacote(e)["avisos"] if "não vão ao TQS" in a)
    assert aviso.startswith("P1:")
