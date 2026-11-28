"""Vista 3D no estilo do Trimble Connect (thread «Visualizador 3D», regra do Eng. Rodrigo de 27/11/2026: o estilo do
Trimble é o padrão de toda vista 3D). Oráculos: cores e câmera medidas nas capturas do mesmo edifício no Trimble
(visualizador-3d/trimble/mesmo-modelo/) e cálculo manual da posição da câmera."""
import math

import pytest

from estructo.modelo import arquivo


@pytest.fixture
def janela(qtbot):
    from estructo_ui.vista3d.janela import JanelaVista3D
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    j = JanelaVista3D(projeto.edificios[0])
    qtbot.addWidget(j)
    return j


def test_renderer_novo_ja_nasce_no_estilo_do_trimble():
    from estructo_ui.vista3d.renderer_vtk import RendererVTK
    r = RendererVTK(ssao=False)
    assert r.aparencia_trimble and r.selecao_contorno
    # fundo #EEEEEE (238/255 = 0,933), o padrão do Trimble Connect
    assert r.ren.GetBackground() == pytest.approx((238 / 255,) * 3, abs=1e-3)


def test_cores_padrao_viram_um_concreto_so_e_cor_do_usuario_fica():
    from estructo_ui.vista3d.renderer_vtk import COR_CONCRETO_TRIMBLE, RendererVTK
    r = RendererVTK(ssao=False)
    assert r._cor_do_tipo("Laje") == COR_CONCRETO_TRIMBLE
    assert r._cor_do_tipo("Pilar") == COR_CONCRETO_TRIMBLE
    assert r._cor_do_tipo("Bloco") == COR_CONCRETO_TRIMBLE          # sem cor própria: a da viga, que é padrão
    r.estilo.cores["Pilar"] = (1.0, 0.0, 0.0)
    assert r._cor_do_tipo("Pilar") == (1.0, 0.0, 0.0)
    assert r._cor_do_tipo("Cubeta") != COR_CONCRETO_TRIMBLE         # cores extras (cubeta azul) continuam


def test_luz_medida_no_trimble():
    # oráculo: tons do Trimble (IFC v3, c = 195) separados pela orientação da face, com a normal n na câmera e n·v:
    # frente (0; 0; 1) 199 (1,00); −y (−0,755; −0,203; 0,624) 163; +x (0,656; −0,233; 0,718) 164; topo a meia altura
    # (0; 0,951; 0,309) 144; na frontal, topo (0; 0,99; 0,14) 165 e fundo (0; −0,99; 0,14) 155. Cálculo manual de
    # v = 0,529 + 0,484 · max(0, n·L) + 0,751 · (1 − n·v)^8, L = (−0,056; 0,067; 0,996) / 0,99982:
    # frente n·L 0,9962 → 1,0112 c = 197,2; −y 0,6503 (brilho 0,0003) → 164,6; +x 0,6629 → 165,7; topo 0,3715 e brilho
    # 0,751 · 0,691^8 = 0,0390 → 145,8; topo da frontal 0,2058 e 0,751 · 0,86^8 = 0,2247 → 166,4; fundo 0,0731 → 153,9.
    # Todos a ≤ 3 do medido.
    import numpy as np
    from estructo_ui.vista3d.renderer_vtk import (AMBIENTE_TRIMBLE, BRILHO_RASANTE_TRIMBLE, DIFUSA_TRIMBLE,
                                                  LUZ_TRIMBLE, POTENCIA_RASANTE_TRIMBLE, RendererVTK)
    r = RendererVTK(ssao=False)
    luz = r.ren.GetLights().GetItemAsObject(0)
    assert luz.LightTypeIsCameraLight()
    L = np.asarray(LUZ_TRIMBLE) / np.linalg.norm(LUZ_TRIMBLE)
    casos = [((0, 0, 1), 1.00, 199, 197.2), ((-0.755, -0.203, 0.624), 0.624, 163, 164.6),
             ((0.656, -0.233, 0.718), 0.718, 164, 165.7), ((0, 0.951, 0.309), 0.309, 144, 145.8),
             ((0, 0.99, 0.14), 0.14, 165, 166.4), ((0, -0.99, 0.14), 0.14, 155, 153.9)]
    for n, nv, medido, manual in casos:
        calculado = 195 * (AMBIENTE_TRIMBLE + DIFUSA_TRIMBLE * max(0.0, float(np.dot(n, L)))
                           + BRILHO_RASANTE_TRIMBLE * (1 - nv) ** POTENCIA_RASANTE_TRIMBLE)
        assert calculado == pytest.approx(manual, abs=0.1)
        assert abs(calculado - medido) <= 3


def _pixel_do_centro(r, janela):
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter
    r.desenhar()
    janela.Render()
    f = vtkWindowToImageFilter()
    f.SetInput(janela)
    f.ReadFrontBufferOff()
    f.Update()
    img = f.GetOutput()
    w, h, _ = img.GetDimensions()
    return vtk_to_numpy(img.GetPointData().GetScalars()).reshape(h, w, -1)[h // 2, w // 2, :3].astype(float)


def test_topo_visto_de_raspao_clareia_como_no_trimble():
    # laje de 200 × 200 m, projeção paralela. Oráculo manual (canal vermelho, concreto 0,765):
    # de cima (n·v = 1, n na câmera (0; 0; 1)): n·L = 0,996 / 0,99982 = 0,9962 → 0,529 + 0,484 · 0,9962 = 1,0112 →
    # 255 · 0,765 · 1,0112 = 197,3.
    # de raspão, elevação com sen e = 0,2 (n·v = 0,2; n na câmera (0; cos e; sen e) = (0; 0,9798; 0,2)):
    # n·L = (0,067 · 0,9798 + 0,996 · 0,2) / 0,99982 = 0,2649; brilho 0,751 · 0,8^8 = 0,1260 → 0,529 + 0,1282 + 0,1260 =
    # 0,7832 → 152,8 (sem o brilho rasante seria 128,2).
    import math
    from vtkmodules.vtkRenderingCore import vtkRenderWindow
    from estructo.cena3d import Camera
    from estructo.geometria.solidos import Prisma
    from estructo_ui.vista3d.renderer_vtk import RendererVTK
    janela = vtkRenderWindow()
    janela.SetOffScreenRendering(1)
    janela.SetMultiSamples(0)
    janela.SetSize(120, 120)
    r = RendererVTK(janela, ssao=False)
    r.adicionar(Prisma("L1:0", "L1", "Laje", "pav", 1, ((-100.0, -100.0), (100.0, -100.0), (100.0, 100.0),
                                                       (-100.0, 100.0)), (), -0.1, 0.0))
    r.definir_camera(Camera((0.0, 0.0, 0.0), (0.0, 0.0, 50.0), (0.0, 1.0, 0.0), True, 0.6, 4.0))
    assert _pixel_do_centro(r, janela)[0] == pytest.approx(197.3, abs=1.5)
    e = math.asin(0.2)
    r.definir_camera(Camera((0.0, 0.0, 0.0), (0.0, -50.0 * math.cos(e), 50.0 * math.sin(e)), (0.0, 0.0, 1.0),
                            True, 0.6, 4.0))
    assert _pixel_do_centro(r, janela)[0] == pytest.approx(152.8, abs=1.5)
    janela.Finalize()


def test_estilo_trimble_sem_ssao_e_aresta_de_um_pixel_e_meio():
    # a oclusão de ambiente do VTK desenha as faces sem o deslocamento de profundidade e quebra as arestas
    from estructo.geometria.solidos import Prisma
    from estructo_ui.vista3d.renderer_vtk import LARGURA_ARESTA_TRIMBLE, RendererVTK
    r = RendererVTK(ssao=True)
    assert not r.ren.GetUseSSAO()
    r.adicionar(Prisma("L1:0", "L1", "Laje", "pav", 1, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)), (), 0.0, 0.1))
    r.atualizar()
    lote = next(iter(r.lotes.values()))
    assert lote.linhas.GetProperty().GetLineWidth() == LARGURA_ARESTA_TRIMBLE == 1.5
    r.definir_aparencia_trimble(False)
    assert r.ren.GetUseSSAO()


def test_cubeta_fora_do_estilo_trimble():
    # a cubeta (fôrma recuperável) é vazio depois da desforma: o Trimble mostra só as nervuras
    from estructo.geometria.solidos import Prisma
    from estructo_ui.vista3d.renderer_vtk import RendererVTK
    r = RendererVTK(ssao=False)
    ret = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))
    r.adicionar(Prisma("C1:0", "L1#cubeta:1", "Cubeta", "pav", 1, ret, (), 0.0, 0.2))
    r.adicionar(Prisma("E1:0", "L2#cubeta:1", "Enchimento", "pav", 1, ret, (), 0.0, 0.2))
    lotes = {lote.chave[1]: lote for lote in r.lotes.values()}
    assert r._desenhados(lotes["Cubeta"]) == []
    assert len(r._desenhados(lotes["Enchimento"])) == 1
    r.definir_aparencia_trimble(False)
    assert len(r._desenhados(lotes["Cubeta"])) == 1


def test_axonometrica_com_a_camera_medida_no_trimble(janela):
    from estructo_ui.vista3d.janela import AXON_AZIMUTE, AXON_CAMPO, AXON_DISTANCIA, AXON_ELEVACAO
    janela.vista_padrao(None)
    cam = janela.vista.cena.camera
    caixa = janela.vista.cena.caixa(janela.vista.cena.mostrados())
    diagonal = math.dist(caixa[:3], caixa[3:])
    d = [p - a for p, a in zip(cam.posicao, cam.alvo)]
    # manual: distância = 1,601 × diagonal; elevação = asen(dz/dist) = 18°; azimute = atan2(dy, dx) = −41°
    assert math.hypot(*d) == pytest.approx(AXON_DISTANCIA * diagonal)
    assert math.degrees(math.asin(d[2] / math.hypot(*d))) == pytest.approx(AXON_ELEVACAO)
    assert math.degrees(math.atan2(d[1], d[0])) == pytest.approx(AXON_AZIMUTE)
    assert math.degrees(cam.campo_visao) == pytest.approx(AXON_CAMPO)
    assert (AXON_AZIMUTE, AXON_ELEVACAO, AXON_CAMPO, AXON_DISTANCIA) == (-41.0, 18.0, 35.0, 1.601)
    assert not janela.vista.ortogonal.isChecked()


def test_paineis_acham_a_janela_por_referencia_fraca(janela):
    # sem ciclo painel ↔ janela: a janela fechada sai da memória na hora (o pytest-qt a fecha de novo no fim)
    paineis = [w for w in janela.findChildren(object) if hasattr(w, "_ref_janela")]
    assert len(paineis) >= 4
    assert all(p.janela is janela for p in paineis)


def _um_elemento(janela, tipo):
    cena = janela.vista.cena
    return next(i for i, ps in cena.por_elemento.items() if ps and ps[0].tipo == tipo)


def test_barra_de_selecao_com_os_botoes_e_a_cor_do_trimble(janela):
    # oráculo: barra do Trimble Connect medida no navegador (27–28/11/2026): fundo #363545, botões 40 × 40 com ícone
    # de 24 px, nesta ordem, um separador e «Alterar visibilidade ▲» por último
    from estructo_ui.vista3d.janela import COR_BARRA_SELECAO
    barra = janela.barra_selecao
    assert COR_BARRA_SELECAO.lower() == "#363545"
    assert list(barra.botoes) == ["propriedades", "anexo", "enquadrar", "caixa_corte", "cor", "ocultar",
                                  "ocultar_outros", "alterar_visibilidade"]
    assert barra.botoes["anexo"].isEnabled()              # 28/11/2026: anexos dos itens da compatibilização
    assert barra.botoes["cor"].iconSize().width() == 24
    textos = [a.text() for a in barra.menu_visibilidade.actions()]
    assert textos == ["Exibir todos os objetos ocultos", "", "Isolar camadas", "Desisolar todas as camadas"]


def test_menu_de_cor_com_6_por_5_e_transparencia(janela):
    menu = janela.barra_selecao.menu_cor
    assert len(menu.botoes_cor) == 30
    assert menu.transparencia.maximum() == 95
    assert menu.findChild(object, "tc_restaurar_cor") is not None
    assert menu.findChild(object, "tc_cor_personalizada") is not None


def test_caixa_de_corte_em_volta_da_selecao(janela):
    # a caixa envolve a seleção com folga: o pilar escolhido cabe inteiro e a caixa é menor que o edifício
    vista = janela.vista
    cena = vista.cena
    pilar = _um_elemento(janela, "Pilar")
    vista.selecionar([pilar])
    janela.barra_selecao.caixa_na_selecao()
    assert vista.caixa_corte.isChecked()
    c = cena.corte
    ps = cena.caixa(cena.por_elemento[pilar])
    tudo = cena.caixa(cena.prismas())
    # como a «Caixa de fixação» do Trimble: justa na seleção, 1 mm para dentro (as faces que encostam saem cortadas,
    # com o contorno verde)
    for k in range(3):
        assert c.minimo[k] == pytest.approx(ps[k] + 0.001) and c.maximo[k] == pytest.approx(ps[k + 3] - 0.001)
    assert (c.maximo[0] - c.minimo[0]) < (tudo[3] - tudo[0])


def test_isolar_e_desisolar_camadas(janela):
    vista = janela.vista
    cena = vista.cena
    pilar = _um_elemento(janela, "Pilar")
    viga = _um_elemento(janela, "Viga")
    vista.selecionar([pilar])
    barra = janela.barra_selecao
    barra.isolar_camadas()
    escondidos = cena.escondidos()
    assert viga in escondidos and pilar not in escondidos
    assert not any(cena.por_elemento[i][0].tipo == "Pilar" for i in escondidos)
    barra.desisolar_camadas()
    assert viga not in cena.escondidos()


def test_caixa_concluida_com_arestas_finas_e_corte_verde_agua(janela):
    # oráculo: caixa concluída no Trimble (tm-62): 12 arestas cinza finas e o contorno do corte em verde-água
    # (mediana da captura 117/201/178 → 0,459/0,788/0,698)
    from estructo_ui.vista3d.renderer_vtk import COR_CONTORNO_CORTE_TRIMBLE
    vista = janela.vista
    pilar = _um_elemento(janela, "Pilar")
    vista.selecionar([pilar])
    janela.barra_selecao.caixa_na_selecao()
    r = vista.renderer
    r.atualizar()
    ator = r._arestas_caixa
    assert ator is not None and ator.GetVisibility()
    assert ator.GetMapper().GetInput().GetNumberOfLines() == 12
    assert ator.GetProperty().GetLineWidth() == 1.25
    assert r.lotes_corte
    assert r.lotes_corte[0].linhas.GetProperty().GetColor() == pytest.approx(COR_CONTORNO_CORTE_TRIMBLE)
    assert COR_CONTORNO_CORTE_TRIMBLE == pytest.approx((117 / 255, 201 / 255, 178 / 255), abs=0.01)
    # o brilho «tipo neon» (pedido de 28/11/2026): halo claro mais largo sob o núcleo
    halo = r.lotes_corte[0].halo
    assert halo is not None and halo.GetProperty().GetLineWidth() > r.lotes_corte[0].linhas.GetProperty().GetLineWidth()
    assert 0.0 < halo.GetProperty().GetOpacity() < 1.0
    # em degradê (28/11/2026, «no Trimble fica mais bonito»): camada de dentro mais forte e mais estreita que a de fora
    assert all(lote.solido.GetTexture() is None for lote in r.lotes_corte)   # seção lisa, sem hachura
    brilho = r.lotes_corte[0].brilho
    assert brilho is not None
    assert r.lotes_corte[0].linhas.GetProperty().GetLineWidth() < brilho.GetProperty().GetLineWidth() \
        < halo.GetProperty().GetLineWidth()
    assert brilho.GetProperty().GetOpacity() > halo.GetProperty().GetOpacity()
    vista.caixa_corte.setChecked(False)
    r.atualizar()
    assert r._arestas_caixa is None


def _laje_repetida(janela):
    cena = janela.vista.cena
    return next(i for i, ps in cena.por_elemento.items() if ps[0].tipo == "Laje" and len(cena.pecas_de(i)) > 1)


def test_peca_seleciona_cor_e_transparencia_so_numa_repeticao(janela):
    # decisão do Eng. Rodrigo (28/11/2026): o clique pega só a ocorrência do pavimento, como um objeto do IFC no Trimble
    from estructo.cena3d import elemento_da_chave, peca_de
    vista = janela.vista
    cena = vista.cena
    laje = _laje_repetida(janela)
    pecas = cena.pecas_de(laje)
    uma = pecas[1]
    assert elemento_da_chave(uma) == laje and cena.chave_escolhida(uma) == uma
    assert len(cena.prismas_de(uma)) == 1
    vista.selecionar([uma])
    assert cena.selecao == {uma}
    janela.barra_selecao.menu_cor.aplicar_cor((1.0, 0.0, 0.0))
    janela.barra_selecao.menu_cor.aplicar_transparencia(50)
    r = vista.renderer
    r.atualizar()
    pintadas = [p for p in cena.por_elemento[laje] if r._transparente(p)]
    assert [peca_de(p) for p in pintadas] == [uma]
    assert r._alfa(pintadas[0]) == pytest.approx(0.5)
    # elemento que não se repete: o clique devolve o próprio elemento
    unica = next(i for i, ps in cena.por_elemento.items() if len(cena.pecas_de(i)) == 1)
    assert cena.chave_escolhida(cena.pecas_de(unica)[0]) == unica


def test_peca_isolada_esconde_as_outras_repeticoes(janela):
    vista = janela.vista
    cena = vista.cena
    laje = _laje_repetida(janela)
    pecas = cena.pecas_de(laje)
    vista.selecionar([pecas[0]])
    vista.isolar_selecao()
    escondidos = cena.escondidos()
    assert set(pecas[1:]) <= escondidos and pecas[0] not in escondidos and laje not in escondidos
    assert {p.elemento_id for p in cena.mostrados()} == {laje} and len(cena.mostrados()) == 1
    vista.mostrar_tudo()
    vista.selecionar([pecas[2]])
    vista.ocultar_selecao()
    assert len([p for p in cena.mostrados() if p.elemento_id == laje]) == len(pecas) - 1


def test_clique_duplo_na_peca_pega_o_elemento_todo(janela, monkeypatch):
    vista = janela.vista
    laje = _laje_repetida(janela)
    uma = vista.cena.pecas_de(laje)[2]
    monkeypatch.setattr(vista, "escolher_no_pixel", lambda x, y: uma)
    recebidos = []
    vista.elementoClicado.connect(lambda ident, aditivo: recebidos.append(ident))
    vista.clicar(100, 100)
    vista.clicar(100, 100)
    assert recebidos == [uma, laje]
