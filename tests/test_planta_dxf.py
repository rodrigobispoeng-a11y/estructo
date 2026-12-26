"""P.7l1 e P.14b2: DXF da planta de fôrmas (gravador sem Qt e leitura da cena da planta).

Oráculos à mão:
- unidade cm: 1 m do modelo = 100 unidades; texto de 0,12 m = 12; LTSCALE = 50 na escala 1:50 (o valor da planta de
  fôrmas do TQS em cm, F_2_2_Planta_de_formas.DXF);
- layer pela configuração do DWG (nome, cor, tipo de linha e lineweight em centésimos de mm: 0,50 mm → 50);
- com o LAYERST de fôrmas, a parte com nível no TQS usa o nome e a cor da regra do nível (Viga › faces → nível 1,
  Cubeta › enchimento → 208); a parte sem nível (Laje › contorno) fica com a layer da configuração.
"""
from __future__ import annotations

import ezdxf
import pytest

from estructo.desenho import camadas as cm
from estructo.desenho import config_dwg as cd
from estructo.desenho import planta_dxf as pd
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)

QUADRADO = ((0.0, 0.0), (2.0, 0.0), (2.0, 1.0), (0.0, 1.0))
TABELA = "VIGAS,1,0,7\r\nPILARES,3,0,13\r\nNOMEPIL,9,0,113\r\nBLOCOEPS,208,0,8\r\nFORPLASEXT,251,0,251\r\n"


def _cfg():
    cfg = cd.padrao()
    cfg.partes["Viga"]["face"] = cd.LayerDwg("FORMA-VIGA", 3, "DASHED", 0.5, nivel_tqs=1)
    return cfg


def test_grava_linhas_hachura_e_texto_em_cm():
    tracos = [pd.Traco("Pilar", "titulo", "texto", (((1.0, 2.0),),), texto="P1", altura=0.12, angulo=90.0),
              pd.Traco("Viga", "face", "linha", (QUADRADO,), True),
              pd.Traco("Viga", "face", "linha", (((0.0, 0.0), (3.0, 0.0)),)),
              pd.Traco("Pilar", "preenchimento", "hachura", (QUADRADO,), padrao="ANSI31")]
    dxf, rel = pd.gravar(tracos, _cfg(), escala=50.0)
    assert dxf.header["$INSUNITS"] == 5 and dxf.header["$LTSCALE"] == pytest.approx(50.0)
    camada = dxf.layers.get("FORMA-VIGA")
    assert (camada.color, camada.dxf.linetype, camada.dxf.lineweight) == (3, "DASHED", 50)
    msp = list(dxf.modelspace())
    assert [e.dxftype() for e in msp] == ["HATCH", "LWPOLYLINE", "LINE", "TEXT"]     # hachura atrás, texto por cima
    poli = msp[1]
    assert poli.closed and [tuple(p[:2]) for p in poli.get_points()] == [(0, 0), (200, 0), (200, 100), (0, 100)]
    assert (tuple(msp[2].dxf.start)[:2], tuple(msp[2].dxf.end)[:2]) == ((0, 0), (300, 0))
    t = msp[3]
    assert t.dxf.text == "P1" and t.dxf.height == pytest.approx(12.0) and t.dxf.rotation == pytest.approx(90.0)
    assert tuple(t.dxf.insert)[:2] == pytest.approx((100.0, 200.0)) and t.dxf.style == pd.ESTILO_TEXTO
    assert t.dxf.layer == "PILAR-TITULO" and msp[0].dxf.pattern_name == "ANSI31"
    # 2 mm de papel a 1:50 = 10 cm entre as linhas; o ANSI31 tem 3,175 na escala 1
    assert msp[0].dxf.pattern_scale == pytest.approx(10.0 / 3.175)
    assert rel.por_layer["FORMA-VIGA"] == 2 and rel.entidades["TEXT"] == 1


def test_unidade_metro_e_parte_sem_configuracao():
    dxf, rel = pd.gravar([pd.Traco("Desenho", "risco", "linha", (((0.0, 0.0), (1.0, 1.0)),))], _cfg(), unidade="m",
                         escala=100.0)
    e = next(iter(dxf.modelspace()))
    assert e.dxf.layer == "DESENHO-RISCO" and tuple(e.dxf.end)[:2] == (1.0, 1.0)
    assert dxf.header["$LTSCALE"] == pytest.approx(1.0)         # 100 × (1 unidade por m) / 100
    assert rel.sem_configuracao == {("Desenho", "risco")}


def test_layerst_de_formas_da_nome_e_cor():
    tabela = cm.ler_texto(TABELA, "formas")
    cfg = pd.config_com_layerst(_cfg(), tabela)
    face = cfg.layer("Viga", "face")
    assert (face.layer, face.cor, face.tipo_linha, face.espessura_mm) == ("VIGAS", 7, "DASHED", 0.5)
    assert (cfg.layer("Cubeta", "enchimento").layer, cfg.layer("Cubeta", "enchimento").cor) == ("BLOCOEPS", 8)
    assert cfg.layer("Cubeta", "contorno").layer == "FORPLASEXT"
    assert cfg.layer("Laje", "contorno").layer == "LAJE-CONTORNO"           # sem nível no TQS
    assert cfg.layer("Pilar", "titulo").layer == "NOMEPIL"
    assert _cfg().layer("Viga", "face").layer == "FORMA-VIGA"              # a original não muda
    assert pd.config_com_layerst(cfg, None) is cfg
    with pytest.raises(pd.PlantaDxfInvalida):
        pd.config_com_layerst(cfg, cm.ler_texto("FERRO,6,0,1\r\n", "armaduras"))


def test_nivel_tqs_editavel_na_configuracao():
    """D-340 confirmada (14/11/2026): o nível do TQS de cada parte é campo da configuração do DWG, editável."""
    tabela = cm.ler_texto(TABELA, "formas")
    assert cd.padrao().layer("Pilar", "titulo").nivel_tqs == 9 and cd.padrao().layer("Laje", "contorno").nivel_tqs == 0
    cfg = cd.aplicar_sobre(cd.padrao(), {"partes": {"Laje": {"contorno": {"nivel_tqs": 3}},
                                                    "Pilar": {"titulo": {"nivel_tqs": 0}}}})
    final = pd.config_com_layerst(cfg, tabela)
    assert final.layer("Laje", "contorno").layer == "PILARES"               # passou a usar o nível 3
    assert final.layer("Pilar", "titulo").layer == cd.nome_padrao("Pilar", "titulo")   # sem nível: a da config
    assert cd.diferencas(cd.padrao(), cfg) == {"partes": {"Laje": {"contorno": {"nivel_tqs": 3}},
                                                          "Pilar": {"titulo": {"nivel_tqs": 0}}}}
    with pytest.raises(cd.ConfigDwgInvalida):
        cd.aplicar_sobre(cd.padrao(), {"partes": {"Laje": {"contorno": {"nivel_tqs": 300}}}})


def test_tracos_invalidos():
    erros = pd.validar([pd.Traco("Viga", "face", "risco", ()),
                        pd.Traco("Texto", "texto", "texto", (((0, 0),),), texto="A", altura=0.0),
                        pd.Traco("Laje", "preenchimento", "hachura", (((0, 0), (1, 0)),)),
                        pd.Traco("Viga", "face", "linha", (((0, 0),),))])
    assert len(erros) == 4
    with pytest.raises(pd.PlantaDxfInvalida):
        pd.gravar([pd.Traco("Viga", "face", "linha", (((0, 0),),))])
    with pytest.raises(pd.PlantaDxfInvalida):
        pd.gravar([], unidade="pol")


def _eps(janela, tipo, nomes):
    from estructo.modelo import enchimentos as en
    item = en.item_proprio("EPS 40×100 h12", "genérico", "Treliçada", 0.12, 1.0, 1.0, 0.40, 0.40, 0.0, 0.53,
                           fracionamento="recorte livre")
    ed = janela.projeto.edificios[0]
    lajes = [lj.id for lj in tipo.lajes if lj.nome in nomes]
    assert janela._executar_dominio(en.distribuir_nas_lajes(ed, lajes, item, 0.04, 90.0,
                                                            en.CriteriosDistribuicao(0.10)))
    return [lj for lj in tipo.lajes if lj.nome in nomes]


def test_planta_do_exemplo_com_layerst(janela_planta, tmp_path):
    """A planta do pavimento Tipo do exemplo: um título por pilar na layer NOMEPIL, o contorno de cada pilar em
    PILARES, um bloco de EPS por vazio em BLOCOEPS (P.14b2); a vista volta ao estado em que estava."""
    from estructo_ui.planta import exportar_dxf as ex
    janela, planta, ed, tipo = janela_planta
    lajes = _eps(janela, tipo, ("L1", "L2"))
    n_eps = sum(len(lj.nervura.vazios) for lj in lajes)
    assert n_eps > 0
    planta.definir_estado_plotagem("modelador")
    caminho = tmp_path / "tipo.dxf"
    _, rel = ex.exportar_planta_formas(planta, caminho, tabela=cm.ler_texto(TABELA, "formas"))
    assert planta.estado_plotagem == "modelador"
    msp = ezdxf.readfile(str(caminho)).modelspace()
    titulos = {e.dxf.text: e for e in msp.query("TEXT[layer=='NOMEPIL']")}
    pilares = [p for p in ed.pilares if any(f.elemento_id == p.id for f in planta.figuras)]
    assert set(titulos) == {p.nome for p in pilares}
    for f in (f for f in planta.figuras if f.tipo == "Pilar"):
        x, y = tuple(titulos[f.titulo].dxf.insert)[:2]                         # o título junto do pilar (cm)
        xs, ys = [p[0] * 100 for p in f.contornos[0]], [p[1] * 100 for p in f.contornos[0]]
        assert min(xs) - 5 <= x <= max(xs) + 80 and min(ys) - 80 <= y <= max(ys) + 5
    assert len(msp.query("LWPOLYLINE[layer=='PILARES']")) >= len(pilares)
    assert len(msp.query("INSERT[layer=='BLOCOEPS']")) == n_eps            # P.7l2: um INSERT por bloco de EPS
    assert all(b.startswith("EPS_") for b in rel.blocos) and sum(rel.blocos.values()) == n_eps
    assert rel.por_layer["VIGAS"] > 0 and not rel.sem_configuracao


def test_sem_layerst_usa_a_configuracao_do_edificio(janela_planta, tmp_path):
    from estructo_ui.planta import exportar_dxf as ex
    janela, planta, ed, tipo = janela_planta
    ed.config_dwg = {"partes": {"Viga": {"titulo": {"layer": "TITULO-VIGA"}}}}
    dxf, _ = ex.exportar_planta_formas(planta)
    nomes = {e.dxf.text for e in dxf.modelspace().query("TEXT[layer=='TITULO-VIGA']")}
    assert nomes == {v.nome for v in tipo.vigas}
    assert not dxf.modelspace().query("*[layer=='BLOCOEPS']")


def test_botao_do_ribbon_exporta_a_planta(janela_planta, tmp_path):
    """Emitir › Planta de fôrmas em DXF: o comando tem ação (não fica «em construção») e grava o pavimento da planta,
    nas layers do modelo do escritório (20/12/2026: título da laje em NOMELAJE, `test_layers_escritorio_dxf`)."""
    janela, planta, ed, tipo = janela_planta
    assert "documentacao.planta_dxf" in janela.registro._acoes_executar
    caminho = tmp_path / "tipo.dxf"
    assert janela.exportar_planta_dxf(str(caminho))
    msp = ezdxf.readfile(str(caminho)).modelspace()
    assert {e.dxf.text for e in msp.query("TEXT[layer=='NOMELAJE']")} == {lj.nome for lj in tipo.lajes}
    assert "Planta exportada" in janela.statusBar().currentMessage()


def _cubeta(ident, cx, cy, girada=False, parte="contorno"):
    """Pegada 0,70 × 0,70 e face menor 0,60 × 0,60, centradas em (cx, cy); girada = 90° (a primeira aresta sobe)."""
    def q(m):
        pts = ((cx - m, cy - m), (cx + m, cy - m), (cx + m, cy + m), (cx - m, cy + m))
        return pts[1:] + pts[:1] if girada else pts
    return [pd.Traco("Cubeta", parte, "linha", (q(0.35),), True, elemento_id=ident),
            pd.Traco("Cubeta", "interno", "linha", (q(0.30),), True, elemento_id=ident)]


def test_cubetas_iguais_dividem_o_bloco():
    """Oráculo: três cubetas iguais (uma girada 90°) → um bloco CUBETA_70X70 com a pegada na layer da pegada e a face
    menor na da face menor, três INSERT nos centros (cm) com rotação 0, 90 e 0; o EPS ganha bloco próprio."""
    tracos = (_cubeta("c1", 1.0, 1.0) + _cubeta("c2", 2.0, 1.0, girada=True) + _cubeta("c3", 3.0, 2.5)
              + _cubeta("e1", 5.0, 5.0, parte="enchimento"))
    dxf, rel = pd.gravar(tracos, _cfg())
    insercoes = list(dxf.modelspace().query("INSERT"))
    assert [(i.dxf.name, tuple(i.dxf.insert)[:2], i.dxf.rotation) for i in insercoes] == [
        ("CUBETA_70X70", pytest.approx((100.0, 100.0)), pytest.approx(0.0)),
        ("CUBETA_70X70", pytest.approx((200.0, 100.0)), pytest.approx(90.0)),
        ("CUBETA_70X70", pytest.approx((300.0, 250.0)), pytest.approx(0.0)),
        ("EPS_70X70", pytest.approx((500.0, 500.0)), pytest.approx(0.0))]
    assert insercoes[0].dxf.layer == "CUBETA-CONTORNO" and insercoes[3].dxf.layer == "CUBETA-ENCHIMENTO"
    bloco = dxf.blocks.get("CUBETA_70X70")
    camadas = sorted(e.dxf.layer for e in bloco)
    assert camadas == ["CUBETA-CONTORNO", "CUBETA-INTERNO"]
    pegada = next(e for e in bloco if e.dxf.layer == "CUBETA-CONTORNO")
    assert sorted(tuple(round(v, 6) for v in p[:2]) for p in pegada.get_points()) == [
        (-35.0, -35.0), (-35.0, 35.0), (35.0, -35.0), (35.0, 35.0)]
    assert rel.blocos == {"CUBETA_70X70": 3, "EPS_70X70": 1} and not dxf.modelspace().query("LWPOLYLINE")
    soltas, _ = pd.gravar(tracos, _cfg(), blocos=False)
    assert len(soltas.modelspace().query("LWPOLYLINE")) == 8 and not soltas.modelspace().query("INSERT")


def test_cota_linear_e_alinhada_como_dimension():
    """Oráculo: cota linear horizontal de (0,0) a (2,0) com a linha em y = 0,5 mede 200 cm; a alinhada de (0,0) a
    (3,4) mede 500 cm; arquivo em cm e cota em cm → DIMLFAC 1; texto de 2 mm a 1:50 = 10 cm; tick arquitetônico."""
    tracos = [pd.Traco("Cota", "linha", "cota", (((0.0, 0.0), (2.0, 0.0), (1.0, 0.5)),), padrao="linear"),
              pd.Traco("Cota", "linha", "cota", (((0.0, 0.0), (3.0, 4.0), (0.0, 1.0)),), padrao="alinhada",
                       texto="<> (eixo)")]
    dxf, rel = pd.gravar(tracos, _cfg(), escala=50.0)
    dims = list(dxf.modelspace().query("DIMENSION"))
    assert len(dims) == 2 and rel.entidades["DIMENSION"] == 2
    assert dims[0].get_measurement() == pytest.approx(200.0)
    assert dims[1].get_measurement() == pytest.approx(500.0) and dims[1].dxf.text == "<> (eixo)"
    sobre = dims[0].override()
    assert sobre.get("dimlfac") == pytest.approx(1.0) and sobre.get("dimtxt") == pytest.approx(10.0)
    assert sobre.get("dimblk") == "ARCHTICK" and dims[0].dxf.layer == "COTA-LINHA"
    linhas = [e for e in dxf.blocks.get(dims[0].dxf.geometry) if e.dxftype() == "LINE"]
    assert linhas and all(e.dxf.layer == "COTA-LINHA" and e.dxf.color == 256 for e in linhas)
    with pytest.raises(pd.PlantaDxfInvalida):
        pd.gravar([pd.Traco("Cota", "linha", "cota", (((0, 0), (1, 0)),), padrao="linear")])


def test_cota_medida_da_direita_para_a_esquerda_com_o_texto_em_cima():
    """OBRA-3 R02 folha 010 (09/12/2026): a fôrma do TQS mede parte da corrente de baixo da direita para a esquerda
    (188,3 e 225 do Térreo) e o texto saía embaixo da linha; a entrega 009 tem todos em cima. Oráculo: linha de cota em
    y = −1 (cm × 100 no arquivo), texto acima dela nos dois sentidos; na vertical, à esquerda."""
    for pts in ((((2.0, 0.0), (0.0, 0.0), (1.0, -1.0)),), (((0.0, 0.0), (2.0, 0.0), (1.0, -1.0)),)):
        dxf, _ = pd.gravar([pd.Traco("Cota", "linha", "cota", pts, padrao="linear", orientacao="horizontal")],
                           _cfg(), escala=50.0)
        (dim,) = dxf.modelspace().query("DIMENSION")
        assert dim.dxf.text_midpoint.y > -100.0
    dxf, _ = pd.gravar([pd.Traco("Cota", "linha", "cota", (((0.0, 2.0), (0.0, 0.0), (-1.0, 1.0)),), padrao="linear",
                                 orientacao="vertical")], _cfg(), escala=50.0)
    (dim,) = dxf.modelspace().query("DIMENSION")
    assert dim.dxf.text_midpoint.x < -100.0


def test_arquitetura_por_baixo_e_cotas_por_cima():
    """Eng. Rodrigo, 09/12/2026 (folha 010 da OBRA-3 R02): a referência da arquitetura fica por baixo de todas as linhas
    e as cotas por cima de todas as camadas. Oráculo: na ordem do modelspace, o traço «Vizinho» primeiro (antes até da
    hachura) e a cota e o texto de cota por último."""
    tracos = [pd.Traco("Cota", "linha", "cota", (((0.0, 0.0), (2.0, 0.0), (1.0, 0.5)),), padrao="linear"),
              pd.Traco("Viga", "contorno", "linha", (((0.0, 0.0), (2.0, 0.0)),)),
              pd.Traco("Vizinho", "linha", "linha", (((0.0, 1.0), (2.0, 1.0)),)),
              pd.Traco("Cota", "texto", "texto", (((0.0, 2.0),),), texto="X", altura=0.1),
              pd.Traco("Pilar", "hachura", "hachura", (((0.0, 0.0), (1.0, 0.0), (1.0, 1.0)),), padrao="SOLID")]
    dxf, _ = pd.gravar(tracos, _cfg(), escala=50.0)
    tipos = [e.dxftype() for e in dxf.modelspace()]
    camadas = [e.dxf.layer for e in dxf.modelspace()]
    assert tipos[-1] == "DIMENSION" and tipos[-2] == "TEXT" and tipos[1] == "HATCH"
    assert camadas[0] == "VIZINHO-LINHA" and camadas.count("VIZINHO-LINHA") == 1


def test_cota_da_planta_sai_como_dimension(janela_planta, tmp_path):
    """Uma cota linear lançada na planta do Tipo sai como uma DIMENSION na layer COTAS (LAYERST), com a medida."""
    from estructo.modelo.elementos import DesenhoPlanta
    from estructo_ui.planta import exportar_dxf as ex
    janela, planta, ed, tipo = janela_planta
    tipo.desenhos.append(DesenhoPlanta("Cota linear", pontos=[(0.0, -1.0), (4.0, -1.0), (2.0, -1.5)],
                                       orientacao="horizontal"))
    planta.redesenhar()
    tabela = cm.ler_texto(TABELA + "COTAS,221,0,12\r\n", "formas")
    dxf, _ = ex.exportar_planta_formas(planta, tabela=tabela)
    dims = list(dxf.modelspace().query("DIMENSION"))
    assert len(dims) == 1 and dims[0].dxf.layer == "COTAS"
    assert dims[0].get_measurement() == pytest.approx(400.0)
    assert not dxf.modelspace().query("TEXT[layer=='COTAS']")           # nada da cota explodido


def test_eps_por_baixo_das_vigas_e_pilares():
    """Eng. Rodrigo, 09/12/2026 (folha 012 da OBRA-3 R02): as linhas do EPS ficam abaixo das linhas da viga e do pilar.
    Oráculo: no modelspace, a arquitetura primeiro, depois o INSERT do EPS, e só então a viga e o pilar."""
    q = ((0.0, 0.0), (0.4, 0.0), (0.4, 1.0), (0.0, 1.0))
    tracos = [pd.Traco("Viga", "contorno", "linha", (((0.0, 0.0), (2.0, 0.0)),)),
              pd.Traco("Cubeta", "enchimento_trelicada", "linha", (q,), True, elemento_id="L1#cubeta:0"),
              pd.Traco("Pilar", "contorno", "linha", (((0.0, 0.0), (0.2, 0.2)),)),
              pd.Traco("Vizinho", "linha", "linha", (((0.0, 1.0), (2.0, 1.0)),))]
    dxf, _ = pd.gravar(tracos, _cfg(), escala=50.0)
    tipos = [e.dxftype() for e in dxf.modelspace()]
    camadas = [e.dxf.layer for e in dxf.modelspace()]
    assert camadas[0] == "VIZINHO-LINHA" and tipos[1] == "INSERT" and tipos.count("INSERT") == 1


def test_hachura_solida_atras_das_listras():
    """09/12/2026 (viga protendida, D-1337): o fundo sólido amarelo fica atrás das listras laranja, qualquer que seja a
    ordem em que a cena entrega as duas hachuras."""
    q = ((0.0, 0.0), (2.0, 0.0), (2.0, 0.3), (0.0, 0.3))
    tracos = [pd.Traco("Viga", "protendida_listras", "hachura", (q,), padrao="ANSI31"),
              pd.Traco("Viga", "protendida", "hachura", (q,), padrao="SOLID")]
    dxf, _ = pd.gravar(tracos, _cfg(), escala=50.0)
    assert [e.dxf.layer for e in dxf.modelspace() if e.dxftype() == "HATCH"] == \
        ["VIGA-PROTENDIDA", "VIGA-PROTENDIDA_LISTRAS"]


def test_eps_sobre_a_hachura_de_desnivel_d1746():
    """D-1746 (Eng. Rodrigo, 11/12/2026, Cobertura da OBRA-2: «Quero ver os EPS sobre a hachura»). Oráculo: no
    modelspace, a hachura do desnível da laje antes do INSERT do EPS, e o INSERT antes da linha da viga."""
    q = ((0.0, 0.0), (0.4, 0.0), (0.4, 1.0), (0.0, 1.0))
    laje = ((0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (0.0, 2.0))
    tracos = [pd.Traco("Cubeta", "enchimento_trelicada", "linha", (q,), True, elemento_id="L1#cubeta:0"),
              pd.Traco("Laje", "desnivel_negativo", "hachura", (laje,)),
              pd.Traco("Viga", "contorno", "linha", (((0.0, 0.0), (2.0, 0.0)),))]
    dxf, _ = pd.gravar(tracos, _cfg(), escala=50.0)
    tipos = [e.dxftype() for e in dxf.modelspace()]
    assert tipos.index("HATCH") < tipos.index("INSERT") < tipos.index("LINE")


def test_eps_sobre_a_hachura_mais_escuro_d1747():
    """D-1747 (Eng. Rodrigo, 11/12/2026: «os EPS em laje com hachura: deixe a linha com uma cor um pouco mais escura»).
    Oráculo: dois EPS iguais, um com o centro (0,2; 0,5) dentro da hachura de desnível (0–2 × 0–2) e outro com o centro
    (5,2; 0,5) fora. O de dentro vai num bloco próprio, com as linhas e o INSERT na camada «…_SOBRE_HACHURA» cor 8;
    o de fora fica na camada do EPS."""
    q = ((0.0, 0.0), (0.4, 0.0), (0.4, 1.0), (0.0, 1.0))
    fora = tuple((x + 5.0, y) for x, y in q)
    laje = ((0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (0.0, 2.0))
    tracos = [pd.Traco("Cubeta", "enchimento_trelicada", "linha", (q,), True, elemento_id="L1#cubeta:0"),
              pd.Traco("Cubeta", "enchimento_trelicada", "linha", (fora,), True, elemento_id="L2#cubeta:0"),
              pd.Traco("Laje", "desnivel_negativo", "hachura", (laje,))]
    dxf, _ = pd.gravar(tracos, _cfg(), escala=50.0)
    ins = list(dxf.modelspace().query("INSERT"))
    camadas = sorted(i.dxf.layer for i in ins)
    assert len({i.dxf.name for i in ins}) == 2
    assert camadas[1] == camadas[0] + pd.SUFIXO_EPS_SOBRE_HACHURA
    assert dxf.layers.get(camadas[1]).color == 8
    dentro = next(i for i in ins if i.dxf.layer == camadas[1])
    assert {e.dxf.layer for e in dxf.blocks[dentro.dxf.name]} == {camadas[1]}


def test_eps_sobre_a_hachura_mais_escuro_no_pdf_d1747():
    from types import SimpleNamespace

    import ezdxf

    from estructo.desenho import saida_folha as sf
    doc = ezdxf.new()
    linha = doc.modelspace().add_line((0, 0), (1, 0))
    fundo = sf._FundoReportLab(canvas=None, k=1.0, cinzas=True)
    fundo.penas_camadas = {}
    fundo.enter_entity(linha, SimpleNamespace(layer="CUBETA-ENCHIMENTO_TRELICADA_SOBRE_HACHURA", color="#808080"))
    assert fundo._cor_propria == "#A0A0A0"
    fundo.enter_entity(linha, SimpleNamespace(layer="CUBETA-ENCHIMENTO_TRELICADA", color="#c0c0c0"))
    assert fundo._cor_propria == "#C0C0C0"
