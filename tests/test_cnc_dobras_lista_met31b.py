"""MET.31b: as linhas de dobra (bloco KA da norma DSTV de 1998) e a lista de peças `.xsr`.

Oráculos: o desenvolvimento da chapa dobrada feito à mão (trecho reto + arco na linha média); a chapa do arquivo dobrada de volta aqui, com a
convenção de sinal da norma, tem de pôr os furos onde o corpo os tem; e as linhas da lista da ajuda do Tekla Structures («DSTV-Export»)."""
import math
from dataclasses import replace
from datetime import date

import ezdxf
import numpy as np
import pytest
from shapely.geometry import LineString

from estructo.aco import cnc_dstv as nc
from estructo.aco import cnc_dxf
from estructo.aco import cnc_pecas as cp
from estructo.aco import lista_mis as lm
from estructo.aco import pecas_exatas as px
from estructo.aco.perfis_dobrados import linha_media
from estructo.modelo import pecas_detalhadas as pd

L = [(0, 0), (200, 0), (200, 120)]
Z = [(0, 0), (150, 0), (150, 80), (290, 80)]
O = [(0, 0), (180, 0), (280, 100)]


def _parte(vertices, t, raio, comprimento, furos=(), R=None, facetas=8):
    """A chapa dobrada como corpo: a seção no plano (u, v) e o comprimento em s. `furos`: [(s, u, v, du, dv, ø)] na linha média."""
    R = np.eye(3) if R is None else R
    eixo = linha_media(vertices, t, raio, por_face=1, por_dobra=facetas).nos if raio else vertices
    q = list(LineString(eixo).buffer(t / 2, cap_style="flat", join_style="mitre").exterior.coords)[:-1]
    a, b = [(0.0, u, v) for u, v in q], [(comprimento, u, v) for u, v in q]
    faces = [a, b, *([a[k - 1], a[k], b[k], b[k - 1]] for k in range(len(q)))]
    return pd.ParteDetalhada(pd.CHAPA, "", "CH1", "A36", [[tuple(R @ np.array(p, float)) for p in f] for f in faces],
                             [(*(R @ np.array(f[:3], float)), *(R @ np.array([0.0, *f[3:5]])), f[5]) for f in furos], espessura=float(t))


def _nc(parte):
    p, avisos = cp.da_chapa("CH1", px.chapa(parte), parte)
    assert avisos == []
    return p


def _dobrar(p: nc.PecaCNC, x: float, y: float) -> np.ndarray:
    """O ponto da linha média no espaço, dobrando a chapa do arquivo: ângulo positivo leva para +z, o lado de quem olha a face."""
    em_pe = p.dobras[0].x1 == p.dobras[0].x2
    s, ao_longo = (x, y) if em_pe else (y, x)
    pos, direcao, feito = np.zeros(2), 0.0, 0.0                                   # (na chapa, z) e o quanto já se dobrou
    for d in p.dobras:
        a = math.radians(d.angulo)
        rm = d.raio + p.medidas[1] / 2
        inicio = (d.x1 if em_pe else d.y1) - rm * abs(a) / 2
        anda = min(s, inicio) - feito
        pos = pos + anda * np.array([math.cos(direcao), math.sin(direcao)])
        if s <= inicio:
            break
        giro = min(1.0, (s - inicio) / (rm * abs(a))) * a
        n = np.array([-math.sin(direcao), math.cos(direcao)]) * math.copysign(rm, a)
        c, k = math.cos(giro), math.sin(giro)
        pos = pos + n - np.array([[c, -k], [k, c]]) @ n
        direcao, feito = direcao + giro, inicio + rm * abs(a)
        if s < feito:
            break
    else:
        pos = pos + (s - feito) * np.array([math.cos(direcao), math.sin(direcao)])
    return np.array([pos[0], ao_longo, pos[1]] if em_pe else [ao_longo, pos[0], pos[1]])


def _giro(a, b, c):
    rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    ry = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return rz @ ry @ rx


# --- as linhas de dobra -------------------------------------------------------------------------------------------------
def test_desenvolvimento_e_meio_da_dobra_a_mao():
    """t = 8, raio interno 12, linha média com raio 16: reto 200 − 16 = 184, arco 16·π/2 = 25,13, reto 120 − 16 = 104."""
    p = _nc(_parte(L, 8, 12, 150, facetas=16))
    (d,) = p.dobras
    assert p.comprimento == pytest.approx(184 + 8 * math.pi + 104, abs=0.1)
    assert (d.y1, d.y2) == (0, 150) and d.x1 == d.x2
    assert min(d.x1, p.comprimento - d.x1) == pytest.approx(104 + 4 * math.pi, abs=0.1)
    assert abs(d.angulo) == pytest.approx(90, abs=0.01) and d.raio == pytest.approx(12, abs=0.15)


def test_duas_dobras_para_lados_opostos_e_dobra_de_45():
    """Z: retos de 134, 48 e 124 mm. O: raio médio 25, tangente 25·tan 22,5° = 10,36; retos de 169,64 e 131,07 mm."""
    p = _nc(_parte(Z, 8, 12, 150, facetas=16))
    a, b = p.dobras
    assert a.x1 < b.x1 and a.angulo == pytest.approx(-b.angulo) and abs(a.angulo) == pytest.approx(90, abs=0.01)
    assert b.x1 - a.x1 == pytest.approx(48 + 8 * math.pi, abs=0.1)
    (d,) = _nc(_parte(O, 10, 20, 200, facetas=16)).dobras
    meio = 25 * math.pi / 8
    assert abs(d.angulo) == pytest.approx(45, abs=0.01) and d.raio == pytest.approx(20, abs=0.15)
    assert any(d.x1 == pytest.approx(v, abs=0.1) for v in (169.64 + meio, 131.07 + meio))


FUROS = {"L": (L, [(30, 50, 0, 0, 1, 18.0), (110, 50, 0, 0, 1, 20.0), (40, 120, 0, 0, 1, 22.0), (100, 200, 90, 1, 0, 24.0)]),
         "Z": (Z, [(30, 40, 0, 0, 1, 18.0), (110, 90, 0, 0, 1, 20.0), (70, 150, 40, 1, 0, 22.0), (45, 250, 80, 0, 1, 24.0)])}


@pytest.mark.parametrize("espelhada", [False, True])
@pytest.mark.parametrize("comprimento", [150, 900])
@pytest.mark.parametrize("nome", "LZ")
def test_chapa_do_arquivo_dobrada_de_volta_e_a_peca(nome, comprimento, espelhada):
    """Em qualquer posição no edifício. As distâncias entre os furos conferem as posições; o lado do quarto furo, o sinal do ângulo."""
    vertices, furos = FUROS[nome]
    if espelhada:
        vertices, furos = [(u, -v) for u, v in vertices], [(s, u, -v, du, -dv, d) for s, u, v, du, dv, d in furos]
    for R in (np.eye(3), _giro(0.7, -1.9, 2.6), _giro(-2.2, 0.4, 1.1)):
        parte = _parte(vertices, 8, 12, comprimento, furos, R, facetas=16)
        p = _nc(parte)
        no_corpo = {f[6]: np.array(f[:3]) for f in parte.furos}
        no_arquivo = {f.d: _dobrar(p, f.x, f.y) for f in p.furos}
        ds = sorted(no_corpo)
        assert sorted(no_arquivo) == ds
        a, b = (np.array([q[d] for d in ds]) for q in (no_corpo, no_arquivo))
        for i in range(4):
            assert np.linalg.norm(a - a[i], axis=1) == pytest.approx(np.linalg.norm(b - b[i], axis=1), abs=0.3)
        assert np.linalg.det(a[1:] - a[0]) == pytest.approx(np.linalg.det(b[1:] - b[0]), rel=0.02)


@pytest.mark.parametrize("facetas", [2, 3, 8, 20])
def test_arco_desenhado_em_poucos_ou_muitos_lados(facetas):
    (d,) = _nc(_parte(L, 8, 12, 150, facetas=facetas)).dobras
    assert abs(d.angulo) == pytest.approx(90, abs=0.01) and d.raio == pytest.approx(12, abs=0.9)


def test_dobra_viva_e_dobras_iguais_seguidas():
    (d,) = _nc(_parte(L, 8, 0, 150)).dobras
    assert abs(d.angulo) == pytest.approx(90, abs=0.01) and d.raio == 0
    # meio octógono: quatro dobras de 45° com abas iguais não são um arco
    r = 100 / math.sqrt(2)
    p = _nc(_parte([(0, 0), (100, 0), (100 + r, r), (100 + r, 100 + r), (100, 100 + 2 * r), (0, 100 + 2 * r)], 6, 0, 90))
    assert [abs(x.angulo) for x in p.dobras] == pytest.approx([45] * 4, abs=0.01)
    assert [x.x1 for x in p.dobras] == pytest.approx([100, 200, 300, 400], abs=0.1)


@pytest.mark.parametrize("outra", [
    [(u, -v) for u, v in L],                                              # a dobra para o outro lado
    None,                                                                 # o furo na outra aba, à mesma distância da ponta
])
def test_chapas_que_so_diferem_na_dobra_sao_duas(outra):
    furos = [(30, 50, 0, 0, 1, 18.0), (100, 120, 0, 0, 1, 18.0)]
    a = px.chapa(_parte(L, 8, 12, 900, furos))
    b = px.chapa(_parte(outra, 8, 12, 900, furos) if outra else _parte(L, 8, 12, 900, [(30, 200, 70, 1, 0, 18.0), (100, 200, 0, 1, 0, 18.0)]))
    assert not px._mesma_chapa(a, b)


@pytest.mark.parametrize("comprimento", [900, 100])
def test_a_mesma_chapa_dobrada_em_qualquer_posicao_e_uma_so(comprimento):
    furos = [(30, 50, 0, 0, 1, 18.0), (60, 120, 0, 0, 1, 20.0)]
    a = px.chapa(_parte(L, 8, 12, comprimento, furos))
    for angulos in ((math.pi, 0, 0), (0, math.pi, 0), (0, 0, math.pi), (0.4, 1.1, -0.7)):
        assert px._mesma_chapa(a, px.chapa(_parte(L, 8, 12, comprimento, furos, R=_giro(*angulos))))


def test_chapa_de_5_desenhada_com_4_75_abre_na_medida_do_desenho():
    """Degrau em U de dobra viva: a linha média mede 90 + 280 + 177 = 547. Com a área pela espessura do nome, 5, abriria com 519,7."""
    parte = _parte([(0, 90), (0, 0), (280, 0), (280, 177)], 4.75, 0, 3300)
    parte.espessura = 5.0
    c = px.chapa(parte)
    assert (c.largura, c.altura, c.t) == (3300.0, pytest.approx(547.0, abs=0.1), 5.0)
    assert sorted(min(x[1], 547.0 - x[1]) for x in c.linhas_de_dobra) == pytest.approx([90.0, 177.0], abs=0.1)
    # a face da ponta em pedaços que se sobrepõem não aumenta a chapa
    faces = list(parte.faces)
    parte.faces = [*faces, [(0.0, 0.0, -2.0), (0.0, 30.0, -2.0), (0.0, 30.0, 2.0), (0.0, 0.0, 2.0)], [(3300.0, 0.0, -2.0), (3300.0, 30.0, -2.0), (3300.0, 30.0, 2.0), (3300.0, 0.0, 2.0)]]
    assert px.chapa(parte).altura == pytest.approx(547.0, abs=0.1)


def test_arco_que_nao_se_reconhece_nao_vira_dobras_falsas():
    """O degrau de 32 mm só cabe com os dois arcos encostados: sem o trecho reto, a chapa sai sem as linhas e com o aviso."""
    parte = _parte([(0, 0), (100, 0), (100, 32), (200, 32)], 8, 12, 300)
    c = px.chapa(parte)
    assert c.dobra and not c.linhas_de_dobra
    assert "linhas de dobra" in cp.da_chapa("CH1", c, parte)[1][0]


def test_bloco_ka_no_arquivo_e_na_volta(tmp_path):
    p = _nc(_parte(Z, 8, 12, 150, facetas=16))
    texto = nc.escrever(p)
    linhas = texto.splitlines()
    k = linhas.index("KA")
    # dois pontos do eixo, ângulo e raio, com dois decimais (norma, «Bloc Bended Parts»)
    assert [float(v) for v in linhas[k + 1].split()] == pytest.approx([p.dobras[0].x1, 0, p.dobras[0].x2, 150, p.dobras[0].angulo, p.dobras[0].raio])
    assert linhas[k + 2].startswith("   ") and len(linhas[k + 2].split()) == 6
    assert nc.ler(texto).dobras == p.dobras and p.dobras[0] in p.geometria[-1]
    plana = px.ChapaExata("CH1", 100, 60, 8.0, "A36", ((0, 0), (100, 0), (100, 60), (0, 60)))
    assert "KA" not in nc.escrever(cp.da_chapa("CH1", plana)[0]).splitlines()
    cnc_dxf.exportar(p, tmp_path / "a.dxf")
    ms = ezdxf.readfile(tmp_path / "a.dxf").modelspace()
    assert [(e.dxf.start.x, e.dxf.end.y) for e in ms.query('LINE[layer=="BEND"]')] == [(d.x1, 150) for d in p.dobras]
    assert sum("para cima, 90 graus" in t.dxf.text or "para baixo, 90 graus" in t.dxf.text for t in ms.query("TEXT")) == 2


# --- a lista ------------------------------------------------------------------------------------------------------------
# ajuda do Tekla Structures, «DSTV-Export: Berichtsvorlage DSTVExport_Attribute.rpt, TEIL-Zeile» e «Registerkarte DSTV-Stückliste»
DO_TEKLA = """H#HE300A#2000##H/4#1#S235JR###Träger######S#S#177.410#3.440#10###8###2.000#0.3#0.3
N#Z34pH_4.nc1
W#BL10#261#145#N/1016#1#S235JR###Rippe######S#S#2.967#0.079#11###0##
A#N/1016#2#H/4#1
N#Z34pN_1016.nc1"""


def test_registros_iguais_aos_da_ajuda_do_tekla():
    viga = lm.PecaDaLista("H/4", "HE300A", 2000, 0, "S235JR", 177.41, 3.44, 8, "Träger", "Z34pH_4.nc1")
    nervura = lm.PecaDaLista("N/1016", "BL10", 261, 145, "S235JR", 2.967, 0.079, 0, "Rippe", "Z34pN_1016.nc1")
    texto = lm.escrever([lm.ConjuntoDaLista("H/4", 1, viga, (2000, 300, 300), ((nervura, 2),))], "Obra #1", date(2018, 9, 18))
    linhas = texto.splitlines()
    assert linhas[:7] == ["0#_@", "1#", "2#Obra -1", "3#####", "4##", "5#", "9###Obra -1####18092018####"]

    def campos(linha):
        c = nc.simples(linha).split("#")
        if c[0] in "HW":
            c[19] = ""                                                           # a linha de produção, que é da oficina
        return [float(v) if v.replace(".", "", 1).isdigit() else v for v in c]
    assert [campos(x) for x in linhas[7:]] == [campos(x) for x in DO_TEKLA.splitlines()]


def test_mesma_peca_em_dois_conjuntos_tem_um_w_so():
    p = lm.PecaDaLista("PL1", "W310", 6000, 0, "A572", 300, 8)
    c = lm.PecaDaLista("CH1", "CH8", 100, 80, "A36", 0.5, 0.02)
    linhas = lm.escrever([lm.ConjuntoDaLista(m, 1, p, (6000, 100, 300), ((c, n),)) for m, n in (("PL1", 2), ("PL2", 4))]).splitlines()
    assert [x for x in linhas if x[0] in "WA"] == [next(x for x in linhas if x[0] == "W"), "A#CH1#2#PL1#1", "A#CH1#4#PL2#1"]


@pytest.fixture(scope="module")
def obra():
    from tools.bench.capturar_met21b import galpao
    return galpao()


def test_lista_da_obra_fecha_com_a_fabricacao(obra, tmp_path):
    """Pela lista, sozinha: o peso e as quantidades são os da fabricação, e cada N é um arquivo gravado."""
    from estructo.aco import fabricacao as fb
    from estructo.aplicacoes import exportar_cnc as ec
    p, e = obra
    f = fb.fabricacao(e, p.criterios)
    xs = ec.linhas(e, p.criterios, f)
    r = ec.gravar([x for x in xs if x.peca], tmp_path, (ec.NC, ec.LISTA), ordem="Galpão", todas=xs, quando=date(2026, 12, 25))
    assert r.arquivos[-1] == tmp_path / "Galpao.xsr" and r.fora_da_lista == []
    dados = r.arquivos[-1].read_bytes()
    assert dados.isascii() and dados.count(b"\n") == dados.count(b"\r\n")
    regs = [x.split("#") for x in dados.decode().splitlines()]
    h, w = ({x[4]: x for x in regs if x[0] == t} for t in "HW")
    lig = [x for x in regs if x[0] == "A"]
    massa = sum(float(x[17]) * int(x[5]) for x in h.values()) + sum(float(w[a[1]][17]) * int(a[2]) * int(h[a[3]][5]) for a in lig)
    de_eixo_a_eixo = sum(m.peca.peso * m.quantidade for m in f.marcas if m.peca.eixo_a_eixo)
    assert massa == pytest.approx(f.peso - de_eixo_a_eixo, rel=1e-4)
    quantas = {m: sum(int(a[2]) * int(h[a[3]][5]) for a in lig if a[1] == m) + (int(h[m][5]) if m in h else 0) for m in f.chapas.values()}
    assert quantas == {m: f.quantas[c] for c, m in f.chapas.items()}
    # o pilar pronto: do chão ao topo, com a chapa de base de 25 mm
    assert [float(v) for v in h["PL1"][-3:]] == [6.95, 0.39, 0.43] and int(h["PL1"][5]) == 4 and int(h["PL1"][22]) == 12
    gravados = {a.name for a in r.arquivos}
    assert {x[1] for x in regs if x[0] == "N"} == gravados - {"Galpao.xsr"}


def test_lista_completa_o_conjunto_da_peca_escolhida(obra, tmp_path):
    from estructo.aplicacoes import exportar_cnc as ec
    p, e = obra
    xs = ec.linhas(e, p.criterios)
    tp = [x for x in xs if x.marca == "TP1"]
    r = ec.gravar(tp, tmp_path, (ec.NC, ec.LISTA), ordem="", todas=xs)
    regs = [x.split("#") for x in r.arquivos[-1].read_text().splitlines()]
    assert r.arquivos[-1].name == "lista.xsr"
    # a viga vem na lista, mas sem N: o arquivo dela não foi gravado
    assert [(x[0], x[4]) for x in regs if x[0] in "HW"] == [("H", "VG2"), ("W", "TP1")] and [x[1] for x in regs if x[0] == "N"] == ["TP1.nc1"]
    # a peça de um conjunto da lista que não tem medida de fabricação é dita
    sem = [ec.Linha(**{**x.__dict__, "peca": None}) if x.marca == "ER1" else x for x in xs]
    cs, fora = ec.lista(sem, [x for x in sem if x.marca == "PL1"])
    assert fora == ["ER1"] and [q.marca for q, _n in cs[0].partes] == ["B1", "LT1"]


def test_dois_conjuntos_de_mesma_marca_nao_se_misturam(obra):
    """Dois detalhes lidos podem repetir a marca: 3 com uma chapa de 2 kg e 2 com ela e outra de 5 kg; a viga tem 100 kg."""
    from estructo.aplicacoes import exportar_cnc as ec

    def linha(marca, chapa, massa, lugares):
        peca = nc.PecaCNC(marca, "A36", "" if chapa else "W 310 × 38,7", "B" if chapa else "I", 200.0, (100.0, 10.0, 0.0, 0.0, 0.0), 0.0, 0.0)
        return ec.Linha(marca, chapa, "", "A36", sum(d.conjuntos * d.n for d in lugares), peca, massa=massa, lugares=lugares)
    um, dois = ec.NoConjunto("VG1", 3, numero=0), ec.NoConjunto("VG1", 2, numero=1)
    xs = [linha("P1", False, 100.0, [replace(um, principal=True), replace(dois, principal=True)]), linha("CH1", True, 2.0, [um, dois]), linha("CH2", True, 5.0, [dois])]
    conjuntos, fora = ec.lista(xs, xs)
    assert not fora
    assert [(c.marca, c.quantidade, [(p.marca, n) for p, n in c.partes]) for c in conjuntos] == [("VG1", 3, [("CH1", 1)]), ("VG1-B", 2, [("CH1", 1), ("CH2", 1)])]
    assert sum(c.quantidade * (c.principal.massa + sum(p.massa * n for p, n in c.partes)) for c in conjuntos) == pytest.approx(3 * 102 + 2 * 107)


def test_janela_grava_a_lista_e_desenha_as_dobras(obra, tmp_path):
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.janelas.exportar_cnc import JanelaExportarCNC
    p, e = obra
    j = JanelaExportarCNC(p, e, str(tmp_path), marcas=["VG2"])
    j.nc.setChecked(False)
    j.dxf.setChecked(False)
    assert j.botao.isEnabled() and "1 arquivo" in j.contagem.text()
    assert [a.suffix for a in j.exportar().arquivos] == [".xsr"]
    plana = _nc(_parte(Z, 8, 12, 150, facetas=16))
    j.faces.mostrar(plana)
    assert j.faces._dobras().count("90° para") == 2 and "raio 12" in j.faces._dobras()
    com = j.faces.grab().toImage()
    plana.dobras = []
    j.faces.mostrar(plana)
    assert com != j.faces.grab().toImage()
    app.processEvents()
    j.close()
