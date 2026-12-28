"""AS.2r: o que o usuário mudou no programa antes de girar ou mover o edifício inteiro continua dele na revisão seguinte do IFC. Os arquivos são sintéticos;
o lugar esperado é o de antes, girado e movido aqui à mão."""
from __future__ import annotations

import math

import numpy as np
import pytest
import test_ifc_revisado_as2d as t2d
from test_barras_do_ifc_as2i import _ler
from test_ifc_advance_as2e import _Advance, _gravar
from test_ifc_pecas_soldadas_as2m import U150, Y, _peca, _pilares, _soldar, _u, escada, trelica
from test_ifc_revisado_ponta_as2q import _executar, _viga

from estructo.aplicacoes import revisar_ifc as ri
from estructo.bim import leitura_aco_ifc as la
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import cargas_3d as c3
from estructo.modelo import comandos as cm
from estructo.modelo import pecas_detalhadas as pd

DX, DY = 3.0, -2.0
GIROS = [0.0, 0.4, math.pi / 2, math.pi]


def _levado(e, giro):
    return _executar(e, cm.transformar_edificio(e, DX, DY, giro, centro=(1.0, 2.0)))


def _ponto(p, giro) -> np.ndarray:
    c, s, x, y = math.cos(giro), math.sin(giro), p[0] - 1.0, p[1] - 2.0
    return np.array([1.0 + c * x - s * y + DX, 2.0 + s * x + c * y + DY, *p[2:]])


def _encaixe(giro) -> ri.Encaixe:
    """O que leva a origem do arquivo à do edifício levado, em mm."""
    x, y = 1000 * _ponto((0.0, 0.0), giro)
    return ri.Encaixe(1.0, giro, float(x), float(y))


def _revisar(e, tmp_path, a, giro):
    r = ri.revisar(e, la.ler_sem_marcas(_gravar(a, tmp_path, "r1.ifc")), _encaixe(giro))
    return r, _executar(e, r.diferenca())


@pytest.mark.parametrize("giro", GIROS)
@pytest.mark.parametrize("muda", ["encurta", "perfil", "gira", "desloca"])
def test_a_barra_mudada_antes_do_giro_fica_como_o_usuario_deixou(tmp_path, giro, muda):
    e, _avisos = _ler(_viga(), tmp_path)
    b, = e.barras_metalicas
    if muda == "encurta":
        b.fim = (5.5, 0.0, 3.0)
    elif muda == "perfil":
        b.perfil = "W 200 × 15,0"
    elif muda == "gira":
        b.angulo += 0.3
    else:
        b.desloc_altura += 0.05
    b.cargas_3d = [c3.CargaNaBarra(c3.CONCENTRADA, 10.0, inicio=1.0)]
    era = (b.id, b.perfil, b.angulo, b.desloc_altura, _ponto(b.inicio, giro), _ponto(b.fim, giro))
    e = _levado(e, giro)
    assert pd.vencidos(e, e.detalhamentos_metalicos[0]) == {b.id}
    r, e = _revisar(e, tmp_path, _viga(), giro)
    assert r.mantidos == {b.id} or muda in ("perfil", "gira") and r.acertam == {b.id}
    b, = e.barras_metalicas
    assert (b.id, b.perfil, b.desloc_altura) == (era[0], era[1], pytest.approx(era[3])) and math.remainder(b.angulo - era[2], 2 * math.pi) == pytest.approx(0, abs=1e-6)
    assert np.allclose(b.inicio, era[4], atol=2e-3) and np.allclose(b.fim, era[5], atol=2e-3) and [c.inicio for c in b.cargas_3d] == [1.0]
    assert not any("voltam a ser os do arquivo" in x for x in r.avisos)


@pytest.mark.parametrize("giro", GIROS)
@pytest.mark.parametrize("monta", [trelica, escada])
def test_na_peca_soldada_a_barra_mudada_nao_e_refeita(tmp_path, giro, monta):
    a = _Advance()
    monta(a)
    e, _avisos = _ler(a, tmp_path)
    b = max(e.barras_metalicas, key=lambda b: b.comprimento)
    b.fim = tuple(p + (q - p) * 0.8 for p, q in zip(b.inicio, b.fim))
    b.cargas_3d = [*b.cargas_3d, c3.CargaNaBarra(c3.CONCENTRADA, 10.0, inicio=1.0, natureza="Variável")]
    b.articulada_fim = True
    ids, onde = {x.id for x in e.barras_metalicas}, _ponto(b.fim, giro)
    e = _levado(e, giro)
    outro = _Advance()
    monta(outro)
    r, e = _revisar(e, tmp_path, outro, giro)
    assert {x.id for x in e.barras_metalicas} == ids and not any("saem do edifício" in x for x in r.avisos)
    nova = next(x for x in e.barras_metalicas if x.id == b.id)
    assert np.allclose(nova.fim, onde, atol=2e-3) and nova.articulada_fim and any(c.valor == 10.0 and c.inicio == 1.0 for c in nova.cargas_3d)


@pytest.mark.parametrize("giro", GIROS)
def test_pilar_e_viga_mudados_e_apagados_antes_do_giro(tmp_path, giro):
    e, h = t2d._primeira(tmp_path)
    pilares, vigas = t2d._ids(e)
    h.executar(cm.alterar(e, vigas[0.0], perfil="W 360 × 44,6"))
    h.executar(cm.apagar(e, [vigas[10.0]]))
    ident = min(pilares.items())[1]
    p = next(p for p in e.pilares if p.id == ident)
    for x in p.lances:
        x.perfil = "W 360 × 44,6"
    e = _levado(h.projeto.edificios[0], giro)
    r = ri.revisar(e, t2d._crua(tmp_path, t2d._obra), _encaixe(giro))
    e = _executar(e, r.diferenca())
    das = {v.id: v.perfil for q in e.pavimentos for v in q.vigas}
    assert das[vigas[0.0]] == "W 360 × 44,6" and vigas[10.0] not in das and len(das) == 2
    assert {x.perfil for q in e.pilares if q.id == ident for x in q.lances} == {"W 360 × 44,6"}
    assert any("continuam de fora" in x for x in r.avisos) and not any("voltam a ser" in x for x in r.avisos)


@pytest.mark.parametrize("fim", [(0.0, 0.0, 6.0), (4.0, 3.0, 5.0)])
@pytest.mark.parametrize("curva", [{}, {"flecha": 0.4, "curva_para": bm.DIREITA}])
@pytest.mark.parametrize("posicao", [{}, {"pos_plano": bm.DIREITA, "desloc_lateral": 0.03, "ponta_fim": 0.1}])
def test_a_assinatura_levada_e_a_do_elemento_levado(fim, curva, posicao):
    b = bm.BarraMetalica(inicio=(0.0, 0.0, 0.0), fim=fim, perfil="W 200 × 15,0", angulo=0.3, **curva, **posicao)

    def levar(x):
        cm._girar_objeto(x, (1.0, 2.0), 0.7)
        cm._transladar(x, DX, DY)
    texto = pd._levada(pd.assinatura(None, b), levar)
    levar(b)
    assert ri._mesmo_lugar(texto, pd.assinatura(None, b))


@pytest.mark.parametrize("giro", GIROS)
@pytest.mark.parametrize("monta", [trelica, escada])
def test_a_barra_apagada_da_peca_soldada_nao_volta(tmp_path, giro, monta):
    a = _Advance()
    monta(a)
    e, _avisos = _ler(a, tmp_path)
    fora = e.barras_metalicas.pop().id
    ids = {b.id for b in e.barras_metalicas}
    e = _levado(e, giro)
    outro = _Advance()
    monta(outro)
    r, e = _revisar(e, tmp_path, outro, giro)
    assert {b.id for b in e.barras_metalicas} == ids and fora in r.continuam and any("continuam de fora" in x for x in r.avisos)


def test_dois_giros_e_duas_revisoes_seguidas(tmp_path):
    a = _Advance()
    trelica(a)
    e, _avisos = _ler(a, tmp_path)
    b = max(e.barras_metalicas, key=lambda b: b.comprimento)
    b.fim = tuple(p + (q - p) * 0.8 for p, q in zip(b.inicio, b.fim))
    b.cargas_3d = [*b.cargas_3d, c3.CargaNaBarra(c3.CONCENTRADA, 10.0, inicio=1.0, natureza="Variável")]
    ids, onde = {x.id for x in e.barras_metalicas}, b.fim
    total = 0.0
    for giro in (0.4, 0.7):
        e = _levado(e, giro)
        onde, total = tuple(_ponto(onde, giro)), total + giro
        origem = _ponto(_ponto((0.0, 0.0), 0.4), 0.7) if total > 1 else _ponto((0.0, 0.0), 0.4)
        for _vez in range(2):
            outro = _Advance()
            trelica(outro)
            r = ri.revisar(e, la.ler_sem_marcas(_gravar(outro, tmp_path, "r1.ifc")), ri.Encaixe(1.0, total, *(1000 * float(v) for v in origem)))
            e = _executar(e, r.diferenca())
            nova = next(x for x in e.barras_metalicas if x.id == b.id)
            assert {x.id for x in e.barras_metalicas} == ids and r.mantidos == {b.id} and np.allclose(nova.fim, onde, atol=2e-3)
            assert [c.inicio for c in nova.cargas_3d if c.valor == 10.0] == [1.0]


def _quadro(a, banzo=0.0):
    """Peça soldada de dois banzos e três montantes de prumo; `banzo`: quanto o de cima passa dos pilares, em mm."""
    _pilares(a, (0.0, 0.0), (6000.0, 0.0))
    ps = [_peca(a, U150, _u(), (110.0, 0.0, 2500.0), (5890.0, 0.0, 2500.0), Y, "Truss_FW_Lower"),
          _peca(a, U150, _u(), (110.0, 0.0, 3500.0), (5890.0 + banzo, 0.0, 3500.0), Y, "Truss_FW_Upper")]
    ps += [_peca(a, U150, _u(), (x, 0.0, 2550.0), (x, 0.0, 3450.0), Y, "Truss_VerticalElement") for x in (1500.0, 3000.0, 4500.0)]
    _soldar(a, "TR1", ps)


@pytest.mark.parametrize("giros", [(0.0,), (0.4,), (math.pi / 2,), (-math.pi / 2,), (math.pi / 4, math.pi / 4), (math.pi,)])
@pytest.mark.parametrize("muda", ["perfil", "encurta", "gira", "desloca"])
def test_o_montante_de_prumo_mudado_fica_quando_o_arquivo_muda_o_banzo(tmp_path, giros, muda):
    a = _Advance()
    _quadro(a)
    e, _avisos = _ler(a, tmp_path)
    b = [b for b in e.barras_metalicas if abs(b.fim[2] - b.inicio[2]) > 0.5][1]
    if muda == "perfil":
        b.perfil = "W 200 × 15,0"
    elif muda == "encurta":
        b.fim = (*b.fim[:2], b.fim[2] - math.copysign(0.2, b.fim[2] - b.inicio[2]))
    elif muda == "gira":
        b.angulo += 0.3
    else:
        b.desloc_altura += 0.05
    origem = (0.0, 0.0)
    for giro in giros:
        e, origem = _levado(e, giro), tuple(_ponto(origem, giro))
    era = next(x for x in e.barras_metalicas if x.id == b.id)
    outro = _Advance()
    _quadro(outro, 60.0)
    r = ri.revisar(e, la.ler_sem_marcas(_gravar(outro, tmp_path, "r1.ifc")), ri.Encaixe(1.0, sum(giros), *(1000 * float(v) for v in origem)))
    assert r.mantidos == {b.id} and not any("voltam a ser os do arquivo" in x for x in r.avisos)
    ids, e = {x.id for x in e.barras_metalicas}, _executar(e, r.diferenca())
    nova = next(x for x in e.barras_metalicas if x.id == b.id)
    assert {x.id for x in e.barras_metalicas} == ids
    assert (nova.perfil, nova.inicio, nova.fim, nova.angulo, nova.desloc_altura) == (era.perfil, era.inicio, era.fim, era.angulo, era.desloc_altura)


def test_desfazer_o_giro_devolve_as_assinaturas(tmp_path):
    a = _Advance()
    trelica(a)
    e, _avisos = _ler(a, tmp_path)
    e.barras_metalicas[0].angulo += 0.3
    eram = dict(e.detalhamentos_metalicos[0].assinaturas)
    d = cm.transformar_edificio(e, DX, DY, 0.4, centro=(1.0, 2.0))
    cm.aplicar(e, d)
    assert e.detalhamentos_metalicos[0].assinaturas != eram
    cm.aplicar(e, d.inversa())
    assert e.detalhamentos_metalicos[0].assinaturas == eram


@pytest.mark.parametrize("giro", GIROS + [-2.5])
@pytest.mark.parametrize("fora", [0.0, 0.1, 0.3, 0.6])
@pytest.mark.parametrize("muda", ["perfil", "gira", "gira depois"])
def test_a_barra_quase_de_prumo_mudada_nao_vira_a_secao(tmp_path, giro, fora, muda):
    """`fora`: mm fora de prumo, da ordem do arredondamento da assinatura. A barra mudada antes do giro do edifício ou girada depois dele."""
    def arquivo():
        a = _Advance()
        _pilares(a, (0.0, 0.0), (6000.0, 0.0))
        for z in (2500.0, 3500.0):
            _peca(a, U150, _u(), (110.0, 0.0, z), (5890.0, 0.0, z), Y)
        _peca(a, U150, _u(), (3000.0, 0.0, 2580.0), (3000.0 + fora, fora / 2, 3420.0), Y)
        return a

    def montante(e):
        b, = (b for b in e.barras_metalicas if abs(b.fim[2] - b.inicio[2]) > 0.5)
        return b
    e, _avisos = _ler(arquivo(), tmp_path)
    if muda == "gira depois":
        e = _levado(e, giro)
    b = montante(e)
    if muda == "perfil":
        b.perfil = "W 200 × 15,0"
    else:
        b.angulo += 0.3
    lado, perfil = np.array(bm.eixos_locais(b.inicio, b.fim, b.angulo)[1]), b.perfil
    if muda != "gira depois":
        c, s = math.cos(giro), math.sin(giro)
        lado, e = np.array([c * lado[0] - s * lado[1], s * lado[0] + c * lado[1], lado[2]]), _levado(e, giro)
    _r, e = _revisar(e, tmp_path, arquivo(), giro)
    nova = montante(e)
    assert nova.id == b.id and nova.perfil == perfil and np.allclose(bm.eixos_locais(nova.inicio, nova.fim, nova.angulo)[1], lado, atol=3e-3)
