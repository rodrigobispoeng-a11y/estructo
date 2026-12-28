"""AS.9r: a telha como trava ao giro da terça do beiral (D-3903).

Oráculos: a rigidez da telha PS 35/207 calculada em «Tragwerksplanung einer Stahlhalle nach DIN EN 1993» (p. 18: 4,98 kN·m/m); a série de Fourier da barra entre garfos sobre
mola contínua de giro; a mesa de baixo do I como viga sozinha e a área varrida a partir da mesa de cima no Ue, para o giro em torno da telha; e contas à mão nos parafusos."""
import copy
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import telha_no_giro as tg
from estructo.aco import torcao_barras as tb
from estructo.aco import torcao_da_calha as tdc
from estructo.aco.materiais import E, G, aco
from estructo.aco.secoes import linha_media_u, secao
from estructo.criterios.catalogo.metalicas import NAO, SIM
from estructo.modelo import Criterio
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import cargas_da_calha as cc
from estructo.modelo import conjuntos_metalicos as cj
from tests.test_carga_da_calha_as9p import TUBO, UE, W, _do_beiral, _galpao, _verificador
from tests.test_calha_na_parede_as9q import _com_parede
from tests.test_macros_metalicas_met20d import _por

CF26 = "NBR 6649/6650 CF-26"


def _telha(**v):
    return tg.da_macro({"linha": "Telha de aço", "produto": "Trapezoidal 40/980", "espessura": "0,65 mm", **v})


# --- telha e parafusos ----------------------------------------------------------------------------------------------
def test_rigidez_no_exemplo_publicado():
    """PS 35/207 de 1,5 mm, parafuso em toda onda, sucção. O exemplo toma kbT = 1, e por isso entra o vale de 40 mm."""
    assert tg.rigidez(1, 0.207, 0.040, 0.0015) == pytest.approx(4.98, abs=0.01)
    assert tg.rigidez(1, 0.207, 0.119, 0.0015) == pytest.approx(4.98 * math.sqrt(40 / 119), abs=0.01)      # com o kbT da norma


def test_telha_da_macro_a_mao():
    """40/980 × 0,65: 5 ondas de 196 mm com 4 parafusos, o maior salto de duas ondas; vale de 196 − 40 − 80 = 76 mm."""
    t, porque = _telha()
    assert not porque and t.por_parafuso == pytest.approx(0.392) and t.rigidez_100 == pytest.approx(1.7 * 0.8667 ** 1.5 * 185 / 196 * math.sqrt(40 / 76), rel=1e-3)
    for v in ({"produto": "Ondulada 17/980"}, {"linha": "Telha termoacústica", "produto": "Isotelha trapezoidal 1000", "espessura": "PIR 30 mm"}):
        assert _telha(**v)[0] is None and "trapezoidal" in _telha(**v)[1]


def test_parafuso_na_terca_a_mao():
    t = tg.na_terca(_telha()[0], secao(UE), aco(CF26))
    assert t.braco == pytest.approx(0.0375) and t.mola == pytest.approx(_telha()[0].rigidez_100 * 0.5625)
    # rasga: sem o zinco, 1,5 · 0,61 · (7,94 + 2,54 + 0,61) · 310 / 2 = 1.573 N, menos que o arrancamento, 0,85 · 2,65 · 5,5 · 400 / 2 = 2.478 N
    assert t.rd == pytest.approx(1.573, abs=2e-3) and "Rasgamento" in t.modo
    forca, _p = tg.nos_parafusos(t, np.array([[0.05]]), np.array([[1.2]]))
    assert forca[0, 0] == pytest.approx(0.392 * (0.05 / 0.0375 + 1.2))
    assert tg.na_terca(_telha()[0], replace(secao(UE), b=0.045), aco(CF26)) is None                       # 22,5 mm até a borda


# --- barra sobre a mola ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("mola", [0.05, 0.5, 20.0])
def test_barra_entre_garfos_sobre_mola_continua(mola):
    """φ = Σ (2T/L)·sen(αz)·sen(αx) / (E·Cw·α⁴ + G·J·α² + c), com α = nπ/L; o bimomento é E·Cw·φ″. No meio do vão governam as pontas livres para empenar."""
    s, L, z, x = secao(UE), 5.0, 2.0, 2.5
    a = np.arange(1, 20001) * math.pi / L
    termos = 2 / L * np.sin(a * z) * np.sin(a * x) / (1e3 * E * s.cw * a ** 4 + 1e3 * G * s.j * a ** 2 + mola)
    b, _t, _w, giro = tb.empenamento(s, L, [(z, 1.0)], [(0.0, tb.PRESO), (L, tb.PRESO)], [x], mola)
    assert giro[0] == pytest.approx(termos.sum(), rel=1e-3)
    if mola < 1.0:
        assert b[0] == pytest.approx(1e3 * E * s.cw * (a ** 2 * termos).sum(), rel=5e-3)


def test_giro_em_torno_da_mesa_de_cima_no_i():
    """Presa a mesa de cima, só a de baixo flete de lado, com momento B/h0. O polo fica no meio da espessura da mesa."""
    s = secao(W)
    h0 = s.h - s.tf
    s = replace(s, iy=2 * s.tf * s.b ** 3 / 12, cw=s.tf * s.b ** 3 / 12 * h0 ** 2 / 2)
    q = tb.na_aberta(s, h0 / 2)
    assert q.por_bimomento == pytest.approx(1 / h0 / (s.tf * s.b ** 2 / 6) / 1e3, rel=1e-6)
    # o cortante da mesa: 1,5 · (T/h0) / (b·tf)
    assert q.empenada == pytest.approx(1.5 / h0 / (s.b * s.tf) / 1e3, rel=1e-6)


def test_giro_em_torno_da_mesa_de_cima_no_ue():
    """A área setorial varrida do polo, na altura da mesa de cima e no prumo do centro de torção, em pontos de 0,1 mm da linha média."""
    s = secao(UE)
    t, cantos = s.tw, linha_media_u(s.h, s.b, s.tw, s.enrijecedor)                                        # com as dobras; a face de fora da alma em x = 0
    p = np.vstack([np.linspace(u, v, math.ceil(math.dist(u, v) / 1e-4) + 1)[(1 if k else 0):] for k, (u, v) in enumerate(zip(cantos, cantos[1:]))])
    polo = np.array([s.xg + s.x0, s.h])
    r = p - polo
    w = np.concatenate([[0.0], np.cumsum(r[:-1, 0] * r[1:, 1] - r[1:, 0] * r[:-1, 1])])
    da = t * np.hypot(*np.diff(p, axis=0).T)
    media = lambda f: float(da @ (f[:-1] + f[1:]) / 2)  # noqa: E731
    w -= media(w) / da.sum()
    inercia = media(w ** 2)
    assert s.cw + (s.h / 2) ** 2 * s.iy == pytest.approx(inercia, rel=5e-3)
    assert tb.na_aberta(s, s.h / 2).por_bimomento == pytest.approx(np.abs(w).max() / inercia / 1e3, rel=5e-3)


# --- no edifício ----------------------------------------------------------------------------------------------------
def _contar(p, e, conta):
    p.criterios[:] = [c for c in p.criterios if c.chave != "metalicas_telha_no_giro"] + [Criterio("metalicas_telha_no_giro", conta, "edifício", e.id)]


def _iguais(a, b) -> bool:
    """O mesmo resultado, a menos dos ids e do arredondamento."""
    return a.avisos == b.avisos and [z.nome for z in a.verificacoes] == [z.nome for z in b.verificacoes] and \
        [z.aproveitamento for z in a.verificacoes] == pytest.approx([z.aproveitamento for z in b.verificacoes], rel=1e-9)


def _peca(conta=SIM, perfil=UE, espessura="0,65 mm", calha=cj.RETANGULAR, **telha):
    p, e, t = _galpao(calha, perfil)
    outra = copy.deepcopy(t)
    outra.parametros.update(espessura=espessura, **telha)
    cm.aplicar(e, cj.lancar(e, outra))
    if conta is not None:
        _contar(p, e, conta)
    v = _verificador(p, e)
    k = _do_beiral(v, e)
    return v, k, v.peca(k)


def _linha(r, nome):
    return next((z for z in r.verificacoes if z.nome == nome), None)


def test_de_partida_a_telha_nao_conta():
    partida, nao, sim = (_peca(c)[2] for c in (None, NAO, SIM))
    assert _iguais(partida, nao) and _linha(nao, tg.NOME) is None
    assert _linha(sim, tdc.NOME).aproveitamento < 0.7 * _linha(nao, tdc.NOME).aproveitamento
    assert any("critério do edifício" in a and "°" in a for a in sim.avisos) and tdc.RESOLVE in sim.avisos
    # as outras linhas não mudam
    resto = [{z.nome: z.aproveitamento for z in r.verificacoes if z.nome not in (tdc.NOME, tg.NOME)} for r in (sim, nao)]
    assert resto[0] == pytest.approx(resto[1], rel=1e-9)


def test_a_telha_mais_grossa_segura_mais():
    fina, grossa = _peca(espessura="0,43 mm")[2], _peca(espessura="0,80 mm")[2]
    assert _linha(grossa, tdc.NOME).aproveitamento < _linha(fina, tdc.NOME).aproveitamento
    assert _linha(fina, tg.NOME).aproveitamento > 1 > _linha(grossa, tg.NOME).aproveitamento


def test_os_parafusos_levam_pelo_menos_o_torque_todo():
    v, k, r = _peca()
    passos = {q.simbolo: q.valor for q in _linha(r, tg.NOME).passos}
    com, _ = v._calha.com_telha(k, v.pecas[k], v._estacoes[k][1], aco(CF26))
    c, onde, rumo = v._calha, v.pecas[k], v._estacoes[k][1]
    comeco, u, L, _x = c._linha(k, onde.elemento.id, rumo)
    torque = np.abs(np.array([t for _p, t in c._torques(onde.elemento.id, secao(UE), comeco, u)])).sum(axis=0) / L
    assert (com.momento.min(axis=1) >= torque - 1e-12).all()
    assert _linha(r, tg.NOME).solicitante == pytest.approx(passos["terça por parafuso"] * (passos["momento na telha"] / 0.0375 + passos["sucção na terça"]))


def test_quando_a_telha_nao_conta_a_nota_diz_por_que():
    r = _peca(produto="Ondulada 17/980")[2]
    assert _linha(r, tg.NOME) is None and any(a.startswith("A telha não conta como trava ao giro") for a in r.avisos)
    assert _linha(r, tdc.NOME).aproveitamento == pytest.approx(_linha(_peca(NAO, produto="Ondulada 17/980")[2], tdc.NOME).aproveitamento, rel=1e-9)
    assert _iguais(_peca(perfil=TUBO)[2], _peca(NAO, perfil=TUBO)[2])


def test_sucao_sai_da_inclinacao_do_cortante(monkeypatch):
    """Carga de 1,2 kN/m para cima e um suporte da calha com 0,5 kN para baixo no meio: a força concentrada não esconde a sucção."""
    v, k, _r = _peca()
    x = np.array([0.0, 1.0, 1.0, 2.0])
    esf = np.zeros((2, 4, 6))
    esf[0, :, 2] = [1.2, 0.0, 0.5, -0.7]
    esf[1, :, 2] = [-1.0, 0.0, 0.5, 1.5]                     # para baixo
    monkeypatch.setattr(v, "_esforcos", lambda _k: esf)
    # mais o peso da terça, que não passa pelo parafuso: 1,25 · 77 · A
    assert v._succao(k, v.pecas[k], x)[:, 0] == pytest.approx([1.2 + 1.25 * 77 * secao(UE).area, 0.0])


def test_terca_continua_com_transpasse():
    def linha(conta):
        p, e, _t = _galpao(apoio=cj.COM_TRANSPASSE)
        _contar(p, e, conta)
        v = _verificador(p, e)
        return v.peca(_do_beiral(v, e, meio=False))
    sem, com = linha(NAO), linha(SIM)
    assert _linha(com, tdc.NOME).aproveitamento < _linha(sem, tdc.NOME).aproveitamento and _linha(com, tg.NOME) is not None


def test_escorada_na_parede_o_torque_em_torno_da_mesa_a_mao():
    """Peso e empuxo no parafuso: o torque é o produto vetorial em torno do ponto da mesa de cima no prumo do centro de torção, na terça inclinada com a telha."""
    p, e, _t = _com_parede(corrente=True)
    _contar(p, e, SIM)
    v = _verificador(p, e)
    k = _do_beiral(v, e)
    s, peca, c = secao(UE), v.pecas[k], v._calha
    comeco, rumo, _L, _x = c._linha(k, peca.elemento.id, v._estacoes[k][1])
    cargas = c._cargas[peca.elemento.id]
    assert all(q.empuxo > 0 for q in cargas)
    _u, largura, altura = map(np.array, bm.eixos_locais(*bm.eixo_montado(peca.elemento), peca.elemento.angulo))
    assert abs(altura[0]) > 0.05                             # inclinada
    for q, (_onde, (_perm, var)) in zip(cargas, c._torques(peca.elemento.id, s, comeco, rumo, na_mesa=True)):
        a = np.array(bm.eixo_montado(q.barra)[0])
        polo = a + tb.centro_de_torcao(s) * largura + s.h / 2 * altura
        forca = q.variavel * (q.empuxo * np.array(q.fora) - np.array([0.0, 0.0, 1.0]))
        momento = np.cross(np.array(q.ponto) - polo, forca) @ rumo
        assert abs(var) == pytest.approx(abs(momento), rel=1e-6)
    com, sem = v.peca(k), None
    _contar(p, e, NAO)
    sem = _verificador(p, e).peca(k)
    assert _linha(com, tdc.NOME).aproveitamento <= _linha(sem, tdc.NOME).aproveitamento * (1 + 1e-9)


@pytest.mark.parametrize("espessura, conta", [("0,43 mm", False), ("0,50 mm", True), ("0,80 mm", True)])
def test_a_telha_conta_na_terca_inteira_ou_em_nenhum_vao(espessura, conta):
    """Terça contínua de três vãos: a mola é a da barra toda, e a decisão também. Sem a telha, 89 % no vão de ponta e 111 % no meio.
    Com a de 0,50 mm os parafusos vão a 96 %: o vão de ponta sozinho a dispensaria. Com a de 0,43 mm, sem o zinco, vão a 114 %, e ela não ajuda nenhum."""
    p, e, t = _galpao(perfil="Ue 250 × 85 × 25 × 3,00", apoio=cj.CONTINUAS)
    outra = copy.deepcopy(t)
    outra.parametros.update(espessura=espessura)
    cm.aplicar(e, cj.lancar(e, outra))
    tercas = next(c for c in e.conjuntos_metalicos if c.tipo == cj.TERCAS)
    _por(e, cj.CORRENTES, base=list(tercas.barras.values())[:1])
    _contar(p, e, SIM)
    v = _verificador(p, e)
    ident = v.pecas[_do_beiral(v, e, meio=False)].elemento.id
    ks = v._calha.pecas_da(ident)
    assert len(ks) > 1 and [_linha(v.peca(k), tg.NOME) is not None for k in ks] == [conta] * len(ks)


def test_a_telha_cortada_num_vao_ao_lado_nao_conta():
    """AS.9d: o vão de y = 6,50 a 8,50 fica entre a terça do beiral e a seguinte; só a do beiral do mesmo tramo perde a telha."""
    p, e, t = _galpao()
    outra = copy.deepcopy(t)
    outra.parametros.update(espessura="0,65 mm")
    cm.aplicar(e, cj.lancar(e, outra))
    _contar(p, e, SIM)
    v = _verificador(p, e)
    k = _do_beiral(v, e)
    assert _linha(v.peca(k), tg.NOME) is not None
    _por(e, cj.ABRIR, [(x, y, 6.0) for x, y in ((0.4, 6.5), (1.2, 6.5), (1.2, 8.5), (0.4, 8.5))], normal=(0.0, 0.0, 1.0))
    v = _verificador(p, e)
    ids = {c.barra.id for c in cc.do_edificio(e)[0]}
    contam = {(round(q.elemento.inicio[0]), round(min(q.elemento.inicio[1], q.elemento.fim[1]))): _linha(v.peca(k), tg.NOME) is not None
              for k, q in enumerate(v.pecas) if q.elemento.id in ids}
    assert contam == {(x, y): (x, y) != (0, 5) for x in (0, 12) for y in (0, 5, 10)}
