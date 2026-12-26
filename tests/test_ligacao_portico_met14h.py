"""MET.14h: joelho e cumeeira de pórtico, com mísula (D-3350). Oráculos à mão nas docstrings: trigonometria das barras e das chapas, equilíbrio com a barra
inclinada e o binário entre os parafusos tracionados e a mesa da mísula."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_portico as po
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se

ACO = lm.Aco("ASTM A572 Gr. 50", 345.0, 450.0)


def _p(tipo: str, viga: str = "W 360 × 44,6", pilar: str = "W 360 × 64,0", caso=(0.0,) * 6, **k) -> lt.Parametros:
    b = lambda nome, perfil: lt.Barra(nome, se.secao(perfil), ACO)  # noqa: E731
    base = po.Portico() if tipo == lt.JOELHO else po.Portico(angulo=-po.INCLINACAO_USUAL, chapa=po.DIAGONAL)
    p = po.sugerir(tipo, b("Viga", viga), b("Pilar", pilar), replace(base, **k))
    p.casos = {"A": caso}
    return p


def _extremo(g: lm.Ligacao, barra: str) -> lm.Extremo:
    return next(e for e in g.extremos if e.barra == barra)


def _reacao(r: lm.Resultado) -> np.ndarray:
    return r.casos[0].reacoes.reshape(-1, 6)[:, :3].sum(axis=0)


def _cruzamento(p1, u1, p2, u2) -> np.ndarray:
    """Onde se cruzam duas retas do plano XZ."""
    t = np.linalg.solve(np.array([[u1[0], -u2[0]], [u1[2], -u2[2]]]), np.array([p2[0] - p1[0], p2[2] - p1[2]]))
    return p1 + t[0] * u1


def test_joelho_inclinacao_e_misula():
    """Viga a 5,71° (10 %) no pilar W 360 × 64,0 (h = 347 mm) com a chapa de topo de 16 mm: o corte da viga fica a 173,5 + 16 mm do eixo do pilar. Mísula de 300 × 900: na
    chapa, a face de fora dela fica 300 mm abaixo da mesa da viga, que está a h/(2·cos 5,71°) do eixo; a ponta, 900 mm adiante, na face da mesa."""
    p = _p(lt.JOELHO)
    p.t_chapa, p.portico.misula_h, p.portico.misula_l = 16.0, 300.0, 900.0
    g = lt.montar(p)
    hv, hp, a = p.viga.secao.h, p.pilar.secao.h, math.atan(0.10)
    assert _extremo(g, "Viga").eixos[0] == pytest.approx([math.cos(a), 0.0, math.sin(a)])
    viga = np.concatenate(g.peca("Viga alma").poligonos)
    assert viga[:, 0].min() == pytest.approx(hp / 2 + 0.016)
    mesa, corte = np.concatenate(g.peca("Mísula, mesa").poligonos), hp / 2 + 0.016
    face = lambda x: (x - hp / 2) * math.tan(a) - hv / 2 / math.cos(a)  # noqa: E731
    na_chapa, na_ponta = mesa[np.argmin(mesa[:, 0])], mesa[np.argmax(mesa[:, 0])]
    beta = math.atan((na_ponta[2] - na_chapa[2]) / 0.900)      # a mesa chega inclinada: na chapa, a meia espessura dela ocupa tf/(2·cos β)
    assert na_chapa[2] - p.viga.secao.tf / 2 / math.cos(beta) == pytest.approx(face(corte) - 0.300, abs=2e-5)
    assert (na_ponta[0], na_ponta[2]) == pytest.approx((corte + 0.900, face(corte + 0.900)))


@pytest.mark.parametrize("viga, pilar, angulo", [("W 360 × 44,6", "W 360 × 44,6", 0.0), ("W 360 × 44,6", "W 360 × 44,6", 10.0), ("W 310 × 38,7", "W 360 × 64,0", 5.71)])
def test_chapa_na_diagonal_passa_pelos_dois_cantos(viga, pilar, angulo):
    """O plano da junta liga o canto de fora (mesa de cima da viga com a face de fora do pilar) ao de dentro. Com perfis iguais e viga horizontal, a 45°."""
    p = _p(lt.JOELHO, viga, pilar, angulo=angulo, chapa=po.DIAGONAL, misula=po.NENHUMA)
    g = lt.montar(p)
    v, c = _extremo(g, "Viga"), _extremo(g, "Pilar")
    assert v.eixos[0] == pytest.approx([math.cos(math.radians(angulo)), 0.0, math.sin(math.radians(angulo))]) and c.eixos[0] == pytest.approx([0.0, 0.0, -1.0])
    n = np.array([-v.eixos[0][2], 0.0, v.eixos[0][0]])
    fora, dentro = (_cruzamento(v.origem + k * p.viga.secao.h / 2 * n, v.eixos[0], c.origem - k * p.pilar.secao.h / 2 * lt.X, c.eixos[0]) for k in (1, -1))
    junta = (dentro - fora) / np.linalg.norm(dentro - fora)
    normal = g.peca("Chapa de topo").normal
    assert abs(junta @ normal) < 1e-6
    meio = g.peca("Chapa de topo").poligonos[0].mean(axis=0)
    assert abs((fora - meio) @ normal) == pytest.approx(p.t_chapa / 2000)
    if viga == pilar and angulo == 0:
        assert np.abs(normal) == pytest.approx([math.sqrt(0.5), 0.0, math.sqrt(0.5)])


def test_cumeeira_na_bissetriz():
    """Vigas a 20° e na horizontal: a chapa fica perpendicular à bissetriz, 10° fora do prumo; e as duas pontas, cada uma na direção dela."""
    g = lt.montar(_p(lt.CUMEEIRA, angulo=20.0, angulo_outro=0.0, misula=po.NENHUMA))
    n = g.peca("Chapa de topo").normal
    assert abs(n @ [math.cos(math.radians(10)), 0.0, math.sin(math.radians(10))]) == pytest.approx(1.0)
    assert _extremo(g, "Viga").eixos[0] == pytest.approx([math.cos(math.radians(20)), 0.0, math.sin(math.radians(20))])
    assert _extremo(g, "Viga (outro lado)").eixos[0] == pytest.approx([-1.0, 0.0, 0.0])


def test_chapa_deitada_no_topo_do_pilar():
    """A viga passa por cima e segue para +X; a mísula do pilar fica do lado de dentro, que é o da viga, e a face de fora do pilar, do lado da ponta dela."""
    p = _p(lt.JOELHO, angulo=0.0, chapa=po.HORIZONTAL)
    g = lt.montar(p)
    v, c = _extremo(g, "Viga"), _extremo(g, "Pilar")
    assert v.eixos[0] == pytest.approx([1.0, 0.0, 0.0]) and c.eixos[0] == pytest.approx([0.0, 0.0, -1.0]) and c.origem[2] < v.origem[2]
    meia = p.pilar.secao.tf / 2 * math.hypot(1, 1 / 3)      # a mesa sobe 3 para 1
    assert np.concatenate(g.peca("Mísula, mesa").poligonos)[:, 0].max() == pytest.approx(c.origem[0] + p.pilar.secao.h / 2 + p.portico.misula_h / 1000 - meia, abs=5e-5)
    assert np.concatenate(g.peca("Mísula, alma").poligonos)[:, 0].min() == pytest.approx(c.origem[0] + p.pilar.secao.h / 2)
    assert abs(g.peca("Chapa de topo").normal @ lt.Z) == pytest.approx(1.0)
    assert abs(g.peca("Chapa de fechamento").poligonos[0][:, 0].max() - c.origem[0]) > p.pilar.secao.h / 2


def test_reacoes_com_a_viga_inclinada():
    """Cumeeira soldada numa chapa, viga descendo 10 % (cos = 0,99504, sen = −0,09950): N = −30 e V = −60 kN nos eixos da viga, que são (cos, sen) e (−sen, cos), dão
    (−30·0,99504 − 60·0,09950, 30·0,09950 − 60·0,99504) = (−35,82; −56,72); a outra viga devolve o contrário."""
    r = lm.calcular(lt.montar(_p(lt.CUMEEIRA, caso=(-30.0, 0.0, -60.0, 0.0, -60.0, 0.0), parafusada=False, misula=po.NENHUMA)))
    assert r.casos[0].fator == 1.0 and not r.ligacao.parafusos
    assert _reacao(r) == pytest.approx([35.82, 0.0, 56.72], abs=0.05)


@pytest.mark.lento
@pytest.mark.parametrize("misula, soma", [(po.CORTADA, 142.0), (po.NENHUMA, 275.0)])
def test_binario_dos_parafusos_com_a_misula(misula, soma):
    """Joelho com M = 90 kN·m tracionando em cima, viga horizontal e sem força normal. Com chapa de 38 mm no pilar W 360 × 122,0 (mesa de 21,7 mm) não há alavanca: a
    compressão entra pela mesa de baixo e ΣT·d, com d de cada parafuso ao meio dela, dá 90. O contato espalha-se um pouco acima dela: 3 % de folga. `soma`: ΣT da análise,
    só para a mísula mostrar o que alivia; com as medidas usuais (16 mm e mesa de 13,5), a alavanca aumenta a tração."""
    s = {}
    for pilar, t in (("W 360 × 122,0", 38.0), ("W 360 × 64,0", 16.0)):
        p = _p(lt.JOELHO, pilar=pilar, caso=(0.0, 0.0, 0.0, 0.0, 90.0, 0.0), angulo=0.0, misula=misula)
        p.elemento, p.t_chapa = 50.0, t
        g = lt.montar(p)
        c = lm.calcular(g).casos[0]
        assert c.fator == 1.0
        comprimida = g.peca("Viga mesa inferior" if misula == po.NENHUMA else "Mísula, mesa").poligonos[0]
        z0 = float(comprimida[np.argmin(comprimida[:, 0]), 2])
        s[t] = sum(f.tracao * (b.centro[2] - z0) for f, b in zip(c.parafusos.values(), g.parafusos))
        if t == 38.0:
            assert sum(f.tracao for f in c.parafusos.values()) == pytest.approx(soma, rel=0.02) == pytest.approx(c.contato, rel=0.02)
    assert s[38.0] == pytest.approx(90.0, rel=0.03)
    assert s[16.0] > 1.1 * 90.0


ARRANJOS = {
    "reto": (lt.JOELHO, {}), "contínuo": (lt.JOELHO, {"fim": po.CONTINUA, "diagonal": 9.5}), "nervura": (lt.JOELHO, {"nervura": 8.0, "misula": po.SOLDADA}),
    "inclinado": (lt.JOELHO, {"fim": po.INCLINADO, "misula": po.SOLDADA, "enrijecedor_viga": 8.0}), "deitada": (lt.JOELHO, {"chapa": po.HORIZONTAL}),
    "diagonal": (lt.JOELHO, {"chapa": po.DIAGONAL, "misula": po.NENHUMA}), "soldado": (lt.JOELHO, {"parafusada": False}),
    "cumeeira": (lt.CUMEEIRA, {}), "em pé": (lt.CUMEEIRA, {"chapa": po.VERTICAL, "misula_lado": po.DOIS_LADOS}),
    "cumeeira soldada": (lt.CUMEEIRA, {"parafusada": False, "misula": po.SOLDADA}), "quebrada": (lt.CUMEEIRA, {"angulo": 20.0, "angulo_outro": 0.0, "misula_lado": po.EM_CIMA})}


@pytest.mark.parametrize("nome", ARRANJOS)
@pytest.mark.parametrize("viga, pilar", [("W 200 × 26,6", "W 250 × 73,0"), ("W 530 × 66,0", "W 460 × 74,0")])
def test_medidas_sugeridas_montam_e_fecham(nome, viga, pilar):
    """Cada arranjo gera malha com as medidas sugeridas, nenhuma porca bate em peça e nenhum furo fica a menos de 1,25 d da borda da chapa."""
    tipo, k = ARRANJOS[nome]
    p = _p(tipo, viga, pilar, **k)
    g = lt.montar(p)
    lm.malhar(g)
    chapa = next(x for x in g.pecas if x.nome in ("Chapa de topo", "Chapa do canto")) if p.portico.parafusada or tipo == lt.CUMEEIRA else None
    assert bool(g.parafusos) is p.portico.parafusada
    for b in g.parafusos:
        lm.pontas_do_parafuso(g, b)
        dist = [np.linalg.norm(np.cross(b.centro - a, (c - a) / np.linalg.norm(c - a))) for a, c in zip(chapa.poligonos[0], np.roll(chapa.poligonos[0], -1, axis=0))]
        assert min(dist) >= 1.25 * b.d / 1000


def test_misula_cortada_tem_o_aco_da_barra_e_cabe_na_chapa():
    """Chapas de A36 e viga de A572: a cortada é da barra; a de chapas, das chapas. E com 300 mm de mesa a chapa de topo alarga para 300 + 2 · 10."""
    p = _p(lt.JOELHO)
    p.aco_chapa = lm.Aco("ASTM A36", 250.0, 400.0)
    assert lt.montar(p).peca("Mísula, mesa").aco == ACO
    p.portico.misula, p.portico.misula_b = po.SOLDADA, 300.0
    g = lt.montar(p)
    assert g.peca("Mísula, alma").aco.fy == 250.0
    assert np.ptp(g.peca("Chapa de topo").poligonos[0][:, 1]) == pytest.approx(0.320)


def test_soldas_que_nao_sao_filete():
    """A mesa da mísula chega à da viga com atan(h/L), 18°: o cordão fica num diedro de 162°, fora de 60° a 120°. Na chapa, a mesa da mísula faz 90° menos esses 18° mais a
    inclinação, dentro. Na diagonal do joelho com viga horizontal, as mesas chegam a 45°."""
    assert po.soldas_fora_do_filete(lt.montar(_p(lt.JOELHO))) == ["Mísula, mesa, na viga"]
    na_diagonal = po.soldas_fora_do_filete(lt.montar(_p(lt.JOELHO, angulo=0.0, chapa=po.DIAGONAL, misula=po.NENHUMA)))
    assert na_diagonal and all("mesa" in x for x in na_diagonal)


@pytest.mark.parametrize("trecho, tipo, k, mexe", [
    ("não há mísula", lt.JOELHO, {"chapa": po.DIAGONAL}, None),
    ("a mísula do pilar só cabe", lt.JOELHO, {"chapa": po.HORIZONTAL}, lambda p: setattr(p.portico, "misula_lado", po.EM_CIMA)),
    ("não sai de um W 360 × 44,6", lt.JOELHO, {}, lambda p: setattr(p.portico, "misula_h", 400.0)),
    ("curta demais", lt.JOELHO, {}, lambda p: setattr(p.portico, "misula_l", 100.0)),
    ("mais de 60°", lt.JOELHO, {"misula": po.NENHUMA}, lambda p: setattr(p.portico, "angulo", 65.0)),
    ("dê espessura aos enrijecedores", lt.JOELHO, {"diagonal": 9.5}, lambda p: setattr(p, "enrijecedores", 0.0)),
    ("não pode acabar na mesa da viga", lt.JOELHO, {"parafusada": False}, lambda p: setattr(p.portico, "fim", po.INCLINADO)),
    ("não há sobra de chapa para a nervura", lt.JOELHO, {"parafusada": False}, lambda p: setattr(p.portico, "nervura", 8.0)),
    ("alto e estreito demais", lt.JOELHO, {}, lambda p: (setattr(p, "pilar", replace(p.pilar, secao=se.secao("W 200 × 26,6"))), setattr(p.portico, "diagonal", 9.5))),
    ("na cumeeira a chapa fica", lt.CUMEEIRA, {}, lambda p: setattr(p.portico, "chapa", po.HORIZONTAL)),
    ("a nervura precisa", lt.JOELHO, {}, lambda p: (setattr(p.portico, "nervura", 8.0), setattr(p, "sobra_sup", 10.0), setattr(p.furos, "posicoes", [x for x in p.furos.posicoes if x[1] < 150]))),
])
def test_recusas(trecho, tipo, k, mexe):
    p = _p(tipo, **k)
    if mexe:
        mexe(p)
    with pytest.raises(lm.LigacaoInvalida, match=trecho):
        lt.montar(p)
