"""AS.2t: o peso das chapas soldadas na peça do IFC de um perfil só (o U com chapas de piso, a peça curva com a chapa que a acompanha) vira carga permanente
na barra dela, como na de vários perfis (D-4470). Os arquivos são sintéticos; pesos, centros e reações são contas feitas aqui, a partir de onde as chapas foram postas."""
from __future__ import annotations

import copy
import math

import numpy as np
import pytest
from test_barras_do_ifc_as2i import U150, U200, X, Y, _brep, _ler, _meio, _peca, _pilares, _resolver, _revisar, _u
from test_ifc_advance_as2e import _Advance, _gravar
from test_ifc_pecas_soldadas_as2m import _chapa, _soldar
from test_peso_dos_degraus_as2p import CHAPAS, KN_MM3, _atualizar, _do_arquivo, _peso_e_centro

from estructo.aplicacoes import revisar_ifc as ri
from estructo.bim import leitura_aco_ifc as la
from estructo.modelo import Obra, Projeto, arquivo
from estructo.modelo import cargas_3d as c3
from estructo.modelo import comandos as cm

PISO = (300.0, 600.0)                                                    # mm: ao longo do perfil e atravessada nele


def _com_pisos(t=12.0, onde=(1000.0,), base=0.0):
    """Um U de 150 em nível entre dois pilares a 6 m, com chapas de `t` mm soldadas em cima, nas abscissas `onde`."""
    a = _Advance()
    _pilares(a, (0.0, base), (6000.0, base))
    _soldar(a, "Q1", [_peca(a, U150, _u(), (110.0, base, 3000.0), (5890.0, base, 3000.0), Y), *(_chapa(a, (*PISO, t), (x, base, 3075.0)) for x in onde)])
    return a


def _kn(t, n=1) -> float:
    return n * PISO[0] * PISO[1] * t * KN_MM3


def test_a_chapa_pesada_vira_carga_onde_ela_esta(tmp_path):
    """Duas chapas iguais, em 1 m e em 4 m do pilar: o centro fica em 2,5 m e o peso delas chega inteiro aos pilares."""
    e, avisos = _ler(_com_pisos(12.0, (1000.0, 4000.0)), tmp_path)
    b, = e.barras_metalicas
    assert sorted(c.inicio for c in _do_arquivo(b)) == pytest.approx([1.0, 4.0], abs=2e-3) and all(c.tipo == c3.CONCENTRADA for c in b.cargas_3d)
    kn, centro = _peso_e_centro(b)
    assert kn == pytest.approx(_kn(12.0, 2), rel=1e-3) and centro == pytest.approx((2.5, 0.0, 3.0), abs=2e-3)
    aviso, = (x for x in avisos if CHAPAS in x)
    assert "Q1 (34 kg)" in aviso                                         # 2 × 300 × 600 × 12 mm³ × 7850 kg/m³
    _s, r = _resolver(e, "Permanente")
    assert sum(q[2] for q in r.reacoes.values()) == pytest.approx(_kn(12.0, 2), rel=2e-3)


def test_cinco_pisos_no_mesmo_passo_sao_uma_faixa(tmp_path):
    e, _avisos = _ler(_com_pisos(12.0, [1000.0 + 500.0 * k for k in range(5)]), tmp_path)
    c, = _do_arquivo(e.barras_metalicas[0])
    assert c.tipo == c3.FAIXA and (c.inicio, c.fim) == pytest.approx((0.75, 3.25), abs=2e-3) and c.valor == pytest.approx(_kn(12.0, 5) / 2.5, rel=1e-3)


def test_a_chapa_de_ligacao_continua_desprezada(tmp_path):
    e, avisos = _ler(_com_pisos(3.0), tmp_path)                          # 4 kg num perfil de 34 kg
    assert not e.barras_metalicas[0].cargas_3d and not any(CHAPAS in x for x in avisos)


def _partida(t=10.0, outra=False):
    """A peça leve de 5,78 m passa pela ponta de um balanço, que a parte em duas barras, com uma chapa corrida; `outra`: soldada também num segundo U, a 1,2 m."""
    a = _Advance()
    _pilares(a, (0.0, 0.0), *((x, y) for x in ((3000.0, 4200.0) if outra else (3000.0,)) for y in (-3000.0, 3000.0)))
    _peca(a, U200, _u(200.0, 100.0, 6.35), (110.0, 0.0, 3000.0), (2960.0, 0.0, 3000.0), Y)
    ps = [_peca(a, U150, _u(), (x, -2890.0, 3000.0), (x, 2890.0, 3000.0), X) for x in ((3000.0, 4200.0) if outra else (3000.0,))]
    _soldar(a, "Q1", [*ps, _chapa(a, (1300.0 if outra else 100.0, 5780.0, t), (3600.0 if outra else 3000.0, 0.0, 3075.0))])
    return a


def _corrida(t) -> float:
    return 100.0 * 5780.0 * t * KN_MM3


def test_a_chapa_corrida_se_reparte_entre_as_barras_que_o_no_partiu(tmp_path):
    e, _avisos = _ler(_partida(), tmp_path)
    leves = [b for b in e.barras_metalicas if b.perfil.startswith("U 150")]
    assert len(leves) == 2 and not any(b.cargas_3d for b in e.barras_metalicas if b not in leves)
    for b in leves:
        c, = _do_arquivo(b)
        kn, centro = _peso_e_centro(b)
        assert c.tipo == c3.FAIXA and c.fim - c.inicio == pytest.approx(2.89, abs=5e-3)
        assert kn == pytest.approx(_corrida(10.0) / 2, rel=2e-3) and abs(centro[1]) == pytest.approx(1.445, abs=5e-3)


@pytest.mark.parametrize("t, kg", [(10.0, None), (20.0, 91)])
@pytest.mark.parametrize("giro", [math.pi / 2, math.pi])
def test_no_edificio_girado_a_barra_partida_tem_o_peso_certo_no_aviso(tmp_path, giro, t, kg):
    """A faixa vai até a ponta da barra: 100 × 5780 × 20 mm são 91 kg, e a chapa que não mudou não dá aviso."""
    e, _avisos = _ler(_partida(), tmp_path)
    r, h = _girar_e_atualizar(e, tmp_path, _partida(t), giro)
    avisos = [x for x in r.avisos if CHAPAS in x]
    assert [f"Q1 ({kg} kg)" in x for x in avisos] == ([True] if kg else [])
    assert sum(_peso_e_centro(b)[0] for b in h.projeto.edificios[0].barras_metalicas) == pytest.approx(_corrida(t), rel=2e-3)


def test_o_piso_por_dentro_da_curva_nao_anda_ao_longo_dela(tmp_path):
    """Raio de 4 m, 90°, piso de 1 m por dentro do U: cada trecho inteiro leva o mesmo peso, centrado no meio dele."""
    raio, giro = 4000.0, math.radians(90)
    a = _Advance()
    _pilares(a, (raio, 0.0), (0.0, raio))

    def aneis(contorno, z0, p, q):
        rs = [np.array([math.cos(t), math.sin(t), 0.0]) for t in np.linspace(p, q, 41)]
        return [[r * (raio + x) + np.array([0, 0, z0 + z]) for x, z in contorno] for r in rs]
    u = _brep(a, U150, aneis(_meio(_u()), 3000.0, math.radians(1.8), giro - math.radians(1.8)))
    piso = _brep(a, "", aneis([(-1000.0, 0.0), (0.0, 0.0), (0.0, 6.0), (-1000.0, 6.0)], 3075.0, math.radians(1.8), giro - math.radians(1.8)), "PLATE", "IfcPlate")
    _soldar(a, "Q1", [u, piso])
    e, _avisos = _ler(a, tmp_path)
    com = [(b, *_peso_e_centro(b)) for b in e.barras_metalicas]
    assert sum(x[1] for x in com) == pytest.approx(math.radians(86.4) * (4.0 ** 2 - 3.0 ** 2) / 2 * 0.006 * 77.0, rel=5e-3)
    meio = [x for x in com if all(math.radians(10) < math.atan2(p[1], p[0]) < math.radians(80) for p in (x[0].inicio, x[0].fim))]
    assert len(meio) >= 5
    for b, kn, centro in meio:
        assert kn == pytest.approx(meio[0][1], rel=0.03) and [c.tipo for c in b.cargas_3d] == [c3.FAIXA]
        assert centro == pytest.approx([(p + q) / 2 for p, q in zip(b.inicio, b.fim)], abs=0.02)


def test_a_chapa_por_cima_da_curva_em_pe_fica_no_lugar(tmp_path):
    """U calandrado de 0° a 30° do alto, com raio de 4 m, e a chapa a 75 mm por fora: o centro do arco dela está a R·(1 − cos α)/α do eixo do círculo."""
    raio, fim, de, ate = 4000.0, math.radians(32), math.radians(2), math.radians(30)
    a = _Advance()
    _pilares(a, (0.0, 0.0), (raio * math.sin(fim), 0.0))

    def aneis(contorno, p, q):
        rs = [np.array([math.sin(t), 0.0, math.cos(t)]) for t in np.linspace(p, q, 41)]
        return [[r * (raio + z) + np.array([0, x, 3000.0 - raio]) for x, z in contorno] for r in rs]
    u = _brep(a, U150, aneis([(z, x) for x, z in _meio(_u())][::-1], math.radians(1.5), fim - math.radians(1.5)))
    chapa = _brep(a, "", aneis([(-75.0, 25.0), (75.0, 25.0), (75.0, 37.0), (-75.0, 37.0)], de, ate), "PLATE", "IfcPlate")
    _soldar(a, "Q1", [u, chapa])
    e, _avisos = _ler(a, tmp_path)
    com = [_peso_e_centro(b) for b in e.barras_metalicas if b.cargas_3d]
    total, r = sum(x[0] for x in com), (raio + 31.0) / 1000
    assert len(com) > 2 and total == pytest.approx(r * (ate - de) * 0.150 * 0.012 * 77.0, rel=5e-3)
    assert sum(k * c[0] for k, c in com) / total == pytest.approx(r * (math.cos(de) - math.cos(ate)) / (ate - de), abs=6e-3)


@pytest.mark.parametrize("mudou", [False, True])
def test_a_chapa_que_a_leitura_anterior_pos_numa_barra_so_nao_dobra(tmp_path, mudou):
    """A AS.2p punha numa das duas barras do perfil partido toda a parte dele. Intacta, ela se reparte; mudada pelo usuário, a vizinha não ganha nada."""
    e, _avisos = _ler(_partida(outra=True), tmp_path)
    d, = e.detalhamentos_metalicos
    par = [b for b in e.barras_metalicas if b.perfil.startswith("U 150") and abs(b.inicio[0] - 3.0) < 0.01]
    metade = 1300.0 * 5780.0 * 10.0 * KN_MM3 / 2
    assert len(par) == 2 and sum(_peso_e_centro(b)[0] for b in par) == pytest.approx(metade, rel=2e-3)
    cheia, vazia = par
    n = cheia.comprimento
    cheia.cargas_3d, vazia.cargas_3d = [c3.CargaNaBarra(c3.FAIXA, metade / n, inicio=0.0, fim=n)], []
    d.peso_das_chapas[cheia.id] = [(c3.FAIXA, metade / n, 0.0, n)]
    del d.peso_das_chapas[vazia.id]
    d.leitura_do_peso = 0
    if mudou:
        cheia.cargas_3d[0].valor *= 0.9
    _r, h = _atualizar(e, tmp_path, _partida(20.0, outra=True))
    barras = h.projeto.edificios[0].barras_metalicas
    novas = {b.id: b for b in barras}
    kn = [_peso_e_centro(novas[b.id])[0] for b in par]
    assert kn == pytest.approx([0.9 * metade, 0.0] if mudou else [metade] * 2, rel=5e-3)          # a chapa dobrou de espessura
    outro = [b for b in barras if b.perfil.startswith("U 150") and abs(b.inicio[0] - 4.2) < 0.01]
    assert sum(_peso_e_centro(b)[0] for b in outro) == pytest.approx(2 * metade, rel=5e-3)         # e o outro perfil, em que ninguém mexeu, acompanha


def test_a_chapa_que_acompanha_a_peca_curva_vai_a_todos_os_trechos(tmp_path):
    """Raio de 10 m, chapa de 100 × 12 mm de 10° a 50°: o centro do arco fica a R·sen(20°)/20° do centro do círculo, na direção de 30°."""
    raio, giro, de, ate = 10000.0, math.radians(60), math.radians(10), math.radians(50)
    a = _Advance()
    _pilares(a, *((raio * math.cos(t), raio * math.sin(t)) for t in (0.0, giro)))

    def aneis(contorno, z0, p, q):
        rs = [(np.array([math.cos(t), math.sin(t), 0.0])) for t in np.linspace(p, q, 41)]
        return [[r * (raio + x) + np.array([0, 0, z0 + z]) for x, z in contorno] for r in rs]
    u = _brep(a, U150, aneis(_meio(_u()), 3000.0, math.radians(0.7), giro - math.radians(0.7)))
    chapa = _brep(a, "", aneis([(-50.0, 0.0), (50.0, 0.0), (50.0, 12.0), (-50.0, 12.0)], 3075.0, de, ate), "PLATE", "IfcPlate")
    _soldar(a, "Q1", [u, chapa])
    e, _avisos = _ler(a, tmp_path)
    com = [(b, *_peso_e_centro(b)) for b in e.barras_metalicas if b.cargas_3d]
    total = sum(x[1] for x in com)
    arco = 2 * 40 * raio * math.sin((ate - de) / 80)                     # as 40 cordas do arquivo
    assert len(e.barras_metalicas) == 17 and len(com) in (12, 13)        # 40° em trechos de 3,53°
    assert total == pytest.approx(arco * 100.0 * 12.0 * KN_MM3, rel=5e-3)
    centro = sum(np.array(x[2]) * x[1] for x in com) / total
    longe = raio / 1000 * math.sin((ate - de) / 2) / ((ate - de) / 2)
    assert centro[:2] == pytest.approx((longe * math.cos(giro / 2), longe * math.sin(giro / 2)), abs=0.02)
    inteiras = [x[1] for x in com if all(de < math.atan2(p[1], p[0]) < ate for p in (x[0].inicio, x[0].fim))]
    assert len(inteiras) >= 10 and max(inteiras) == pytest.approx(min(inteiras), rel=0.03)


# --- a revisão do arquivo ---------------------------------------------------------------------------------------------------------------
def test_a_chapa_que_engrossa_muda_a_carga_e_a_do_usuario_fica(tmp_path):
    e, _avisos = _ler(_com_pisos(12.0), tmp_path)
    b, = e.barras_metalicas
    dele = c3.CargaNaBarra(valor=1.5, natureza="Variável")
    b.cargas_3d = [copy.copy(dele), *b.cargas_3d]
    r, h = _atualizar(e, tmp_path, _com_pisos(20.0))
    nova, = h.projeto.edificios[0].barras_metalicas
    assert nova.id == b.id and dele in nova.cargas_3d and _peso_e_centro(nova)[0] == pytest.approx(_kn(20.0), rel=1e-3)
    assert any(CHAPAS in x and "Q1 (28 kg)" in x for x in r.avisos)


def test_o_mesmo_arquivo_nao_muda_nada(tmp_path):
    e, _avisos = _ler(_com_pisos(), tmp_path)
    r = _revisar(e, str(tmp_path / "advance.ifc"))
    assert not r.muda and not any(CHAPAS in x for x in r.avisos)


@pytest.mark.parametrize("lancou", [False, True])
def test_o_edificio_lido_antes_nao_ganha_a_carga_e_avisa(tmp_path, lancou):
    """A leitura que só olhava a peça de vários perfis: o usuário pode já ter lançado o peso à mão, e ele não pode entrar em dobro."""
    e, _avisos = _ler(_com_pisos(12.0), tmp_path)
    d, = e.detalhamentos_metalicos
    d.peso_das_chapas, d.leitura_do_peso = {}, 0
    b, = e.barras_metalicas
    b.cargas_3d = [c3.CargaNaBarra(c3.CONCENTRADA, 0.2, inicio=1.0)] if lancou else []
    caminho = tmp_path / "p.estr"
    arquivo.salvar(Projeto(obra=Obra("T"), edificios=[e]), caminho)
    e = arquivo.abrir(caminho).edificios[0]
    antes = copy.deepcopy(e.barras_metalicas[0].cargas_3d)
    for t, kg in ((12.0, 17), (20.0, 28)):                               # e a revisão seguinte também não põe
        r, h = _atualizar(e, tmp_path, _com_pisos(t))
        e = h.projeto.edificios[0]
        assert e.barras_metalicas[0].cargas_3d == antes
        assert any("não foi lançado" in x and f"Q1 ({kg} kg)" in x for x in r.avisos)
    assert e.detalhamentos_metalicos[0].leitura_do_peso == 2


def test_a_peca_nova_no_edificio_lido_antes_entra_com_o_peso(tmp_path):
    a = _Advance()
    _pilares(a, *((x, y) for x in (0.0, 6000.0) for y in (0.0, 5000.0)))
    _peca(a, U150, _u(), (110.0, 0.0, 3000.0), (5890.0, 0.0, 3000.0), Y)
    e, _avisos = _ler(a, tmp_path)
    d, = e.detalhamentos_metalicos
    d.peso_das_chapas, d.leitura_do_peso = {}, 0
    _soldar(a, "Q1", [_peca(a, U150, _u(), (110.0, 5000.0, 3000.0), (5890.0, 5000.0, 3000.0), Y), _chapa(a, (*PISO, 12.0), (1000.0, 5000.0, 3075.0))])
    _r, h = _atualizar(e, tmp_path, a)
    velha, nova = sorted(h.projeto.edificios[0].barras_metalicas, key=lambda b: b.inicio[1])
    assert not velha.cargas_3d and _peso_e_centro(nova)[0] == pytest.approx(_kn(12.0), rel=1e-3)


def _girar_e_atualizar(e, tmp_path, a, giro):
    h = cm.Historico(Projeto(obra=Obra("T"), edificios=[e]))
    h.executar(cm.transformar_edificio(e, 0.0, 0.0, giro))
    e = h.projeto.edificios[0]
    r = ri.revisar(e, la.ler_sem_marcas(_gravar(a, tmp_path, "r1.ifc")), ri.Encaixe(1.0, giro))
    h = cm.Historico(Projeto(obra=Obra("T"), edificios=[e]))
    h.executar(r.diferenca())
    return r, h


def test_no_edificio_girado_a_carga_fica_na_chapa(tmp_path):
    e, _avisos = _ler(_com_pisos(12.0), tmp_path)
    _r, h = _girar_e_atualizar(e, tmp_path, _com_pisos(20.0), math.pi / 2)
    kn, centro = _peso_e_centro(h.projeto.edificios[0].barras_metalicas[0])
    assert kn == pytest.approx(_kn(20.0), rel=1e-3) and centro == pytest.approx((0.0, 1.0, 3.0), abs=5e-3)


def _solta(t=12.0, y=600.0):
    """Dois U em nível a 1,2 m um do outro, ligados por um travessão, e uma chapa de 400 mm que não encosta em nada, com o centro em `y`."""
    a = _Advance()
    _pilares(a, *((x, y) for x in (0.0, 6000.0) for y in (0.0, 1200.0)))
    ps = [_peca(a, U150, _u(), (110.0, y, 3000.0), (5890.0, y, 3000.0), Y) for y in (0.0, 1200.0)]
    ps.append(_peca(a, U150, _u(), (4000.0, 25.0, 3000.0), (4000.0, 1175.0, 3000.0), X))
    _soldar(a, "Q1", [*ps, _chapa(a, (1500.0, 400.0, t), (1500.0, y, 3100.0))])
    return a


@pytest.mark.parametrize("y, partes", [(600.0, (0.5, 0.5)), (596.0, (0.5, 0.5)), (400.0, (1.0, 0.0)), (800.0, (0.0, 1.0))])
@pytest.mark.parametrize("giro", [-1.3, 0.7, math.pi / 2, math.pi])
def test_a_chapa_solta_no_meio_vai_metade_para_cada_longarina_com_qualquer_giro(tmp_path, y, partes, giro):
    """AS.2u: no meio exato, o arredondamento do giro escolhia uma das duas, e a revisão trocava a carga de longarina."""
    e, _avisos = _ler(_solta(12.0, y), tmp_path)
    ids = [next(b.id for b in e.barras_metalicas if b.comprimento > 5.0 and abs(b.inicio[1] - lado) < 0.01) for lado in (0.0, 1.2)]
    r, h = _girar_e_atualizar(copy.deepcopy(e), tmp_path, _solta(12.0, y), giro)
    assert not any(CHAPAS in x for x in r.avisos)                        # o mesmo arquivo
    r, h = _girar_e_atualizar(e, tmp_path, _solta(20.0, y), giro)
    peso = 1500.0 * 400.0 * 20.0 * KN_MM3
    barras = {b.id: b for b in h.projeto.edificios[0].barras_metalicas}
    for i, parte in zip(ids, partes):
        assert sum(c3.total(c, barras[i].comprimento, ()) for c in barras[i].cargas_3d) == pytest.approx(parte * peso, rel=0.02)
        if parte:
            assert math.hypot(*_peso_e_centro(barras[i])[1][:2]) == pytest.approx(math.hypot(1.5, 0.0 if i == ids[0] else 1.2), abs=5e-3)


@pytest.mark.parametrize("leitura", [0, 1])
@pytest.mark.parametrize("a, b", [(1.0, 0.0), (0.9, 0.0), (0.5, 0.5)])
def test_a_chapa_solta_lida_antes_nao_dobra_quando_o_usuario_mexeu_nela(tmp_path, leitura, a, b):
    """As leituras anteriores punham a chapa inteira numa longarina. Intacta, ela se divide; mudada ou repartida à mão, as duas ficam como o usuário deixou."""
    e, _avisos = _ler(_solta(), tmp_path)
    d, = e.detalhamentos_metalicos
    par = [next(x for x in e.barras_metalicas if x.comprimento > 5.0 and abs(x.inicio[1] - lado) < 0.01) for lado in (0.0, 1.2)]
    assert all(x.cargas_3d for x in par) and not any(c.nula or c.valor < 1e-3 for x in e.barras_metalicas for c in x.cargas_3d)
    peso = 1500.0 * 400.0 * 12.0 * KN_MM3
    for x, parte in zip(par, (a, b)):
        x.cargas_3d = [c3.CargaNaBarra(c3.CONCENTRADA, parte * peso, inicio=1.5)] if parte else []
    d.peso_das_chapas, d.leitura_do_peso = {par[0].id: [(c3.CONCENTRADA, peso, 1.5, None)]}, leitura
    r, h = _atualizar(e, tmp_path, _solta())
    novas = {x.id: x for x in h.projeto.edificios[0].barras_metalicas}
    kn = [sum(c3.total(c, 6.0, ()) for c in novas[x.id].cargas_3d) / peso for x in par]
    assert kn == pytest.approx([0.5, 0.5] if a == 1.0 else [a, b], abs=2e-3)
    assert any("entrou como carga" in x for x in r.avisos) == (a == 1.0)
