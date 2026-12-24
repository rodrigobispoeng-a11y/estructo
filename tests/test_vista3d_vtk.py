"""I.3: malha dos prismas e renderer VTK da Cena3D (ADR-0005). Sem janela: VTK fora da tela.

Oráculos por contagem manual:
- Caixa (prisma de base com 4 vértices): 8 pontos, 2·2 + 2·4 = 12 triângulos, 4·3 = 12 arestas.
- Laje 5 × 4 com furo 1 × 1: planta com 8 vértices e 1 furo → 8 + 2 − 2 = 8 triângulos por tampa; paredes
  2·(4 + 4) = 16; total 2·8 + 16 = 32 triângulos; arestas 3·(4 + 4) = 24.
- Volume pelo teorema da divergência (soma de det(v0, v1, v2)/6 sobre os triângulos, normais para fora):
  caixa 0,2 × 0,4 × 3 = 0,24 m³; laje (20 − 1) × 0,12 = 2,28 m³.
- Lotes: um por (pavimento, tipo). Edifício de teste da I.1: pilar em 2 pavimentos, viga e laje em um cada
  → pilar no térreo, pilar no tipo, viga no tipo, laje no térreo = 4 lotes.
"""
import math

import pytest

np = pytest.importorskip("numpy")
from estructo.cena3d import Camera, Cena3D, PlanoCorte  # noqa: E402
from estructo.geometria.solidos import Prisma  # noqa: E402
from estructo_ui.vista3d.malha import malha_de_prismas  # noqa: E402

from tests.test_cena3d import _edificio  # noqa: E402


def _volume(m):
    v = m.pontos[m.triangulos]
    return float(np.einsum("ij,ij->i", v[:, 0], np.cross(v[:, 1], v[:, 2])).sum() / 6)


def test_malha_da_caixa():
    p = Prisma("a", "e", "Pilar", "pav", 1, ((0, 0), (0.2, 0), (0.2, 0.4), (0, 0.4)), z0=0.0, z1=3.0)
    m = malha_de_prismas([p])
    assert (len(m.pontos), len(m.triangulos), len(m.arestas)) == (8, 12, 12)
    assert _volume(m) == pytest.approx(0.24)
    # contorno horário dá a mesma malha para fora
    q = Prisma("b", "e", "Pilar", "pav", 1, ((0, 0.4), (0.2, 0.4), (0.2, 0), (0, 0)), z0=0.0, z1=3.0)
    assert _volume(malha_de_prismas([q])) == pytest.approx(0.24)


def test_malha_guardada_pelos_mesmos_prismas_e_refeita_com_outros():
    """J.7: as vistas 3D abertas pedem a mesma malha; prismas novos (mesmo iguais) refazem, e a conta não muda."""
    p = Prisma("a", "e", "Pilar", "pav", 1, ((0, 0), (0.2, 0), (0.2, 0.4), (0, 0.4)), z0=0.0, z1=3.0)
    q = Prisma("b", "f", "Pilar", "pav", 1, ((1, 0), (1.2, 0), (1.2, 0.4), (1, 0.4)), z0=0.0, z1=3.0)
    m = malha_de_prismas([p, q])
    assert malha_de_prismas([p, q]) is m
    assert malha_de_prismas([q, p]) is not m and _volume(malha_de_prismas([q, p])) == pytest.approx(0.48)
    r = Prisma("b", "f", "Pilar", "pav", 1, ((1, 0), (1.5, 0), (1.5, 0.4), (1, 0.4)), z0=0.0, z1=3.0)
    assert _volume(malha_de_prismas([p, r])) == pytest.approx(0.24 + 0.6)     # 0,2·0,4·3 + 0,5·0,4·3


def test_malha_da_laje_com_furo_e_varios_prismas():
    laje = Prisma("l", "L1", "Laje", "pav", 1, ((0, 0), (5, 0), (5, 4), (0, 4)),
                  furos=(((1, 1), (2, 1), (2, 2), (1, 2)),), z0=2.88, z1=3.0)
    m = malha_de_prismas([laje])
    assert (len(m.triangulos), len(m.arestas)) == (32, 24)
    assert _volume(m) == pytest.approx(19 * 0.12)
    caixa = Prisma("a", "e", "Pilar", "pav", 1, ((0, 0), (0.2, 0), (0.2, 0.4), (0, 0.4)), z0=0.0, z1=3.0)
    m2 = malha_de_prismas([laje, caixa])
    assert list(np.bincount(m2.elemento)) == [32, 12]
    assert _volume(m2) == pytest.approx(19 * 0.12 + 0.24)
    assert malha_de_prismas([]).triangulos.shape == (0, 3)


def test_malha_em_coordenadas_utm_fica_exata():
    x0, y0 = 500_000.0, 7_400_000.0
    p = Prisma("a", "e", "Pilar", "pav", 1, ((x0, y0), (x0 + 0.2, y0), (x0 + 0.2, y0 + 0.4), (x0, y0 + 0.4)),
               z0=0.0, z1=3.0)
    m = malha_de_prismas([p])
    assert m.pontos.dtype == np.float64
    assert m.pontos[:, 0].max() - m.pontos[:, 0].min() == pytest.approx(0.2, abs=1e-9)


vtk = pytest.importorskip("vtkmodules")


@pytest.fixture
def renderer():
    from estructo_ui.vista3d.renderer_vtk import RendererVTK      # registra a fábrica do OpenGL antes da janela
    from vtkmodules.vtkRenderingCore import vtkRenderWindow
    janela = vtkRenderWindow()
    janela.SetOffScreenRendering(1)
    janela.SetSize(320, 200)
    r = RendererVTK(janela, ssao=False)
    yield r
    janela.Finalize()


def test_lotes_por_pavimento_e_tipo_e_atualizacao_por_diferenca(renderer):
    e = _edificio()
    cena = Cena3D(renderer)
    cena.carregar(e)
    assert renderer.atualizar() == 4 and len(renderer.lotes) == 4
    assert {k[1] for k in renderer.lotes} == {"Pilar", "Viga", "Laje"}
    assert renderer.atualizar() == 0                          # nada mudou: nada refeito
    # tirar a viga: só o lote da viga muda (e some, porque ficou vazio)
    viga = next(p for p in cena.prismas() if p.tipo == "Viga")
    for p in cena.por_elemento.pop(viga.elemento_id):
        renderer.remover(p.id)
    assert renderer.atualizar() == 1 and len(renderer.lotes) == 3
    n_atores = renderer.ren.GetActors().GetNumberOfItems()
    assert n_atores == 2 * 3                                  # sólido e arestas por lote
    renderer.desenhar()


def test_estados_selecao_corte_e_camera(renderer):
    e = _edificio()
    cena = Cena3D(renderer)
    cena.carregar(e)
    renderer.atualizar()
    terreo, tipo, _cob = sorted(e.pavimentos, key=lambda p: p.cota)
    cena.definir_modo("isolado", terreo.id)
    for (pav, _), lote in renderer.lotes.items():
        assert bool(lote.solido.GetVisibility()) == (pav == terreo.id)
    cena.definir_modo("vizinhos", tipo.id)          # o de baixo (Térreo) e o de cima (Cobertura) esmaecidos
    for (pav, _), lote in renderer.lotes.items():
        assert lote.solido.GetVisibility()
        assert lote.solido.GetProperty().GetOpacity() == pytest.approx(1.0 if pav == tipo.id else 0.25)
    pilar = e.pilares[0].id
    cena.selecionar([pilar])
    renderer.atualizar()
    assert set(renderer.lote_selecao.prismas) == {p.id for p in cena.por_elemento[pilar]}
    cena.cortar(PlanoCorte((1.0, 0.0, 0.0), (1.0, 0.0, 0.0)))
    for lote in (*renderer.lotes.values(), renderer.lote_selecao):
        assert lote.solido.GetMapper().GetClippingPlanes().GetNumberOfItems() == 1
    cena.cortar(None)
    assert all(l.solido.GetMapper().GetClippingPlanes().GetNumberOfItems() == 0 for l in renderer.lotes.values())
    cam = Camera((1.0, 2.0, 3.0), (11.0, -8.0, 13.0), (0.0, 0.0, 1.0), True, math.radians(30.0), 12.0)
    renderer.definir_camera(cam)
    lida = renderer.camera()
    assert lida.alvo == pytest.approx(cam.alvo) and lida.posicao == pytest.approx(cam.posicao)
    assert lida.ortogonal and lida.escala_ortogonal == pytest.approx(12.0)
    assert lida.campo_visao == pytest.approx(cam.campo_visao)
    renderer.desenhar()


def test_selecao_mantem_furos_e_some_no_pavimento_oculto(renderer):
    e = _edificio()
    cena = Cena3D(renderer)
    cena.carregar(e)
    laje = e.pavimentos[0].lajes[0]
    cena.selecionar([laje.id])
    renderer.atualizar()
    (p,) = renderer.lote_selecao.prismas.values()
    assert p.furos and p is cena.por_elemento[laje.id][0]           # mesma geometria, furo e abertura incluídos
    tipo = sorted(e.pavimentos, key=lambda q: q.cota)[1]
    cena.definir_modo("isolado", tipo.id)                          # laje do térreo fica oculta
    renderer.atualizar()
    assert renderer.lote_selecao.prismas == {} and renderer.lote_selecao.solido is None


# --- I.4: escolha por buffer de IDs, ocultar, transparência, caixa de corte ------------------------
def _tela(renderer, ponto):
    """Pixel (x, y) do VTK de um ponto do mundo."""
    ren = renderer.ren
    ren.SetWorldPoint(*ponto, 1.0)
    ren.WorldToDisplay()
    x, y, _ = ren.GetDisplayPoint()
    return int(round(x)), int(round(y))


def _cena_topo(renderer):
    """Vista de topo ortogonal do edifício de teste. Em planta: pilar 0,2 × 0,4 centrado em (1; 2); viga V1 com
    trecho 1 de (0; 0) a (4; 0) e trecho 2 de (4; 0) a (4; 3), largura 0,14; laje 5 × 4 com furo 1..2 × 1..2 e abertura
    3..4 × 1..3; ponto (4,03; 1,5) fica sobre o trecho 2 da viga e sobre a laje (fora da abertura)."""
    e = _edificio()
    cena = Cena3D(renderer)
    cena.carregar(e)
    c = cena.vista_padrao("topo")
    cena.camera = Camera(c.alvo, c.posicao, c.cima, True, c.campo_visao, 6.0)   # 6 m na altura de 200 px
    renderer.definir_camera(cena.camera)
    renderer.desenhar()
    tipo = sorted(e.pavimentos, key=lambda p: p.cota)[1]
    return e, cena, e.pilares[0].id, tipo.vigas[0].id, e.pavimentos[0].lajes[0].id


def test_escolha_por_id_no_pixel_e_no_furo(renderer):
    e, cena, pilar, viga, laje = _cena_topo(renderer)
    assert renderer.escolher(*_tela(renderer, (1.0, 2.0, 0.0)), raio=0) == pilar
    assert renderer.escolher(*_tela(renderer, (4.03, 1.5, 0.0)), raio=0) == viga     # viga por cima da laje
    assert renderer.escolher(*_tela(renderer, (4.6, 3.6, 0.0)), raio=0) == laje
    assert renderer.escolher(*_tela(renderer, (1.5, 1.5, 0.0)), raio=0) is None      # centro do furo da laje
    assert renderer.escolher(-5, -5) is None


def test_barra_fina_achada_pelo_raio_e_a_mais_perto_ganha(renderer):
    e, cena, pilar, viga, laje = _cena_topo(renderer)
    xa, _ = _tela(renderer, (0.0, 0.0, 0.0))
    xb, _ = _tela(renderer, (1.0, 0.0, 0.0))
    px_por_m = xb - xa
    assert px_por_m > 20                                       # escala da vista: 0,07 m da meia largura ≥ 1 px
    # clique 3 px abaixo da face y = −0,07 da viga, fora da laje (que começa em y = 0): sem acerto no pixel
    x, y = _tela(renderer, (2.5, -0.07, 0.0))
    assert renderer.escolher(x, y - 3, raio=0) is None
    assert renderer.escolher(x, y - 3, raio=5) == viga
    # entre a viga (trecho 2, face x = 4,07) e nada à direita até a laje acabar em x = 5: clique sobre a laje perto
    # da viga fica na laje (acerto no próprio pixel vence o vizinho)
    xv, yv = _tela(renderer, (4.07, 3.5, 0.0))
    assert renderer.escolher(xv + 3, yv, raio=5) == laje


def test_escolha_respeita_corte_ocultar_modo_e_transparencia(renderer):
    e, cena, pilar, viga, laje = _cena_topo(renderer)
    ponto = _tela(renderer, (4.03, 1.5, 0.0))
    # corte horizontal mantendo z ≤ 2,0: a viga (2,40 a 2,90) sai; o clique passa à laje
    cena.cortar(PlanoCorte((0.0, 0.0, 2.0), (0.0, 0.0, -1.0)))
    renderer.desenhar()
    assert renderer.escolher(*ponto, raio=0) == laje
    cena.cortar(None)
    cena.definir_transparencia([viga])                          # transparente continua escolhível
    renderer.desenhar()
    assert renderer.escolher(*ponto, raio=0) == viga
    cena.ocultar([viga])
    renderer.desenhar()
    assert renderer.escolher(*ponto, raio=0) == laje
    cena.mostrar_tudo()
    terreo = sorted(e.pavimentos, key=lambda p: p.cota)[0]
    cena.definir_transparencia([viga], False)
    cena.definir_modo("vizinhos", terreo.id)                     # viga do tipo esmaecida: o clique passa (D-27)
    renderer.desenhar()
    assert renderer.escolher(*ponto, raio=0) == laje
    cena.definir_transparencia([viga])                          # transparente num pavimento esmaecido também passa
    renderer.desenhar()
    assert renderer.escolher(*ponto, raio=0) == laje
    cena.definir_modo("edificio", None)
    cena.isolar([pilar])
    renderer.desenhar()
    assert renderer.escolher(*ponto, raio=5) is None
    assert renderer.escolher(*_tela(renderer, (1.0, 2.0, 0.0)), raio=0) == pilar


def test_visibilidade_refaz_so_os_lotes_afetados_e_caixa_de_corte(renderer):
    from estructo.cena3d import CaixaCorte
    e, cena, pilar, viga, laje = _cena_topo(renderer)
    assert renderer.atualizar() == 0
    cena.ocultar([viga])
    assert renderer.atualizar() == 1                            # só o lote da viga no tipo
    assert renderer.lotes[next(k for k in renderer.lotes if k[1] == "Viga")].solido is None
    cena.definir_transparencia([laje])
    assert renderer.atualizar() == 1                            # só o lote da laje do térreo
    assert set(renderer.lote_transparente.prismas) == {p.id for p in cena.por_elemento[laje]}
    # VIS-07: a opacidade vai por elemento no canal alfa (0,35 · 255 = 89,25 → 89), não na propriedade do ator
    from vtkmodules.util.numpy_support import vtk_to_numpy
    rgba = vtk_to_numpy(renderer.lote_transparente.solido.GetMapper().GetInput().GetCellData().GetScalars())
    assert rgba.shape[1] == 4 and (rgba[:, 3] == 89).all()
    cena.cortar(CaixaCorte((0.0, 0.0, -1.0), (5.0, 4.0, 2.0)))
    for lote in (*renderer.lotes.values(), renderer.lote_transparente):
        if lote.solido is not None:
            assert lote.solido.GetMapper().GetClippingPlanes().GetNumberOfItems() == 6
    renderer.desenhar()


def test_entre_duas_barras_finas_no_raio_a_mais_perto_ganha(renderer):
    """Segunda viga paralela no tipo, de (0; −0,5) a (4; −0,5), faces em y −0,57 e −0,43; a V1 tem a face de baixo em
    y −0,07. Vão livre de 0,36 m (12 px com 6 m em 200 px): clique 2 px abaixo da V1 fica a ~10 px da outra."""
    e = _edificio()
    tipo = sorted(e.pavimentos, key=lambda p: p.cota)[1]
    from estructo.modelo.elementos import Viga
    v2 = Viga("V2", b=0.14, h=0.50, dfs=0.10, pontos=[(0.0, -0.5), (4.0, -0.5)])
    tipo.vigas.append(v2)
    cena = Cena3D(renderer)
    cena.carregar(e)
    c = cena.vista_padrao("topo")
    cena.camera = Camera(c.alvo, c.posicao, c.cima, True, c.campo_visao, 6.0)
    renderer.definir_camera(cena.camera)
    renderer.desenhar()
    v1 = tipo.vigas[0].id
    x, y1 = _tela(renderer, (2.5, -0.07, 0.0))
    _, y2 = _tela(renderer, (2.5, -0.43, 0.0))
    assert y1 - y2 >= 10
    assert renderer.escolher(x, y1 - 2, raio=0) is None
    assert renderer.escolher(x, y1 - 2, raio=12) == v1
    assert renderer.escolher(x, y2 + 2, raio=12) == v2.id
    # V1 selecionada num pavimento esmaecido: o realce não pega o clique (D-27)
    cena.selecionar([v1])
    terreo = sorted(e.pavimentos, key=lambda p: p.cota)[0]
    cena.definir_modo("vizinhos", terreo.id)
    renderer.desenhar()
    assert renderer.lote_selecao.solido is not None
    assert renderer.escolher(*_tela(renderer, (2.5, 0.0, 0.0)), raio=0) == e.pavimentos[0].lajes[0].id


def test_cor_por_elemento_pinta_so_os_triangulos_dele_e_refaz_so_o_lote(renderer):
    """Oráculo: a cor vai por triângulo; no lote do pilar da cobertura (D-590: o lance que chega a ela, 1 prisma,
    caixa: 12 triângulos) todos ficam vermelhos (255, 0, 0); os outros lotes não são refeitos."""
    from vtkmodules.util.numpy_support import vtk_to_numpy
    e, cena, pilar, viga, laje = _cena_topo(renderer)
    cob = sorted(e.pavimentos, key=lambda p: p.cota)[-1]
    cena.definir_cor([pilar], (1.0, 0.0, 0.0))
    assert renderer.atualizar() == 2                               # lotes do pilar no tipo e na cobertura
    lote = renderer.lotes[(cob.id, "Pilar")]
    rgb = vtk_to_numpy(lote.solido.GetMapper().GetInput().GetCellData().GetScalars())
    assert rgb.shape == (12, 3) and (rgb == [255, 0, 0]).all()
    assert lote.solido.GetMapper().GetScalarVisibility()
    assert renderer.escolher(*_tela(renderer, (1.0, 2.0, 0.0)), raio=0) == pilar   # a escolha não muda
    cena.definir_cor([pilar], None)
    assert renderer.atualizar() == 2
    assert not renderer.lotes[(cob.id, "Pilar")].solido.GetMapper().GetScalarVisibility()


def test_cor_por_elemento_vale_no_lote_transparente(renderer):
    """Oráculo: laje do térreo transparente e pintada de azul; o lote transparente refaz com todos os triângulos
    da laje em (0, 0, 255) e o alfa continua 0,35."""
    from vtkmodules.util.numpy_support import vtk_to_numpy
    e, cena, pilar, viga, laje = _cena_topo(renderer)
    cena.definir_transparencia([laje])
    renderer.atualizar()
    cena.definir_cor([laje], (0.0, 0.0, 1.0))
    renderer.atualizar()
    tr = renderer.lote_transparente.solido
    rgb = vtk_to_numpy(tr.GetMapper().GetInput().GetCellData().GetScalars())
    assert len(rgb) > 0 and (rgb == [0, 0, 255, 89]).all()       # alfa 0,35 · 255 → 89 (VIS-07)


def _area_da_malha(poly):
    from vtkmodules.util.numpy_support import vtk_to_numpy
    pts = vtk_to_numpy(poly.GetPoints().GetData())
    tri = vtk_to_numpy(poly.GetPolys().GetConnectivityArray()).reshape(-1, 3)
    v = pts[tri]
    return float(np.linalg.norm(np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]), axis=1).sum() / 2)


def test_secao_cortada_preenchida_no_plano_e_na_caixa(renderer):
    """VIS-06. Plano horizontal em z = 1,5 (fica o de baixo): só o lance do pilar no térreo é cortado; a seção tem
    área 0,20 · 0,40 = 0,080 m², fica em z = 1,5, tem a hachura do estilo e escolhe o pilar no clique."""
    from estructo.cena3d import CaixaCorte
    from estructo.estilo3d import EstiloVisualizacao
    e, cena, pilar, viga, laje = _cena_topo(renderer)
    cena.cortar(PlanoCorte((0.0, 0.0, 1.5), (0.0, 0.0, -1.0)))
    renderer.desenhar()
    assert len(renderer.lotes_corte) == 1
    lote = renderer.lotes_corte[0]
    poly = lote.solido.GetMapper().GetInput()
    assert _area_da_malha(poly) == pytest.approx(0.080, abs=1e-9)
    from vtkmodules.util.numpy_support import vtk_to_numpy
    assert np.allclose(vtk_to_numpy(poly.GetPoints().GetData())[:, 2], 1.5)
    assert set(lote.elementos) == {pilar} and lote.solido.GetTexture() is not None
    assert poly.GetPointData().GetTCoords() is not None
    assert lote.solido.GetMapper().GetClippingPlanes() is None or \
        lote.solido.GetMapper().GetClippingPlanes().GetNumberOfItems() == 0     # o próprio plano não corta a seção
    assert renderer.escolher(*_tela(renderer, (1.0, 2.0, 1.5)), raio=0) == pilar
    # sem hachura: só a cor de preenchimento
    estilo = EstiloVisualizacao()
    estilo.corte.hachura, estilo.corte.preenchimento = "Sem hachura", (0.9, 0.1, 0.1)
    cena.definir_estilo(estilo)
    renderer.atualizar()
    cap = renderer.lotes_corte[0].solido
    assert cap.GetTexture() is None and cap.GetProperty().GetColor() == pytest.approx((0.9, 0.1, 0.1))
    # oculto não tem seção; esmaecido também não
    cena.ocultar([pilar])
    renderer.atualizar()
    assert renderer.lotes_corte == []
    cena.mostrar_tudo()
    # caixa: cada face com seção é recortada pelas outras cinco
    cena.cortar(CaixaCorte((0.5, 1.5, -1.0), (0.95, 2.5, 10.0)))
    renderer.desenhar()
    assert renderer.lotes_corte
    for lote in renderer.lotes_corte:
        assert lote.solido.GetMapper().GetClippingPlanes().GetNumberOfItems() == 5
    assert any(pilar in lote.elementos for lote in renderer.lotes_corte)
    # tipo transparente pelo estilo também mostra só o corte (D-29)
    cena.cortar(PlanoCorte((0.0, 0.0, 1.5), (0.0, 0.0, -1.0)))
    estilo = EstiloVisualizacao()
    estilo.opacidades["Pilar"] = 0.5
    cena.definir_estilo(estilo)
    renderer.atualizar()
    assert renderer.lotes_corte == []
    cena.cortar(None)
    renderer.atualizar()
    assert renderer.lotes_corte == []


def test_estilo_cor_e_opacidade_por_tipo(renderer):
    """VIS-07: cor do tipo refaz só os lotes desse tipo (pilar no térreo e no tipo = 2); a opacidade do tipo muda só a
    propriedade do ator, sem refazer."""
    from estructo.estilo3d import EstiloVisualizacao
    e, cena, pilar, viga, laje = _cena_topo(renderer)
    estilo = EstiloVisualizacao()
    estilo.cores["Pilar"] = (1.0, 0.0, 0.0)
    estilo.opacidades["Viga"] = 0.5
    cena.definir_estilo(estilo)
    assert renderer.atualizar() == 2
    lote_pilar = next(l for k, l in renderer.lotes.items() if k[1] == "Pilar")
    assert lote_pilar.solido.GetProperty().GetAmbientColor() == pytest.approx((1.0, 0.0, 0.0))
    lote_viga = next(l for k, l in renderer.lotes.items() if k[1] == "Viga")
    assert lote_viga.solido.GetProperty().GetOpacity() == pytest.approx(0.5)
    estilo.opacidades["Viga"] = 1.0           # o renderer guarda uma cópia: mudar o objeto não muda a vista
    assert lote_viga.solido.GetProperty().GetOpacity() == pytest.approx(0.5)
    # transparência por elemento com grau próprio (canal alfa): 0,6 · 255 = 153
    cena.definir_transparencia([laje], opacidade=0.6)
    renderer.atualizar()
    from vtkmodules.util.numpy_support import vtk_to_numpy
    rgba = vtk_to_numpy(renderer.lote_transparente.solido.GetMapper().GetInput().GetCellData().GetScalars())
    assert (rgba[:, 3] == 153).all()
    with pytest.raises(ValueError):
        cena.definir_transparencia([laje], opacidade=0.0)


@pytest.mark.parametrize("tamanho", [(1000, 700), (420, 900), (900, 260)])
@pytest.mark.parametrize("direcao", [(0, -1, 0), (1, -1, 0.6), (0.2, -0.3, 1)])
@pytest.mark.parametrize("ortogonal", [False, True])
def test_enquadrar_mostra_a_caixa_inteira_na_vista(renderer, tamanho, direcao, ortogonal):
    """Os 8 cantos da caixa, projetados pela própria câmera do VTK no campo padrão de 30°, ficam dentro da vista."""
    r = renderer
    r.janela.SetSize(*tamanho)
    assert r.proporcao() == pytest.approx(tamanho[0] / tamanho[1])
    cena = Cena3D(r)
    for caixa in ((0, 0, 0, 1, 1, 20), (0, 0, 0, 20, 1, 1), (0, 0, 0, 5, 4, 3)):
        cena.camera = Camera((0, 0, 0), direcao, ortogonal=ortogonal, campo_visao=math.radians(30))
        cena.enquadrar(caixa=caixa)
        m = r.ren.GetActiveCamera().GetCompositeProjectionTransformMatrix(tamanho[0] / tamanho[1], -1, 1)
        m = np.array([[m.GetElement(i, j) for j in range(4)] for i in range(4)])
        cantos = [(x, y, z, 1) for x in caixa[::3] for y in caixa[1::3] for z in caixa[2::3]]
        q = np.array(cantos, float) @ m.T
        assert np.abs(q[:, :2] / q[:, 3:]).max() <= 1.0
