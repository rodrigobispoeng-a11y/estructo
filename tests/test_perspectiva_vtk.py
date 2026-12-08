"""G.10: renderizador VTK das perspectivas (fora da tela) e a janela «Estilo das perspectivas».

Oráculos:
- Esquemático sem luz: cada face sai exatamente na cor da orientação (`cor_da_face`): o topo #D4D4BF = (212, 212,
  191), a face voltada para −x #9F9F9F = (159, 159, 159) e a voltada para −y #828282 = (130, 130, 130), as três
  visíveis da quina frontal esquerda; fundo branco.
- Realista com o sol vindo de +x (azimute 0°, fora da vista): a face −x fica só com a luz difusa do céu e sai mais
  escura que a mesma face com o sol vindo de −x (azimute 180°).
- Textura: repete sem emenda (a primeira e a última coluna diferem só pelo grão), tons em torno de 225.
- Sombra de contato (27/11): o chão é renderizado em verde numa passada à parte, sem sol; luz no chão = G − max(R, B)
  relativa ao chão livre da vizinhança. Numa imagem com 3/4 de chão livre (0, 200, 0) e 1/4 a meia luz (0, 100, 0):
  fração = 100/200 = 0,5 longe da borda (perto dela a sombra se apaga); chão livre e concreto = 1.
"""
import io

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("vtkmodules")
Image = pytest.importorskip("PIL.Image")

from estructo import perspectiva as pv
from estructo.geometria.solidos import Prisma


def _caixa():
    return [Prisma("C:t:1", "C", "Laje", "t", 1, ((0, 0), (4, 0), (4, 4), (0, 4)), z0=0.0, z1=4.0)]


def _imagem(estilo, lado=240):
    from estructo_ui.vista3d.perspectiva import renderizar
    png = renderizar(_caixa(), "Frontal esquerda", estilo, lado, lado)
    return np.asarray(Image.open(io.BytesIO(png)).convert("RGB")).reshape(-1, 3)


def _tem(pixels, cor, tol=3):
    alvo = np.array([int(cor[i:i + 2], 16) for i in (1, 3, 5)])
    return int((np.abs(pixels.astype(int) - alvo).max(axis=1) <= tol).sum())


def test_esquematico_tres_faces_nas_cores_da_referencia():
    e = pv.estilo_pre_definido("Esquemático")
    e.arestas = False
    px = _imagem(e)
    n = len(px)
    for cor in ("#D4D4BF", "#9F9F9F", "#828282", "#FFFFFF"):
        assert _tem(px, cor) > n * 0.05, cor


def test_trimble_tons_da_luz_presa_a_camera():
    """Estilo «Trimble» (28/11/2026): o renderer da vista 3D da tela. Oráculo: o modelo de luz medido no Trimble
    (renderer_vtk, #676), refeito à mão para as três faces do cubo na isométrica frontal esquerda: tom = c · (A + D ·
    max(0, n·L)) + c · B · (1 − |n·v|)^8, com n e L no referencial da câmera (x direita, y cima, z para o olho)."""
    import math
    c = (0.765, 0.765, 0.745)                       # concreto do Trimble
    a_, d_, b_ = 0.529, 0.484, 0.751
    luz = (-0.056, 0.067, 0.996)
    nl = math.sqrt(sum(x * x for x in luz))
    luz = tuple(x / nl for x in luz)
    el = math.atan(1 / math.sqrt(2))
    # câmera da frontal esquerda: olha do azimute 225° (−x, −y), elevação el; direita = (1, −1, 0)/√2
    olho = (-math.cos(el) / math.sqrt(2), -math.cos(el) / math.sqrt(2), math.sin(el))
    direita = (1 / math.sqrt(2), -1 / math.sqrt(2), 0.0)
    cima = (olho[1] * direita[2] - olho[2] * direita[1], olho[2] * direita[0] - olho[0] * direita[2],
            olho[0] * direita[1] - olho[1] * direita[0])
    if cima[2] < 0:
        cima = tuple(-x for x in cima)
    esperados = []
    for n in ((0, 0, 1), (-1, 0, 0), (0, -1, 0)):           # topo e as duas faces de frente para a câmera
        ncam = (sum(n[i] * direita[i] for i in range(3)), sum(n[i] * cima[i] for i in range(3)),
                sum(n[i] * olho[i] for i in range(3)))
        k = a_ + d_ * max(0.0, sum(ncam[i] * luz[i] for i in range(3))) + b_ * (1 - abs(ncam[2])) ** 8
        esperados.append("#" + "".join(f"{min(255, round(255 * ci * k)):02X}" for ci in c))
    e = pv.estilo_pre_definido("Trimble")
    e.arestas = False
    px = _imagem(e)
    for cor in esperados:
        assert _tem(px, cor, tol=4) > len(px) * 0.05, cor
    assert _tem(px, "#FFFFFF") > len(px) * 0.05            # o papel


def test_realista_luz_do_sol_e_sombra():
    def media_face_x(azimute):
        e = pv.estilo_pre_definido("Realista")
        e.sol_na_vista, e.sol_azimute, e.sol_altura = False, azimute, 30.0
        e.textura, e.oclusao, e.arestas = "Nenhuma", False, False
        from estructo_ui.vista3d.perspectiva import renderizar
        png = renderizar(_caixa(), "Frontal esquerda", e, 240, 240)
        img = np.asarray(Image.open(io.BytesIO(png)).convert("L")).astype(float)
        # a face −x da isométrica frontal esquerda fica à esquerda do meio, abaixo do topo
        return img[150:200, 50:100].mean()
    assert media_face_x(180.0) > media_face_x(0.0) + 15


def test_textura_de_concreto_sem_emenda():
    from estructo_ui.vista3d.perspectiva import textura_concreto
    t = textura_concreto(lado=256).astype(float)
    assert 200 < t.mean() < 240
    liso = textura_concreto("Concreto liso", lado=256).astype(float)
    assert np.abs(liso[:, 0] - liso[:, -1]).mean() < 6 and liso.min() > 180


def test_janela_estilo_perspectiva(qtbot):
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from estructo.modelo.pranchas import validar_criterios_pranchas
    from estructo_ui.janelas.estilo_perspectiva import JanelaEstiloPerspectiva
    from tests.test_cena3d import _edificio
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    adicionar_edificio(projeto, _edificio())
    j = JanelaEstiloPerspectiva(projeto)
    qtbot.addWidget(j)
    # padrão da folha: o ray tracing escolhido pelo Eng. Rodrigo para a folha 001 (08/12/2026; até então o Trimble)
    assert j.estilo.currentText() == "Ray tracing" and j.estilo_atual() == pv.EstiloPerspectiva()
    assert j.preset_raytracing.currentData() == "externo_branco" and j.preset_raytracing.isEnabled()
    assert not j.cores["Lajes"].isEnabled()                          # ray tracing: o material do preset
    assert not j.barra.botao_aplicar.isEnabled()                     # nada alterado
    j.preset_raytracing.setCurrentIndex(j.preset_raytracing.findData("externo_preto"))
    j.bloco_viewer.setChecked(False)
    e = j.estilo_atual()
    assert e.preset_raytracing == "externo_preto" and not e.bloco_viewer and j.barra.botao_aplicar.isEnabled()
    # a ordem das quinas, que a janela não mostra, fica a do estilo gravado
    assert e.ordem_vistas == pv.ORDEM_VISTAS_ESCRITORIO
    j.estilo.setCurrentText("Realista")
    j.partir.click()
    e = j.estilo_atual()
    assert e.estilo == "Realista" and e.sombras and e.oclusao and j.sombras.isEnabled()
    assert j.alterado() and validar_criterios_pranchas(j.criterios()) == [] and j.barra.botao_aplicar.isEnabled()
    j.cores["Lajes"].definir("#AABBCC")
    assert j.estilo_atual().cores["Lajes"] == "#AABBCC"
    assert j.atualizar_previa() and not j.previa.pixmap().isNull()



def test_janela_estilo_chamadas_e_fachadas(qtbot):
    """G.10b1: as chamadas na janela; os valores padrão do estilo não apagam os nomes das ruas."""
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from estructo_ui.janelas.estilo_perspectiva import JanelaEstiloPerspectiva
    from tests.test_cena3d import _edificio
    from dataclasses import replace
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    adicionar_edificio(projeto, _edificio())
    # o padrão (folha 001 do escritório) vem sem chamadas: o teste parte da referência G.10, que as tem
    projeto.criterios_pranchas = replace(projeto.criterios_pranchas, estilo_perspectiva=pv.estilo_pre_definido(
        pv.REFERENCIA_G10).para_dict())
    j = JanelaEstiloPerspectiva(projeto)
    qtbot.addWidget(j)
    assert j.chamadas.isChecked() and j.altura_chamada.value() == 2.0
    j.fachadas["Frontal"].setText("Rua Francisco Souza da Cruz")
    assert j.estilo_atual().fachadas == {"Frontal": "Rua Francisco Souza da Cruz"}
    assert j.alterado() and j.barra.botao_aplicar.isEnabled()
    j.partir.click()
    assert j.estilo_atual().fachadas == {"Frontal": "Rua Francisco Souza da Cruz"}
    j.chamadas.setChecked(False)
    assert not j.fachadas["Frontal"].isEnabled() and not j.estilo_atual().chamadas
    # G.10b3: detalhes ampliados (padrão 2; 0 = nenhum)
    assert j.detalhes_ampliados.value() == 2
    j.detalhes_ampliados.setValue(0)
    assert j.estilo_atual().detalhes_ampliados == 0
    # G.10b4: link do modelo 3D (QR code); inválido trava o OK
    j.link_modelo.setText("https://exemplo.com/modelo")
    assert j.estilo_atual().link_modelo == "https://exemplo.com/modelo" and j.barra.botao_aplicar.isEnabled()
    j.link_modelo.setText("exemplo sem http")
    assert not j.barra.botao_aplicar.isEnabled()


def test_luz_do_chao_para_a_sombra_de_contato():
    from estructo_ui.vista3d.perspectiva import _luz_do_chao
    img = np.zeros((200, 200, 3), np.uint8)
    img[:, :] = (0, 200, 0)
    img[150:, :] = (0, 100, 0)                    # faixa a meia luz (1/4 da imagem)
    img[:50, :50] = (180, 178, 170)               # um pedaço de concreto
    k = _luz_do_chao(img)
    assert k[80, 120] == pytest.approx(1.0)
    assert k[168, 100] == pytest.approx(0.5, abs=0.01)
    assert k[10, 10] == 1.0


def test_realista_sem_sombra_projetada_no_chao():
    """Pedido de 27/11 00h28: sem a faixa da sombra no chão; o papel fica branco fora do edifício."""
    e = pv.estilo_pre_definido("Realista")
    e.sol_na_vista, e.sol_azimute, e.sol_altura = False, 45.0, 35.0     # sol por trás: a sombra viria para a frente
    px = _imagem(e)
    verde = (px[:, 1].astype(int) - np.maximum(px[:, 0], px[:, 2])) > 10
    magenta = (np.minimum(px[:, 0], px[:, 2]).astype(int) - px[:, 1]) > 30
    assert not verde.any() and not magenta.any()
    assert _tem(px, "#FFFFFF", tol=2) > len(px) * 0.3


def test_texturas_foto_pbr():
    """As três fotos PBR (Poly Haven, CC0): cor normalizada para a média 225 (cálculo: média de luminância × 225 /
    média original), normal em espaço tangente (componente z, azul, perto de 1 → canal ~255), rugosidade no G."""
    from estructo_ui.vista3d.perspectiva import TEXTURAS_FOTO, _mapas_da_textura
    assert set(TEXTURAS_FOTO) <= set(pv.TEXTURAS)
    for nome in TEXTURAS_FOTO:
        m = _mapas_da_textura(nome)
        lum = (m["cor"].astype(float) @ np.array([0.2126, 0.7152, 0.0722])).mean()
        assert abs(lum - 225) < 6, nome
        assert m["normal"][..., 2].mean() > 230 and m["orm"][..., 2].max() == 0 and m["tamanho"] > 0
    e = pv.estilo_pre_definido("Realista")
    e.textura = "Concreto granular"
    assert len(_imagem(e)) == 240 * 240
