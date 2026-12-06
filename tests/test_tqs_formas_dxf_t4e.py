"""T.4e: faces e pontas das vigas da planta do Estructo × a camada VIGAS da fôrma do TQS (`FOR<nnnn>.DXF`).

A camada VIGAS do TQS tem as faces das vigas como polilinhas de 2 pontos, interrompidas nos pilares (FOR0014 do
CalcPunc, 64 polilinhas). A conferência cobre cada linha de um lado com as linhas paralelas do outro, a até 1 mm
(tolerância provisória D-798), nos dois sentidos; o trecho que sobra é a diferença, com o comprimento. Trecho dentro ou
sobre a face de um pilar não conta (o TQS desenha o pilar por cima).

Caso: o da grelha do pavimento (P1 a P4 20 × 20 nos cantos de 4,00 × 2,50; V1 a V4 20/50). As faces que o Estructo
desenha (conferidas à mão no caso): V1 em y = ±10 cm de x = 10 a 390 (entre as faces de P1 e P2) e as testas em
x = 10 e x = 390, sobre as faces dos pilares; V2 em y = 240 e 260; V3 em x = ±10 de y = 10 a 240; V4 em x = 390 e 410.

Oráculos (contas à mão):
- fôrma do TQS com as mesmas oito faces: nenhuma diferença;
- face de baixo da V1 no TQS só até x = 387: sobram 390 − 387 = 3,0 cm só no Estructo, na V1 (a ponta que termina antes
  da do TQS é o mesmo caso, visto do outro lado);
- face de baixo da V1 no TQS até x = 396: os 6 cm de 390 a 396 caem dentro do P2 (390 a 410): nenhuma diferença;
- linha do TQS em y = 30, de x = 100 a 106, que o Estructo não tem: 6,0 cm só no TQS, da viga mais próxima (V1, a
  20 cm; a V3 está a 90 cm);
- face deslocada 2 mm (y = −10,2): os 380 cm aparecem dos dois lados (3,8 m só no Estructo e 3,8 m só no TQS);
  deslocada 0,5 mm, dentro da tolerância: nenhuma diferença.
"""
import ezdxf
from test_grelha_pavimento import _caso

from estructo.tqs import formas_dxf as fd

FACES = {
    "V1": [((10, -10), (390, -10)), ((10, 10), (390, 10))],
    "V2": [((10, 240), (390, 240)), ((10, 260), (390, 260))],
    "V3": [((-10, 10), (-10, 240)), ((10, 10), (10, 240))],
    "V4": [((390, 10), (390, 240)), ((410, 10), (410, 240))],
}


def _dxf(tmp_path, troca=None, extra=()):
    """Fôrma do TQS só com a camada VIGAS (cm). `troca`: a face de baixo da V1 no lugar da original."""
    d = ezdxf.new()
    m = d.modelspace()
    for nome, faces in FACES.items():
        for k, (a, b) in enumerate(faces):
            if nome == "V1" and k == 0 and troca is not None:
                a, b = troca
            m.add_polyline2d([a, b], dxfattribs={"layer": "VIGAS"})
    for a, b in extra:
        m.add_polyline2d([a, b], dxfattribs={"layer": "VIGAS"})
    caminho = tmp_path / "FOR0001.DXF"
    d.saveas(caminho)
    return caminho


def _faces(tmp_path, **kw):
    _proj, ed, cob, _laje = _caso()
    conf = fd.conferir(ed, cob.id, fd.ler_formas(_dxf(tmp_path, **kw)))
    return conf, [x for x in conf.diferencas if "face da viga" in x.mensagem]


def test_faces_iguais_nao_tem_diferenca(tmp_path):
    conf, difs = _faces(tmp_path)
    assert difs == []
    assert conf.conferidos["faces de vigas"] == 4


def test_le_so_as_faces_da_camada_vigas(tmp_path):
    f = fd.ler_formas(_dxf(tmp_path))
    assert len(f.faces_vigas) == 8
    assert ((0.1, -0.1), (3.9, -0.1)) in f.faces_vigas


def test_face_do_tqs_mais_curta_sobra_no_estructo(tmp_path):
    _conf, difs = _faces(tmp_path, troca=((10, -10), (387, -10)))
    assert len(difs) == 1, [d.mensagem for d in difs]
    d = difs[0]
    assert d.elemento == "V1"
    assert d.mensagem.startswith("V1: 3.0 cm de face da viga só no Estructo")
    assert abs(d.posicao[0] - 3.885) < 1e-6 and abs(d.posicao[1] + 0.10) < 1e-6


def test_trecho_dentro_do_pilar_nao_conta(tmp_path):
    _conf, difs = _faces(tmp_path, troca=((10, -10), (396, -10)))
    assert difs == []


def test_linha_so_no_tqs_vai_para_a_viga_mais_proxima(tmp_path):
    _conf, difs = _faces(tmp_path, extra=(((100, 30), (106, 30)),))
    assert len(difs) == 1, [d.mensagem for d in difs]
    assert difs[0].elemento == "V1"
    assert difs[0].mensagem.startswith("V1: 6.0 cm de face da viga só no TQS")


def test_face_deslocada_alem_da_tolerancia(tmp_path):
    _conf, difs = _faces(tmp_path, troca=((10, -10.2), (390, -10.2)))
    msgs = sorted(d.mensagem[:40] for d in difs)
    assert msgs == ["V1: 380.0 cm de face da viga só no Estru", "V1: 380.0 cm de face da viga só no TQS, "], msgs
    _conf, difs = _faces(tmp_path, troca=((10, -10.05), (390, -10.05)))
    assert difs == []


def test_forma_sem_camada_vigas_nao_confere_faces(tmp_path):
    d = ezdxf.new()
    caminho = tmp_path / "FOR0002.DXF"
    d.saveas(caminho)
    _proj, ed, cob, _laje = _caso()
    conf = fd.conferir(ed, cob.id, fd.ler_formas(caminho))
    assert conf.conferidos["faces de vigas"] == 0
    assert not [x for x in conf.diferencas if "face da viga" in x.mensagem]


# ------------------------------------------------------------------------------------------- bordas livres das lajes
# Caso à mão (m): V1 de 20 cm entre P1 e P2 (20 × 20, centros em x = 0 e x = 4), eixo em y = 0, e a laje L1 em balanço
# para baixo, de y = 0 a y = −1,5. A borda de cima da L1 fica sob a V1 e os pilares (escondida); as livres são a de
# baixo (4,00 m), e as dos lados de y = −0,10 (face do pilar) a −1,5 (1,40 m cada). O TQS desenha essas três na
# camada 237. Uma L2 do lado (x = 4 a 6, sem viga entre as duas) divide com a L1 o lado x = 4 abaixo do P2, que o TQS
# não desenha.
from estructo.planta import Figura  # noqa: E402

P1 = ((-0.1, -0.1), (0.1, -0.1), (0.1, 0.1), (-0.1, 0.1))
P2 = ((3.9, -0.1), (4.1, -0.1), (4.1, 0.1), (3.9, 0.1))
V1 = ((0.1, -0.1), (3.9, -0.1), (3.9, 0.1), (0.1, 0.1))
L1 = ((0.0, 0.0), (0.0, -1.5), (4.0, -1.5), (4.0, 0.0))
L2 = ((4.0, 0.0), (4.0, -1.5), (6.0, -1.5), (6.0, 0.0))
BORDAS = [((0.0, -0.1), (0.0, -1.5)), ((0.0, -1.5), (4.0, -1.5)), ((4.0, -1.5), (4.0, -0.1))]


def _figs(com_l2=False):
    figs = [Figura("p1", "Pilar", "P1", (P1,)), Figura("p2", "Pilar", "P2", (P2,)), Figura("v1", "Viga", "V1", (V1,)),
            Figura("l1", "Laje", "L1", (L1,))]
    return figs + ([Figura("l2", "Laje", "L2", (L2,))] if com_l2 else [])


def _bordas(bordas, com_l2=False):
    formas = fd.FormasTQS((), (), linhas=tuple(bordas), bordas=tuple(bordas))
    saida = []
    n = fd._bordas_das_lajes(_figs(com_l2), formas, fd.TOLERANCIA_M, {}, saida)
    return n, [d.mensagem for d in saida]


def test_bordas_livres_iguais():
    assert _bordas(BORDAS) == (1, [])


def test_borda_do_tqs_mais_curta():
    n, msgs = _bordas([BORDAS[0], ((0.0, -1.5), (3.95, -1.5)), BORDAS[2]])
    assert msgs and all(m.startswith("L1: 5.0 cm de borda livre de laje só no Estructo") for m in msgs), msgs
    assert len(msgs) == 1


def test_borda_so_no_tqs():
    _n, msgs = _bordas(BORDAS + [((1.0, -3.0), (2.0, -3.0))])
    assert len(msgs) == 1 and msgs[0].startswith("L1: 100.0 cm de borda livre de laje só no TQS"), msgs


def test_divisa_entre_lajes_sem_viga_nao_conta():
    # L1 e L2: o lado x = 4 de −0,10 a −1,5 é a divisa (sem linha no TQS); as livres passam a ser a de baixo das duas
    # (0 a 6), os lados x = 0 e x = 6 e o lado de cima da L2 além do P2 (sem viga, de x = 4,1 a 6)
    bordas = [BORDAS[0], ((0.0, -1.5), (6.0, -1.5)), ((6.0, -1.5), (6.0, 0.0)), ((4.1, 0.0), (6.0, 0.0))]
    n, msgs = _bordas(bordas, com_l2=True)
    assert n == 2
    assert msgs == [], msgs


def test_viga_desenhada_em_dois_contornos_esconde_a_borda_inteira():
    # Guilherme-Anna (FOR0004): a planta parte a viga nos encontros (um contorno por pedaço). A borda de cima da L1
    # (y = 0, de 0,10 a 3,90) fica sob os dois pedaços da V1 (0,10 a 1,50 e 1,50 a 3,90): nada a conferir ali. Só com o
    # primeiro contorno, sobrariam 240 cm «só no Estructo».
    meia_a = ((0.1, -0.1), (1.5, -0.1), (1.5, 0.1), (0.1, 0.1))
    meia_b = ((1.5, -0.1), (3.9, -0.1), (3.9, 0.1), (1.5, 0.1))
    figs = [Figura("p1", "Pilar", "P1", (P1,)), Figura("p2", "Pilar", "P2", (P2,)),
            Figura("v1", "Viga", "V1", (meia_a, meia_b)), Figura("l1", "Laje", "L1", (L1,))]
    formas = fd.FormasTQS((), (), linhas=tuple(BORDAS), bordas=tuple(BORDAS))
    saida = []
    assert fd._bordas_das_lajes(figs, formas, fd.TOLERANCIA_M, {}, saida) == 1
    assert saida == [], [d.mensagem for d in saida]


def test_face_tracejada_da_viga_invertida_contra_o_nivel_201(tmp_path):
    # T.10f (Ronaldo 03-COBERTURA, FOR0005.DWG; Eng. Rodrigo 06/12/2026): a face de dentro da platibanda rente ao
    # fundo da laje sai tracejada no nível 201 do TQS. Caso à mão: viga de y = 0 a 10 cm em x 0–400 cm; face de fora
    # (y = 0) na VIGAS, a de dentro (y = 10) no 201. Estructo com a de dentro em `arestas_ocultas`: nada a apontar. Sem
    # ela no Estructo: 400,0 cm de face tracejada só no TQS. Com o 201 do TQS só até x = 300: 100,0 cm só no Estructo.
    from types import SimpleNamespace

    d = ezdxf.new()
    m = d.modelspace()
    m.add_polyline2d([(0, 0), (400, 0)], dxfattribs={"layer": "VIGAS"})
    m.add_line((0, 10), (400, 10), dxfattribs={"layer": "201"})
    d.saveas(tmp_path / "FOR0005.DXF")
    formas = fd.ler_formas(tmp_path / "FOR0005.DXF")
    assert formas.faces_ocultas == (((0.0, 0.10), (4.0, 0.10)),)
    assert formas.faces_vigas == (((0.0, 0.0), (4.0, 0.0)),)

    def viga(ocultas):
        return SimpleNamespace(tipo="Viga", nome="V301", contornos=[((0, 0), (4, 0), (4, 0.10), (0, 0.10))],
                               arestas=(((0.0, 0.0), (4.0, 0.0)),), arestas_ocultas=ocultas)

    def difs(fig, f=formas):
        saida = []
        fd._faces_das_vigas([fig], f, fd.TOLERANCIA_M, {}, saida)
        return [x.mensagem.split(" (de ")[0] for x in saida]

    assert difs(viga((((4.0, 0.10), (0.0, 0.10)),))) == []
    assert difs(viga(())) == ["V301: 400.0 cm de face tracejada (viga invertida) só no TQS, sem a linha no Estructo"]
    curta = fd.FormasTQS((), (), faces_vigas=formas.faces_vigas, faces_ocultas=(((0.0, 0.10), (3.0, 0.10)),))
    assert difs(viga((((4.0, 0.10), (0.0, 0.10)),)), curta) == [
        "V301: 100.0 cm de face tracejada (viga invertida) só no Estructo, sem a linha no TQS"]


def test_nota_da_forma_anterior_ao_ldf(tmp_path):
    # T.10f (Ronaldo 02-SUPERIOR): FOR0004.DWG gravado 5 h antes do LDF (VP101 50/30 na fôrma, 100/30 no modelo). Fôrma
    # 5 h mais velha: a nota sai, com o nome dos dois arquivos; 5 min mais velha (mesma rodada): nada; sem LDF: nada.
    import os
    forma, ldf = tmp_path / "FOR0004.DWG", tmp_path / "02-SUPERIOR.LDF"
    forma.write_bytes(b"x")
    ldf.write_bytes(b"x")
    t = 1_800_000_000.0
    os.utime(ldf, (t, t))
    os.utime(forma, (t - 5 * 3600, t - 5 * 3600))
    nota = fd.nota_forma_anterior(forma, ldf)
    assert nota.startswith("FOR0004.DWG (") and "é anterior ao 02-SUPERIOR.LDF (" in nota
    os.utime(forma, (t - 300, t - 300))
    assert fd.nota_forma_anterior(forma, ldf) == ""
    assert fd.nota_forma_anterior(forma, None) == ""


def test_face_junto_a_laje_rebaixada_no_nivel_101(tmp_path):
    # T.10f (Yara 02-COBERTURA): a face da V118 junto à L107 rebaixada vem no nível 101 do TQS. Caso à mão: viga de
    # y = 0 a 14 cm em x 0–400 cm, face de baixo na VIGAS, a de cima (y = 14) no 101: nada a apontar. Sem o 101: 400,0 cm
    # só no Estructo. Um 101 do TQS sem face no Estructo não vira diferença (o 101 é só referência).
    from types import SimpleNamespace

    def ler(com_101, extra_101=()):
        d = ezdxf.new()
        m = d.modelspace()
        m.add_polyline2d([(0, 0), (400, 0)], dxfattribs={"layer": "VIGAS"})
        if com_101:
            m.add_polyline2d([(400, 14), (0, 14)], dxfattribs={"layer": "101"})
        for a, b in extra_101:
            m.add_line(a, b, dxfattribs={"layer": "101"})
        d.saveas(tmp_path / "FOR0004.DXF")
        return fd.ler_formas(tmp_path / "FOR0004.DXF")

    viga = SimpleNamespace(tipo="Viga", nome="V118", contornos=[((0, 0), (4, 0), (4, 0.14), (0, 0.14))],
                           arestas=(((0.0, 0.0), (4.0, 0.0)), ((4.0, 0.14), (0.0, 0.14))), arestas_ocultas=())

    def difs(formas):
        saida = []
        fd._faces_das_vigas([viga], formas, fd.TOLERANCIA_M, {}, saida)
        return [x.mensagem.split(" (de ")[0] for x in saida]

    assert difs(ler(True)) == []
    assert difs(ler(False)) == ["V118: 400.0 cm de face da viga só no Estructo, sem a linha no TQS"]
    assert difs(ler(True, [((0, 300), (400, 300))])) == []
