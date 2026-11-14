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
    cfg.partes["Viga"]["face"] = cd.LayerDwg("FORMA-VIGA", 3, "DASHED", 0.5)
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
    assert len(msp.query("LWPOLYLINE[layer=='BLOCOEPS']")) == n_eps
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
    """Emitir › Planta de fôrmas em DXF: o comando tem ação (não fica «em construção») e grava o pavimento da planta."""
    janela, planta, ed, tipo = janela_planta
    assert "documentacao.planta_dxf" in janela.registro._acoes_executar
    caminho = tmp_path / "tipo.dxf"
    assert janela.exportar_planta_dxf(str(caminho))
    msp = ezdxf.readfile(str(caminho)).modelspace()
    assert {e.dxf.text for e in msp.query("TEXT[layer=='LAJE-TITULO']")} == {lj.nome for lj in tipo.lajes}
    assert "Planta exportada" in janela.statusBar().currentMessage()
