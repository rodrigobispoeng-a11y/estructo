"""Ray tracing (30/11/2026). Oráculos à mão: as coordenadas de textura da projeção na caixa, os pontos da curva ACES de
Narkowicz e da sRGB, e um render pequeno de controle (chão iluminado pelo sol mais claro que a sombra de um bloco)."""
from __future__ import annotations

import numpy as np
import pytest

from estructo.render import raytracing as rt


def test_desdobrar_uv_pelo_plano_da_face():
    # um triângulo no chão (normal Z): uv = (x, y) / 2; um na parede x = 1 (normal X): uv = (y, z) / 2
    v = [(0, 0, 0), (2, 0, 0), (0, 4, 0), (1, 0, 0), (1, 2, 0), (1, 0, 6)]
    vv, tt, uv, n = rt.desdobrar(v, [(0, 1, 2), (3, 4, 5)])
    assert tt.tolist() == [[0, 1, 2], [3, 4, 5]] and len(vv) == 6
    assert uv[:3].ravel().tolist() == pytest.approx([0, 0, 1, 0, 0, 2])
    assert uv[3:].ravel().tolist() == pytest.approx([0, 0, 1, 0, 0, 3])
    assert np.abs(n[0]).tolist() == pytest.approx([0, 0, 1]) and np.abs(n[3]).tolist() == pytest.approx([1, 0, 0])


def test_curvas_aces_e_srgb():
    # ACES(1) = (2,51 + 0,03) / (2,43 + 0,59 + 0,14) = 2,54 / 3,16 = 0,80380; ACES(0) = 0; satura em 1
    assert rt.aces([0.0, 1.0, 100.0]).tolist() == pytest.approx([0.0, 2.54 / 3.16, 1.0], abs=1e-3)
    # sRGB: 0,002 → 12,92·0,002 = 0,02584; 0,5 → 1,055·0,5^(1/2,4) − 0,055 = 0,73536
    assert rt.srgb([0.002, 0.5, 1.0]).tolist() == pytest.approx([0.02584, 0.73536, 1.0], abs=1e-5)


def test_revelar_poe_a_mediana_no_alvo():
    hdr = np.full((4, 4, 3), 0.05)
    img = rt.revelar(hdr)
    esperado = round(float(rt.srgb(rt.aces(rt.ALVO_EXPOSICAO))) * 255)
    assert img.dtype == np.uint8 and int(img[0, 0, 0]) == esperado


def test_render_pequeno_chao_ao_sol_e_sombra_do_bloco():
    pytest.importorskip("mitsuba")
    # bloco 2 × 2 × 4 m; sol a −100° e 50°: a sombra cai para +Y (para trás); câmera de cima, olhando para baixo
    cubo = np.array([[0, 0, 0], [2, 0, 0], [2, 2, 0], [0, 2, 0], [0, 0, 4], [2, 0, 4], [2, 2, 4], [0, 2, 4]], float)
    tri = np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5],
                    [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]])
    cam = rt.CameraRender(posicao=(1.0, 3.0, 40.0), alvo=(1.0, 3.0, 0.0), cima=(0.0, 1.0, 0.0), campo_visao=20.0)
    opcoes = rt.OpcoesRender(largura=64, altura=64, amostras=16, passadas=2)
    img = rt.renderizar([rt.MalhaRender(cubo, tri)], cam, opcoes)
    assert img.shape == (64, 64, 3) and img.dtype == np.uint8
    # a comparação vai na imagem linear (física): a exposição do preset satura o chão ao sol na de 8 bits
    lum = rt.renderizar([rt.MalhaRender(cubo, tri)], cam, opcoes, hdr=True)[..., :3] @ rt.LUMINANCIA
    # pixel de chão ao sol (bem à frente, −Y) e de chão na sombra (logo atrás do bloco, +Y): a imagem cresce para baixo
    # em linhas; com «cima» = +Y, +Y fica no alto da imagem. Escala: 2·40·tan(10°) = 14,1 m em 64 px → 0,22 m/px
    px = lambda x, y: (int(round(32 - (y - 3.0) / 0.2204)), int(round(32 + (x - 1.0) / 0.2204)))
    sol, sombra = lum[px(1.0, -2.5)], lum[px(1.0, 4.6)]
    assert sol > 1.5 * sombra


def test_cancelar_antes_da_primeira_passada():
    pytest.importorskip("mitsuba")
    cubo = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], float)
    cam = rt.CameraRender(posicao=(0, -5, 3), alvo=(0, 0, 0))
    assert rt.renderizar([rt.MalhaRender(cubo, np.array([[0, 1, 2]]))], cam,
                         rt.OpcoesRender(largura=8, altura=8, amostras=2, passadas=2), cancelado=lambda: True) is None


def test_fundos_dos_presets():
    assert rt.fundo("ceu", 2, 2) is None
    assert rt.fundo("branco", 2, 3).tolist() == np.ones((2, 3, 3)).tolist()
    assert rt.fundo("preto", 1, 1).tolist() == [[[0.0, 0.0, 0.0]]]
    f = rt.fundo("degrade_escuro", 2, 2)
    # (0, 0): g = 0 → 0,06; (1, 1): x = y = 1/2, g = 0,5 → 0,06 + 0,40·0,5^1,3 = 0,06 + 0,40·0,40613 = 0,22245
    assert f[0, 0, 0] == pytest.approx(0.06) and f[1, 1, 1] == pytest.approx(0.22245, abs=1e-4)


def test_revelar_preset_compoe_sobre_o_fundo():
    branco, preto = rt.PRESETS["externo_branco"], rt.PRESETS["externo_preto"]
    import dataclasses
    p = dataclasses.replace(branco, exposicao=("fixa", 0.0), halo=0.0, contorno=0.0)
    # pixel 0: vazio (alfa 0) → o fundo; pixel 1: cheio, cor 1 → sRGB(ACES(1)); pixel 2: meia cobertura com a cor
    # 1 pré-multiplicada (0,5) → metade da cor do edifício + metade do fundo
    hdr = np.array([[[0, 0, 0, 0], [1, 1, 1, 1], [0.5, 0.5, 0.5, 0.5]]], float)
    cheio = float(rt.srgb(rt.aces(1.0)))
    img = rt.revelar_preset(hdr, p)
    assert img[0, 0].tolist() == [255] * 3
    assert int(img[0, 1, 0]) == round(cheio * 255)
    assert int(img[0, 2, 0]) == round((0.5 * cheio + 0.5) * 255)
    q = dataclasses.replace(preto, exposicao=("fixa", 0.0), halo=0.0, contorno=0.0)
    assert rt.revelar_preset(hdr, q)[0, 0].tolist() == [0, 0, 0]
    assert int(rt.revelar_preset(hdr, q)[0, 2, 0]) == round(0.5 * cheio * 255)


def test_luz_presa_a_camera():
    cam = rt.CameraRender(posicao=(10.0, 0.0, 0.0), alvo=(0.0, 0.0, 0.0))
    # da câmera em +X: azimute relativo 0 = luz atrás do observador (+X); 90 = +Y; elevação 90 = zênite
    assert rt.direcao_relativa(cam, 0.0, 0.0).tolist() == pytest.approx([1, 0, 0], abs=1e-12)
    assert rt.direcao_relativa(cam, 90.0, 0.0).tolist() == pytest.approx([0, 1, 0], abs=1e-12)
    assert rt.direcao_relativa(cam, 0.0, 90.0).tolist() == pytest.approx([0, 0, 1], abs=1e-12)
    with pytest.raises(ValueError):
        rt.preset("nenhum")


def test_superamostragem_reduz_a_imagem():
    img = np.zeros((8, 12, 3), np.uint8)
    assert rt.reduzir(img, 2).shape == (4, 6, 3) and rt.reduzir(img, 1) is img


@pytest.mark.parametrize("nome", sorted(rt.PRESETS))
def test_todos_os_presets_renderizam(nome, tmp_path):
    pytest.importorskip("mitsuba")
    cubo = np.array([[0, 0, 0], [2, 0, 0], [2, 2, 0], [0, 2, 0], [0, 0, 2], [2, 0, 2], [2, 2, 2], [0, 2, 2]], float)
    tri = np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5],
                    [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]])
    cam = rt.CameraRender(posicao=(12.0, -14.0, 10.0), alvo=(1.0, 1.0, 1.0))
    img = rt.renderizar([rt.MalhaRender(cubo, tri)], cam,
                        rt.OpcoesRender(largura=24, altura=16, amostras=4, passadas=1, preset=nome, superamostragem=2),
                        cache=tmp_path)
    assert img.shape == (16, 24, 3) and img.dtype == np.uint8
    # sem chão, o canto de cima fica no fundo do preset (com chão, a câmera alta vê o chão até o canto)
    canto = img[0, 0].tolist()
    esperado = {"branco": [255] * 3, "preto": [0] * 3}.get(rt.PRESETS[nome].fundo)
    if esperado is not None and rt.PRESETS[nome].chao is None:
        assert canto == esperado


def test_luz_de_area_pela_irradiancia():
    pytest.importorskip("mitsuba")
    rt.variante()
    cam = rt.CameraRender(posicao=(0.0, -50.0, 0.0), alvo=(0.0, 0.0, 0.0))
    # caixa de 0 a (3, 4, 0): diagonal 5 m; D = 3·5 = 15 m; meio lado a = 0,2·5 = 1 m; E = 2 →
    # L = 2·15² / (4·1²) = 112,5; azimute relativo 0 e elevação 0: a luz fica do lado da câmera, em (1,5; −13; 0)
    d = rt._luz_area(cam, (0, 0, 0), (3, 4, 0), 0.0, 0.0, 2.0, (1.0, 0.5, 0.0), 0.2)
    assert d["emitter"]["radiance"]["value"] == pytest.approx([112.5, 56.25, 0.0])
    m = np.array(d["to_world"].matrix, dtype=float)
    assert m[:3, 3].tolist() == pytest.approx([1.5, -13.0, 0.0], abs=1e-6)


def test_ajustes_dos_efeitos_e_da_luz():
    o = rt.OpcoesRender(preset="externo_branco", contorno=2.0, halo=0.1, sombra_macia=0.0, luz_dourada=1.0,
                        azul_sombra=2.0, intensidade_sol=0.5, azimute_sol=-30.0, elevacao_sol=20.0)
    base, p = rt.PRESETS["externo_branco"], rt.preset_ajustado(o)
    assert p.contorno == 1.0 and p.halo == 0.1 and p.tamanho_sol == 0.0       # contorno limitado a 1
    assert p.cor_sol == pytest.approx(rt.COR_LUZ_DOURADA)
    assert p.ceu == pytest.approx(tuple(2 * c for c in base.ceu))
    assert p.sol == pytest.approx((-30.0, 20.0, 0.5 * base.sol[2]))
    # meio-termo da luz dourada: média da branca e da dourada
    m = rt.preset_ajustado(rt.OpcoesRender(preset="externo_preto", luz_dourada=0.5)).cor_sol
    assert m == pytest.approx(tuple((a + b) / 2 for a, b in zip(rt.COR_LUZ_BRANCA, rt.COR_LUZ_DOURADA)))
    assert rt.preset_ajustado(rt.OpcoesRender(preset="externo_preto")) is rt.PRESETS["externo_preto"]


def test_halo_so_nas_partes_claras():
    escuro = np.full((20, 20, 3), 0.5)                   # abaixo do limiar: nada muda
    assert rt.halo(escuro, 1.0) == pytest.approx(escuro)
    s = np.zeros((41, 41, 3))
    s[20, 20] = 1.0                                       # ponto claro: o halo clareia a vizinhança e não passa de 1
    h = rt.halo(s, 1.0)
    assert h[20, 22, 0] > 0 and h.max() <= 1.0 and h[0, 0, 0] == pytest.approx(0.0, abs=1e-9)


def test_contorno_marca_silhueta_e_dobra():
    # passe de profundidade e normal: metade de cima vazia; embaixo duas faces (normais X e Y) divididas na coluna 5
    aov = np.zeros((10, 10, 4))
    aov[5:, :, 0] = 10.0
    aov[5:, :5, 1] = 1.0
    aov[5:, 5:, 2] = 1.0
    m = rt.arestas(aov)
    assert (m[5, 1:-1] > 0).all()                         # silhueta: a 1ª linha cheia
    assert (m[6:-1, 5] > 0).all() and (m[6:-1, 2] == 0).all()   # dobra na coluna 5; face lisa sem traço
    assert (m[:4] == 0).all()                             # vazio sem traço


def test_espessura_do_traco_por_peca():
    # Eng. Rodrigo, 01/12/2026: «ferro com aresta fina, concreto em corte com aresta grossa». Traço vertical de 1 px
    # na coluna 5 (11 × 11), à direita da peça grossa (colunas 0 a 4, espessura 3): a dobra é marcada de um lado só,
    # então a peça grossa vale no vizinho e o traço vira um quadrado de lado 2·3 − 1 = 5 px, colunas 3 a 7
    traco = np.zeros((11, 11))
    traco[:, 5] = 1.0
    e = np.ones((11, 11))
    e[:, :5] = 3.0
    g = rt.engrossar(traco, e)
    assert (g[5, 3:8] == 1.0).all() and g[5, 2] == 0.0 and g[5, 8] == 0.0
    # peça fina (0,5): o traço de 1 px fica com a metade da força; 0 apaga
    e = np.full((11, 11), 0.5)
    assert rt.engrossar(traco, e)[5, 5] == pytest.approx(0.5) and rt.engrossar(traco, e)[5, 4] == 0.0
    assert rt.engrossar(traco, np.zeros((11, 11))).max() == 0.0


def test_aresta_de_cada_malha_no_render(monkeypatch):
    # o passe do contorno lê o índice da malha vista em cada pixel e dá a ela a espessura MalhaRender.aresta
    pytest.importorskip("mitsuba")

    def cubo(x):
        v = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]], float)
        return v + [x, 0, 0], np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6],
                                        [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]])
    vistos = []
    real = rt.arestas
    monkeypatch.setattr(rt, "arestas", lambda a, semente=0, espessura=None: (vistos.append((np.array(a), espessura)),
                                                                            real(a, semente, espessura))[1])
    cam = rt.CameraRender(posicao=(1.5, -6.0, 4.0), alvo=(1.5, 0.5, 0.5), cima=(0.0, 0.0, 1.0), campo_visao=40.0)
    rt.renderizar([rt.MalhaRender(*cubo(0.0), aresta=3.0), rt.MalhaRender(*cubo(2.0), aresta=0.0)], cam,
                  rt.OpcoesRender(largura=80, altura=50, amostras=2, passadas=1, preset="externo_branco", motor="cpu"))
    aov, esp = vistos[0]
    assert esp is not None and aov.shape[-1] == 4
    cheio = aov[..., 0] > 0
    assert set(np.unique(esp[cheio])) == {0.0, 3.0}
    assert esp[cheio][:, None].shape[0] > 50 and (esp[:, :40][cheio[:, :40]] == 3.0).all()


def test_texturas_em_caminho_com_acento(tmp_path):
    # o Mitsuba não abre arquivo em caminho com acento: a pasta do Eng. Rodrigo é «.PROGRAMAÇÃO» e o render falhava
    # com «No such file or directory» na textura (Predator, 01/12/2026). Todo arquivo passado ao Mitsuba fica ASCII
    import shutil
    from pathlib import Path
    pasta = tmp_path / ".PROGRAMAÇÃO" / "concreto_granular"
    shutil.copytree(rt.PASTA_TEXTURAS / "concreto_granular", pasta)
    cache = tmp_path / "cache ção"
    d = rt._bsdf(rt.Material(textura=str(pasta), relevo=True, rugosidade_textura=True, forca_relevo=1.0), cache)
    nomes = []

    def coletar(x):
        if isinstance(x, dict):
            if "filename" in x:
                nomes.append(x["filename"])
            for v in x.values():
                coletar(v)
    coletar(d)
    assert len(nomes) == 3                                 # cor clareada, rugosidade e relevo
    assert all(n.isascii() and Path(n).exists() for n in nomes)
    assert str(rt.pasta_ascii(cache)).isascii()
    # o render com a textura do caminho com acento sai (antes: erro do parser do Mitsuba)
    pytest.importorskip("mitsuba")
    v = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], float)
    img = rt.renderizar([rt.MalhaRender(v, np.array([[0, 1, 2], [0, 2, 3]]),
                                        material=rt.Material(textura=str(pasta)))],
                        rt.CameraRender(posicao=(0.5, -3.0, 2.0), alvo=(0.5, 0.5, 0.0)),
                        rt.OpcoesRender(largura=16, altura=12, amostras=2, passadas=1, motor="cpu"), cache=cache)
    assert img.shape == (12, 16, 3)


def test_chao_abaixo_da_camera_que_olha_por_baixo():
    # laje vista de baixo com os pavimentos de baixo ocultos: o chão do preset ficava logo abaixo da laje, acima da
    # câmera, e o render saía preto (Predator, 05/12/2026). O chão desce a ALTURA_OLHO abaixo da câmera
    pytest.importorskip("mitsuba")
    import mitsuba as mi
    mi.set_variant("scalar_rgb")
    v = np.array([[0, 0, 3], [4, 0, 3], [4, 4, 3], [0, 4, 3]], float)
    m = rt.MalhaRender(v, np.array([[0, 2, 1], [0, 3, 2]]))
    baixo = rt.CameraRender(posicao=(2.0, -1.0, 1.0), alvo=(2.0, 2.0, 3.0))
    d = rt.cena([m], baixo, rt.OpcoesRender(largura=8, altura=8, preset="interno_branco"))
    z = np.array(mi.traverse(d["chao"])["vertex_positions"]).reshape(-1, 3)[:, 2]
    assert z == pytest.approx(1.0 - rt.ALTURA_OLHO)
    alto = rt.CameraRender(posicao=(2.0, -8.0, 9.0), alvo=(2.0, 2.0, 3.0))
    d = rt.cena([m], alto, rt.OpcoesRender(largura=8, altura=8, preset="interno_branco"))
    z = np.array(mi.traverse(d["chao"])["vertex_positions"]).reshape(-1, 3)[:, 2]
    assert z == pytest.approx(3.0 - rt.PRESETS["interno_branco"].folga_chao)


def test_media_em_blocos():
    # 4 × 6 com blocos 2 × 2 (largura 3): cada pixel é a média dos 4 do bloco, à mão
    a = np.arange(24, dtype=float).reshape(4, 6, 1)
    m = rt.media_em_blocos(a, 3)
    assert m.shape == (2, 3, 1)
    assert m[0, 0, 0] == pytest.approx((0 + 1 + 6 + 7) / 4) and m[1, 2, 0] == pytest.approx((16 + 17 + 22 + 23) / 4)
    assert rt.media_em_blocos(a, 640) is a


def test_relevo_com_forca(tmp_path):
    from PIL import Image
    # normal (0,6; 0; 0,8) → RGB (0,8; 0,5; 0,9)·255; com força 0,5: x = 0,3, z = √(1 − 0,09) = 0,95394
    px = np.round(np.array([0.8, 0.5, 0.9]) * 255).astype(np.uint8)
    Image.fromarray(np.tile(px, (2, 2, 1))).save(tmp_path / "n.png")
    out = rt.normal_com_forca(tmp_path / "n.png", tmp_path / "m.png", 0.5)
    n = np.asarray(Image.open(out), dtype=float)[0, 0] / 255 * 2 - 1
    x0 = px[0] / 255 * 2 - 1
    assert n[0] == pytest.approx(0.5 * x0, abs=0.01) and n[2] == pytest.approx(np.sqrt(1 - (0.5 * x0) ** 2), abs=0.01)
    p = rt.preset_ajustado(rt.OpcoesRender(preset="interno_branco", relevo=2.0))
    base = rt.PRESETS["interno_branco"]
    assert p.concreto.forca_relevo == pytest.approx(2 * base.concreto.forca_relevo)
    assert p.piso.forca_relevo == pytest.approx(2 * base.piso.forca_relevo)


def test_plano_de_passadas_limita_a_memoria():
    """Queda de 01/12/2026: Full HD «Boa» (1920 × 1080, 2×, 256 amostras em 8 passadas) pedia 3840·2160·32 =
    265 420 800 caminhos numa passada só. Com o limite 2^24 = 16 777 216: 16 777 216 // 8 294 400 = 2 amostras por
    passada, 256 / 2 = 128 passadas, imagem inteira numa faixa (2 · 8 294 400 = 16 588 800 ≤ 2^24)."""
    por, total, faixas = rt.plano_de_passadas(3840, 2160, 256, 8)
    assert (por, total, faixas) == (2, 128, [(0, 2160)])
    # 4K 2× (7680 × 4320 = 33 177 600 pixels > 2^24): 1 amostra por passada, faixas de 16 777 216 // 7680 = 2184 linhas
    por, total, faixas = rt.plano_de_passadas(7680, 4320, 512, 8)
    assert (por, total) == (1, 512) and faixas == [(0, 2184), (2184, 2136)]
    # imagem pequena: o plano pedido fica como está
    assert rt.plano_de_passadas(100, 100, 64, 8) == (8, 8, [(0, 100)])
    # nenhuma passada passa do limite e as faixas cobrem a altura toda
    for w, h, a, p in ((1920, 1080, 64, 8), (2560, 1440, 512, 8), (1600, 1600, 256, 8)):
        for k in (1, 2):
            por, total, faixas = rt.plano_de_passadas(k * w, k * h, a, p)
            assert max(n for _, n in faixas) * k * w * por <= rt.LIMITE_CAMINHOS and por * total >= a
            assert sum(n for _, n in faixas) == k * h


def test_render_em_faixas_igual_ao_inteiro(monkeypatch):
    """Com o limite baixo, a imagem sai em faixas do filme e tem que ser a mesma imagem (mesma média por região,
    dentro do ruído de Monte Carlo) que a renderizada de uma vez."""
    pytest.importorskip("mitsuba")
    cubo = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]], float)
    tri = np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5],
                    [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]])
    cam = rt.CameraRender(posicao=(3, -4, 2.5), alvo=(0.5, 0.5, 0.5), campo_visao=35)
    op = rt.OpcoesRender(largura=48, altura=40, amostras=64, passadas=1, preset="externo_preto", superamostragem=1)
    inteira = rt.renderizar([rt.MalhaRender(cubo, tri)], cam, op, hdr=True)
    chamadas = []
    monkeypatch.setattr(rt, "LIMITE_CAMINHOS", 48 * 12 * 16)       # 16 amostras por passada, faixas de 12 linhas
    em_faixas = rt.renderizar([rt.MalhaRender(cubo, tri)], cam, op, hdr=True,
                              andamento=lambda f, t: chamadas.append((f, t)))
    assert em_faixas.shape == inteira.shape == (40, 48, 4)
    assert chamadas[-1] == (16, 16)                                  # 4 passadas × 4 faixas (12, 12, 12, 4 linhas)
    for y in (0, 12, 24, 36):
        a, b = inteira[y:y + 4, :, :3].mean(), em_faixas[y:y + 4, :, :3].mean()
        assert b == pytest.approx(a, rel=0.08, abs=0.01)


# --- placa NVIDIA (01/12/2026, cartão «Os dois, NVIDIA primeiro») ---------------------------------------------------
def test_ordem_dos_motores():
    # auto e gpu tentam a placa primeiro; cpu nunca a usa
    assert rt.variantes_candidatas("auto") == ("cuda_ad_rgb", "llvm_ad_rgb", "scalar_rgb")
    assert rt.variantes_candidatas("gpu") == ("cuda_ad_rgb", "llvm_ad_rgb", "scalar_rgb")
    assert rt.variantes_candidatas("cpu") == ("llvm_ad_rgb", "scalar_rgb")


@pytest.mark.parametrize("cuda, llvm, motor, esperado", [
    (True, True, "auto", "cuda_ad_rgb"),
    (True, True, "cpu", "llvm_ad_rgb"),
    (False, True, "gpu", "llvm_ad_rgb"),      # pediu a placa sem NVIDIA: cai no processador
    (False, False, "auto", "scalar_rgb"),     # Windows sem LLVM (queda de 01/12, #891)
    (True, False, "cpu", "scalar_rgb"),
])
def test_escolha_da_variante(monkeypatch, cuda, llvm, motor, esperado):
    pytest.importorskip("mitsuba")
    import drjit as dr
    import mitsuba as mi
    monkeypatch.setattr(dr, "has_backend", lambda b: {dr.JitBackend.CUDA: cuda, dr.JitBackend.LLVM: llvm}[b])
    ativadas = []
    monkeypatch.setattr(mi, "set_variant", lambda v: ativadas.append(v))
    assert rt.escolher_variante(motor) == esperado
    assert ativadas == []                      # escolher não troca a variante
    assert rt.variante(motor) == esperado and ativadas == [esperado]


def test_remover_ruido_passa_guias_e_mantem_alfa(monkeypatch):
    # dublê do OptixDenoiser (a nuvem não tem placa NVIDIA): confere tamanho, guias e referencial da câmera
    pytest.importorskip("mitsuba")
    import mitsuba as mi
    rt.variante("cpu")
    chamadas = {}

    class Denoiser:
        def __init__(self, input_size, albedo, normals, temporal):
            chamadas["init"] = (int(input_size[0]), int(input_size[1]), albedo, normals, temporal)

        def __call__(self, ruidosa, albedo, normals, to_sensor):
            chamadas["guias"] = (np.array(albedo), np.array(normals), to_sensor)
            return mi.TensorXf(np.full(np.array(ruidosa).shape, 0.5, dtype=np.float32))

    monkeypatch.setattr(mi, "OptixDenoiser", Denoiser, raising=False)
    monkeypatch.setattr(mi, "TensorXf", lambda a: np.asarray(a), raising=False)
    rgba = np.random.default_rng(1).random((3, 5, 4))
    guias = np.concatenate([np.full((3, 5, 3), 0.2), np.tile([0.0, 0.0, 1.0], (3, 5, 1))], axis=-1)
    out = rt.remover_ruido(rgba, guias, "T")
    assert chamadas["init"] == (5, 3, True, True, False)     # input_size = (largura, altura)
    al, nn, t = chamadas["guias"]
    assert al.shape == (3, 5, 3) and np.allclose(al, 0.2) and np.allclose(nn[..., 2], 1.0) and t == "T"
    assert np.allclose(out[..., :3], 0.5) and np.allclose(out[..., 3], rgba[..., 3])


def test_remover_ruido_sem_negativo_nem_nan(monkeypatch):
    pytest.importorskip("mitsuba")
    import mitsuba as mi
    rt.variante("cpu")

    class Denoiser:
        def __init__(self, **k):
            pass

        def __call__(self, ruidosa, **k):
            a = np.full(np.array(ruidosa).shape, 0.4, dtype=np.float32)
            a[0, 0] = (-0.2, np.nan, 0.1)
            return a

    monkeypatch.setattr(mi, "OptixDenoiser", Denoiser, raising=False)
    monkeypatch.setattr(mi, "TensorXf", lambda a: np.asarray(a), raising=False)
    out = rt.remover_ruido(np.ones((2, 2, 4)), np.ones((2, 2, 6)), None)
    assert out[0, 0, :3].tolist() == pytest.approx([0.0, 0.0, 0.1]) and np.allclose(out[1, 1, :3], 0.4)


def test_sem_placa_nao_chama_o_removedor(monkeypatch):
    pytest.importorskip("mitsuba")
    monkeypatch.setattr(rt, "remover_ruido", lambda *a: (_ for _ in ()).throw(AssertionError("chamou")))
    tri = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], float)
    cam = rt.CameraRender(posicao=(0, -5, 3), alvo=(0, 0, 0))
    usadas = []
    img = rt.renderizar([rt.MalhaRender(tri, np.array([[0, 1, 2]]))], cam,
                        rt.OpcoesRender(largura=8, altura=8, amostras=2, passadas=1, motor="cpu", remover_ruido=True),
                        informar=usadas.append)
    assert img.shape == (8, 8, 3) and not usadas[0].startswith("cuda")


def test_render_na_variante_escalar(monkeypatch):
    # Windows sem LLVM e sem placa (queda no Predator, 01/12/2026): na escalar o mi.Float não aceita vetor
    pytest.importorskip("mitsuba")
    import drjit as dr
    monkeypatch.setattr(dr, "has_backend", lambda b: False)
    tri = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], float)
    cam = rt.CameraRender(posicao=(0, -5, 3), alvo=(0, 0, 0))
    usadas = []
    img = rt.renderizar([rt.MalhaRender(tri, np.array([[0, 1, 2]]))], cam,
                        rt.OpcoesRender(largura=6, altura=4, amostras=1, passadas=1), informar=usadas.append)
    assert usadas == ["scalar_rgb"] and img.shape == (4, 6, 3)


def test_placa_sem_optix_cai_no_processador(monkeypatch):
    # driver antigo: a sonda do OptiX falha no processo à parte e o render vai para o processador
    pytest.importorskip("mitsuba")
    import drjit as dr
    monkeypatch.setattr(dr, "has_backend", lambda b: True)
    monkeypatch.setattr(rt, "_SONDAS", {"externo_branco": False})
    assert rt.variante("auto", "externo_branco") == "llvm_ad_rgb"
    monkeypatch.setattr(rt, "_SONDAS", {"externo_branco": True})
    import mitsuba as mi
    monkeypatch.setattr(mi, "set_variant", lambda v: None)
    assert rt.variante("auto", "externo_branco") == "cuda_ad_rgb"


def test_sonda_em_processo_a_parte_sem_placa(monkeypatch):
    # sem placa NVIDIA na nuvem: o processo filho falha e a resposta é «não», sem derrubar este processo
    pytest.importorskip("mitsuba")
    monkeypatch.setattr(rt, "_SONDAS", {})
    import drjit as dr
    if dr.has_backend(dr.JitBackend.CUDA):
        pytest.skip("máquina com placa NVIDIA")
    assert rt.optix_funciona("externo_branco", tempo=120) is False and rt._SONDAS == {"externo_branco": False}


def test_com_removedor_filtro_caixa_e_guias_limpas(monkeypatch):
    # ruído correlacionado pelo filtro tenda o removedor quase não tira (Predator, 01/12/2026: só 18 % menos erro);
    # com o removedor o filme usa o filtro caixa, e as guias saem com AMOSTRAS_GUIAS amostras
    pytest.importorskip("mitsuba")
    import mitsuba as mi
    real = rt.variante
    monkeypatch.setattr(rt, "variante", lambda motor, preset=None: (real("cpu"), "cuda_ad_rgb")[1])
    filtros, amostras, guias = [], [], []
    carregar, render = mi.load_dict, mi.render
    monkeypatch.setattr(mi, "load_dict", lambda d, **k: (
        filtros.append(d["sensor"]["film"]["rfilter"]["type"]) if "sensor" in d else None, carregar(d, **k))[1])
    monkeypatch.setattr(mi, "render", lambda sc, spp, seed=0: (amostras.append(spp), render(sc, spp=spp, seed=seed))[1])
    monkeypatch.setattr(rt, "remover_ruido", lambda rgba, g, t: (guias.append(g.shape), rgba)[1])
    tri = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], float)
    cam = rt.CameraRender(posicao=(0, -5, 3), alvo=(0, 0, 0))
    rt.renderizar([rt.MalhaRender(tri, np.array([[0, 1, 2]]))], cam,
                  rt.OpcoesRender(largura=8, altura=6, amostras=2, passadas=1, preset="externo_sol"))
    assert filtros == ["box", "box"] and amostras == [2, rt.AMOSTRAS_GUIAS] and guias == [(6, 8, 6)]


def test_contorno_sem_pontos_na_laje_vista_de_raspao(monkeypatch):
    # laje plana 20 × 20 m vista de raspão (câmera a 4 m de altura e 25 m de distância): o contorno só pode marcar a
    # silhueta. Com 4 amostras sorteadas no passe de profundidade marcava milhares de pontos pela laje (Predator,
    # 01/12/2026); com uma amostra no centro do pixel, nenhum
    pytest.importorskip("mitsuba")
    v = np.array([[-10, -10, 0], [10, -10, 0], [10, 10, 0], [-10, 10, 0]], float)
    t = np.array([[0, 1, 2], [0, 2, 3]])
    cam = rt.CameraRender(posicao=(0.0, -25.0, 4.0), alvo=(0.0, 0.0, 0.0), cima=(0.0, 0.0, 1.0), campo_visao=30.0)
    aovs, mascaras = [], []
    real = rt.arestas
    monkeypatch.setattr(rt, "arestas", lambda a, semente=0, **kw: (aovs.append(np.array(a)),
                                                                    mascaras.append(real(a, semente)), mascaras[-1])[2])
    rt.renderizar([rt.MalhaRender(v, t)], cam, rt.OpcoesRender(largura=320, altura=180, amostras=2, passadas=1,
                                                               preset="externo_branco", motor="cpu"))
    cheio = aovs[0][..., 0] > 0
    interior = cheio.copy()
    for eixo in (0, 1):
        for passo in (1, -1):
            interior &= np.roll(cheio, passo, eixo)
    for eixo in (0, 1):                      # a 2 px da silhueta
        for passo in (1, -1):
            interior &= np.roll(interior, passo, eixo)
    assert interior.sum() > 5000 and int((mascaras[0][interior] > 0).sum()) == 0
