"""K.9d7 (D-2804): as barras das escadas com viga (degrau em balanço e viga central) em 3D, e no IFC as das do modelo (balanço e espinha
de peixe).

Escadas do teste: 16 pisos de 28 cm e espelhos de 17 cm, placa de 12 cm, viga 20 × 40 cm, cobrimento de 2,5 cm nos degraus e 3 cm na viga.
tg = 17/28, U = 1/cos. x na subida, y para a esquerda com 0 no eixo da viga, z = 0 no pé. O degrau k (de 0 a 15) vai de 0,28·k a 0,28·(k + 1),
com o topo em 0,17·(k + 1). O topo da viga passa pelo canto de trás das placas: z = s·tg no balanço e s·tg − 0,12 na viga central.
"""
import math
from collections import Counter

import numpy as np
import pytest

from estructo.aplicacoes import escada_especial_armacao as ea
from estructo.aplicacoes import escada_especial_desenho as des
from estructo.colisao import barra3d as b3
from estructo.colisao import colocacao as co
from estructo.colisao import ocorrencias as oc
from estructo.escadas_especiais import analise as an
from estructo.escadas_especiais import dimensionamento as di

TG, U = 17 / 28, math.hypot(1.0, 17 / 28)
TIPOS = ("Balanço", "Viga central")


@pytest.fixture(scope="module")
def casos():
    prontos = {}

    def de(tipo, **k):
        chave = (tipo, *sorted(k.items()))
        if chave not in prontos:
            medidas = dict(largura=1.2, espessura=0.12, piso=0.28, espelho=0.17, degraus=16, viga_b=0.2, viga_h=0.4) | k
            doc = des.documento(ea.armar(di.dimensionar(an.EscadaEspecial(tipo, **medidas))))
            prontos[chave] = doc, co.do_documento(doc)
        return prontos[chave]
    return de


def _peca(doc, familia, vista=None):
    return next(p for p in doc.aplicacao["pecas"] if p["familia"] == familia and vista in (None, p["vista"]))


def _pontos(c, p):
    return np.array([b.pontos for b in c.barras if b.marca == p["marca"]])


@pytest.mark.parametrize("tipo", TIPOS)
def test_quantidades_e_ligacao_com_o_desenho(casos, tipo):
    doc, c = casos(tipo)
    assert Counter(b.marca for b in c.barras) == {p["marca"]: p["quantidade"] for p in doc.aplicacao["pecas"]}
    assert {b.marca: b.bitola for b in c.barras} == {p["marca"]: p["bitola"] for p in doc.aplicacao["pecas"]}
    assert len({b.id for b in c.barras}) == len(c.barras)
    assert not c.editavel and c.objetos_de([c.barras[0].id])


@pytest.mark.parametrize("tipo, medidas", [
    ("Balanço", {}), ("Viga central", {}), ("Balanço", dict(largura=1.5, espessura=0.18, degraus=18, viga_b=0.3, viga_h=0.6)),
    ("Balanço", dict(piso=0.30, espelho=0.15, viga_h=0.45)), ("Viga central", dict(largura=1.8, degraus=10, viga_b=0.15))])
def test_sem_choque_e_dentro_do_concreto(casos, tipo, medidas):
    _doc, c = casos(tipo, **medidas)
    assert oc.verificar(c.barras, c.hospedeiros, c.contatos) == []


@pytest.mark.parametrize("tipo, topo", [("Balanço", 0.0), ("Viga central", -0.12)])
def test_barras_da_viga_a_mao(casos, tipo, topo):
    """No lance, a barra de baixo fica a 40 − 3 − øt − ø/2 cm do topo da viga, na perpendicular, e a de cima, a 3 + øt + ø/2."""
    doc, c = casos(tipo)
    ft = _peca(doc, "estribo", "Viga")["bitola"]
    for familia in ("viga inferior", "viga superior"):
        p = _peca(doc, familia)
        a = 0.03 + (ft + p["bitola"] / 2) / 1000
        prof = 0.40 - a if familia == "viga inferior" else a
        for linha in _pontos(c, p):
            i = max(range(len(linha) - 1), key=lambda k: math.dist(linha[k], linha[k + 1]))
            assert linha[i:i + 2, 2] == pytest.approx(topo + linha[i:i + 2, 0] * TG - prof * U, abs=2e-6)
            assert np.ptp(linha[:, 1]) == 0 and abs(linha[0, 1]) <= 0.10 - a + 1e-9
    lateral = _pontos(c, _peca(doc, "viga lateral"))[:, 0, 1]
    assert lateral[0] < 0 < lateral[1]


def test_degrau_em_balanco_a_mao(casos):
    """A armadura de cima do degrau: da ponta livre, à direita de quem sobe (y = −(0,10 + 1,20 − 0,025)), a 2,5 + øt + ø/2 cm do topo, até
    dentro da viga, onde desce."""
    doc, c = casos("Balanço")
    p, est = _peca(doc, "degrau superior"), _peca(doc, "estribo", "Degrau")
    n = len(p["posicoes"])
    a = 0.025 + (est["bitola"] + p["bitola"] / 2) / 1000
    pts = _pontos(c, p)
    pts = pts[np.argsort(pts[:, 0, 0])]
    for i, (ponta, dobra, fim) in enumerate(pts):
        k = i // n
        assert ponta[1:] == pytest.approx([-1.275, 0.17 * (k + 1) - a]) and dobra[2] == ponta[2]
        assert 0.0 < dobra[1] == fim[1] < 0.10 - 0.03 and fim[2] < dobra[2] - 0.17
        assert 0.28 * k + a - 1e-9 <= ponta[0] == fim[0] <= 0.28 * (k + 1) - a + 1e-9
    # no lugar do detalhe, ou a menos de 5 cm dele no piso
    do_detalhe = [0.28 * (k + 0.5) + v for k in range(16) for v in p["posicoes"]]
    assert pts[:, 0, 0] == pytest.approx(do_detalhe, abs=0.05)


def test_estribos_do_degrau_a_mao(casos):
    """Retângulos de 23 × 7 cm por fora, na viga central dos dois lados dela, a partir de 5 cm da face."""
    for tipo in TIPOS:
        doc, c = casos(tipo)
        p = _peca(doc, "estribo", "Degrau")
        fi, pts = p["bitola"] / 1000, _pontos(c, p)
        assert np.linalg.norm(pts[:, 1] - pts[:, 0], axis=1) == pytest.approx(0.23 - fi, abs=1e-5)
        assert np.linalg.norm(pts[:, 2] - pts[:, 1], axis=1) == pytest.approx(0.07 - fi, abs=1e-5)
        ys = sorted({round(float(y), 6) for y in pts[:, 0, 1]})
        ponta = (1.30 if tipo == "Balanço" else 0.60) - 0.025 - fi / 2
        assert ys[0] == pytest.approx(-ponta) and -0.15 in ys
        assert (ys == pytest.approx([-y for y in ys[::-1]])) == (tipo == "Viga central")
        assert np.max(np.diff([y for y in ys if y < 0])) <= p["espacamento"] + 1e-6


def test_estribos_da_viga_a_mao(casos):
    """Na perpendicular da rampa, 14 × 34 cm por fora; cada um a até 3 cm do lugar dele na divisão igual."""
    for tipo in TIPOS:
        doc, c = casos(tipo)
        p = _peca(doc, "estribo", "Viga")
        fi, pts = p["bitola"] / 1000, _pontos(c, p)
        assert np.linalg.norm(pts[:, 1] - pts[:, 0], axis=1) == pytest.approx(0.14 - fi, abs=1e-5)
        n = pts[:, 2] - pts[:, 1]
        assert np.linalg.norm(n, axis=1) == pytest.approx(0.34 - fi, abs=1e-5)
        assert n / np.linalg.norm(n, axis=1)[:, None] == pytest.approx(np.tile([-TG / U, 0.0, 1 / U], (len(n), 1)), abs=1e-6)
        s = pts[:, 0, 0]
        assert s == pytest.approx(np.linspace(s[0], s[-1], len(s)), abs=2 * 0.03)
        # o topo do primeiro fica a uns 5 cm do pé, e o fundo do último, a uns 5 cm do topo da escada
        assert (0.0 < pts[0, 2, 0] < 0.05 / U + 0.40 * TG / U) and 4.48 - 0.05 / U - 0.03 - 0.02 < s[-1] < 4.48


def test_u_da_ligacao_a_mao(casos):
    """O U da viga central: o ramo de cima a 2,5 cm do topo da placa, e as pernas na perpendicular da viga até dentro dela."""
    doc, c = casos("Viga central")
    p = _peca(doc, "degrau ligação")
    r, pts = 0.025 + p["bitola"] / 2000, _pontos(c, p)
    k = np.arange(len(pts)) // (p["quantidade"] // 16)
    assert pts[:, 1, 2] == pytest.approx(0.17 * (k + 1) - r) and pts[:, 2, 2] == pytest.approx(pts[:, 1, 2])
    assert pts[:, 2, 1] == pytest.approx(0.10 - 0.03 - p["bitola"] / 2000) and pts[:, 1, 1] == pytest.approx(-pts[:, 2, 1])
    v = pts[:, 0] - pts[:, 1]
    assert v / np.linalg.norm(v, axis=1)[:, None] == pytest.approx(np.tile([TG / U, 0.0, -1 / U], (len(v), 1)), abs=1e-6)
    dentro = (pts[:, 0, 0] * TG - 0.12 - pts[:, 0, 2]) / U              # abaixo do topo da viga, na perpendicular
    assert np.all(dentro > 0.10) and np.all(dentro < 0.40 - 0.03)


def test_concreto_a_mao(casos):
    def tem(c, x, y, z):
        return any(h.contem((x, y, z)) for h in c.hospedeiros)
    _doc, c = casos("Balanço")
    # no meio do 8º degrau (s = 2,10; topo em 1,36): a placa à direita da viga; à esquerda dela, nada
    assert tem(c, 2.10, -1.299, 1.359) and tem(c, 2.10, -0.8, 1.241) and not tem(c, 2.10, -0.8, 1.239) and not tem(c, 2.10, -1.301, 1.3)
    assert tem(c, 2.10, 0.099, 1.359) and not tem(c, 2.10, 0.101, 1.3)
    fundo = 2.10 * TG - 0.40 * U
    assert tem(c, 2.10, 0.0, fundo + 0.001) and not tem(c, 2.10, 0.0, fundo - 0.001)
    _doc, c = casos("Viga central")
    assert tem(c, 2.10, 0.599, 1.359) and tem(c, 2.10, -0.599, 1.359) and not tem(c, 2.10, 0.3, 1.239)
    assert all(tem(c, 2.10, 0.0, z) for z in np.linspace(fundo - 0.12 + 0.001, 1.359, 40)) and not tem(c, 2.10, 0.0, fundo - 0.121)


# -------------------------------------------------------------------------------------------------------- na calculadora
def test_ferros_em_3d_na_janela(monkeypatch):
    from estructo_ui.janelas.escadas_especiais import JanelaEscadasEspeciais
    from estructo_ui.vista3d import armaduras
    abertas = []

    class Falsa:
        def __init__(self, barras, hospedeiros, **k):
            abertas.append((barras, hospedeiros, k))

        def __getattr__(self, _nome):
            return _Nada()

    class _Nada:
        def __call__(self, *_a, **_k):
            return None

        def connect(self, *_a):
            return None
    monkeypatch.setattr(armaduras, "JanelaArmaduras3D", Falsa)
    j = JanelaEscadasEspeciais(calcular_ao_abrir=False)
    try:
        j.escolher_tipo("Balanço")
        assert j.abrir_3d() is None and "Dimensionar" in j.erro.text()
        assert j.dimensionar(), j.erro.text()
        j.botao_3d.click()
        ((barras, hospedeiros, k),) = abertas
        assert len(barras) == sum(p["quantidade"] for p in j.documento.aplicacao["pecas"]) and hospedeiros and k["contatos"]
        assert not j.erro.text()
    finally:
        j.janela_3d = None
        j.close()


# ----------------------------------------------------------------------------------------------------- do modelo, no IFC
@pytest.mark.parametrize("tipo, lado, y0, y1, graus", [("Espinha de peixe", "Esquerdo", 0.6, 1.8, 0), ("Balanço", "Esquerdo", 0.6, 2.0, 0),
                                                       ("Balanço", "Direito", 0.4, 1.8, 0), ("Balanço", "Esquerdo", 0.6, 2.0, 37)])
def test_escada_com_viga_do_modelo_no_ifc(tipo, lado, y0, y1, graus):
    """Escada de 1,20 m com a linha de subida em y = 1,20: os degraus vão de 0,60 a 1,80; no balanço, a viga de 20 cm fica por fora do lado
    dela. As barras ficam dentro disso, e com menos de 5 cm até as duas faces. `graus`: o edifício todo girado em torno da origem."""
    from estructo.aplicacoes import detalhar as dtl
    from estructo.bim import posicao_detalhe as pd
    from estructo.bim.dxf_3d import nomes_dos_elementos
    from estructo.bim.exportar_ifc import barras_do_edificio
    from estructo.cena3d import Cena3D
    from tools.bench.capturar_k9d7 import edificio_com_viga
    proj, ed = edificio_com_viga(tipo, lado)
    co_, se = math.cos(math.radians(graus)), math.sin(math.radians(graus))
    for pav in ed.pavimentos:
        for lista, campo in ((pav.vigas, "pontos"), (pav.escadas, "pontos"), (pav.lajes, "contorno")):
            for x in lista:
                setattr(x, campo, [(co_ * a - se * b, se * a + co_ * b) for a, b in getattr(x, campo)])
    (doc,), _avisos = dtl.gerar(proj, ed, ("escadas",))
    pd.gravar_posicoes(ed, [doc])
    ed.documentos.append(doc)
    cena = Cena3D()
    cena.carregar(ed)
    barras, avisos = barras_do_edificio(ed, list(cena.exibidos.values()), nomes_dos_elementos(ed))
    c = co.do_documento(doc)
    assert not avisos and len(barras) == len(c.barras)
    # a vista abre: toda barra tem lugar para as dobras (a lateral do balanço passava 2 mm da mudança de direção)
    assert all(b3.curva(b) for b in c.barras)
    ys = np.concatenate([np.array(b.pontos)[:, :2] @ [-se, co_] for b in barras])
    assert y0 < ys.min() < y0 + 0.05 and y1 - 0.05 < ys.max() < y1
