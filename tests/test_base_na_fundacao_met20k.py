"""MET.20k: a placa de base sobre a fundação lançada (D-3551).

Oráculos: a geometria do topo do concreto feita à mão (distâncias do pilar às faces, quadrado inscrito) e as áreas do cone da EN 1992-4 contadas em
retângulos. HP 250 × 62,0: d 246, bf 256.
"""
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import ancoragem as anc
from estructo.aco import base_pilar as bp
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_projeto as lgp
from tests.test_fundacao_das_barras_met20i import _poste
from tests.test_ligacoes_do_projeto_met29 import galpao

RET = [(-1.5, -0.8), (1.5, -0.8), (1.5, 0.8), (-1.5, 0.8)]


def _sapata(e, *ids, contorno=RET, origem=(0.0, 0.0), h=0.8, h0=None, **k):
    s = el.Sapata(nome=f"S{len(e.pavimentos[0].sapatas) + 1}", origem=origem, contorno=list(contorno), altura=h, altura_borda=h if h0 is None else h0, pilares=list(ids), **k)
    e.pavimentos[0].sapatas.append(s)
    return s


def _base(e, ident):
    return next(x for x in lp.lugares(e) if x.pecas == (ident,))


# --- a leitura da fundação ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("girado, esperado", [(False, (700.0, 900.0, 1800.0, 1200.0)), (True, (1200.0, 1800.0, 700.0, 900.0))])
def test_do_pilar_fora_do_centro_as_faces(girado, esperado):
    """Sapata de 3,00 × 1,60 com o centro em (0,30; −0,10): do pilar, na origem, vão 1,80 m para +X, 1,20 para −X, 0,70 para +Y e 0,90 para −Y.
    Sem giro a alma está em Y e, à direita dela vista de cima, as mesas em −X; girado de 90°, a alma vai a −X e as mesas a −Y."""
    g = galpao(girado)
    _sapata(g.e, g.e.pilares[0].id, origem=(0.3, -0.1), fck=30.0)
    x = _base(g.e, g.e.pilares[0].id)
    alma = x.pontas[0].Z
    lados = {(1, 0): 1800.0, (-1, 0): 1200.0, (0, 1): 700.0, (0, -1): 900.0}
    X = tuple(round(c) for c in alma[:2])
    Y = (-X[1], X[0])
    assert x.concreto.margens == tuple(lados[q] for q in (X, (-X[0], -X[1]), Y, (-Y[0], -Y[1])))
    assert sorted(x.concreto.margens[:2]) == sorted(esperado[:2])
    assert (x.concreto.nomes, x.concreto.altura, x.concreto.fck) == (("S1",), 800.0, 30.0)
    v = x.concreto.campos()
    assert v["bloco_x"] == sum(esperado[:2]) and v["bloco_y"] == sum(esperado[2:]) and abs(v["bloco_dx"]) == abs(esperado[0] - esperado[1]) / 2


def test_o_eixo_y_da_calculadora_e_o_das_mesas():
    """Vy da ponta está em −Y da calculadora e Vz em X (`ligacao_tipos`, extremo [Z, −Y, X]): os lados da fundação seguem os mesmos eixos dos esforços."""
    g = galpao()
    _sapata(g.e, g.e.pilares[0].id, origem=(0.3, -0.1))
    x = _base(g.e, g.e.pilares[0].id)
    p, faces = x.pontas[0], {(1, 0): 1800.0, (-1, 0): 1200.0, (0, 1): 700.0, (0, -1): 900.0}
    assert x.concreto.margens[2] == faces[tuple(round(-c) for c in p.Y[:2])]


def test_girada_e_redonda_dao_o_retangulo_que_cabe():
    g = galpao()
    a, b, c = (q.id for q in g.e.pilares[:3])
    quadrado = [(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]
    _sapata(g.e, a, contorno=quadrado, angulo=math.pi / 4)
    g.e.pavimentos[0].tubuloes.append(el.Tubulao(nome="T1", origem=(6.0, 0.0), fuste=0.9, comprimento=6.0, pilares=[b]))
    # no quadrado de 2 m a 45° cabe outro de 1,414 m; no círculo de 90 cm, o de 63,6 cm
    assert _base(g.e, a).concreto.margens == pytest.approx((707, 707, 707, 707), abs=1.0)
    t = _base(g.e, b).concreto
    assert t.margens == pytest.approx((318, 318, 318, 318), abs=2.0) and t.altura == 6000.0
    assert _base(g.e, c).concreto is None and _base(g.e, c).calculavel


def test_na_chanfrada_so_a_parte_plana():
    """Pilar de 246 × 256 com 30 cm de folga: 123 + 300 e 128 + 300."""
    g = galpao()
    _sapata(g.e, g.e.pilares[0].id, h=0.6, h0=0.25, folga=0.30)
    assert _base(g.e, g.e.pilares[0].id).concreto.margens == pytest.approx((423, 423, 428, 428), abs=1.0)


def test_pilar_fora_do_topo_tem_motivo():
    g = galpao()
    _sapata(g.e, g.e.pilares[0].id, origem=(3.0, 0.0))
    x = _base(g.e, g.e.pilares[0].id)
    assert x.motivo == "o pilar não está sobre o topo de S1" and not x.calculavel


def test_a_barra_pilar_tem_base_com_os_esforcos_do_portico():
    """10 kN no topo do poste de 5 m: 10 kN e 50 kN·m na base."""
    from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
    p, e, (b,) = _poste()
    _sapata(e, b.id, origem=(2.0, 3.0), h=0.9)
    x = _base(e, b.id)
    assert x.no == lgp.BASE and x.concreto.nomes == ("S1",)
    v = lp.Esforcos(p, e, portico_resolvido(p, e)).no_lugar(x).valores
    assert np.hypot(v[:, 1], v[:, 2]).max() == pytest.approx(np.hypot(v[:, 4], v[:, 5]).max() / 5.0, rel=1e-3)
    assert np.hypot(v[:, 1], v[:, 2]).max() >= 10.0 and v[:, 0].max() < 0.0


# --- a conta com o pilar fora do centro ---------------------------------------------------------------------------------
def _grupo(dx=0.0, dy=0.0, **k):
    a = anc.Ancoragem(anc.GANCHO, 19.05, anc.A36, 200.0)
    p = lt.Parametros(tipo=lt.BASE, casos={"": (0.0,) * 6}, pilar=gd.barra("Pilar", "HP 250 × 62,0", "ASTM A572 Gr. 50"), placa_x=400, placa_y=400, embutimento=200, ancoragem=a, cortante=bp.ARRUELAS,
                      furos=lt.Furacao(19.05, "ASTM A36", posicoes=[(i * 150.0, j * 150.0) for i in (-1, 1) for j in (-1, 1)]), bloco_dx=dx, bloco_dy=dy,
                      **{"bloco_x": 1000.0, "bloco_y": 1000.0, "bloco_h": 600.0, **k})
    return lt.montar(p).base


def _conferencias(b, cortes):
    e = bp.EsforcoBase(0.0, (0.0, 0.0), 0.0, 0.0, np.zeros(1), {c.nome: (10.0, 5.0) for c in b.chumbadores}, 20.0, {c.nome: cortes for c in b.chumbadores})
    return {c.titulo: {p.simbolo: p.valor for p in c.passos} for _g, _e, c in anc.verificar(b, e)}


@pytest.mark.parametrize("cortes, c1", [((5.0, 0.0), 150.0), ((-5.0, 0.0), 550.0)])
def test_a_borda_e_a_do_lado_para_onde_o_cortante_empurra(cortes, c1):
    """Bloco de 1,00 m com o centro a −200 mm: face direita a 300 mm do pilar e a esquerda a 700; os chumbadores, a 150."""
    r = _conferencias(_grupo(dx=-200.0), cortes)["Ruptura da borda do concreto"]
    assert r["c1"] == pytest.approx(c1 if c1 < 200 else max(350.0 / 1.5, 600.0 / 1.5, 300.0 / 3), abs=0.1)


def test_o_cone_para_na_face_mais_perto():
    """hef 200, ccr 300: à direita o cone para na face, a 150 mm do chumbador. Ac = (300 + 300 + 150) × (300 + 300 + 300)."""
    r = _conferencias(_grupo(dx=-200.0), (5.0, 0.0))["Cone de concreto"]
    assert r["Ac"] == pytest.approx(750.0 * 900.0) and r["ψs"] == pytest.approx(0.7 + 0.3 * 150 / 300)


def test_pressao_e_disposicoes_fora_do_centro():
    b = _grupo(dx=-200.0)
    assert b.razao_areas == pytest.approx((600.0 / 400.0) ** 2)               # o contorno homotético para na face a 300 mm
    achadas = {n: c.sd for n, c in bp.disposicoes(b) if c.titulo == "Cobrimento lateral"}
    assert sorted(achadas.values()) == pytest.approx([150 - 19.05 / 2] * 2 + [350 - 19.05 / 2] * 2)
    assert b.faces() == (-700.0, 300.0, -500.0, 500.0) and b.faces(50.0) == (-250.0, 250.0, -250.0, 250.0)
    with pytest.raises(lm.LigacaoInvalida, match="passa da borda"):
        _grupo(dx=-310.0)


# --- a ligação do projeto -----------------------------------------------------------------------------------------------
def _leitura(g):
    return lj.Leitura(g.projeto, g.e, lp.lugares(g.e))


def _bases(g, n):
    ids = [q.id for q in g.e.pilares[:n]]
    lida = _leitura(g)
    return lida, [x for x in lida.lugares if x.no == lgp.BASE and x.pecas[0] in ids]


def test_o_grupo_leva_a_menor_de_cada_medida():
    g = galpao()
    _sapata(g.e, g.e.pilares[0].id, origem=(0.3, 0.0), fck=30.0, h=1.0)
    _sapata(g.e, g.e.pilares[1].id, origem=(6.0, 0.1), fck=25.0, h=0.9)
    lida, dos = _bases(g, 2)
    x = lj.nova(lida, dos)
    faces = [x.entrada[a] / 2 + s * x.entrada.get(d, 0.0) for a, d in (("bloco_x", "bloco_dx"), ("bloco_y", "bloco_dy")) for s in (1, -1)]
    # +X: 1,80 e 1,50; −X: 1,20 e 1,50; +Y: 0,80 e 0,90; −Y: 0,80 e 0,70
    assert sorted(faces) == [700.0, 800.0, 1200.0, 1500.0] and (x.entrada["bloco_h"], x.entrada["fck"]) == (900.0, 25.0)
    lm.malhar(gd.montar(x.entrada))


@pytest.mark.parametrize("h, tipo", [(1.0, None), (0.6, anc.QUIMICO), (0.45, anc.QUIMICO)])
def test_o_chumbador_de_partida_cabe_na_altura(h, tipo):
    """HP 250: Tabela 18 de 1\" pede 465 + 150 = 615 mm; o químico (12 d), 310 + 100."""
    g = galpao()
    _sapata(g.e, g.e.pilares[0].id, h=h)
    lida, dos = _bases(g, 1)
    p = gd.ler(lj.nova(lida, dos).entrada)
    assert (p.ancoragem and p.ancoragem.tipo) == tipo and p.embutimento + 100 <= p.bloco_h == 1000 * h


def test_fundacao_menor_desatualiza_e_reler_acerta():
    g = galpao()
    s = _sapata(g.e, g.e.pilares[0].id, h=1.0)
    lida, dos = _bases(g, 1)
    x = lj.nova(lida, dos)
    assert not il.mudou_no_lugar(x, dos[0])
    s.altura = s.altura_borda = 1.2                                             # maior continua servindo
    assert not il.mudou_no_lugar(x, _bases(g, 1)[1][0])
    s.altura = s.altura_borda = 0.7
    lida, dos = _bases(g, 1)
    assert "S1 tem 70 cm de altura, e o cálculo usou 100 cm" in il.mudou_no_lugar(x, dos[0])
    y = lj.reler(lida, x)
    assert y.entrada["bloco_h"] == 700.0 and not il.mudou_no_lugar(y, dos[0])
    assert lj.reler(lida, y).entrada == y.entrada
    s.desnivel_topo = 0.5
    assert "50 cm abaixo do pé" in il.mudou_no_lugar(y, _bases(g, 1)[1][0])


def test_sem_fundacao_nada_muda():
    g = galpao()
    lida, dos = _bases(g, 1)
    x = lj.nova(lida, dos)
    p = lt.sugerir(lt.BASE, None, gd.ler(x.entrada).pilar)
    assert (x.entrada["bloco_x"], x.entrada["bloco_h"], x.entrada["fck"]) == (p.bloco_x, p.bloco_h, p.fck)
    assert "bloco_dx" not in x.entrada and "bloco_dy" not in x.entrada              # a assinatura das guardadas antes não muda


def test_o_ajuste_nao_aumenta_a_fundacao():
    g = galpao()
    p = lt.sugerir(lt.BASE, None, gd.barra("Pilar", "HP 250 × 62,0", "ASTM A572 Gr. 50"))
    p = replace(p, bloco_h=620.0, casos={"ELU": (-100.0, 0.0, 0.0, 0.0, 0.0, 0.0)})          # a Tabela 18 pede bloco tão alto quanto comprido
    livre, preso = aj._Ajustador(replace(p)), aj._Ajustador(replace(p), ("S1", "S2"))
    assert not livre.acertar() and livre.p.bloco_h == 800.0
    assert "S1 e S2" in preso.acertar() and preso.p.bloco_h == 620.0
    assert g.e.nome


# --- a tela -------------------------------------------------------------------------------------------------------------
def test_na_calculadora_o_bloco_e_o_da_fundacao(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    g = galpao()
    _sapata(g.e, g.e.pilares[0].id, origem=(0.3, 0.0), h=1.0)
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(g.projeto)
    x = lj.nova(*_bases(g, 1))
    assert j.ligacoes.guardar(x)
    try:
        v = j.ligacoes.abrir(x.id)
        c = v.calc
        assert not c.bloco_x.isEnabled() and not c.fck.isEnabled() and "S1" in c.bloco_h.toolTip() and "sobre S1" in c.faixa.texto.text()
        assert v.entrada()["bloco_h"] == pytest.approx(1000.0) and c.placa_x.isEnabled()
        assert {k: v.entrada().get(k, 0.0) for k in x.entrada if k.startswith("bloco")} == pytest.approx({k: w for k, w in x.entrada.items() if k.startswith("bloco")})
    finally:
        j.ligacoes.fechar()
