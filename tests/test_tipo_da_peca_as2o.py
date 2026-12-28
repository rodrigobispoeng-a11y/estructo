"""AS.2o (D-4169): o nome da peça de vários perfis soldados que o IFC traz inteira. As peças são montadas aqui, em mm, com perfis de seção quadrada."""
from __future__ import annotations

import math

import numpy as np
import pytest
from test_barras_do_ifc_as2i import _ler
from test_ifc_advance_as2e import _Advance
from test_ifc_pecas_soldadas_as2m import escada, trelica

from estructo.aco import fabricacao as fb
from estructo.aco import pecas_exatas as px
from estructo.aco import tipo_da_peca as tp
from estructo.aplicacoes import exportar_cnc as cnc
from estructo.aplicacoes import listas_aco as li
from estructo.aplicacoes import numerar_pecas as np_
from estructo.aplicacoes import pecas_e_conjuntos as pc
from estructo.modelo import pecas_detalhadas as pd


def _prisma(tipo, nome, a, b, lados=(60.0, 60.0), alto=(0.0, 0.0, 1.0)):
    a, b = np.array(a, float), np.array(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    u = np.cross(alto, d) if abs(d @ np.array(alto)) < 0.99 else np.array([0.0, 1.0, 0.0])
    u /= np.linalg.norm(u)
    v = np.cross(d, u)
    roda = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    p, q = ([o + i * lados[0] / 2 * u + j * lados[1] / 2 * v for i, j in roda] for o in (a, b))
    faces = [p[::-1], q, *([p[k], p[(k + 1) % 4], q[(k + 1) % 4], q[k]] for k in range(4))]
    return pd.ParteDetalhada(tipo, nome, faces=[[tuple(float(c) for c in x) for x in f] for f in faces])


def _perfil(a, b):
    return _prisma(pd.PERFIL, "P", a, b)


def _peca(*partes, giro=0.0, elemento=pd.AVULSA):
    """`giro`: a peça guardada nos eixos do arquivo e girada em planta no edifício."""
    c, s = math.cos(giro), math.sin(giro)
    return pd.PecaDetalhada("X", elemento, list(partes), [pd.LugarDaPeca((1000.0, 2000.0, 3000.0), (c, s, 0.0), (-s, c, 0.0))])


def _paralela(diagonais, vao=6000.0, h=1000.0, sobe=0.0):
    """Os dois banzos e as diagonais (x embaixo, x em cima), que param 80 mm antes do nó; `sobe`: a inclinação dos banzos."""
    def no(x, em_cima):
        return np.array([x, 0.0, sobe * x + (h if em_cima else 0.0)])
    partes = [_perfil(no(0, k), no(vao, k)) for k in (False, True)]
    for x0, x1 in diagonais:
        p, q = no(x0, False), no(x1, True)
        d = 80 * (q - p) / np.linalg.norm(q - p)
        partes.append(_perfil(p + d, q - d))
    return partes


EM_W = [(k * 1000.0 + 1000.0 * (k % 2), k * 1000.0 + 1000.0 * (1 - k % 2)) for k in range(6)]


@pytest.mark.parametrize("giro", [0.0, 0.7])
@pytest.mark.parametrize("sobe", [0.0, 0.1, 0.5])
@pytest.mark.parametrize("diagonais", [EM_W, [(3000.0, 4000.0), (4000.0, 5000.0)]])
def test_banzos_paralelos(diagonais, sobe, giro):
    partes = _paralela(diagonais, sobe=sobe)
    assert tp.nome(_peca(*partes, giro=giro)) == "Treliça"
    assert tp.nome(_peca(*partes, giro=giro, elemento=pd.ESCADA)) == "Treliça"                     # o que a leitura diz da peça de muitos perfis


def test_tesoura_e_painel_em_x():
    apoio, cume = 5000.0, 1500.0
    pernas = [_perfil((0, 0, 0), (apoio, 0, cume)), _perfil((apoio, 0, cume), (2 * apoio, 0, 0))]
    assert tp.nome(_peca(_perfil((0, 0, 0), (2 * apoio, 0, 0)), *pernas, _perfil((apoio, 0, 60), (apoio, 0, cume - 60)))) == "Treliça"
    quadro = [_perfil((0, 0, z), (4000, 0, z)) for z in (0, 3000)] + [_perfil((x, 0, 60), (x, 0, 2940)) for x in (0, 4000)]
    assert tp.nome(_peca(*quadro, _perfil((60, 0, 45), (3940, 0, 2955)), _perfil((60, 0, 2955), (3940, 0, 45)))) == "Treliça"
    assert tp.nome(_peca(*quadro)) == "Avulsa"


def test_a_mao_francesa_e_o_guarda_corpo_nao_sao_trelica():
    quadro = [_perfil((0, 0, 3000), (4000, 0, 3000)), _perfil((0, 0, 0), (0, 0, 2940)), _perfil((4000, 0, 0), (4000, 0, 2940))]
    maos = [_perfil((60, 0, 2400), (540, 0, 2940)), _perfil((3940, 0, 2400), (3460, 0, 2940))]
    assert tp.nome(_peca(*quadro, *maos)) == "Avulsa"
    # o da escada: três travessas inclinadas e montantes de prumo
    corrimao = [_perfil((0, 0, z), (3000, 0, 1900 + z)) for z in (0, 500, 1000)]
    assert tp.nome(_peca(*corrimao, *(_perfil((x, 0, x * 1900 / 3000), (x, 0, 1000 + x * 1900 / 3000)) for x in (0, 1000, 2000, 3000)))) == "Avulsa"


@pytest.mark.parametrize("vao", [1500.0, 4500.0])
@pytest.mark.parametrize("travessas", [(366.0, 733.0, 1100.0), (275.0, 550.0, 825.0, 1100.0)])
def test_o_guarda_corpo_em_nivel_nao_e_marinheiro(vao, travessas):
    montantes = [_perfil((x, 0, 0), (x, 0, 1100)) for x in (0.0, vao / 2, vao)]
    assert tp.nome(_peca(*montantes, *(_perfil((0, 0, z), (vao, 0, z)) for z in travessas))) == "Avulsa"


@pytest.mark.parametrize("b, h", [(4000, 3000), (3000, 4000), (2000, 2000)])
def test_o_quadro_com_uma_diagonal_nao_e_trelica(b, h):
    quadro = [_perfil((0, 0, z), (b, 0, z)) for z in (0, h)] + [_perfil((x, 0, 60), (x, 0, h - 60)) for x in (0, b)]
    assert tp.nome(_peca(*quadro, _perfil((60, 0, 45), (b - 60, 0, h - 45)))) == "Avulsa"


def test_dois_consolos_nao_sao_escada():
    partes = [p for y in (0, 1500) for p in (_perfil((0, y, 0), (0, y, 1000)), _perfil((0, y, 1000), (1000, y, 1000)), _perfil((0, y, 100), (900, y, 1000)))]
    assert tp.nome(_peca(*partes, _perfil((900, 0, 1000), (900, 1500, 1000)))) == "Avulsa"


@pytest.mark.parametrize("faces", [[], [[]], [[(0.0, 0.0, 0.0)] * 4]])
def test_perfil_sem_corpo(faces):
    vazio = pd.ParteDetalhada(pd.PERFIL, "P", faces=faces)
    assert tp.nome(_peca(vazio, vazio)) == "Avulsa" and tp.nome(_peca(*_rampa(), vazio)) == "Escada"


def _rampa(largura=1000.0, avanco=280.0, espelho=175.0, n=8):
    return [_perfil((0, y, 0), (n * avanco, y, n * espelho)) for y in (0.0, largura)]


def test_escadas():
    degraus = [_prisma(pd.CHAPA, "Ch", (280.0 * k, 30, 175.0 * k), (280.0 * k, 970, 175.0 * k), (280.0, 6.0)) for k in range(1, 8)]
    assert tp.nome(_peca(*_rampa(), *degraus)) == "Escada"
    assert tp.nome(_peca(*_rampa(), *(_perfil((280.0 * k, 30, 175.0 * k), (280.0 * k, 970, 175.0 * k)) for k in range(1, 8)))) == "Escada"            # degrau de perfil
    assert tp.nome(_peca(*_rampa())) == "Escada"                                                                                                  # degraus noutras peças
    patamar = [_perfil((2240, y, 1400), (3240, y, 1400)) for y in (0.0, 1000.0)] + [_perfil((3240, 0, 1400), (3240, 1000, 1400))]
    assert tp.nome(_peca(*_rampa(), *patamar)) == "Escada"
    marinheiro = [_perfil((0, y, 0), (0, y, 4000)) for y in (0.0, 450.0)] + [_perfil((0, 30, 300.0 * k), (0, 420, 300.0 * k)) for k in range(1, 13)]
    assert tp.nome(_peca(*marinheiro)) == "Escada"
    cantoneiras = [_perfil((150.0 * k + d, 30, 214.0 * k), (150.0 * k + d, 970, 214.0 * k)) for k in range(1, 8) for d in (-60, 60)]
    assert tp.nome(_peca(*_rampa(avanco=150.0, espelho=214.0), *cantoneiras)) == "Escada"
    voltas = [(k, math.radians(25 * k)) for k in range(1, 16)]
    helice = [_prisma(pd.CHAPA, "Ch", (90 * math.cos(g), 90 * math.sin(g), 200.0 * k), (900 * math.cos(g), 900 * math.sin(g), 200.0 * k), (250.0, 6.0)) for k, g in voltas]
    assert tp.nome(_peca(_perfil((0, 0, 0), (0, 0, 3500)), _perfil((0, 0, 3500), (900, 0, 3500)), *helice)) == "Escada"


def test_trelica_em_pe_com_montantes_perto():
    """Os montantes sobem de 400 em 400 mm como degraus; as diagonais dizem que é treliça."""
    em_pe = [_perfil((x, 0, 0), (x, 0, 4000)) for x in (0.0, 500.0)] + [_perfil((30, 0, 400.0 * k), (470, 0, 400.0 * k)) for k in range(1, 10)]
    assert tp.nome(_peca(*em_pe, *(_perfil((30, 0, 400.0 * k + 30), (470, 0, 400.0 * k + 370)) for k in range(1, 9)))) == "Treliça"


def test_fora_da_conta():
    assert tp.nome(_peca(*_paralela(EM_W), elemento=pd.VIGA)) == "Viga"
    assert tp.nome(_peca(_perfil((0, 0, 0), (3000, 0, 0)))) == "Avulsa"
    assert tp.nome(_peca()) == "Avulsa"


@pytest.mark.parametrize("monta, marca, esperado", [(trelica, "TR1", "Treliça"), (escada, "ES1", "Escada")])
def test_as_listas_dizem_o_que_a_peca_e(tmp_path, monta, marca, esperado):
    a = _Advance()
    monta(a)
    e, _avisos = _ler(a, tmp_path)
    f = fb.fabricacao(e)
    m, = (m for m in f.marcas if m.marca == marca)
    assert fb.nome_na_lista(m.peca) == esperado and cnc._do_conjunto(m).texto == esperado
    p, = (p for p in li.pecas(e, (), f) if p.marca == marca)
    assert p.funcao == esperado and set(p.ids) == {b.id for b in e.barras_metalicas}
    assert {x.funcao for x in np_.linhas(e, (), f) if x.marca == marca} == {esperado}
    assert {x.peca for itens in pc.quadro(e, (), f).grupos.values() for x in itens if x.marca == marca} == {esperado}


def test_a_marca_que_o_programa_da():
    for partes, prefixo in ((_paralela(EM_W), "PC"), (_rampa(), "ES")):
        p = _peca(*partes, elemento=pd.ESCADA if len(partes) > 6 else pd.AVULSA)
        p.marca = ""
        px.separar_marcas(pd.DetalhamentoMetalico(pecas=[p]))
        assert p.marca == prefixo + "1"


def test_o_lote_da_peca_vale_para_todas_as_barras(tmp_path):
    from estructo.aplicacoes import cores_aco as ca
    from estructo.modelo import comandos as cm
    a = _Advance()
    escada(a)
    e, _avisos = _ler(a, tmp_path)
    todas = li.pecas(e, ())
    ids = {b.id for b in e.barras_metalicas}
    peca, = (p for p in todas if p.marca == "ES1")
    achadas = li.do_modelo(todas, [peca.ids[-1]])                                                    # por uma barra que não é a primeira
    assert achadas == [peca]
    cm.aplicar(e, li.definir(e, achadas, todas, lote="L1"))
    assert ca.valores(e, ca.LOTE, ids) == dict.fromkeys(ids, frozenset({"L1"}))


@pytest.mark.parametrize("graus", [0, 30, 40])
def test_passarela_de_duas_trelicas(graus):
    t = math.tan(math.radians(graus))
    lados = [_paralela(EM_W, sobe=t) for _k in range(2)]
    for p in lados[1]:
        p.faces = [[(x, y + 1200.0, z) for x, y, z in f] for f in p.faces]
    travessas = [_perfil((x, 30, t * x), (x, 1170, t * x)) for x in (0.0, 2000.0, 4000.0, 6000.0)]
    assert tp.nome(_peca(*lados[0], *lados[1], *travessas)) == "Treliça"
