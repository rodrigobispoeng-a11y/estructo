"""EO.1/OBRA-3 R02 (08/12/2026): a folha de perspectivas no padrão da entrega 001 do escritório.

Pedidos do Eng. Rodrigo (08/12/2026 14h39–14h48 Cuiabá): o título de cada perspectiva no estilo dos títulos da planta
de fôrmas; as notas do «perspectivas.dxf» do escritório e o espaço do QR code que leva ao Viewer 3D no site.
Oráculos: a ordem e os títulos lidos da entrega 001 (posterior direita, frontal direita, posterior esquerda, frontal
esquerda; «PERSPECTIVA DA ESTRUTURA n»), as medidas do espaço de papel «PERSPECTIVAS» do DXF (mm de papel).
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo import perspectiva as pv
from estructo.desenho import documento as dd
from estructo.desenho import folha as fl
from estructo.desenho import gerar_folhas as gf
from estructo.desenho import perspectivas_folha as pf
from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cm
from estructo.modelo.pranchas import CriteriosPranchas
from tests.test_cena3d import _edificio


def _titulos(doc):
    return [o.anotacao for o in doc.objetos if o.anotacao is not None and o.nivel == pf.NIVEL_TITULO]


def test_padrao_e_o_da_entrega_do_escritorio_com_o_ray_tracing_escolhido():
    e = pv.EstiloPerspectiva()
    # 08/12/2026 15h19 Cuiabá: o Eng. Rodrigo escolheu o 4º preset mostrado (externo, fundo branco com contorno)
    assert e.estilo == "Ray tracing" and e.preset_raytracing == "externo_branco"
    assert not e.chamadas and not e.nota and e.bloco_viewer
    assert e.pavimento_isolado == "Nenhum" and e.detalhes_ampliados == 0 and e.titulos_numerados
    assert e.validar() == [] and pv.estilo_pre_definido("Ray tracing") == e
    assert pv.EstiloPerspectiva.de_dict(e.para_dict()) == e
    # o Esquemático cinza da entrega continua como o estilo «Escritório»
    esc = pv.estilo_pre_definido("Escritório")
    assert esc.estilo == "Esquemático" and esc.cor("Lajes") == pv.COR_TOPO_ESCRITORIO and not esc.sombras
    # a ordem das quinas precisa ter as 4 vistas; o preset e as amostras, conhecidos e na faixa
    assert pv.EstiloPerspectiva(ordem_vistas=("Frontal direita",)).validar()
    assert pv.EstiloPerspectiva(preset_raytracing="xyz").validar()
    assert pv.EstiloPerspectiva(amostras_raytracing=2).validar()


def test_presets_do_estilo_sao_os_do_raytracing():
    from estructo.render import raytracing as rt
    assert set(pv.PRESETS_RAYTRACING) == set(rt.PRESETS) and pv.PRESET_RAYTRACING_PADRAO in rt.PRESETS


def test_camera_paralela_vira_sensor_ortografico():
    """O sensor paralelo do Mitsuba cobre x de −1 a 1 no espaço da câmera; a escala do to_world dá a meia largura.
    Oráculo: um retângulo de 2 × 1 m visto de frente com meia largura 2 m num filme de 200 × 100 px ocupa a metade
    central: x de 50 a 149 e y de 25 a 74 px."""
    mi = pytest.importorskip("mitsuba")
    import numpy as np
    from estructo.render import raytracing as rt
    cam = rt.CameraRender(posicao=(0.0, 0.0, 5.0), alvo=(0.0, 0.0, 0.0), cima=(0.0, 1.0, 0.0),
                          meia_largura_paralela=2.0)
    mi.set_variant(rt.escolher_variante("cpu"))
    d = rt.cena([], cam, rt.OpcoesRender(largura=200, altura=100, preset="externo_preto"))
    assert d["sensor"]["type"] == "orthographic" and "fov" not in d["sensor"]
    T = mi.ScalarTransform4f
    d = {"type": "scene", "integrator": {"type": "aov", "aovs": "dd:depth"},
         "sensor": dict(d["sensor"], film={"type": "hdrfilm", "width": 200, "height": 100,
                                            "rfilter": {"type": "box"}}),
         "r": {"type": "rectangle", "to_world": T().scale([1.0, 0.5, 1.0])}}
    img = np.array(mi.render(mi.load_dict(d), spp=4))[..., 0]
    ys, xs = np.where(img > 0)
    assert (xs.min(), xs.max(), ys.min(), ys.max()) == (50, 149, 25, 74)


def test_titulos_numerados_na_ordem_da_entrega_e_alinhados_por_coluna():
    doc = pf.documento(_edificio(), 500.0, 700.0)
    assert dd.validar(doc) == []
    figs = pf.figuras(doc)
    assert [f.vista for f in figs] == list(pv.ORDEM_VISTAS_ESCRITORIO)
    titulos = _titulos(doc)
    # sem o título geral: um título por figura, «PERSPECTIVA DA ESTRUTURA n», na altura da 1ª linha das fôrmas
    assert [t.texto for t in titulos] == [pf.TITULO_FIGURA.format(n=n) for n in (1, 2, 3, 4)]
    assert all(t.altura_texto == pf.ALTURA_TITULO_FIGURA_MM and not t.negrito for t in titulos)
    # cada título acima da sua figura, a 4 mm de papel
    m = doc.escala / 1000.0
    for t, f in zip(titulos, figs):
        assert t.pontos[0][1] >= f.caixa[3] + pf.AFASTAMENTO_TITULO_FIGURA_MM * m - 1e-6
    # títulos da mesma coluna com o mesmo x (a entrega alinha 1 com 3 e 2 com 4)
    xs = [t.pontos[0][0] for t in titulos]
    if len(figs) == 4 and len({round(f.caixa[1], 6) for f in figs}) == 2:     # grade 2 × 2
        assert xs[0] == pytest.approx(xs[2]) and xs[1] == pytest.approx(xs[3])
    # tudo cabe na área pedida
    c = dd.caixa(doc)
    assert (c[2] - c[0]) * 1000 / doc.escala <= 500.0 + 1e-6 and (c[3] - c[1]) * 1000 / doc.escala <= 700.0 + 1e-6


def test_sem_numerar_volta_o_titulo_geral():
    e = replace(pv.estilo_pre_definido("Escritório"), titulos_numerados=False)
    assert [t.texto for t in _titulos(pf.documento(_edificio(), 500.0, 700.0, e))] == [pf.TITULO]


def test_bloco_do_viewer_sem_link_marca_o_lugar_do_qr():
    doc = pf.documento_do_viewer("", imagem="")
    assert dd.validar(doc) == [] and doc.aplicacao["coluna_das_notas"]
    m = doc.escala / 1000.0
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert "QR CODE" in textos and "INSTRUÇÕES:" in textos and "NOTA" in textos
    assert "1. Faça leitura do QR code acima;" in textos
    # o quadrado do QR: 45 mm de papel, 4 mm à direita da imagem do celular (112,35 mm)
    quadros = [o.primitiva for o in doc.objetos if o.nivel == pf.NIVEL_QR and o.primitiva is not None]
    assert len(quadros) == 1
    xs = [p[0] for p in quadros[0].pontos]
    ys = [p[1] for p in quadros[0].pontos]
    assert min(xs) == pytest.approx((pf.CELULAR_MM[0] + pf.FOLGA_QR_VIEWER_MM) * m)
    assert max(xs) - min(xs) == pytest.approx(pf.LADO_QR_VIEWER_MM * m)
    assert max(ys) - min(ys) == pytest.approx(pf.LADO_QR_VIEWER_MM * m)
    # sem a imagem particular, nenhuma figura
    assert doc.aplicacao["dados"]["figuras"] == []


def test_bloco_do_viewer_com_link_e_imagem(tmp_path):
    from PIL import Image
    png = tmp_path / "celular.png"
    Image.new("RGB", (450, 342), (255, 255, 255)).save(png)
    doc = pf.documento_do_viewer("https://exemplo.com/viewer/obra", imagem=str(png))
    assert dd.validar(doc) == []
    assert doc.aplicacao["qr"] == "https://exemplo.com/viewer/obra"
    figs = doc.aplicacao["dados"]["figuras"]
    m = doc.escala / 1000.0
    assert len(figs) == 1 and figs[0]["imagem"]
    assert figs[0]["caixa"][2] == pytest.approx(pf.CELULAR_MM[0] * m)
    # QR em hachuras sólidas: o da direita e o da tela do celular (menor)
    hach = [o.anotacao for o in doc.objetos if o.nivel == pf.NIVEL_QR and o.anotacao is not None]
    assert hach and all(a.tipo == "Hachura" for a in hach)
    xs = [p[0] for a in hach for p in a.pontos]
    assert min(xs) < pf.CELULAR_MM[0] * m < max(xs)
    assert "QR CODE" not in [o.anotacao.texto for o in doc.objetos if o.anotacao is not None
                             and o.anotacao.tipo == "Texto"]


def test_nota_do_viewer_quebrada_na_largura_do_dxf():
    linhas = pf.quebrar_linhas(pf.NOTA_VIEWER, pf.LARGURA_TEXTOS_VIEWER_MM, pf.ALTURA_TEXTO_VIEWER_MM)
    assert len(linhas) > 1 and " ".join(linhas) == " ".join(pf.NOTA_VIEWER.split())
    assert all(pf.largura_texto_mm(l, pf.ALTURA_TEXTO_VIEWER_MM) <= pf.LARGURA_TEXTOS_VIEWER_MM for l in linhas)


def test_folha_padrao_com_o_bloco_do_viewer_e_sem_nota_antiga():
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    ed = adicionar_edificio(projeto, _edificio())
    r = gf.gerar(ed, {gf.PERSPECTIVAS})
    for f in r.novas:
        ed.folhas.append(f)
    cm.aplicar(ed, r.diferenca)
    folha = r.novas[0]
    docs = {d.id: d for d in ed.documentos}
    vistas = fl.vistas_da_folha(ed, folha.id)
    nomes = {docs[v.documento_id].nome for v in vistas}
    assert "Viewer 3D: QR code e notas" in nomes
    assert "Nota das perspectivas" not in nomes and not any("pavimento" in n for n in nomes)
    assert fl.conflitos_da_folha(ed, folha) == [] and fl.fora_do_papel(ed, folha) == []
    # o bloco no alto da coluna do carimbo
    p = fl.papel_da_folha(folha, CriteriosPranchas())
    coluna = p.reservas["notas"]
    v = next(v for v in vistas if docs[v.documento_id].nome == "Viewer 3D: QR code e notas")
    c = fl.caixa_no_papel(v, docs[v.documento_id])
    assert coluna[0] - 1e-6 <= c[0] and c[2] <= coluna[2] + 1e-6
    assert c[3] == pytest.approx(p.moldura[3] - CriteriosPranchas().afastamento_moldura, abs=1.0)
