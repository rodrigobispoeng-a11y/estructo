"""T.4a: a planta de fôrmas do Estructo (o modelo importado) comparada com o `FOR<nnnn>.DXF` do TQS: contornos dos
pilares pela camada da situação (PILARES passa, PILMOR morre, PILNASC nasce), nomes e seções dos pilares (NOMEPIL,
DIMPIL) e das vigas (NOMEVIGA, DIMVIGA). Camadas e unidade (cm) como no FOR0004.DXF do edifício de conferência
(TQS V22, fora do repositório).

Caso: o da grelha do pavimento (P1 a P4 20 × 20 nos cantos de 4,00 × 2,50, morrendo na Cobertura; V1 a V4 20/50). A
fôrma do TQS é escrita à mão no teste com os mesmos contornos (cm) e rótulos. Oráculo: nenhuma diferença; com o P2
deslocado 5 mm no DXF, a seção do P3 trocada para 20/30, a V4 sem nome e uma etiqueta 20/40 junto da V1, saem
exatamente essas quatro diferenças (tolerância provisória de posição 1 mm, D-798).
"""
import ezdxf
from test_grelha_pavimento import _caso

from estructo.tqs import formas_dxf as fd

PILARES = {"P1": (0.0, 0.0), "P2": (400.0, 0.0), "P3": (400.0, 250.0), "P4": (0.0, 250.0)}


def _dxf(tmp_path, desloca_p2=0.0, dim_p3="20/20", sem_v4=False, etiqueta_v1="20/50"):
    d = ezdxf.new()
    m = d.modelspace()
    for nome, (x, y) in PILARES.items():
        if nome == "P2":
            x += desloca_p2
        m.add_polyline2d([(x - 10, y - 10), (x + 10, y - 10), (x + 10, y + 10), (x - 10, y + 10)], close=True,
                         dxfattribs={"layer": "PILMOR"})
        m.add_text(nome, dxfattribs={"layer": "NOMEPIL", "insert": (x + 20, y - 20)})
        m.add_text(dim_p3 if nome == "P3" else "20/20", dxfattribs={"layer": "DIMPIL", "insert": (x + 20, y - 38)})
    vigas = {"V1": (200, 15), "V2": (200, 265), "V3": (15, 125), "V4": (415, 125)}
    for nome, (x, y) in vigas.items():
        if nome == "V4" and sem_v4:
            continue
        m.add_text(nome, dxfattribs={"layer": "NOMEVIGA", "insert": (x, y)})
        m.add_text(etiqueta_v1 if nome == "V1" else "20/50", dxfattribs={"layer": "DIMVIGA", "insert": (x + 40, y)})
    caminho = tmp_path / "FOR0001.DXF"
    d.saveas(caminho)
    return caminho


def _diferencas(tmp_path, **kw):
    _proj, ed, cob, _laje = _caso()
    return [x.mensagem for x in fd.comparar(ed, cob.id, fd.ler_formas(_dxf(tmp_path, **kw)))]


def test_forma_igual_nao_tem_diferenca(tmp_path):
    assert _diferencas(tmp_path) == []


def test_diferencas_da_forma(tmp_path):
    msgs = _diferencas(tmp_path, desloca_p2=0.5, dim_p3="20/30", sem_v4=True, etiqueta_v1="20/40")
    assert len(msgs) == 4, msgs
    assert any(m.startswith("P2: contorno") for m in msgs)
    assert any(m.startswith("P3: seção 20/20 no Estructo × 20/30 no TQS") for m in msgs)
    assert any(m.startswith("V4: viga sem nome na fôrma do TQS") for m in msgs)
    assert any(m.startswith("V1: seção 20/50 no Estructo × 20/40 no TQS") for m in msgs)


def test_le_as_camadas_em_metros(tmp_path):
    f = fd.ler_formas(_dxf(tmp_path))
    assert sorted(t for t, _p in f.textos["NOMEPIL"]) == ["P1", "P2", "P3", "P4"]
    (c,) = [c for camada, c in f.pilares if camada == "PILMOR" and abs(c[0][0] - 3.9) < 1e-9 and c[0][1] < 0]
    assert c[:2] == ((3.9, -0.1), (4.1, -0.1))


def test_p2_deslocado_diz_quanto(tmp_path):
    """5 mm para a direita: cada vértice a 0,5 cm do do Estructo, centro a 0,5 cm; uma diferença só."""
    msgs = _diferencas(tmp_path, desloca_p2=0.5)
    assert msgs == [("P2: contorno do Estructo difere do da fôrma do TQS em até 0.5 cm (centro a 0.5 cm; tolerância "
                     "provisória 1 mm)")]


def test_desnivel_titulo_ficticia_e_diametro(tmp_path):
    """Como no FOR0004.DXF do Guilherme-Anna: «-20» sob a seção da V1 é o desnível do topo (V1.dfs = 0,20 m confere,
    0 não); a V4 aparece na fôrma com o título «PAR4» (`titulos`); a V3 fictícia não tem nome na fôrma; «%%c20» do
    TEXT é «Ø20»."""
    _proj, ed, cob, _laje = _caso()
    caminho = _dxf(tmp_path)
    d = ezdxf.readfile(caminho)
    m = d.modelspace()
    for e in list(m):
        if e.dxftype() == "TEXT" and e.dxf.text in ("V3", "V4"):
            m.delete_entity(e)
    m.add_text("PAR4", dxfattribs={"layer": "NOMEVIGA", "insert": (415, 125)})
    m.add_text("-20", dxfattribs={"layer": "DIMVIGA", "insert": (240, 3)})
    m.add_text("%%c20", dxfattribs={"layer": "DIMPIL", "insert": (300, 300)})
    d.saveas(caminho)
    f = fd.ler_formas(caminho)
    assert "Ø20" in [t for t, _p in f.textos["DIMPIL"]]
    kw = {"titulos": {"V4": "PAR4"}, "ficticias": {"V3"}}
    msgs = [x.mensagem for x in fd.comparar(ed, cob.id, f, **kw)]
    assert msgs == ["V1: desnível 0 cm no Estructo × -20 cm no TQS (etiqueta em (2.40; 0.03) m)"]
    next(v for v in cob.vigas if v.nome == "V1").dfs = 0.20
    assert fd.comparar(ed, cob.id, f, **kw) == []


def _com_laje(tmp_path, textos):
    caminho = _dxf(tmp_path)
    d = ezdxf.readfile(caminho)
    for camada, texto, (x, y) in textos:
        d.modelspace().add_text(texto, dxfattribs={"layer": camada, "insert": (x, y)})
    d.saveas(caminho)
    return fd.ler_formas(caminho)


def test_laje_nome_espessura_e_desnivel(tmp_path):
    """T.4b, como a L214 do FOR0004.DXF: «L1», «h=12» 20 cm abaixo e «-17» 55 cm abaixo. L1 do caso: 12 cm, sem
    rebaixo → só o desnível difere; com `rebaixo` = 0,17 m (positivo para baixo), nada. «h=15» difere da espessura;
    o nome fora do contorno (4,00 × 2,50) e a laje sem nome também saem."""
    _proj, ed, cob, laje = _caso()
    f = _com_laje(tmp_path, [("NOMELAJE", "L1", (200, 125)), ("DIMLAJE", "h=12", (200, 105)),
                             ("DIMLAJE", "-17", (200, 70))])
    assert [x.mensagem for x in fd.comparar(ed, cob.id, f)] == ["L1: desnível 0 cm no Estructo × -17 cm no TQS"]
    laje.rebaixo = 0.17
    assert fd.comparar(ed, cob.id, f) == []


def test_laje_diferencas(tmp_path):
    _proj, ed, cob, _laje = _caso()
    f = _com_laje(tmp_path, [("NOMELAJE", "L1", (500, 125)), ("DIMLAJE", "h=15", (500, 105)),
                             ("NOMELAJE", "L9", (100, 100))])
    msgs = [x.mensagem for x in fd.comparar(ed, cob.id, f)]
    assert msgs == ["L1: nome da fôrma do TQS em (5.00; 1.25) m fora do contorno da laje do Estructo",
                    "L1: espessura 12 cm no Estructo × h=15 no TQS",
                    "L9: laje da fôrma do TQS que não está na planta do Estructo"]
    f = _com_laje(tmp_path, [("NOMELAJE", "L9", (100, 100))])
    assert [x.mensagem for x in fd.comparar(ed, cob.id, f)] == [
        "L9: laje da fôrma do TQS que não está na planta do Estructo", "L1: laje sem nome na fôrma do TQS"]


def test_desnivel_da_laje_longe_do_nome_e_escada_de_outra_planta(tmp_path):
    """Como a L402 do FOR0006.DXF: «-17» 1,07 m abaixo do nome (e 5 cm para o lado) ainda é da L1; «E1» é a escada
    lançada noutra planta do edifício (o Subsolo do Guilherme-Anna mostra a E1 do Térreo): não é diferença."""
    from estructo.modelo.elementos import Escada
    _proj, ed, cob, laje = _caso()
    laje.rebaixo = 0.17
    ed.pavimentos[0].escadas.append(Escada("E1", pontos=[(0.0, 0.0), (1.0, 0.0)]))
    f = _com_laje(tmp_path, [("NOMELAJE", "L1", (200, 200)), ("DIMLAJE", "h=12", (200, 180)),
                             ("DIMLAJE", "-17", (195, 93)), ("NOMELAJE", "E1", (100, 60))])
    assert fd.comparar(ed, cob.id, f) == []


def test_conferir_pasta(tmp_path):
    """T.4d: a planta com `FOR0001.DXF` é comparada pelo pavimento de mesmo nome, com os títulos do LDF (o pilar
    `P2 'PB2'` aparece «PB2» na fôrma); planta sem DXF e planta sem pavimento são avisadas."""
    from types import SimpleNamespace
    _proj, ed, cob, _laje = _caso()
    pasta = tmp_path / cob.nome
    pasta.mkdir()
    (tmp_path / "Outra").mkdir()
    _dxf(pasta)
    d = ezdxf.readfile(pasta / "FOR0001.DXF")
    for e in d.modelspace():
        if e.dxftype() == "TEXT" and e.dxf.text == "P2":
            e.dxf.text = "PB2"
    d.saveas(pasta / "FOR0001.DXF")
    (pasta / "X.LDF").write_text("GEOMETRIA\n 1 400.0, 0.0\n  P2 'PB2' 1 CON\nFIM\n"
                                 "DIMENSOES\n  P2 R 20.0/20.0 BASE 10.0,10.0\nFIM\n")
    (tmp_path / "Outra" / "Y.LDF").write_text("")
    lido = SimpleNamespace(plantas=[SimpleNamespace(nome=cob.nome, ldf=pasta / "X.LDF"),
                                    SimpleNamespace(nome="Outra", ldf=tmp_path / "Outra" / "Y.LDF")])
    linhas = fd.conferir_pasta(ed, lido)
    assert linhas[0] == (cob.nome, "FOR0001.DXF: confere (tolerância provisória 1 mm)"), linhas
    assert linhas[1][0] == "Outra" and "sem FOR<nnnn>.DXF" in linhas[1][1]


def test_comando_conferir_a_forma(qtbot, tmp_path):
    """TQS › Conferir a fôrma: sem projeto só avisa; com a pasta, mostra as linhas do `conferir_pasta`; com o P3 de
    seção trocada no DXF, não confere; cancelado, nada."""
    from types import SimpleNamespace

    from estructo.modelo import Obra
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    cm_ = janela.comandos_modelador
    mostrado = []
    cm_.mostrar_consulta = lambda titulo, linhas, nota="": mostrado.append((titulo, linhas, nota))
    assert cm_.conferir_forma_tqs() is False
    proj, ed, cob, _laje = _caso()
    proj.obra = Obra("x")
    janela.definir_projeto(proj)
    pasta = tmp_path / cob.nome
    pasta.mkdir()
    _dxf(pasta)
    (pasta / "X.LDF").write_text("")
    lido = SimpleNamespace(pasta=tmp_path, plantas=[SimpleNamespace(nome=cob.nome, ldf=pasta / "X.LDF")])
    cm_.pedir_importacao_tqs = lambda fck: (lido, "EDIF", 30.0)
    assert janela._edificio_de_trabalho() is ed
    assert cm_.conferir_forma_tqs() is True
    titulo, linhas, nota = mostrado[-1]
    assert titulo == f"Conferir a fôrma com o TQS: {ed.nome}" and "Nada foi gravado na pasta do TQS" in nota
    assert linhas == [(cob.nome, "FOR0001.DXF: confere (tolerância provisória 1 mm)")]
    _dxf(pasta, dim_p3="20/30")
    assert cm_.conferir_forma_tqs() is False
    assert any("P3: seção 20/20 no Estructo × 20/30 no TQS" in t for _p, t in mostrado[-1][1])
    cm_.pedir_importacao_tqs = lambda fck: None
    assert cm_.conferir_forma_tqs() is False


def test_laje_sem_espessura_na_forma(tmp_path):
    _proj, ed, cob, _laje = _caso()
    f = _com_laje(tmp_path, [("NOMELAJE", "L1", (200, 125))])
    assert [x.mensagem for x in fd.comparar(ed, cob.id, f)] == [
        "L1: espessura sem «h=» junto do nome na fôrma do TQS; não conferida"]
