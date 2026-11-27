"""G.10: renderizador VTK das perspectivas (fora da tela) e a janela «Estilo das perspectivas».

Oráculos:
- Esquemático sem luz: cada face sai exatamente na cor da orientação (`cor_da_face`): o topo #D4D4BF = (212, 212,
  191), a face voltada para −x #9F9F9F = (159, 159, 159) e a voltada para −y #828282 = (130, 130, 130), as três
  visíveis da quina frontal esquerda; fundo branco.
- Realista com o sol vindo de +x (azimute 0°, fora da vista): a face −x fica só com a luz difusa do céu e sai mais
  escura que a mesma face com o sol vindo de −x (azimute 180°).
- Textura: repete sem emenda (a primeira e a última coluna diferem só pelo grão), tons em torno de 225.
- Chão que só recebe sombra (27/11): o chão é renderizado em verde puro e vira papel. Luz no chão = G − max(R, B);
  referência = o chão mais claro na vizinhança de meia imagem. Numa imagem com 3/4 de chão ao sol (0, 200, 0) e 1/4 a meia luz
  (0, 100, 0): ref = 200, luz = 100/200 = 0,5; rampa de 0,3 (sombra plena) a 0,75 (papel): k = 0,2/0,45 = 4/9
  → pixel = (4/9)·255 + (5/9)·(150, 156, 168) = (196,7; 200,0; 206,7), longe da borda (a sombra se apaga nos 12 %
  do lado junto à borda); o chão ao sol vira o fundo (255, 255, 255); o concreto (180, 178, 170) não muda.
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
    assert j.estilo.currentText() == "Esquemático" and not j.sombras.isEnabled()
    assert not j.barra.botao_aplicar.isEnabled()                     # nada alterado
    j.estilo.setCurrentText("Realista")
    j.partir.click()
    e = j.estilo_atual()
    assert e.estilo == "Realista" and e.sombras and e.oclusao and j.sombras.isEnabled()
    assert j.alterado() and validar_criterios_pranchas(j.criterios()) == [] and j.barra.botao_aplicar.isEnabled()
    j.cores["Lajes"].definir("#AABBCC")
    assert j.estilo_atual().cores["Lajes"] == "#AABBCC"
    assert j.atualizar_previa() and not j.previa.pixmap().isNull()


def test_chao_vira_papel_com_a_sombra():
    from estructo_ui.vista3d.perspectiva import _chao_para_branco
    img = np.zeros((200, 200, 3), np.uint8)
    img[:, :] = (0, 200, 0)
    img[150:, :] = (0, 100, 0)                    # faixa a meia luz (1/4 da imagem)
    img[:50, :50] = (180, 178, 170)               # um pedaço de concreto
    out = _chao_para_branco(img, (1.0, 1.0, 1.0)).astype(int)
    assert tuple(out[80, 120]) == (255, 255, 255)
    assert np.abs(out[168, 100] - np.array([196.7, 200.0, 206.7])).max() <= 1.5
    assert tuple(out[10, 10]) == (180, 178, 170)


def test_realista_sombra_no_chao_e_fundo_branco():
    e = pv.estilo_pre_definido("Realista")
    e.sol_na_vista, e.sol_azimute, e.sol_altura = False, 45.0, 35.0     # sol por trás: a sombra vem para a frente
    px = _imagem(e)
    assert not ((px[:, 1].astype(int) - np.maximum(px[:, 0], px[:, 2])) > 25).any()   # nenhum verde sobra
    assert _tem(px, "#FFFFFF") > len(px) * 0.2                                     # papel
    assert _tem(px, "#969CA8", tol=12) > 50                                        # sombra no chão
