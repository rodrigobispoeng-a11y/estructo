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
