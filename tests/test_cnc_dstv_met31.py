"""MET.31: exportar as peças de aço para as máquinas CNC (NC no formato DSTV e DXF das chapas).

Oráculo: os arquivos que o Tekla Structures 2025 gerou de peças criadas com estas medidas (`dados/cnc_tekla.txt`). Aqui cada peça é montada de
novo como um corpo sólido, a partir das medidas com que foi criada no Tekla, e o arquivo tem de sair com os mesmos números."""
import math
from pathlib import Path

import numpy as np
import pytest
from shapely import affinity
from shapely.geometry import Polygon, box

from estructo.aco import cnc_dstv as nc
from estructo.aco import cnc_pecas as cp
from estructo.aco import pecas_exatas as px
from estructo.modelo import perfis_metalicos as pf

GABARITO = Path(__file__).parent / "dados" / "cnc_tekla.txt"
# as seções do catálogo do Tekla que o daqui não tem com as mesmas medidas: forma, h, b, tw, tf, massa, enrijecedor
SECOES = {"U203": ("U", 203.2, 57.4, 5.6, 9.91, 17.1, 0.0), "UE250": ("Ue", 250.0, 85.0, 3.0, 3.0, 10.6, 25.0),
          "L102": ("L", 101.6, 76.2, 7.9, 7.9, 10.7, 0.0), "TS203": ("TR", 203.0, 102.0, 6.4, 6.4, 28.3, 0.0),
          "TUBO168": ("TC", 168.3, 168.3, 7.1, 7.1, 28.3, 0.0)}
W = "W 250 × 17,9"


@pytest.fixture(autouse=True)
def secoes(monkeypatch):
    for n, (forma, h, b, tw, tf, massa, d) in SECOES.items():
        monkeypatch.setitem(pf.catalogo(), n, pf.Perfil(n, "do Tekla", forma, h, b, tw, tf, massa, enrijecedor=d))


def _gabarito() -> dict:
    pecas, p = {}, None
    for linha in GABARITO.read_text(encoding="utf-8").splitlines():
        if linha.startswith("#"):
            continue
        if linha.startswith("PECA"):
            medidas, angulos = linha.split("|")
            _t, nome, _perfil, codigo, comprimento, *m = medidas.split()
            p = pecas[nome] = {"codigo": codigo, "comprimento": float(comprimento), "medidas": list(map(float, m)),
                               "angulos": list(map(float, angulos.split())), "contornos": [], "furos": []}
            continue
        bloco, resto = linha[:2], linha[3:]
        face, itens = resto.split(":")
        for item in itens.split(";") if bloco == "BO" else ():
            v = list(map(float, item.split()))
            p["furos"].append((face, *v, *[0.0] * (5 - len(v))))
        if bloco != "BO":
            pontos = []
            for item in itens.split(";"):
                x, y, *r = item.split()
                r = [*map(float, r), 0.0, 0.0, 0.0][:3]
                pontos.append((float(x), float(y.rstrip("w")), r[0], y[len(y.rstrip("w")):], r[1], r[2]))
            p["contornos"].append((bloco, face, pontos))
    return pecas


def _confere(p: nc.PecaCNC, nome: str) -> None:
    g = _gabarito()[nome]
    assert p.codigo == g["codigo"] and p.comprimento == pytest.approx(g["comprimento"], abs=0.011)
    assert p.medidas[:4] == pytest.approx(g["medidas"], abs=1e-6) and p.angulos == pytest.approx(g["angulos"], abs=0.0011)
    assert [(c.bloco, c.face, len(c.pontos)) for c in p.contornos] == [(b, f, len(q)) for b, f, q in g["contornos"]]
    for c, (bloco, face, pontos) in zip(p.contornos, g["contornos"]):
        for a, b in zip(c.pontos, pontos):
            assert a.marca == b[3] and (a.x, a.y, a.raio, *a.chanfro) == pytest.approx((*b[:3], *b[4:]), abs=0.0151), (bloco, face, a, b)
    meus = sorted((f.face, f.x, f.y, f.d, f.alongado, f.angulo) for f in p.furos)
    assert [f[0] for f in meus] == [f[0] for f in g["furos"]]
    for a, b in zip(meus, sorted(g["furos"])):
        assert a[1:] == pytest.approx(b[1:], abs=0.011)


# --- o corpo das peças do Tekla: x ao longo, z (de trás para a frente) e y (de baixo para cima) ---------------------------
def _secao(nome):
    p = pf.perfil(nome)
    v = pf.vazio(p)
    g = Polygon([(1000 * a, 1000 * b) for a, b in pf.contorno(p)], [[(1000 * a, 1000 * b) for a, b in v]] if v else [])
    return affinity.translate(g, p.b / 2, p.h / 2)


def _prisma(secao, inicio, fim):
    """Faces de um trecho com as pontas em x = inicio(y, z) e x = fim(y, z), nos eixos (s, u, v) = (x, −z, y)."""
    def p(ponta, z, y):
        return (ponta(y, z), -z, y)
    faces, vazios = [], []
    for ponta in (inicio, fim):
        for a in secao.interiors:
            vazios.append((len(faces), [p(ponta, z, y) for z, y in a.coords[:-1]]))
        faces.append([p(ponta, z, y) for z, y in secao.exterior.coords[:-1]])
    for anel in (secao.exterior, *secao.interiors):
        for a, b in zip(anel.coords, anel.coords[1:]):
            faces.append([p(inicio, *a), p(inicio, *b), p(fim, *b), p(fim, *a)])
    return faces, vazios


def _reto(x):
    return lambda y, z: x


def _corpo(*trechos):
    faces, vazios = [], []
    for t in trechos:
        f, v = _prisma(*t)
        vazios += [(k + len(faces), a) for k, a in v]
        faces += f
    return faces, vazios


def _furo(x, y, z, eixo, d):
    return (x, -z, y), {"z": (0.0, 1.0, 0.0), "y": (0.0, 0.0, 1.0)}[eixo], d


T5, T3 = 0.2, 0.3                # as tangentes dos cortes das peças do Tekla: 11,31° e 16,699°
FORA = 1e4


def _peca(nome):
    w = _secao(W)
    if nome == "I":
        fim = lambda y, z: 1874.90 + T5 * y
        c = _corpo((w.intersection(box(-FORA, 65.5, FORA, FORA)), _reto(0), _reto(150)), (w, _reto(150), fim))
        return W, c, [_furo(300, 185.5, 50.5, "z", 21), _furo(700, 250.5, 50.5, "z", 24), _furo(700, 248, 10.5, "y", 23)]
    if nome == "A":
        fim = lambda y, z: 1915.15 - T3 * z
        alto = w.intersection(box(-FORA, 25.5, FORA, FORA))
        com_janela = w.difference(box(-FORA, 95.5, FORA, 155.5))
        baixo, cima = com_janela.geoms
        return W, _corpo((alto.intersection(box(-FORA, -FORA, FORA, 215.5)), _reto(0), _reto(80)), (alto, _reto(80), _reto(120)),
                         (w, _reto(120), _reto(900)), (baixo, _reto(900), _reto(1000)), (cima, _reto(900), _reto(1000)),
                         (w, _reto(1000), fim)), [_furo(600, 145.5, 50.5, "z", 80)]
    if nome == "J":
        return W, _corpo((w, lambda y, z: 0.3 * (101 - z), _reto(115.15))), []
    if nome in "UBV":
        u = _secao("U203")
        if nome == "U":
            return "U203", _corpo((u, _reto(0), _reto(1500))), [_furo(200, 200, 28.7, "y", 22), _furo(500, 200, 18.7, "y", 23),
                                                               _furo(200, 151.6, 3, "z", 21), _furo(500, 202.6, 3, "z", 24)]
        if nome == "V":
            return "U203", _corpo((u, lambda y, z: 0.3 * (57.4 - z), _reto(108.61))), []
        return "U203", _corpo((u, lambda y, z: T5 * y, lambda y, z: 1368.93 - T3 * z)), []
    if nome == "C":
        return "UE250", _corpo((_secao("UE250"), _reto(0), _reto(1500))), [_furo(200, 175, 1.5, "z", 21), _furo(200, 248, 42.5, "y", 22),
                                                                          _furo(500, 248, 32.5, "y", 23)]
    s = _secao("L102")
    if nome == "L":
        return "L102", _corpo((s, _reto(0), _reto(1200))), [_furo(200, 4, 38.1, "y", 22), _furo(500, 4, 23.1, "y", 23),
                                                           _furo(200, 70.8, 4, "z", 21), _furo(500, 50.8, 4, "z", 24)]
    if nome == "E":
        curta = s.intersection(box(-FORA, -FORA, 53.1, FORA))
        baixa = s.intersection(box(-FORA, -FORA, FORA, 50.8))
        return "L102", _corpo((s, lambda y, z: T5 * y, _reto(550.16)), (curta, _reto(550.16), _reto(610.16)), (s, _reto(610.16), _reto(1050.16)),
                              (baixa, _reto(1050.16), _reto(1150.16))), []
    t = _secao("TS203")
    if nome == "M":
        return "TS203", _corpo((t, _reto(0), lambda y, z: 1089.85 + 0.1 * y)), [
            _furo(200, 151.5, 3, "z", 21), _furo(200, 151.5, 99, "z", 21), _furo(200, 3, 51, "y", 22), _furo(200, 200, 51, "y", 22),
            _furo(500, 200, 31, "y", 23)]
    aberto = Polygon(t.exterior, t.interiors).difference(box(95, 81.5, 110, 141.5))
    return "TS203", _corpo((t, _reto(0), _reto(300)), (aberto, _reto(300), _reto(400)), (t, _reto(400), _reto(1200))), []


def _nc(nome, R=None, T=(0.0, 0.0, 0.0)):
    perfil, (faces, vazios), furos = _peca(nome)
    R = np.eye(3) if R is None else R
    passar = lambda ps: np.asarray(ps, float) @ R.T + T
    return cp.do_perfil("X", perfil, "ASTM A36", [passar(f) for f in faces], [(passar(c), R @ np.array(d), n) for c, d, n in furos],
                        [(k, passar(a)) for k, a in vazios])


@pytest.mark.parametrize("nome", "IAJUBVCLEMF")
def test_perfil_igual_ao_do_tekla(nome):
    p, avisos = _nc(nome)
    assert avisos == []
    _confere(p, nome)


@pytest.mark.parametrize("nome", "UBCLE")
def test_perfil_sem_simetria_nunca_sai_espelhado(nome):
    """A peça em qualquer posição no edifício dá o mesmo arquivo: nestas seções só uma posição, sem espelhar, cabe na da norma."""
    a, b, c = 0.7, -1.9, 2.6
    rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    ry = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    if nome in "LE":
        _confere(_nc(nome, rz @ ry @ rx, (812.0, -4000.0, 77.0))[0], nome)
        return
    # o U cabe de duas: a outra é o meio giro em torno da perpendicular da alma, que troca as pontas e as mesas
    p = _nc(nome, rz @ ry @ rx, (812.0, -4000.0, 77.0))[0]
    q = _nc(nome)[0]
    h = q.medidas[0]
    direto = sorted((f.face, round(f.x, 1), round(f.y, 1), f.d) for f in q.furos)
    trocada = {"o": "u", "u": "o"}
    virado = sorted((trocada.get(f.face, f.face), round(q.comprimento - f.x, 1), round(h - f.y if f.face in "vh" else f.y, 1), f.d) for f in q.furos)
    assert sorted((f.face, round(f.x, 1), round(f.y, 1), f.d) for f in p.furos) in (direto, virado)


def test_tubo_redondo_sai_desenvolvido_e_avisa_dos_furos():
    g = _secao("TUBO168")
    faces, vazios = _corpo((g, _reto(0), _reto(1000)))
    p, avisos = cp.do_perfil("X", "TUBO168", "A36", faces, [_furo(200, 160, 84, "y", 22)], vazios)
    _confere(p, "R")
    assert len(avisos) == 1 and "furos" in avisos[0]
    faces, vazios = _corpo((g, _reto(0), lambda y, z: 1000 + 0.2 * y))
    with pytest.raises(cp.SemNC, match="ponta inclinada"):
        cp.do_perfil("X", "TUBO168", "A36", faces, [], vazios)


def _arco(cx, cy, r, a0, a1, n=16):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]


def test_chapa_com_arco_furo_grande_e_oblongo():
    rasgo = [*_arco(72, 150, 9, -90, 90), *_arco(48, 150, 9, 90, 270)]
    c = px.ChapaExata("ch1", 400, 300, 12.5, "A36", ((0, 0), (400, 0), *_arco(360, 210, 40, 0, 90), (250, 250), (100, 300), (0, 200)),
                      ((60, 50, 18.0), (330, 60, 70.0)), vazios=(tuple(rasgo),))
    p = cp.da_chapa("ch1", c)[0]
    _confere(p, "P")
    assert p.massa == pytest.approx(98.125)


def test_chapa_com_canto_recortado_arco_para_dentro_e_janela():
    c = px.ChapaExata("ch2", 400, 250, 12.5, "A36", ((0, 0), (400, 0), *_arco(400, 250, 40, 270, 180), (50, 250), (50, 200), (0, 200)),
                      ((280, 100, 80.0),), vazios=(((100, 100), (180, 100), (180, 160), (100, 160)),))
    _confere(cp.da_chapa("ch2", c)[0], "G")


# --- o texto ------------------------------------------------------------------------------------------------------------
def test_linhas_nas_colunas_do_tekla():
    """Linhas copiadas dos arquivos «CNCI-1.nc1» e «CNCP-1.nc1»."""
    linhas = nc.escrever(_nc("I")[0]).splitlines()
    assert linhas[0] == "ST" and linhas[1] == "** X.nc1" and linhas[-1] == "EN"
    for x in ("  W250X17.9", "     251.00", "     17.900", "    -11.310",
              "  v       0.00s     65.50       0.00       0.00       0.00       0.00       0.00",
              "        148.00      65.50      -2.00       0.00       0.00       0.00       0.00",
              "        150.00      65.50w     -2.00       0.00       0.00       0.00       0.00",
              "       1925.10     101.00       0.00     -11.31       5.30       0.00       0.00", "  o     700.00s     10.50      23.00"):
        assert x in linhas, x
    # o cabeçalho tem 24 linhas entre o ST e o primeiro bloco: 20 dados e 4 textos livres
    assert linhas.index("AK") == 2 + 20 + 4 - 0
    p = nc.PecaCNC("ch1", "A36", "CH", "B", 400, (300, 12.5, 12.5, 12.5, 0), 98.125, 2.0, furos=[nc.FuroNC("v", 48, 150, 18, 24)])
    assert "  v      48.00s    150.00      18.00      0.00l     24.00      0.00      0.00" in nc.escrever(p).splitlines()


def test_ida_e_volta_do_arquivo():
    p = _nc("A")[0]
    p.quantidade = 7
    assert cp.gravar_marca(p)
    q = nc.ler(nc.escrever(p))
    assert q.contornos == p.contornos and q.furos == p.furos and q.gravacoes == p.gravacoes and q.quantidade == 7
    assert q.aco == "ASTM A36" and q.perfil == "W250X17.9"


def test_marca_gravada_nao_passa_por_furo():
    c = px.ChapaExata("ch1", 100, 60, 8.0, "A36", ((0, 0), (100, 0), (100, 60), (0, 60)), ((20, 30, 22.0),))
    p = cp.da_chapa("ch1", c)[0]
    assert cp.gravar_marca(p)
    g = p.gravacoes[0]
    texto = box(g.x, g.y, g.x + 27, g.y + 10)
    assert box(5, 5, 95, 55).buffer(0.1).contains(texto) and texto.distance(affinity.translate(box(0, 0, 0.01, 0.01), 20, 30)) > 11
    pequena = px.ChapaExata("ch1", 30, 20, 8.0, "A36", ((0, 0), (30, 0), (30, 20), (0, 20)), ((15, 10, 14.0),))
    assert not cp.gravar_marca(cp.da_chapa("ch1", pequena)[0])


def test_chanfro_de_solda_dos_dois_lados():
    """Chapa de 300 × 200 × 16 com chanfro de 45° dos dois lados numa borda (nariz de 3 mm) e de 30° só na frente na outra. A altura conta da
    superfície de trás (figura «Welding preparation» da norma): 6,5 e 9,5 mm; e 0 no chanfro da espessura inteira."""
    from estructo.modelo import pecas_detalhadas as pd
    k30 = 16 * math.tan(math.radians(30))
    # a seção: x da borda esquerda e da direita em cada altura z
    esquerda, direita = [(6.5, 0), (0, 6.5), (0, 9.5), (6.5, 16)], [(300, 0), (300 - k30, 16)]
    anel = [*esquerda, *direita[::-1]]
    frente, fundo = [(x, 0.0, z) for x, z in anel], [(x, 200.0, z) for x, z in anel]
    faces = [frente, fundo, *([frente[i], frente[(i + 1) % 6], fundo[(i + 1) % 6], fundo[i]] for i in range(6))]
    parte = pd.ParteDetalhada(pd.CHAPA, "", "ch1", "A36", faces, espessura=16.0)
    p, avisos = cp.da_chapa("ch1", px.chapa(parte), parte)
    assert avisos == [] and (p.comprimento, p.medidas[0]) == (300, 200)
    achados = sorted(q.chanfro for q in p.contornos[0].pontos if any(q.chanfro))
    dois = max(achados, key=len)
    um = min(achados, key=len)
    assert len(achados) == 2 and dois == pytest.approx((45, 9.5, -45, 6.5), abs=0.4)
    assert um in (pytest.approx((30, 0), abs=0.4), pytest.approx((-30, 16), abs=0.4))
    assert nc.ler(nc.escrever(p)).contornos == p.contornos


@pytest.mark.parametrize("nome,forma", [("U300X60X3.00", "U"), ("L150X150X12.70", "L"), ("Ue 200 X 75 X 25 X 2,65", "Ue")])
def test_perfil_fora_do_catalogo_pelo_nome(nome, forma):
    q = cp.perfil_pelo_nome(nome, 10.0)
    assert q.forma == forma and q.massa in (10.0, pf.perfil("Ue 200 × 75 × 25 × 2,65").massa)
    with pytest.raises(cp.SemNC, match="catálogo"):
        cp.perfil_pelo_nome("BARRA CHATA 3X1")


# --- DXF das chapas -----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("d,camada", [(3.0, "UNDERSIZE"), (14.0, "14"), (18.0, "18"), (21.0, "20"), (27.0, "27"), (50.0, "OVERSIZE")])
def test_camada_do_furo_pelo_diametro(d, camada):
    from estructo.aco import cnc_dxf
    assert cnc_dxf.camada_do_furo(d) == camada


def test_dxf_da_chapa(tmp_path):
    """Área de fora: 400 × 300 menos os triângulos de 100 × 100 e de 150 × 50, a faixa de 110 × 50 acima do topo reto e, no canto do arco, o que
    sobra do quadrado de 40 com a faixa de 40 × 50 em cima dele."""
    import ezdxf
    from ezdxf import path
    rasgo = [*_arco(72, 150, 9, -90, 90), *_arco(48, 150, 9, 90, 270)]
    c = px.ChapaExata("ch1", 400, 300, 12.5, "ASTM A36", ((0, 0), (400, 0), *_arco(360, 210, 40, 0, 90), (250, 250), (100, 300), (0, 200)),
                      ((60, 50, 18.0), (330, 60, 70.0)), vazios=(tuple(rasgo),))
    from estructo.aco import cnc_dxf
    p = cp.da_chapa("ch1", c)[0]
    p.quantidade = 4
    cnc_dxf.exportar(p, tmp_path / "ch1.dxf")
    doc = ezdxf.readfile(tmp_path / "ch1.dxf")
    ms = doc.modelspace()
    assert doc.header["$INSUNITS"] == 4 and doc.layers.get("CUT").color == 7 and doc.layers.get("CUTOUT").color == 4

    def area(camada):
        return sum(Polygon([(v.x, v.y) for v in path.make_path(e).flattening(0.001)]).area for e in ms.query(f'LWPOLYLINE[layer=="{camada}"]'))
    a, b, d = 100 * 100 / 2, 150 * 50 / 2, 110 * 50
    cantos = 40 * 40 - math.pi * 40**2 / 4 + 40 * 50
    assert area("CUT") == pytest.approx(400 * 300 - a - b - d - cantos, abs=0.5)
    assert area("CUTOUT") == pytest.approx(math.pi * 70**2 / 4, rel=1e-3)
    assert area("18") == pytest.approx(24 * 18 + math.pi * 18**2 / 4, abs=0.2)
    (furo,) = ms.query("CIRCLE")
    assert furo.dxf.layer == "18" and furo.dxf.radius == 9 and tuple(furo.dxf.center)[:2] == (60, 50)
    assert {t.dxf.text for t in ms.query("TEXT")} == {"Peça: ch1", "Aço: ASTM A36", "Quantidade: 4", "Chapa: CH12.5X300"}
    assert all(t.dxf.insert.y < 0 for t in ms.query("TEXT"))


# --- da obra aos arquivos -----------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def obra():
    from tests.test_fabricacao_metalica_met22 import galpao
    return galpao()


def test_pecas_da_obra_com_as_medidas_da_fabricacao(obra):
    """As mesmas medidas de `test_fabricacao_metalica_met22`: pilar de 7.000 − 50 − 25, viga de topo de 8.000 − 317 − 32."""
    from estructo.aplicacoes import exportar_cnc as ec
    p, e = obra
    xs = {x.marca: x for x in ec.linhas(e, p.criterios)}
    # os perfis dos conjuntos têm marca própria (AS.2w): pm1 é o dos 4 pilares PM.1 e dos 2 PM.2, iguais sem as chapas; vm1, o da viga VM.2
    assert (xs["pm1"].quantidade, xs["pm1"].peca.comprimento) == (6, pytest.approx(6925)) and xs["vm1"].peca.comprimento == pytest.approx(7651)
    assert xs["pm1"].conjuntos == ["PM.1", "PM.2"] and xs["vm1"].conjuntos == ["VM.2"] and not {"PM.1", "PM.2", "VM.2"} & set(xs)
    assert xs["pm1"].peca.quantidade == 6 and {f.d for f in xs["pm1"].peca.furos} == {21.0}
    # seis furos por viga em cada uma das duas mesas que recebem a V3, a V4 ou a V5, no mezanino e na cobertura
    assert len([f for f in xs["pm1"].peca.furos if f.face in "ou"]) == 12
    # os furos da mesa ficam simétricos em relação à alma: 167 de largura
    ys = sorted({round(f.y, 1) for f in xs["pm1"].peca.furos})
    assert len(ys) == 2 and sum(ys) == pytest.approx(167)
    assert xs["b1"].quantidade == 6 and len(xs["b1"].peca.furos) == 4 and xs["b1"].conjuntos == ["PM.1", "PM.2"]
    # de eixo a eixo não sai: o comprimento não é o de corte
    for marca in ("TÇ.1", "VC.1"):
        assert xs[marca].peca is None and ec.EIXO_A_EIXO in xs[marca].avisos


def test_arquivos_gravados_por_tipo(obra, tmp_path):
    from estructo.aplicacoes import exportar_cnc as ec
    p, e = obra
    xs = ec.linhas(e, p.criterios)
    r = ec.gravar(xs, tmp_path, ordem="Galpão")
    perfis, chapas = (sum(x.peca is not None and x.chapa == k for x in xs) for k in (False, True))
    assert len(r.arquivos) == perfis + 2 * chapas
    assert (tmp_path / "NC perfis" / "pm1.nc1").exists() and (tmp_path / "NC chapas" / "b1.nc1").exists() and (tmp_path / "DXF chapas" / "b1.dxf").exists()
    dados = (tmp_path / "NC perfis" / "pm1.nc1").read_bytes()
    assert dados.isascii() and dados.startswith(b"ST\r\n** pm1.nc1\r\n  Galpao\r\n")
    assert nc.ler(dados.decode("ascii")).quantidade == 6
    assert ec.gravar(xs, tmp_path / "b", (ec.DXF,)).arquivos == [tmp_path / "b" / "DXF chapas" / f"{x.marca}.dxf" for x in xs if x.chapa and x.peca]


def test_mesma_peca_virada_soma_e_a_diferente_ganha_letra():
    from estructo.aplicacoes import exportar_cnc as ec
    a = _nc("U")[0]
    # a mesma peça, de ponta a ponta e com a mesa de cima embaixo
    virada = _nc("U", np.array([[-1.0, 0, 0], [0, 1, 0], [0, 0, -1]]))[0]
    outra = _nc("U")[0]
    outra.furos = [nc.FuroNC(f.face, f.x + 50, f.y, f.d) for f in outra.furos]
    xs: dict = {"7": []}
    for p in (a, virada, outra):
        ec._juntar(xs["7"], ec.Linha("7", False, "U", "A36", 2, p, conjuntos=["ES1"]))
    saida = ec._com_nomes(xs)
    assert [(x.marca, x.quantidade) for x in saida] == [("7", 4), ("7-B", 2)] and "marca 7" in saida[1].avisos[0]


# --- a janela -----------------------------------------------------------------------------------------------------------
def test_janela_escolhe_e_grava(obra, tmp_path):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.janelas.exportar_cnc import JanelaExportarCNC
    p, e = obra
    j = JanelaExportarCNC(p, e, "", marcas=["VM.2"])
    assert {x.marca for x in j.escolhidas()} == {"vm1", "tp1"} and not j.botao.isEnabled()
    assert "sem verificação da resistência" in j.aviso.text()
    j.pasta.setText(str(tmp_path))
    j.dxf.setChecked(False)
    j.lista.setChecked(False)
    assert j.botao.isEnabled()
    r = j.exportar()
    assert {a.name for a in r.arquivos} == {"vm1.nc1", "tp1.nc1"} and "2 arquivos" in j.aviso.text()
    j.marcar(lambda x: x.chapa)
    assert all(x.chapa for x in j.escolhidas())
    # a que não sai não se marca, e o motivo aparece no lugar do desenho
    k = next(k for k, x in enumerate(j.linhas) if x.peca is None)
    j.tabela.setCurrentCell(k, 0)
    assert j.faces.peca is None and "eixo a eixo" in j.faces.recado
    for k, x in enumerate(j.linhas):
        j.tabela.setCurrentCell(k, 0)
        j.faces.grab()
    app.processEvents()
    j.close()


def test_comando_na_ribbon_do_edificio_metalico():
    from estructo_ui.ferramentas_metalicas import SO_NO_METALICO
    from estructo_ui.principal.acoes_etapas import e02_modelo
    assert "metalica.exportar_cnc" in SO_NO_METALICO and "metalica.exportar_cnc" in Path(e02_modelo.__file__).read_text(encoding="utf-8")


# --- achados da revisão -------------------------------------------------------------------------------------------------
def _arredondada(nome, r):
    """A seção com os cantos salientes arredondados, como a de um IFC de fabricação."""
    g = _secao(nome)
    return g.buffer(-r / 2).buffer(r / 2 + r / 2, quad_segs=6).buffer(-r / 2)


@pytest.mark.parametrize("nome,faces", [("TS203", {"v": 203, "o": 102, "u": 102, "h": 203}), ("L102", {"v": 101.6, "u": 76.2}),
                                        ("U203", {"v": 203.2, "o": 57.4, "u": 57.4})])
def test_canto_arredondado_nao_encolhe_a_face_nem_vira_chanfro(nome, faces):
    secao = _arredondada(nome, 4.0)
    corpo, vazios = _corpo((secao, _reto(0), lambda y, z: 1000 + T5 * y))
    p, avisos = cp.do_perfil("X", nome, "A36", corpo, [], vazios)
    assert avisos == []
    for c in p.contornos:
        ys = [q.y for q in c.pontos]
        assert (min(ys), max(ys)) == pytest.approx((0, faces[c.face]), abs=0.02), c.face
        # a inclinação da ponta continua: na alma, sem chanfro; na mesa, 11,31°
        assert {round(abs(q.chanfro[0]), 0) for q in c.pontos} <= ({0} if c.face in "vh" else {0, 11})
    v = next(c for c in p.contornos if c.face == "v")
    h = faces["v"]
    assert max(q.x for q in v.pontos) == pytest.approx(1000 + T5 * h, abs=0.05) and p.angulos[1] == pytest.approx(-11.31, abs=0.02)


def test_chanfro_parcial_na_mesa():
    """Mesa de 5,3 mm com 45° até sobrar um nariz de 2 mm: 3,3 mm de altura, contados da superfície de dentro."""
    w = _secao(W)
    mesa = lambda y, z: 1000 - max(0.0, y - (251 - 3.3))
    baixo = w.intersection(box(-FORA, -FORA, FORA, 251 - 3.3))
    topo = w.intersection(box(-FORA, 251 - 3.3, FORA, FORA))
    p = cp.do_perfil("X", W, "A36", _corpo((baixo, _reto(0), _reto(1000)), (topo, _reto(0), mesa))[0])[0]
    o = next(c for c in p.contornos if c.face == "o")
    assert [q.chanfro for q in o.pontos if any(q.chanfro)] == [pytest.approx((45, 2.0), abs=0.2)]


def _chapa_chanfrada(R=None):
    """300 × 200 × 16 com 30° na borda x = 300 e um furo a 40 mm da outra."""
    from estructo.modelo import pecas_detalhadas as pd
    k = 16 * math.tan(math.radians(30))
    anel = [(0, 0), (0, 16), (300 - k, 16), (300, 0)]
    frente, fundo = [(x, 0.0, z) for x, z in anel], [(x, 200.0, z) for x, z in anel]
    faces = [frente, fundo, *([frente[i], frente[(i + 1) % 4], fundo[(i + 1) % 4], fundo[i]] for i in range(4))]
    R = np.eye(3) if R is None else R
    return pd.ParteDetalhada(pd.CHAPA, "", "ch1", "A36", [[tuple(R @ np.array(q)) for q in f] for f in faces],
                             [(*(R @ np.array([40.0, 100.0, 8.0])), *(R @ np.array([0.0, 0, 1.0])), 22.0)], espessura=16.0)


def test_chanfro_fica_na_borda_certa_da_chapa_virada():
    """A lista guarda uma forma para as chapas iguais; o contorno do arquivo tem de ser o do corpo de onde sai o chanfro."""
    forma = px.chapa(_chapa_chanfrada())
    for R in (np.eye(3), np.diag([-1.0, -1.0, 1.0]), np.diag([1.0, -1.0, -1.0]), np.diag([-1.0, 1.0, -1.0])):
        p = cp.da_chapa("ch1", forma, _chapa_chanfrada(R))[0]
        (c,) = p.contornos
        (k,) = [i for i, q in enumerate(c.pontos) if any(q.chanfro)]
        borda = c.pontos[k].x
        assert borda == c.pontos[k + 1].x and abs(borda - p.furos[0].x) == pytest.approx(260, abs=0.2)
        assert abs(c.pontos[k].chanfro[0]) == pytest.approx(30, abs=0.3)


def test_chapa_dobrada_com_recorte_nao_sai():
    from estructo.modelo import pecas_detalhadas as pd
    s = Polygon([(0, 0), (100, 0), (100, 8), (8, 8), (8, 100), (0, 100)])
    curta = s.intersection(box(-1, -1, 60, 200))

    def parte(*trechos):
        faces, _v = _corpo(*trechos)
        return pd.ParteDetalhada(pd.CHAPA, "", "ch1", "A36", faces, espessura=8.0)
    inteira = parte((s, _reto(0), _reto(400)))
    c = px.chapa(inteira)
    assert c.dobra and (p := cp.da_chapa("ch1", c, inteira))[0].comprimento == 400 and len(p[0].dobras) == 1 and not p[1]
    recortada = parte((s, _reto(0), _reto(200)), (curta, _reto(200), _reto(230)), (s, _reto(230), _reto(400)))
    with pytest.raises(cp.SemNC, match="recorte"):
        cp.da_chapa("ch1", c, recortada)


def test_furos_e_chanfros_diferentes_nao_sao_a_mesma_peca():
    from estructo.aplicacoes import exportar_cnc as ec
    base = _nc("U")[0]

    def com(**muda):
        p = _nc("U")[0]
        p.furos = [nc.FuroNC(**{**f.__dict__, **muda}) if k == 0 else f for k, f in enumerate(p.furos)]
        return p
    assert ec._igual(base, com())
    assert not ec._igual(base, com(alongado=20.0)) and not ec._igual(com(alongado=20.0), com(alongado=20.0, angulo=90.0))
    assert not ec._igual(base, com(d=base.furos[0].d + 0.9))
    assert not ec._igual(base, _nc("V")[0])


def test_poligono_de_doze_lados_nao_vira_circulo():
    lados = tuple((200 + 200 * math.cos(math.radians(15 + 30 * k)), 200 + 200 * math.sin(math.radians(15 + 30 * k))) for k in range(12))
    p = cp.da_chapa("ch1", px.ChapaExata("ch1", 400, 400, 8.0, "A36", lados))[0]
    assert len(p.contornos[0].pontos) == 13 and not any(q.raio for q in p.contornos[0].pontos)


def test_peca_que_a_fabricacao_nao_detalha_aparece_com_o_motivo(obra):
    import copy

    from estructo.aplicacoes import exportar_cnc as ec
    from estructo.modelo import barras_metalicas as bm
    p, e = copy.deepcopy(obra)
    e.barras_metalicas.append(bm.BarraMetalica(nome="X9", inicio=(0, 0, 3), fim=(1, 0, 3), perfil="PERFIL QUE NÃO EXISTE"))
    v = e.pavimentos[1].vigas[0]
    (a, y), (b, _y) = v.pontos
    v.pontos = [(a, y), ((a + b) / 2, y + 1.0), (b, y)]
    xs = {x.marca: x for x in ec.linhas(e, p.criterios) if x.peca is None}
    assert v.nome in xs and "X9" in xs and all(xs[k].avisos[0] for k in (v.nome, "X9"))
