"""T.4b e T.4c: a planta de fôrmas do Estructo × o `FOR<nnnn>.DXF` do TQS, agora com lajes (NOMELAJE, DIMLAJE),
sapatas (SAPATAS e o título na camada «73»), eixos (EIXOS, TITEIXOS) e cotas (COTAS).

Formato das camadas conferido em duas fôrmas reais do TQS V22 que não vão ao repositório: FOR0014 de uma obra do CalcPunc
(lajes: «L1» e, 20,4 cm abaixo, «h=14») e FOR0002 do Guilherme-Anna (sapatas, eixos e as 39 cotas: linha de cota,
traços, o TEXT do valor com a rotação da medida e dois LINE de comprimento zero, os pontos medidos). As fôrmas dos
testes são escritas à mão com esse formato.

Oráculos (cálculo à mão, em cm):
- pilares 20 × 20 nos cantos de 400 × 250 (caso da grelha do pavimento): a face direita do P1 em x = 10 e a esquerda
  do P2 em x = 390 → cota 380; com o P2 do Estructo 3 cm à direita, a face vai a 393 → «380 no TQS × 383,0 no
  Estructo»;
- eixos A (y = 0) e B (y = 250) → cota 250 por fora da planta (x = −50); com os eixos do Estructo em 0 e 252 → «250 no
  TQS × 252,0»;
- sapata S1 do Guilherme-Anna (DIMSAP.LST: base 100 × 105, colar 50 × 50 em volta do pilar ø40, folga 5): 4 arestas da
  base, 4 do colar e 4 quinas; a base 5 cm mais larga à direita tira 5 das 12 (a de baixo, a da direita, a de cima e as
  duas quinas da direita);
- S7 do Guilherme-Anna: o LDF diz «PX» 12 para um pilar 19/30 e colar 29/40; a fôrma do TQS desenha o colar 29 × 40,
  isto é, a folga é (29 − 19)/2 = (40 − 30)/2 = 5 cm, não (29 − 12)/2 = 8,5.
"""
import ezdxf
import pytest
from test_grelha_pavimento import _caso

from estructo.modelo import elementos as el
from estructo.tqs import formas_dxf as fd
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

PILARES = {"P1": (0.0, 0.0), "P2": (400.0, 0.0), "P3": (400.0, 250.0), "P4": (0.0, 250.0)}


def _cota(m, texto, a, b, rotacao=0.0, ponto_texto=None):
    """Uma cota como o TQS escreve: linha, o TEXT do valor e os dois pontos medidos (LINE de comprimento zero)."""
    m.add_line(a, b, dxfattribs={"layer": "COTAS"})
    pt = ponto_texto or ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 3)
    m.add_text(texto, dxfattribs={"layer": "COTAS", "insert": pt, "rotation": rotacao})
    m.add_line(a, a, dxfattribs={"layer": "COTAS"})
    m.add_line(b, b, dxfattribs={"layer": "COTAS"})


def _forma(tmp_path, laje=("L1", "h=12"), mais=None):
    d = ezdxf.new()
    m = d.modelspace()
    for nome, (x, y) in PILARES.items():
        m.add_polyline2d([(x - 10, y - 10), (x + 10, y - 10), (x + 10, y + 10), (x - 10, y + 10)], close=True,
                         dxfattribs={"layer": "PILMOR"})
        m.add_text(nome, dxfattribs={"layer": "NOMEPIL", "insert": (x + 20, y - 20)})
        m.add_text("20/20", dxfattribs={"layer": "DIMPIL", "insert": (x + 20, y - 38)})
    if laje:
        m.add_text(laje[0], dxfattribs={"layer": "NOMELAJE", "insert": (200, 125)})
        m.add_text(laje[1], dxfattribs={"layer": "DIMLAJE", "insert": (200, 104.6)})
    if mais:
        mais(m)
    caminho = tmp_path / "FOR0001.DXF"
    d.saveas(caminho)
    return caminho


def _conferir(tmp_path, ed, cob, **kw):
    return fd.conferir(ed, cob.id, fd.ler_formas(_forma(tmp_path, **kw)))


def _mensagens(conf):
    return [x.mensagem for x in conf.diferencas]


# --- lajes -----------------------------------------------------------------------------------------------------------
def test_laje_confere(tmp_path):
    _proj, ed, cob, _laje = _caso(vigas=())
    conf = _conferir(tmp_path, ed, cob)
    assert _mensagens(conf) == []
    assert conf.conferidos["lajes"] == 1 and conf.conferidos["pilares"] == 4


def test_espessura_da_laje_diferente(tmp_path):
    _proj, ed, cob, _laje = _caso(vigas=())
    assert _mensagens(_conferir(tmp_path, ed, cob, laje=("L1", "h=10"))) == [
        "L1: espessura h=12 no Estructo × h=10 no TQS"]


def test_laje_com_outro_nome(tmp_path):
    """«L2» dentro da L1: laje do TQS que o Estructo não tem, e a L1 sem nome na fôrma do TQS."""
    _proj, ed, cob, _laje = _caso(vigas=())
    assert _mensagens(_conferir(tmp_path, ed, cob, laje=("L2", "h=12"))) == [
        "L2: laje da fôrma do TQS que não está na planta do Estructo", "L1: laje sem nome na fôrma do TQS"]


def test_nome_da_laje_dentro_de_outra(tmp_path):
    """Duas lajes no Estructo (L1 e L2 lado a lado); o nome «L2» do TQS cai dentro da L1."""
    _proj, ed, cob, laje = _caso(vigas=())
    laje.contorno = [(0.0, 0.0), (2.5, 0.0), (2.5, 2.5), (0.0, 2.5)]
    cob.lajes.append(el.Laje("L2", contorno=[(2.5, 0.0), (4.0, 0.0), (4.0, 2.5), (2.5, 2.5)], espessura=0.12))

    def nomes(m):
        m.add_text("L2", dxfattribs={"layer": "NOMELAJE", "insert": (100, 200)})

    conf = _conferir(tmp_path, ed, cob, laje=None, mais=nomes)
    assert _mensagens(conf) == ["L2: o nome da fôrma do TQS cai dentro da L1 do Estructo",
                                "L1: laje sem nome na fôrma do TQS"]


def test_titulo_do_ldf_vale_para_laje_e_pilar(tmp_path):
    """No LDF, `L8001 'E1'` e `P901 'PB1'`: a fôrma do TQS escreve o título, não o número."""
    _proj, ed, cob, _laje = _caso(vigas=())
    titulos = {"L1": "E1", "P1": "PB1"}

    def trocar(m):
        for e in list(m):
            if e.dxftype() == "TEXT" and e.dxf.text in ("L1", "P1"):
                e.dxf.text = {"L1": "E1", "P1": "PB1"}[e.dxf.text]

    conf = fd.conferir(ed, cob.id, fd.ler_formas(_forma(tmp_path, mais=trocar)), titulos=titulos)
    assert _mensagens(conf) == []


# --- cotas -----------------------------------------------------------------------------------------------------------
def test_le_as_cotas_e_os_eixos(tmp_path):
    def mais(m):
        _cota(m, "380", (10, -5), (390, -5))
        _cota(m, "999", (10, -30), (390, -30))                  # o valor escrito não é a medida: não é usada
        m.add_line((-100, 0), (500, 0), dxfattribs={"layer": "EIXOS"})
        m.add_text("A", dxfattribs={"layer": "TITEIXOS", "insert": (-150, -10)})

    f = fd.ler_formas(_forma(tmp_path, mais=mais))
    (c,) = f.cotas
    assert (c.texto, c.valor, c.a, c.b) == ("380", pytest.approx(3.80), (0.10, -0.05), (3.90, -0.05))
    assert c.direcao == pytest.approx((1.0, 0.0))
    assert f.cotas_ilegiveis == ("999",)
    assert f.eixos == (("A", ((-1.0, 0.0), (5.0, 0.0))),)


def test_cota_entre_faces_de_pilar(tmp_path):
    _proj, ed, cob, _laje = _caso(vigas=())

    def mais(m):
        _cota(m, "380", (10, -5), (390, -5))
        _cota(m, "400", (0, 0), (400, 0), ponto_texto=(200, -60))       # centro a centro (ponto de inserção)

    conf = _conferir(tmp_path, ed, cob, mais=mais)
    assert _mensagens(conf) == [] and conf.conferidos["cotas"] == 2
    p2 = next(p for p in ed.pilares if p.nome == "P2")
    p2.x += 0.03
    msgs = _mensagens(_conferir(tmp_path, ed, cob, mais=mais))
    # a cota 400 continua certa: o canto da L1 do Estructo segue em x = 400, y = 0 (o ponto medido)
    assert msgs == ["P2: contorno do Estructo difere do da fôrma do TQS em até 3.0 cm (centro a 3.0 cm; tolerância "
                    "provisória 1 mm)",
                    "cota 380 no TQS × 383.0 no Estructo (ponto medido sem face nem eixo do Estructo em (3.90; -0.05) m; "
                    "mais perto: pilar P2)"]


def _eixos(m):
    m.add_line((-100, 0), (500, 0), dxfattribs={"layer": "EIXOS"})
    m.add_text("A", dxfattribs={"layer": "TITEIXOS", "insert": (-150, -10)})
    m.add_line((-100, 250), (500, 250), dxfattribs={"layer": "EIXOS"})
    m.add_text("B", dxfattribs={"layer": "TITEIXOS", "insert": (-150, 240)})
    _cota(m, "250", (-50, 0), (-50, 250), rotacao=90.0, ponto_texto=(-53, 125))


def test_cota_entre_eixos_do_tqs_sem_eixos_no_estructo(tmp_path):
    _proj, ed, cob, _laje = _caso(vigas=())
    conf = _conferir(tmp_path, ed, cob, mais=_eixos)
    assert _mensagens(conf) == []
    assert conf.notas == ["o edifício do Estructo não tem eixos de locação: as cotas foram conferidas também contra os "
                          "2 eixos da fôrma do TQS (1 cota(s) só entre eixos do TQS, fora da contagem de "
                          "conferidas)"]
    assert conf.conferidos["cotas"] == 0


def test_cota_entre_eixos_do_estructo(tmp_path):
    _proj, ed, cob, _laje = _caso(vigas=())
    ed.eixos = [el.Eixo("A", pontos=[(-1.0, 0.0), (5.0, 0.0)]), el.Eixo("B", pontos=[(-1.0, 2.52), (5.0, 2.52)])]
    conf = _conferir(tmp_path, ed, cob, mais=_eixos)
    assert _mensagens(conf) == ["cota 250 no TQS × 252.0 no Estructo (ponto medido sem face nem eixo do Estructo em "
                                "(-0.50; 2.50) m; mais perto: eixo B)"]
    assert conf.notas == []


def test_cota_de_ponto_que_a_forma_do_tqs_nao_desenha(tmp_path):
    """Como três cotas do FOR0002: um ponto onde a própria fôrma do TQS não tem elemento nem eixo. Fica na nota, não é
    diferença, e não conta como conferida."""
    _proj, ed, cob, _laje = _caso(vigas=())

    def mais(m):
        _cota(m, "123", (10, -5), (133, -5))

    conf = _conferir(tmp_path, ed, cob, mais=mais)
    assert _mensagens(conf) == [] and conf.conferidos["cotas"] == 0
    assert conf.notas[0].startswith("1 cota(s) da fôrma do TQS medem de um ponto sem elemento nem eixo")


def test_cota_ate_a_face_de_viga_deslocada(tmp_path):
    """Revisor (29/11/2026): cota 380 da face interna da V3 (x = 10) à da V4 (x = 390), a meia altura (y = 125), com as
    faces das vigas na camada VIGAS. Com a V4 do Estructo 3 cm à direita, a face vai a 393 → «380 × 383,0»; antes a
    cota caía nas notas como se o TQS não desenhasse o ponto."""
    _proj, ed, cob, _laje = _caso(vigas=("V3", "V4"))

    def mais(m):
        for x in (-10, 10, 390, 410):
            m.add_line((x, 10), (x, 240), dxfattribs={"layer": "VIGAS"})
        for y in (0, 250):          # T.4e: sem V1 e V2, os lados de cima e de baixo da L1 são bordas livres (237)
            m.add_line((10, y), (390, y), dxfattribs={"layer": "237"})
        _cota(m, "380", (10, 125), (390, 125))
        m.add_text("V3", dxfattribs={"layer": "NOMEVIGA", "insert": (15, 125)})
        m.add_text("V4", dxfattribs={"layer": "NOMEVIGA", "insert": (415, 125)})

    conf = _conferir(tmp_path, ed, cob, mais=mais)
    assert _mensagens(conf) == [] and conf.conferidos["cotas"] == 1
    v4 = next(v for v in cob.vigas if v.nome == "V4")
    v4.pontos = [(x + 0.03, y) for x, y in v4.pontos]
    msgs = _mensagens(_conferir(tmp_path, ed, cob, mais=mais))
    assert any(m.startswith("cota 380 no TQS × 383.0 no Estructo") for m in msgs), msgs


# --- sapatas ---------------------------------------------------------------------------------------------------------
S1 = "FUNDACAO 0 1 40.0 40.0 1 100.00 105.00 50.00 50.00 0.00 0.00 40.00 30.00 30.00 0.000 1.230 0.375"
S7 = "FUNDACAO 0 0 12.0 30.0 1 90.00 120.00 29.00 40.00 0.00 0.00 40.00 30.00 30.00 0.000 1.26 0.376"
BASE = f"""GEOMETRIA
 1 0.0, 0.0
 2 500.0, 0.0
  P1 1 NAS AP8001
  P8001 'S1' 1 FUNDACAO RP1
  P7 2 NAS AP8007
  P8007 'S7' 2 FUNDACAO RP7
FIM
DIMENSOES
  P1 C 40.000 BASE -0.000000,0.000000 HFUN 40.000
  P8001 R 50.000/50.000 BASE 25.000000,25.000000 EMCONTSOL {S1}
  P7 R 19.000/30.000 BASE 9.500000,15.000000 HFUN 40.000
  P8007 R 29.000/40.000 BASE 14.500000,20.000000 EMCONTSOL {S7}
FIM
"""
TOPO = """GEOMETRIA
 1 0.0, 0.0
 2 500.0, 0.0
  P1 1 MOR
  P7 2 MOR
FIM
DIMENSOES
  P1 C 40.000 BASE -0.000000,0.000000
  P7 R 19.000/30.000 BASE 9.500000,15.000000
FIM
"""


def _sapatas():
    plantas = [PlantaTQS("Fundacao", "Fundação", 0.0, 3.0, ler_ldf(BASE, 9.80665)),
               PlantaTQS("Terreo", "Tipo", 3.0, 3.0, ler_ldf(TOPO, 9.80665))]
    e, _avisos = edificio_de_ldf("T", plantas, 25.0)
    return e, e.pavimentos[0]


def _desenhar_sapata(m, cx, cy, bx, by, colar, nome, direita_a_mais=0.0):
    """A sapata como no FOR0002: as 4 arestas da base e as 4 quinas em polilinhas de 2 pontos, o colar fechado."""
    x0, x1, y0, y1 = cx - bx / 2, cx + bx / 2 + direita_a_mais, cy - by / 2, cy + by / 2
    base = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    u0, u1, v0, v1 = cx - colar[0] / 2, cx + colar[0] / 2, cy - colar[1] / 2, cy + colar[1] / 2
    topo = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    for k in range(4):
        m.add_polyline2d([base[k], base[(k + 1) % 4]], dxfattribs={"layer": "SAPATAS"})
        m.add_polyline2d([topo[k], base[k]], dxfattribs={"layer": "SAPATAS"})
    m.add_polyline2d(topo + [topo[0]], dxfattribs={"layer": "SAPATAS"})
    m.add_text(nome, dxfattribs={"layer": "73", "insert": (x1 + 5, y1 + 5)})


def _forma_sapatas(tmp_path, nome_s1="S1", direita_a_mais=0.0):
    d = ezdxf.new()
    m = d.modelspace()
    m.add_circle((0, 0), 20, dxfattribs={"layer": "PILNASC"})          # P1 ø40, nasce na sapata
    m.add_polyline2d([(490.5, -15), (509.5, -15), (509.5, 15), (490.5, 15)], close=True,
                     dxfattribs={"layer": "PILNASC"})                       # P7 19/30
    _desenhar_sapata(m, 0, 0, 100, 105, (50, 50), nome_s1, direita_a_mais)
    _desenhar_sapata(m, 500, 0, 90, 120, (29, 40), "S7")
    caminho = tmp_path / "FOR0001.DXF"
    d.saveas(caminho)
    return fd.ler_formas(caminho)


def test_folga_do_colar_pela_secao_real_do_pilar():
    e, pav = _sapatas()
    s1, s7 = (next(s for s in pav.sapatas if s.nome == n) for n in ("S1", "S7"))
    assert s1.folga == pytest.approx(0.05) and s7.folga == pytest.approx(0.05)


def test_sapatas_conferem(tmp_path):
    e, pav = _sapatas()
    conf = fd.conferir(e, pav.id, _forma_sapatas(tmp_path))
    assert _mensagens(conf) == [] and conf.conferidos["sapatas"] == 2


def test_sapata_mais_larga_e_titulo_trocado(tmp_path):
    e, pav = _sapatas()
    conf = fd.conferir(e, pav.id, _forma_sapatas(tmp_path, nome_s1="S2", direita_a_mais=5.0))
    assert _mensagens(conf) == [
        "S1: 5 de 12 aresta(s) da sapata do Estructo fora da fôrma do TQS (a mais próxima a 5.0 cm); tolerância "
        "provisória 1 mm",
        "S1: título S2 na fôrma do TQS"]


def test_sapata_do_tqs_sem_sapata_no_estructo(tmp_path):
    e, pav = _sapatas()
    pav.sapatas = [s for s in pav.sapatas if s.nome != "S7"]
    msgs = _mensagens(fd.conferir(e, pav.id, _forma_sapatas(tmp_path)))
    assert msgs == ["12 linha(s) de sapata na fôrma do TQS sem sapata do Estructo, em (5.00; 0.00) m",
                    "S7: sapata da fôrma do TQS que não está na planta do Estructo"]


# --- a pasta do edifício ---------------------------------------------------------------------------------------------
def test_conferir_edificio_pela_pasta(tmp_path):
    e, pav = _sapatas()
    for nome in ("Fundacao", "Terreo"):
        (tmp_path / nome).mkdir()
    (tmp_path / "Fundacao" / "FUNDACAO.LDF").write_text(BASE)
    import shutil
    origem = tmp_path / "origem"
    origem.mkdir()
    _forma_sapatas(origem)
    shutil.copy(origem / "FOR0001.DXF", tmp_path / "Fundacao" / "FOR0001.DXF")
    plantas, avisos = fd.conferir_edificio(e, tmp_path)
    assert [(p.planta, p.arquivo, p.erro[:9]) for p in plantas] == [("Fundacao", "FOR0001.DXF", ""),
                                                                   ("Terreo", "", "sem FOR<n")]
    assert plantas[0].conferencia.diferencas == [] and avisos == []


# --- T.4d: o comando e a janela --------------------------------------------------------------------------------------
def _pasta_com_forma(tmp_path, direita_a_mais=0.0):
    for nome in ("Fundacao", "Terreo"):
        (tmp_path / nome).mkdir()
    (tmp_path / "Fundacao" / "FUNDACAO.LDF").write_text(BASE)
    origem = tmp_path / "origem"
    origem.mkdir()
    _forma_sapatas(origem, direita_a_mais=direita_a_mais)
    (tmp_path / "Fundacao" / "FOR0001.DXF").write_bytes((origem / "FOR0001.DXF").read_bytes())
    return tmp_path


def test_comando_conferir_a_forma(qtbot, tmp_path):
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal, configuracoes_do_usuario
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    cm_ = janela.comandos_modelador
    abertas = []

    def sem_bloquear(conferir, pasta, ir_para):
        from estructo_ui.janelas.conferir_forma_tqs import JanelaConferirForma
        j = JanelaConferirForma(conferir, pasta, ir_para, janela)
        qtbot.addWidget(j)
        j.executar()
        abertas.append(j)
        return j

    cm_.janela_conferir_forma = sem_bloquear
    assert cm_.conferir_forma_tqs() is False                         # sem projeto: só o aviso
    e, pav = _sapatas()
    janela.definir_projeto(Projeto(obra=Obra("x"), edificios=[e]))
    pasta = _pasta_com_forma(tmp_path, direita_a_mais=5.0)
    configuracoes_do_usuario().setValue("tqs/pasta_resultados", str(pasta))
    assert cm_.conferir_forma_tqs() is True
    j = abertas[-1]
    t = j.tabela_plantas
    assert [t.item(k, 0).text() for k in range(t.rowCount())] == ["Fundacao", "Terreo"]
    assert [t.item(0, c).text() for c in (1, 2, 5, 7)] == ["FOR0001.DXF", "2", "2", "1"]
    assert t.item(1, 7).text() == "não conferida"
    assert j.tabela.rowCount() == 1 and j.tabela.item(0, 1).text() == "S1"
    assert j.resumo.text().startswith("1 de 2 planta(s) com fôrma do TQS conferidas; 1 diferença(s)")
    s1 = next(s for s in pav.sapatas if s.nome == "S1")
    j.tabela.cellDoubleClicked.emit(0, 2)                            # vai até a S1
    assert s1.id in janela._selecao_3d
    assert "Fundacao\tsapata\tS1\tS1: 5 de 12" in j.texto()
    j.pasta.setText(str(tmp_path / "nao-existe"))
    assert j.executar() is False and j.resumo.text().startswith("Não conferido: pasta não encontrada")


# --- desnível da laje e escada de outra planta (T.4e) ------------------------------------------------------------------
def test_desnivel_da_laje(tmp_path):
    """Como a L214 do FOR0004 e a L402 do FOR0006 do Guilherme-Anna: «-17» abaixo do nome (aqui 1,07 m abaixo e 5 cm
    para o lado) é o desnível do topo; L1 sem rebaixo → difere; com `rebaixo` = 0,17 m (positivo para baixo), confere;
    rebaixada sem número na fôrma também sai."""
    _proj, ed, cob, laje = _caso(vigas=())

    def menos_17(m):
        m.add_text("-17", dxfattribs={"layer": "DIMLAJE", "insert": (195, 18)})
    assert _mensagens(_conferir(tmp_path, ed, cob, mais=menos_17)) == [
        "L1: desnível 0 cm no Estructo × -17 cm no TQS"]
    laje.rebaixo = 0.17
    assert _mensagens(_conferir(tmp_path, ed, cob, mais=menos_17)) == []
    assert _mensagens(_conferir(tmp_path, ed, cob)) == ["L1: desnível -17 cm no Estructo sem indicação na fôrma do TQS"]


def test_escada_de_outra_planta_nao_e_diferenca(tmp_path):
    """A E1 do Térreo do Guilherme-Anna aparece também na fôrma do Subsolo: nome de escada do edifício não é laje
    faltando; um nome que não é laje nem escada continua diferença."""
    _proj, ed, cob, _laje = _caso(vigas=())
    ed.pavimentos[0].escadas.append(el.Escada("E1", pontos=[(0.0, 0.0), (1.0, 0.0)]))

    def nomes(m):
        m.add_text("E1", dxfattribs={"layer": "NOMELAJE", "insert": (100, 60)})
        m.add_text("L9", dxfattribs={"layer": "NOMELAJE", "insert": (300, 60)})
    assert _mensagens(_conferir(tmp_path, ed, cob, mais=nomes)) == [
        "L9: laje da fôrma do TQS que não está na planta do Estructo"]


def test_bloco_na_camada_sapatas_do_tqs(tmp_path):
    """T.10f (Yara, 00-FUNDAÇÃO): o TQS desenha o bloco na camada SAPATAS. Bloco do Estructo de 1,00 × 0,60 centrado em
    (5,00; 0,00) e, na fôrma do TQS, só as 4 arestas dele: confere (antes, «4 linha(s) de sapata ... sem sapata do
    Estructo»)."""
    from estructo.modelo import elementos as el
    e, pav = _sapatas()
    pav.sapatas = [s for s in pav.sapatas if s.nome != "S7"]
    from estructo.fundacoes.blocos.contrato import Estaca
    pav.blocos.append(el.BlocoEstacas(nome="S7", origem=(5.0, 0.0),
                                      contorno=[(-0.5, -0.3), (0.5, -0.3), (0.5, 0.3), (-0.5, 0.3)],
                                      estacas=[Estaca("E1", 0.0, 0.0, 0.30)]))
    d = ezdxf.new()
    m = d.modelspace()
    m.add_circle((0, 0), 20, dxfattribs={"layer": "PILNASC"})
    m.add_polyline2d([(490.5, -15), (509.5, -15), (509.5, 15), (490.5, 15)], close=True,
                     dxfattribs={"layer": "PILNASC"})
    base = [(450, -30), (550, -30), (550, 30), (450, 30)]
    for k in range(4):
        m.add_polyline2d([base[k], base[(k + 1) % 4]], dxfattribs={"layer": "SAPATAS"})
    d.saveas(tmp_path / "FOR0001.DXF")
    msgs = _mensagens(fd.conferir(e, pav.id, fd.ler_formas(tmp_path / "FOR0001.DXF")))
    assert not any("sapata" in x for x in msgs if "S1" not in x), msgs


def test_bloco_fora_da_camada_sapatas_nao_se_confere(tmp_path):
    """T.10f (Rangel, FOR0002): fôrma do TQS sem nenhuma linha na camada SAPATAS (blocos em outra camada): o bloco do
    Estructo não sai como «4 de 4 arestas fora da fôrma do TQS»."""
    from estructo.fundacoes.blocos.contrato import Estaca
    from estructo.modelo import elementos as el
    e, pav = _sapatas()
    pav.sapatas = []
    pav.blocos.append(el.BlocoEstacas(nome="B7", origem=(5.0, 0.0),
                                      contorno=[(-0.5, -0.3), (0.5, -0.3), (0.5, 0.3), (-0.5, 0.3)],
                                      estacas=[Estaca("E1", 0.0, 0.0, 0.30)]))
    d = ezdxf.new()
    d.modelspace().add_circle((0, 0), 20, dxfattribs={"layer": "PILNASC"})
    d.saveas(tmp_path / "FOR0001.DXF")
    msgs = _mensagens(fd.conferir(e, pav.id, fd.ler_formas(tmp_path / "FOR0001.DXF")))
    assert not any("B7" in x for x in msgs), msgs


def test_ponto_de_cota_em_face_fora_de_esquadro():
    """T.10f (Yara 02-COBERTURA, V147: face de (35,062; 6,062) a (35,059; 3,623), 3 mm em 2,44 m, igual no TQS): a cota
    horizontal que nasce no canto de baixo (35,06; 3,62) cai nessa face. Antes a face saía da conta (seno 0,0012 >
    0,001) e, com ela, a coordenada vinha da ponta de cima (35,062, 2 mm fora). Oráculo: a coordenada da face na
    altura do ponto, y = 3,623 → x = 35,059."""
    from estructo.tqs import formas_dxf as fd
    linhas = [("viga V147", ((35.062, 6.062), (35.059, 3.623)))]
    coords = fd._coordenadas(linhas, (1.0, 0.0))
    achou, c, rot = fd._referencia((35.0593, 3.623), (1.0, 0.0), coords, 0.001)
    assert achou and rot == "viga V147" and c == pytest.approx(35.059, abs=1e-6)
    # uma linha inclinada de verdade (5°) continua fora
    assert fd._coordenadas([("x", ((0.0, 0.0), (0.0875, 1.0)))], (1.0, 0.0)) == []


def test_borda_livre_no_nivel_234(tmp_path):
    """T.10f (Rangel 02-SUPERIOR, FOR0004.DWG): a borda livre da laje em balanço vem no nível 234 da fôrma do TQS (no
    lugar do 237). O caso da cota acima com as bordas da L1 no 234: nenhuma diferença; sem elas, as bordas do Estructo
    ficam «só no Estructo»."""
    _proj, ed, cob, _laje = _caso(vigas=("V3", "V4"))

    def mais(m, camada="234"):
        for x in (-10, 10, 390, 410):
            m.add_line((x, 10), (x, 240), dxfattribs={"layer": "VIGAS"})
        if camada:
            for y in (0, 250):
                m.add_line((10, y), (390, y), dxfattribs={"layer": camada})
        m.add_text("V3", dxfattribs={"layer": "NOMEVIGA", "insert": (15, 125)})
        m.add_text("V4", dxfattribs={"layer": "NOMEVIGA", "insert": (415, 125)})

    assert _mensagens(_conferir(tmp_path, ed, cob, mais=mais)) == []
    msgs = _mensagens(_conferir(tmp_path, ed, cob, mais=lambda m: mais(m, None)))
    assert any("borda livre de laje só no Estructo" in x for x in msgs), msgs
