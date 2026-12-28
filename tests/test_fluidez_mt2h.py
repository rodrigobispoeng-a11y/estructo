"""MT.2h: painéis alveolares, chapas e parafusos do 3D refeitos só onde o comando mudou. Oráculo: a mesma conta com a memória vazia ou sem o atalho."""
from __future__ import annotations

import copy
import itertools
import random

import numpy as np
import pytest
from test_alveolar_fluidez_mt2 import obra  # noqa: F401  (fixture)

from estructo.aplicacoes import metalica_3d as m3
from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_nos as mn
from estructo.aplicacoes import metalica_vistas as mv
from estructo.geometria.encontros import area_em_comum
from estructo.geometria.solidos import solidos_do_edificio
from estructo.modelo import alveolares as al
from estructo.modelo import comandos as cm
from estructo.modelo import contorno_lajes as cl
from estructo.modelo import elementos as el
from tools.bench.medir_pecas_exatas import malha


# --- laje alveolar ------------------------------------------------------------------------------------------------------
def test_mover_viga_nao_divide_nada_entre_o_modelo_e_a_diferenca(obra):  # noqa: F811
    e, pav, h = obra
    antes = copy.deepcopy(pav.lajes)
    dif = h.executar(cm.mover(e, [pav.vigas[1].id], 0.20, 0.0)) or h.desfazer_pilha[-1]
    mudadas = [x for x in dif.alterados if x.tipo == "Laje"]
    assert len(mudadas) == 2
    for x in mudadas:
        laje = next(q for q in pav.lajes if q.id == x.id)
        assert x.antes == next(q for q in antes if q.id == x.id) and x.depois == laje
        for outra in (x.antes, x.depois):
            assert outra.nervura is not laje.nervura and outra.contorno is not laje.contorno
            assert not {id(p) for p in outra.nervura.paineis} & {id(p) for p in laje.nervura.paineis}
    h.desfazer()
    assert pav.lajes == antes
    h.refazer()
    assert [q for q in pav.lajes if q.id in {x.id for x in mudadas}] == [x.depois for x in mudadas]


def test_vigas_do_painel_pela_caixa_dao_as_mesmas():
    """Vigas ao acaso numa malha de 1 m, com painéis retos e em L e um com um lado sem comprimento."""
    sorte = random.Random(3)
    paineis = [[(2, 2), (6, 2), (6, 5), (2, 5)], [(1, 1), (7, 1), (7, 4), (4, 4), (4, 6), (1, 6)], [(2, 2), (6, 2), (6, 2), (6, 5), (2, 5)]]
    achadas = 0
    for painel in paineis:
        vigas = [(k, [(sorte.randint(0, 8), sorte.randint(0, 7)) for _ in range(sorte.randint(2, 3))]) for k in range(400)]
        certas = [k for k, pts in vigas if cl._no_painel(pts, painel)]
        assert cl._vigas_no_painel([(k, pts, cl._caixa(pts)) for k, pts in vigas], painel) == certas
        achadas += len(certas)
    assert achadas > 50


def test_contornos_que_so_se_encostam_nao_tem_area_em_comum():
    sorte = random.Random(5)
    for _ in range(300):
        x, y, a, b = (sorte.uniform(0.1, 9.0) for _ in range(4))
        p, q = [(0, 0), (x, 0), (x, y), (0, y)], [(x, 0), (x + a, 0), (x + a, b), (x, b)]
        assert not cl._caixas_se_cruzam(cl._caixa(p), cl._caixa(q)) and area_em_comum(p, q) == 0.0
    assert cl._caixas_se_cruzam((0, 0, 2, 2), (1, 1, 3, 3))


@pytest.mark.parametrize("so_titulo", [True, False])
def test_primeiro_quadro_da_laje_de_paineis(qtbot, obra, monkeypatch, so_titulo):  # noqa: F811
    from test_duas_etapas_iu_f105 import _igual_a_inteira

    from estructo_ui.planta import VistaPlanta
    monkeypatch.setattr(VistaPlanta, "redesenho_em_duas_etapas", True)
    e, pav, h = obra
    vista = VistaPlanta(None)
    qtbot.addWidget(vista)
    vista.resize(900, 600)
    vista.show()
    qtbot.waitExposed(vista)
    vista.carregar(e, pav.id)
    vista.enquadrar()
    laje = pav.lajes[1]
    contorno, titulo = vista.itens[laje.id][0], vista.rotulos[laje.id]
    dif = al.alterar(e, [laje.id], **({"capa": 0.08} if so_titulo else {"angulo": laje.nervura.angulo + 90.0}))
    h.executar(dif)
    vista.aplicar(dif)
    assert vista._etapa2_pendente and titulo.isVisible() is so_titulo and vista.rotulos[laje.id].isVisible()
    if so_titulo:                                                                  # MT.2i: o mesmo título, com a espessura nova
        assert vista.rotulos[laje.id] is titulo and vista.rotulos_dim[laje.id][0].text().endswith("+8")
    assert contorno.isVisible() is so_titulo                                      # com a direção nova, a laje inteira é outra
    qtbot.waitUntil(lambda: not vista._etapa2_pendente, timeout=3000)
    _igual_a_inteira(vista)


# --- chapas e parafusos no 3D -------------------------------------------------------------------------------------------
MEMORIAS = (mc._CORPOS, mc._APERTOS, mv._PEGAS, mn._FORMAS, mn._COMPARADAS, m3._ANEIS)


def _pecas(e):
    obra_ = md.montar(e, ())
    return obra_, m3.montar(obra_, solidos_do_edificio(e))


def _do_zero(e):
    for x in MEMORIAS:
        x.limpar()
    m3._SOLIDOS.clear()
    return _pecas(e)


def _nomes(obra_) -> list:
    ordem = {id(q): k for k, q in enumerate(obra_.cena.pecas)}
    return [(t.nome, t.espelhados, [(n.tipo, ordem[id(n.apoio)], [ordem[id(v)] for v in n.vigas], n.ponto.tolist()) for n in t.nos]) for t in obra_.ligacoes]


def _parafusos(obra_) -> list:
    return [(b.p.tolist(), b.d.tolist(), b.nome, b.comprimento, mv.pega(b)) for b in obra_.cena.parafusos]


@pytest.fixture
def predio():
    projeto = malha(2, 2, 2)
    return projeto.edificios[0], cm.Historico(projeto)


def test_cada_edicao_da_as_mesmas_pecas_que_do_zero(predio):
    e, h = predio
    _pecas(e)
    viga, outra = e.pavimentos[-1].vigas[0], e.pavimentos[1].vigas[-1]
    passos = [lambda: h.executar(cm.alterar(e, viga.id, perfil="W 310 × 52,0")), lambda: h.executar(cm.mover(e, [outra.id], 0.25, 0.0)),
              lambda: h.executar(cm.apagar(e, [e.pavimentos[1].vigas[2].id])), h.desfazer, h.desfazer, h.desfazer]
    vistos = set()
    for passo in passos:
        passo()
        obra_, detalhe = _pecas(e)
        guardado = _nomes(obra_), _parafusos(obra_), detalhe
        obra_, detalhe = _do_zero(e)
        assert guardado == (_nomes(obra_), _parafusos(obra_), detalhe)
        vistos.add(hash(detalhe.solidos))
    assert len(vistos) == 4                                                        # três edições e a volta: quatro estruturas diferentes


def test_so_a_vizinhanca_do_que_mudou_se_refaz(predio, monkeypatch):
    e, h = predio
    _obra, antes = _do_zero(e)
    contados, original = [], mc._aperto
    monkeypatch.setattr(mc, "_aperto", lambda *a: contados.append(1) or original(*a))
    _obra, iguais = _pecas(e)
    assert not contados and all(a is b for a, b in zip(antes.solidos, iguais.solidos, strict=True))
    viga = e.pavimentos[-1].vigas[0]
    h.executar(cm.alterar(e, viga.id, perfil="W 310 × 52,0"))
    obra_, depois = _pecas(e)
    assert 0 < len(contados) < len(obra_.cena.parafusos) / 4
    por_id = {s.id: s for s in antes.solidos}
    outros = [s for s in depois.solidos if s is not por_id.get(s.id)]
    assert viga.id in {s.elemento_id for s in outros} and len(outros) < len(depois.solidos) / 4


def test_as_copias_do_corpo_dividem_so_a_geometria(predio):
    e, _h = predio
    um, outro = md.montar(e, ()).cena, md.montar(e, ()).cena
    for a, b in zip(um.pecas, outro.pecas, strict=True):
        for x, y in zip(a.corpos, b.corpos, strict=True):
            assert x is not y and x.dono is a and y.dono is b and x.molde is y.molde is not None
            assert x.movido(np.eye(3), np.zeros(3)).molde is None                  # noutro lugar já não é cópia


def test_a_copia_funda_do_corpo_sai_sem_o_que_se_guardou(predio):
    """Quem copia fundo pode mexer nas faces: o que se conta delas não pode vir do corpo antigo."""
    e, _h = predio
    corpo = md.montar(e, ()).cena.pecas[0].corpos[0]
    lado = corpo.da_geometria("_do_teste", lambda c: float(np.ptp(c.faces[0])))
    outra = copy.deepcopy(corpo)
    outra.faces = [2.0 * f for f in outra.faces]
    assert outra.molde is None and outra.da_geometria("_do_teste", lambda c: float(np.ptp(c.faces[0]))) == pytest.approx(2.0 * lado)
    assert corpo.da_geometria("_do_teste", lambda c: -1.0) == lado


def test_pilar_e_viga_do_ponto_pela_caixa(predio, monkeypatch):
    """O atalho por distância não muda quem é achado: a mesma busca com ele desligado."""
    from estructo.aco import fabricacao as fb
    e, _h = predio
    m = fb._Montador(e)
    m.ler_pilares()
    m.ler_vigas()
    sorte = random.Random(11)
    pontos = [(6000.0 * i + sorte.uniform(-250, 250), 8000.0 * j + sorte.uniform(-250, 250)) for i, j in itertools.product(range(3), repeat=2) for _k in range(60)]
    pontos += [(sorte.uniform(0, 12000), 8000.0 * sorte.randint(0, 2) + sorte.uniform(-60, 60)) for _k in range(200)]
    buscas = [lambda: [m._pilar_em((x, y, 3900.0), 3500.0, 4000.0) for x, y in pontos], lambda: [m._viga_em((x, y, 3900.0), "", 3500.0, 4000.0) for x, y in pontos]]
    com = [f() for f in buscas]
    monkeypatch.setattr(m, "_alcance", lambda _i: float("inf"))
    assert com[0] == buscas[0]() and any(com[0]) and None in com[0]

    def longa(ponto, z0, z1):
        for i, lista in m.vigas.items():
            for q, L, _p1 in lista:
                s, u, _v = q.local(ponto)
                p = fb._p(q.perfil)
                topo = q.origem[2] + p.h / 2
                if -5 <= s <= L + 5 and abs(u) <= p.tw / 2 + 1000 * fb.PERTO and topo > z0 + 1 and topo - p.h < z1 - 1:
                    return i, q
        return None
    assert com[1] == [longa((x, y, 3900.0), 3500.0, 4000.0) for x, y in pontos] and any(com[1]) and None in com[1]


def test_o_que_a_laje_toca_nao_segura_os_contornos_antigos():
    """Cada posição da viga faz uma leitura nova, que guarda o que cada laje toca (MT.2i): só as últimas ficam na memória."""
    assert al._OBSTACULOS.maximo <= 1 << 6 and not hasattr(al, "_PERTO")


def test_a_lista_vazia_repetida_continua_uma_so_na_copia():
    vazia: list = []
    laje = el.Laje(nome="L1", furos=vazia, cargas_lineares=vazia)
    outra = copy.deepcopy(laje)
    assert outra.furos is outra.cargas_lineares is not vazia
