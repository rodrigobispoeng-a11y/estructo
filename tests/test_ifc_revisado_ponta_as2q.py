"""AS.2q: na revisão do IFC, a barra que o arquivo novo passa a dar a partir da outra ponta fica com as cargas e as articulações do usuário no lugar delas. Os
arquivos são sintéticos; o lugar esperado de cada carga é o ponto em que ela foi lançada, girado aqui à mão com o edifício."""
from __future__ import annotations

import copy
import math

import numpy as np
import pytest
from test_barras_do_ifc_as2i import U150, Y, _curva, _ler, _peca, _pilares, _resolver, _revisar, _u
from test_ifc_advance_as2e import _Advance, _gravar

from estructo.geometria.solidos import solidos_do_edificio
from estructo.modelo import Edificio, Obra, Projeto
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import cargas_3d as c3
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_detalhadas as pd

L75, CONTORNO = "L 75x50x5,00mm", [(0, 0), (50, 0), (50, 5), (5, 5), (5, 75), (0, 75)]


def _executar(e, dif):
    h = cm.Historico(Projeto(obra=Obra("T"), edificios=[e]))
    h.executar(dif)
    return h.projeto.edificios[0]


def _girado(e, angulo):
    return _executar(e, cm.transformar_edificio(e, 0.0, 0.0, angulo))


def _atualizar(e, tmp_path, a):
    from estructo.aplicacoes import revisar_ifc as ri
    from estructo.bim import leitura_aco_ifc as la
    crua = la.ler_sem_marcas(_gravar(a, tmp_path, "r1.ifc"))
    giro = getattr(e, "_giro", 0.0)
    r = ri.revisar(e, crua, ri.Encaixe(1.0, giro) if giro else None)
    return r, _executar(e, r.diferenca())


def _viga(z=3000.0, secao=U150, contorno=None, vao=6000.0):
    a = _Advance()
    _pilares(a, (0.0, 0.0), (vao, 0.0))
    _peca(a, secao, contorno or _u(), (110.0, 0.0, z), (vao - 110.0, 0.0, z), Y)
    return a


def _no_ponto(b, s) -> np.ndarray:
    p, q = np.array(b.inicio), np.array(b.fim)
    return p + (q - p) * s / b.comprimento


def _roda(p, t) -> np.ndarray:
    return np.array([math.cos(t) * p[0] - math.sin(t) * p[1], math.sin(t) * p[0] + math.cos(t) * p[1], p[2]])


def _cargas():
    """Uma de cada jeito de medir, todas perto da ponta em x = 0."""
    return [c3.CargaNaBarra(c3.CONCENTRADA, 10.0, inicio=1.0, natureza="Variável"),
            c3.CargaNaBarra(c3.TRAPEZOIDAL, 3.0, 1.0, inicio=0.5, fim=2.0, natureza="Variável"),
            c3.CargaNaBarra(c3.CONCENTRADA, 4.0, inicio=1.5, direcao=c3.NO_EIXO, natureza="Variável"),
            c3.CargaNaBarra(c3.CONCENTRADA, 2.0, inicio=1.5, direcao=c3.NA_LARGURA, natureza="Variável")]


def _forcas(b) -> list:
    """[(onde está no edifício, a força, em kN)] de cada carga: a da distribuída, nas duas pontas do trecho."""
    eixos, saida = bm.eixos_locais(b.inicio, b.fim, b.angulo), []
    for c in b.cargas_3d:
        v = np.array(c3.vetor(c, eixos))
        ks = [(c.inicio, c.valor)] if c.tipo in c3.PONTUAIS else [(c.inicio, c.valor), (c.fim, c.valor_fim)]
        saida += [(_no_ponto(b, s), w * v) for s, w in ks]
    return sorted(saida, key=lambda t: [round(float(x), 2) for x in (*t[1], *t[0])])


def _iguais(a, b, tol=2e-3) -> bool:
    return len(a) == len(b) and all(np.abs(p - q).max() < tol and np.abs(v - w).max() < tol for (p, v), (q, w) in zip(a, b))


@pytest.mark.parametrize("giro", [math.pi, -math.pi / 2])
@pytest.mark.parametrize("sobe", [0.0, 40.0])
def test_a_carga_e_a_articulacao_ficam_na_ponta_delas_no_edificio_girado(tmp_path, giro, sobe):
    e, _avisos = _ler(_viga(), tmp_path)
    b, = e.barras_metalicas
    assert b.inicio[0] < 0.2 and not b.articulada_inicio and not b.articulada_fim
    b.cargas_3d, b.articulada_inicio = _cargas(), True
    esperadas = [(_roda(p, giro) + (0, 0, sobe / 1000), _roda(v, giro)) for p, v in _forcas(b)]
    rotula = _roda(b.inicio, giro)[:2]
    e = _girado(e, giro)
    e._giro = giro
    r, e = _atualizar(e, tmp_path, _viga(3000.0 + sobe))
    b, = e.barras_metalicas
    assert _iguais(sorted(esperadas, key=lambda t: [round(float(x), 2) for x in (*t[1], *t[0])]), _forcas(b))
    assert b.articulada_inicio != b.articulada_fim
    assert np.allclose((b.inicio if b.articulada_inicio else b.fim)[:2], rotula, atol=2e-3)
    assert not pd.vencidos(e, e.detalhamentos_metalicos[0])
    if not sobe:
        assert not r.refazem and not r.mudancas                         # o mesmo arquivo: nada muda na barra
    _no_lugar_da_peca(e, b)


def _no_lugar_da_peca(e, b, tol=0.006):
    p, x = next((p, x) for p in e.detalhamentos_metalicos[0].pecas for x in p.lugares if b.id in x.elementos)
    real = (np.array([q for f in p.partes[0].faces for q in f], float) @ x.R.T + x.origem) / 1000
    s, = solidos_do_edificio(e)[b.id]
    assert np.linalg.norm(real[:, None] - np.array(s.vertices)[None], axis=2).min(1).max() < tol


def test_as_reacoes_no_edificio_girado_sao_as_de_antes(tmp_path):
    """10 kN a 1 m do pilar da esquerda, na viga de 6 m: 8,33 kN num pilar e 1,67 no outro, com as duas pontas rotuladas."""
    e, _avisos = _ler(_viga(), tmp_path)
    b, = e.barras_metalicas
    b.cargas_3d, b.articulada_inicio, b.articulada_fim = _cargas()[:1], True, True
    e = _girado(e, math.pi)
    e._giro = math.pi
    _r, e = _atualizar(e, tmp_path, _viga(3040.0))
    s, r = _resolver(e, "Variável")
    xs = {n.id: n.x for n in s.nos}
    cargas = sorted((xs[i], q[2]) for i, q in r.reacoes.items() if abs(q[2]) > 1e-6)
    assert [round(x, 2) for x, _q in cargas] == [-6.0, 0.0]
    assert [q for _x, q in cargas] == pytest.approx([10 / 6, 50 / 6], rel=5e-3)


@pytest.mark.parametrize("apagado", [None, 0, 8, -1])
def test_a_curva_girada_guarda_a_carga_no_trecho_dela(tmp_path, apagado):
    def arco(z=0.0):
        a = _Advance()
        _curva(a, 10000.0 + z, math.radians(60), 110.0)
        return a
    e, _avisos = _ler(arco(), tmp_path)
    barras = sorted(e.barras_metalicas, key=lambda b: b.inicio[1] + b.fim[1])
    b = barras[2]                                                        # um trecho perto do pilar em (10; 0)
    if apagado is not None:
        e.barras_metalicas.remove(barras[apagado])
    n = len(e.barras_metalicas)
    b.cargas_3d = [c3.CargaNaBarra(c3.CONCENTRADA, 10.0, inicio=0.2)]
    onde, ident = _no_ponto(b, 0.2), b.id
    e = _girado(e, math.pi)
    e._giro = math.pi
    r, e = _atualizar(e, tmp_path, arco())
    assert not r.refazem and len(e.barras_metalicas) == n
    b, = (b for b in e.barras_metalicas if b.cargas_3d)
    assert b.id == ident and np.allclose(_no_ponto(b, b.cargas_3d[0].inicio), _roda(onde, math.pi), atol=3e-3)


def test_a_barra_virada_e_mudada_no_programa_volta_ao_arquivo_com_a_carga_onde_estava(tmp_path):
    """As pontas trocadas no programa e a carga lançada depois: o arquivo novo, em que a viga também subiu, não a leva para o outro lado."""
    e, _avisos = _ler(_viga(), tmp_path)
    b, = e.barras_metalicas
    novo = bm.da_outra_ponta(b)
    b.inicio, b.fim, b.angulo = novo.inicio, novo.fim, novo.angulo
    b.cargas_3d, b.articulada_fim = _cargas(), True
    antes, rotula = _forcas(b), b.fim
    _r, e = _atualizar(e, tmp_path, _viga(3040.0))
    b, = e.barras_metalicas
    assert _iguais([(p + (0, 0, 0.04), v) for p, v in antes], _forcas(b))
    assert np.allclose((b.inicio if b.articulada_inicio else b.fim)[:2], rotula[:2], atol=2e-3) and b.articulada_inicio != b.articulada_fim


@pytest.mark.parametrize("vira_x", [1, -1])
@pytest.mark.parametrize("vira_z", [1, -1])
@pytest.mark.parametrize("giro", [0.0, math.pi])
def test_o_perfil_que_vira_cantoneira_desigual_leva_as_cargas_para_a_outra_ponta(tmp_path, vira_x, vira_z, giro):
    """A cantoneira de abas desiguais só cabe num dos sentidos: quando é o contrário do da barra, quem troca de ponta são as cargas."""
    e, _avisos = _ler(_viga(), tmp_path)
    b, = e.barras_metalicas
    b.cargas_3d, b.articulada_inicio = _cargas(), True
    esperadas, rotula = [(_roda(p, giro), _roda(v, giro)) for p, v in _forcas(b)], _roda(b.inicio, giro)
    if giro:
        e = _girado(e, giro)
        e._giro = giro
    contorno = [(vira_x * x, vira_z * z) for x, z in CONTORNO][::vira_x * vira_z]
    _r, e = _atualizar(e, tmp_path, _viga(secao=L75, contorno=contorno))
    b, = e.barras_metalicas
    assert b.perfil.startswith("L 75")
    _no_lugar_da_peca(e, b)
    assert _iguais(sorted(esperadas, key=lambda t: [round(float(x), 2) for x in (*t[1], *t[0])]), _forcas(b))
    assert np.allclose((b.inicio if b.articulada_inicio else b.fim)[:2], rotula[:2], atol=2e-3) and b.articulada_inicio != b.articulada_fim


@pytest.mark.parametrize("vira_x", [1, -1])
@pytest.mark.parametrize("vao", [5000.0, 7000.0])
def test_a_cantoneira_que_troca_de_ponta_e_de_comprimento_fica_com_a_carga(tmp_path, vira_x, vao):
    """10 kN a 0,5 m do pilar que ficou no lugar: a alavanca dá 10 · (L − 0,5) / L nele, e a soma é 10 kN."""
    e, _avisos = _ler(_viga(), tmp_path)
    b, = e.barras_metalicas
    b.cargas_3d, b.articulada_inicio, b.articulada_fim = [c3.CargaNaBarra(c3.CONCENTRADA, 10.0, inicio=0.5, natureza="Variável")], True, True
    _r, e = _atualizar(e, tmp_path, _viga(secao=L75, contorno=[(vira_x * x, z) for x, z in CONTORNO][::vira_x], vao=vao))
    s, r = _resolver(e, "Variável")
    xs, L = {n.id: n.x for n in s.nos}, vao / 1000
    assert sorted((round(xs[i], 2), round(q[2], 1)) for i, q in r.reacoes.items() if abs(q[2]) > 1e-6) == [(0.0, round(10 * (L - 0.5) / L, 1)), (L, round(5 / L, 1))]


@pytest.mark.parametrize("vira_x", [1, -1])
def test_a_barra_que_encurta_com_carga_alem_do_fim_atualiza_e_avisa(tmp_path, vira_x):
    """De 6 para 5 m. Da trapezoidal de 3 a 1 kN/m entre 4,0 e 5,5 m ficam os 4,0 a 5,0 m, com 1,67 kN/m no corte: 2,33 kN."""
    e, _avisos = _ler(_viga(), tmp_path)
    b, = e.barras_metalicas
    b.cargas_3d = [c3.CargaNaBarra(c3.TRAPEZOIDAL, 3.0, 1.0, inicio=4.0, fim=5.5, natureza="Variável"),
                   c3.CargaNaBarra(c3.CONCENTRADA, 10.0, inicio=5.5, natureza="Variável"), c3.CargaNaBarra(c3.FAIXA, 2.0, inicio=5.2, fim=5.6, natureza="Variável")]
    r, e = _atualizar(e, tmp_path, _viga(secao=L75, contorno=[(vira_x * x, z) for x, z in CONTORNO][::vira_x], vao=5000.0))
    assert any("além do fim novo" in x and "B1" in x for x in r.avisos)
    b, = e.barras_metalicas
    distribuida = sum(c3.total(c, b.comprimento, ()) for c in b.cargas_3d if c.tipo not in c3.PONTUAIS)
    assert distribuida == pytest.approx((3.0 + 5.0 / 3.0) / 2, rel=1e-3) and not any(c3.defeito(c) for c in b.cargas_3d)
    trechos = [(_no_ponto(b, s)[0], w) for c in b.cargas_3d if c.tipo not in c3.PONTUAIS for s0, w0, s1, w1 in c3.trechos(c, b.comprimento) for s, w in ((s0, w0), (s1, w1))]
    assert sorted(trechos) == [pytest.approx((4.0, 3.0), abs=2e-3), pytest.approx((5.0, 5.0 / 3.0), abs=2e-3)]
    if b.inicio[0] > b.fim[0]:                                          # trocou de ponta: a concentrada vai para a ponta que encurtou
        assert [c.inicio for c in b.cargas_3d if c.tipo == c3.CONCENTRADA] == [0.0]


def test_a_carga_que_ja_passava_do_fim_nao_impede_a_revisao_seguinte(tmp_path):
    """A 1ª revisão encurta a viga para 5 m e avisa; na 2ª, com a carga ainda a 5,5 m, a barra troca de ponta."""
    e, _avisos = _ler(_viga(), tmp_path)
    b, = e.barras_metalicas
    b.cargas_3d = [c3.CargaNaBarra(c3.CONCENTRADA, 10.0, inicio=5.5, natureza="Variável")]
    _r, e = _atualizar(e, tmp_path, _viga(vao=5000.0))
    r, e = _atualizar(e, tmp_path, _viga(secao=L75, contorno=[(-x, z) for x, z in CONTORNO][::-1], vao=5000.0))
    b, = e.barras_metalicas
    assert b.inicio[0] == pytest.approx(5.0) and [(c.valor, c.inicio) for c in b.cargas_3d] == [(10.0, 0.0)]
    assert any("além do fim novo" in x for x in r.avisos)


@pytest.mark.parametrize("carga, ficam", [
    (c3.CargaNaBarra(c3.CONCENTRADA, 10.0, inicio=6.0005), [(6.0, 10.0)]), (c3.CargaNaBarra(c3.FAIXA, 2.0, inicio=6.2, fim=6.5), []),
    (c3.CargaNaBarra(c3.FAIXA, 2.0, inicio=5.9995), []), (c3.CargaNaBarra(c3.FAIXA, 2.0, inicio=6.0), []),
    (c3.CargaNaBarra(c3.FAIXA, 2.0, inicio=4.0), [(4.0, 2.0), (6.0, 2.0)]), (c3.CargaNaBarra(c3.TRIANGULAR, 2.0, inicio=4.0, fim=8.0), [(4.0, 0.0), (6.0, 2.0)])])
def test_a_carga_junto_do_fim_da_barra_que_troca_de_ponta(tmp_path, carga, ficam):
    e, _avisos = _ler(_viga(), tmp_path)
    b, = e.barras_metalicas
    b.cargas_3d = [carga]
    _r, e = _atualizar(e, tmp_path, _viga(secao=L75, contorno=[(-x, z) for x, z in CONTORNO][::-1]))
    b, = e.barras_metalicas
    achadas = [(b.inicio[0] - c.inicio, c.valor) for c in b.cargas_3d if c.tipo in c3.PONTUAIS]
    achadas += [(b.inicio[0] - s, w) for c in b.cargas_3d for s0, w0, s1, w1 in c3.trechos(c, b.comprimento) for s, w in ((s0, w0), (s1, w1))]
    assert b.inicio[0] == pytest.approx(6.0) and sorted(achadas) == [pytest.approx(x, abs=2e-3) for x in ficam]


@pytest.mark.parametrize("vira_x", [1, -1])
@pytest.mark.parametrize("vira_z", [1, -1])
@pytest.mark.parametrize("giro", [0.0, math.pi])
def test_a_cantoneira_desigual_que_vira_u_guarda_o_sentido_das_cargas(tmp_path, vira_x, vira_z, giro):
    e, _avisos = _ler(_viga(secao=L75, contorno=[(vira_x * x, vira_z * z) for x, z in CONTORNO][::vira_x * vira_z]), tmp_path)
    b, = e.barras_metalicas
    b.cargas_3d = [*_cargas(), c3.CargaNaBarra(c3.CONCENTRADA, 1.0, inicio=2.5, direcao=c3.NA_ALTURA)]
    esperadas = [(_roda(p, giro), _roda(v, giro)) for p, v in _forcas(b)]
    if giro:
        e = _girado(e, giro)
        e._giro = giro
    _r, e = _atualizar(e, tmp_path, _viga())
    b, = e.barras_metalicas
    assert b.perfil.startswith("U 150")
    assert _iguais(sorted(esperadas, key=lambda t: [round(float(x), 2) for x in (*t[1], *t[0])]), _forcas(b))


@pytest.mark.parametrize("perfil", ["W 200 × 15,0", "U 150 × 50 × 2,65", 'L 2" × 1/4"', "variavel"])
@pytest.mark.parametrize("fim", [(6.0, 0.0, 3.0), (4.0, 3.0, 5.0), (0.0, 0.0, 7.0)])
@pytest.mark.parametrize("angulo", [0.0, 0.3, math.pi / 2, 2.0])
def test_a_barra_da_outra_ponta_ocupa_o_mesmo_lugar(perfil, fim, angulo):
    from estructo.modelo import perfis_metalicos as pf
    if perfil == "variavel":
        perfil = pf.nome_variavel(300.0, 500.0, 150.0, 6.3, 9.5)
    b = bm.BarraMetalica(inicio=(0.0, 0.0, 3.0), fim=fim, perfil=perfil, angulo=angulo, pos_plano=bm.DIREITA, pos_altura=bm.ACIMA, desloc_lateral=0.03,
                         desloc_altura=-0.02, ponta_inicio=0.1, ponta_fim=-0.05, articulada_inicio=True,
                         cargas_3d=[*_cargas(), c3.CargaNaBarra(c3.MOMENTO, 5.0, inicio=1.2, direcao=c3.NA_ALTURA), c3.CargaNaBarra(c3.CONCENTRADA, 6.0, inicio=0.4, direcao=c3.NA_ALTURA)])
    outra = bm.da_outra_ponta(b)
    assert (outra.inicio, outra.fim) == (b.fim, b.inicio) and outra.articulada_fim and not outra.articulada_inicio
    va, vb = (np.array(solidos_do_edificio(Edificio(nome="E", barras_metalicas=[x]))[x.id][0].vertices) for x in (b, outra))
    assert np.linalg.norm(va[:, None] - vb[None], axis=2).min(1).max() < 1e-4
    assert _iguais(_forcas(b), _forcas(outra), 1e-6)
    volta = bm.da_outra_ponta(outra)
    assert bm.posicao_de(volta) == pytest.approx(bm.posicao_de(b)) and volta.perfil == b.perfil
    assert math.remainder(volta.angulo - b.angulo, 2 * math.pi) == pytest.approx(0.0, abs=1e-9)


def test_o_arquivo_gravado_com_o_sentido_das_barras_abre():
    """O campo que só a AS.2p gravava, e que as assinaturas já dizem."""
    from estructo.modelo.arquivo_provisorio import _construir
    d = pd.construir_detalhamento({"nome": "Estrutura metálica", "sentido_das_barras": {"a": [1.0, 0.0, 0.0]}}, _construir)
    assert d.nome == "Estrutura metálica" and not hasattr(d, "sentido_das_barras")
