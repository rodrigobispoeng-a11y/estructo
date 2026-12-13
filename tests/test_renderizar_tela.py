"""Janela «Renderizar» da vista 3D (ray tracing, 30/11/2026): botão com ícone e dica, câmera da vista passada ao
render, render fora da linha da tela até o PNG gravado, e cancelar."""
from __future__ import annotations

import math

import numpy as np
import pytest

pytest.importorskip("mitsuba")


@pytest.fixture
def janela(qtbot):
    from estructo.modelo import arquivo
    from estructo_ui.vista3d.janela import JanelaVista3D
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    j = JanelaVista3D(projeto.edificios[0], selecao_propria=True)
    qtbot.addWidget(j)
    j.resize(1000, 700)
    j.show()
    qtbot.waitExposed(j)
    j.vista_padrao(None)
    j.vista.desenhar_agora()
    return j


def test_botao_renderizar_com_icone_e_dica(janela):
    b = janela.botoes["renderizar"]
    assert b.toolTip().startswith("Renderizar") and not b.icon().isNull()


def test_camera_da_vista_vai_para_o_render():
    from estructo.cena3d import Camera
    from estructo_ui.vista3d.renderizar import camera_do_vtk
    c = camera_do_vtk(Camera(alvo=(1, 2, 3), posicao=(11, 2, 3), campo_visao=math.radians(30)), 800, 600)
    assert c.posicao == (11, 2, 3) and c.alvo == (1, 2, 3) and c.campo_visao == pytest.approx(30.0)
    # ortogonal com 20 m visíveis: perspectiva de 10° recuada a 10 / tan 5° = 114,30 m, na mesma direção
    o = camera_do_vtk(Camera(alvo=(0, 0, 0), posicao=(5, 0, 0), ortogonal=True, escala_ortogonal=20.0), 800, 600)
    assert o.campo_visao == 10.0 and o.posicao[0] == pytest.approx(10 / math.tan(math.radians(5)), rel=1e-9)


def test_renderiza_e_grava_png(janela, qtbot, tmp_path, monkeypatch):
    from estructo.render import raytracing as rt
    d = janela.renderizar()
    assert d.preset.count() == len(rt.PRESETS)
    d.preset.setCurrentIndex(d.preset.findData("externo_branco"))
    monkeypatch.setattr(d, "opcoes", lambda: rt.OpcoesRender(largura=64, altura=36, amostras=4, passadas=2,
                                                              preset="externo_branco"))
    d.iniciar()
    qtbot.waitUntil(lambda: d.trabalho is None, timeout=120000)
    assert d.imagem is not None and d.imagem.shape == (36, 64, 3) and d.b_salvar.isEnabled()
    # o edifício aparece (pixels mais escuros que o fundo branco) e o canto fica no fundo
    assert d.imagem[0, 0].tolist() == [255, 255, 255] and int(d.imagem.min()) < 200
    from PIL import Image
    caminho = d.salvar(str(tmp_path / "r.png"))
    assert np.asarray(Image.open(caminho)).shape == (36, 64, 3)


def test_cancelar_render(janela, qtbot, monkeypatch):
    from estructo.render import raytracing as rt
    d = janela.renderizar()
    monkeypatch.setattr(d, "opcoes", lambda: rt.OpcoesRender(largura=32, altura=32, amostras=4, passadas=4))
    d.iniciar()
    d.cancelar()
    qtbot.waitUntil(lambda: d.trabalho is None, timeout=120000)
    assert d.imagem is None and not d.b_cancelar.isEnabled() and d.b_render.isEnabled()


def test_ferros_em_3d_renderiza_barras_coloridas_e_concreto_translucido(qtbot, monkeypatch):
    from estructo.colisao import cena as cn
    from estructo.render import raytracing as rt
    from estructo_ui.folha.editor_documento import JanelaDocumentoProjeto
    from estructo_ui.vista3d.renderizar import _linear, malhas_dos_prismas
    from tests.test_pilar_desenho import _doc
    ed = JanelaDocumentoProjeto(_doc()[2])
    qtbot.addWidget(ed)
    j = ed.abrir_3d()
    qtbot.addWidget(j)
    j.estilo.setCurrentIndex(j.estilo.findData("bim"))
    b = j.botoes["renderizar"]                 # janela 3D única: o botão da barra do alto
    assert b.toolTip().startswith("Renderizar") and not b.icon().isNull()
    solidos = list(j.vista.cena.mostrados())
    malhas = malhas_dos_prismas(solidos)
    # cada cor de barra da vista vira um material (albedo linear da cor da tela); o concreto translúcido mantém a
    # opacidade da vista
    cores_barras = {_linear(s.cor) for s in solidos if s.tipo == cn.TIPO_BARRA}
    assert cores_barras <= {m.material.cor for m in malhas if m.material is not None}
    op_vista = {round(s.opacidade, 6) for s in solidos if s.tipo == cn.TIPO_HOSPEDEIRO and s.opacidade < 1}
    op_render = {round(m.material.opacidade, 6) for m in malhas if m.material is not None and m.material.opacidade < 1}
    assert op_vista == op_render
    # corte vertical pelo meio do pilar: a face cortada do concreto translúcido sai com a cor do corte e a
    # transparência da peça, para os ferros de dentro continuarem à vista (P39, Predator, 01/12/2026)
    from estructo.cena3d import CaixaCorte
    from estructo_ui.vista3d.renderizar import COR_CORTE_PADRAO
    todos = np.concatenate([m.vertices for m in malhas])
    lo, hi = todos.min(axis=0), todos.max(axis=0)
    meio = float((lo[1] + hi[1]) / 2)
    caixa = CaixaCorte(tuple(lo - 1.0), (float(hi[0]) + 1.0, meio, float(hi[2]) + 1.0))
    faces = [m for m in malhas_dos_prismas(solidos, caixa)
             if m.material is not None and tuple(m.material.cor) == tuple(_linear(COR_CORTE_PADRAO))]
    assert faces and {round(m.material.opacidade, 6) for m in faces} & op_vista
    # sRGB → linear: 0,5 → ((0,5 + 0,055) / 1,055)^2,4 = 0,21404
    assert _linear((0.5, 0.0, 1.0)) == pytest.approx((0.21404, 0.0, 1.0), abs=1e-5)
    d = j.renderizar()
    monkeypatch.setattr(d, "opcoes", lambda: rt.OpcoesRender(largura=48, altura=48, amostras=4, passadas=1))
    d.iniciar()
    qtbot.waitUntil(lambda: d.trabalho is None, timeout=120000)
    assert d.imagem is not None and d.imagem.shape == (48, 48, 3)


def test_ajustes_da_luz_e_dos_efeitos(janela):
    from estructo.render import raytracing as rt
    d = janela.renderizar()
    d.preset.setCurrentIndex(d.preset.findData("externo_branco"))
    base = rt.PRESETS["externo_branco"]
    # os ajustes ficam no menu Configurações, escondidos até serem pedidos
    assert d.caixa_ajustes.isHidden() and d.acao_ajustes.isCheckable()
    d.acao_ajustes.setChecked(True)
    assert not d.caixa_ajustes.isHidden()
    d.acao_ajustes.setChecked(False)
    assert d.caixa_ajustes.isHidden()
    # sem mexer: os ajustes reproduzem o preset
    assert rt.preset_ajustado(d.opcoes()) == base
    assert d.ajustes["contorno"].value() == pytest.approx(base.contorno)
    d.ajustes["intensidade_sol"].setValue(2.0)
    d.ajustes["elevacao_sol"].setValue(20.0)
    d.ajustes["sombra_macia"].setValue(0.3)
    d.ajustes["halo"].setValue(0.0)
    p = rt.preset_ajustado(d.opcoes())
    assert p.sol == pytest.approx((base.sol[0], 20.0, 2 * base.sol[2])) and p.tamanho_sol == pytest.approx(0.3)
    assert p.halo == 0.0
    assert all(not x.toolTip() == "" for x in d.ajustes.values())
    d.valores_do_preset()
    assert rt.preset_ajustado(d.opcoes()) == base
    # deslizante ligado ao campo nos dois sentidos, sem mudar o valor do preset ao acompanhar
    s, c = d.deslizantes["halo"], d.ajustes["halo"]
    assert set(d.deslizantes) == set(d.ajustes)
    assert s.value() == round(base.halo / 0.05)
    assert d.deslizantes["exposicao"].value() == 30          # 0 EV no meio de −3 a +3
    s.setValue(s.maximum())
    assert c.value() == pytest.approx(1.0)
    c.setValue(0.2)
    assert s.value() == 4
    d.deslizantes["azimute_sol"].setValue(0)
    assert d.ajustes["azimute_sol"].value() == pytest.approx(-180.0)


def test_enviar_render_para_a_folha_pela_janela_principal(qtbot, tmp_path, monkeypatch):
    """O botão manda a imagem pela janela principal: entra na folha de perspectivas, e Ctrl+Z tira."""
    import io

    from PIL import Image

    from estructo.desenho import gerar_folhas as gf
    from estructo.modelo import arquivo
    from estructo.modelo import comandos as cm
    from estructo_ui.janela_principal import JanelaPrincipal
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.definir_projeto(arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO))
    ed = jp.projeto.edificios[0]
    j = jp.abrir_vista3d_em_janela(ed)
    d = j.renderizar()
    assert not d.b_folha.isHidden() and not d.b_folha.isEnabled()      # com a janela principal; sem imagem ainda                         # sem imagem ainda
    d.imagem = np.full((90, 160, 3), 200, np.uint8)
    d._pronto(d.imagem)
    # sem a folha de perspectivas: pergunta se cria (05/12/2026); com «Não», nada muda
    monkeypatch.setattr("estructo_ui.vista3d.renderizar.QMessageBox.warning", lambda *a: None)
    from estructo_ui.vista3d.renderizar import DialogoRenderizar
    resposta = []
    monkeypatch.setattr(DialogoRenderizar, "_confirmar",
                        staticmethod(lambda caixa, sim: (resposta.append([b.text() for b in caixa.buttons()]),
                                                         False)[1]))
    antes, folhas = len(ed.documentos), len(ed.folhas)
    assert d.enviar_para_folha() is None and len(ed.documentos) == antes and len(resposta) == 1
    # com «Sim»: a folha de perspectivas vazia é criada (como «Criar folha», fora do Ctrl+Z do modelo) e recebe a
    # imagem; o Ctrl+Z tira a imagem e a folha fica
    assert set(resposta[0]) == {"Criar e enviar", "Cancelar"}           # botões em português
    monkeypatch.setattr(DialogoRenderizar, "_confirmar", staticmethod(lambda caixa, sim: True))
    assert d.enviar_para_folha().startswith("Render na folha")
    assert len(ed.folhas) == folhas + 1 and ed.folhas[-1].conteudo == "Perspectivas"
    assert len(ed.documentos) == antes + 1
    jp.pilha_desfazer.undo()
    assert len(ed.folhas) == folhas + 1 and len(ed.documentos) == antes
    ed.folhas.pop()
    # a folha G.10 (pavimento isolado e NOTA): a do padrão do escritório (08/12/2026) fica cheia com as 4 quinas e
    # o bloco do Viewer, sem lugar para um render a mais
    from estructo import perspectiva as pv
    from estructo.modelo.pranchas import CriteriosPranchas
    r = gf.gerar(ed, {gf.PERSPECTIVAS}, criterios=CriteriosPranchas(
        estilo_perspectiva=pv.estilo_pre_definido(pv.REFERENCIA_G10).para_dict()))
    ed.folhas.extend(r.novas)
    cm.aplicar(ed, r.diferenca)
    antes = len(ed.documentos)
    assert d.enviar_para_folha().startswith("Render na folha")
    assert len(ed.documentos) == antes + 1
    jp.pilha_desfazer.undo()
    assert len(ed.documentos) == antes
    for janela in list(jp.janelas_3d):
        janela.close()


def test_sem_mitsuba_avisa_e_nao_renderiza(janela, monkeypatch):
    """Computador sem o Mitsuba instalado: aviso com o que fazer, sem abrir linha de render."""
    import importlib.util

    from PySide6.QtWidgets import QMessageBox
    d = janela.renderizar()
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: avisos.append(a[2]))
    real = importlib.util.find_spec
    monkeypatch.setattr(importlib.util, "find_spec", lambda n, *a: None if n == "mitsuba" else real(n, *a))
    d.iniciar()
    assert d.trabalho is None and len(avisos) == 1 and "Abrir Estructo" in avisos[0]


def test_variante_ativada_na_linha_da_tela(janela, qtbot, monkeypatch):
    # o primeiro import do Dr.Jit num QThread derrubou o Estructo (queda nativa no Predator, 01/12/2026): a variante é
    # escolhida e ativada na linha principal, e o trabalho em segundo plano só renderiza
    import threading

    from estructo.render import raytracing as rt
    linhas = []
    real = rt.variante
    monkeypatch.setattr(rt, "variante", lambda *a, **k: (linhas.append(threading.current_thread()), real("cpu"))[1])
    d = janela.renderizar()
    monkeypatch.setattr(d, "opcoes", lambda: rt.OpcoesRender(largura=16, altura=16, amostras=1, passadas=1))
    d.iniciar()
    qtbot.waitUntil(lambda: d.trabalho is None, timeout=120000)
    assert linhas == [threading.main_thread()] and d.imagem is not None


def test_previa_ao_vivo_a_cada_passada(janela, qtbot, monkeypatch):
    # Eng. Rodrigo, 05/12/2026: «ver em tempo real a imagem sendo renderizada». O trabalho manda a imagem parcial
    # depois de cada passada (menos a última) e a prévia mostra cada uma antes da final
    from estructo.render import raytracing as rt
    monkeypatch.setattr(rt, "INTERVALO_PREVIA", 0.0)
    d = janela.renderizar()
    monkeypatch.setattr(d, "opcoes", lambda: rt.OpcoesRender(largura=32, altura=24, amostras=4, passadas=4,
                                                             motor="cpu"))
    vistas = []
    real = d._mostrar
    monkeypatch.setattr(d, "_mostrar", lambda img: (vistas.append(np.asarray(img).shape), real(img))[1])
    d.iniciar()
    d.trabalho.parcial.disconnect()
    d.trabalho.parcial.connect(d._mostrar)
    qtbot.waitUntil(lambda: d.trabalho is None, timeout=120000)
    assert d.imagem is not None and len(vistas) == 4                 # 3 parciais e a final
    assert all(v[2] == 3 for v in vistas) and vistas[-1] == (24, 32, 3) and d.previa.pixmap() is not None


def test_render_com_caixa_de_corte(janela):
    # Eng. Rodrigo, 01/12/2026: «permita renderizar com caixa de corte»; «a caixa não deve aparecer no render». As
    # malhas do render ficam dentro da caixa ligada na vista, com a face cortada fechada (sólidos inteiros fora dela
    # somem); sem caixa, nada muda
    from estructo.cena3d import CaixaCorte
    from estructo_ui.vista3d.renderizar import malhas_dos_prismas
    inteiro = malhas_dos_prismas(janela.vista.cena.mostrados())
    todos = np.concatenate([m.vertices for m in inteiro])
    lo, hi = todos.min(axis=0), todos.max(axis=0)
    meio = (lo + hi) / 2
    caixa = CaixaCorte(tuple(lo - 1.0), (float(hi[0]) + 1.0, float(meio[1]), float(hi[2]) + 1.0))   # metade em y
    janela.vista.renderer.definir_corte(caixa)
    d = janela.renderizar()
    assert d.corte is caixa
    cortado = malhas_dos_prismas(d.prismas, d.corte)
    v = np.concatenate([m.vertices for m in cortado])
    assert v[:, 1].max() == pytest.approx(meio[1], abs=1e-6) and v[:, 1].min() == pytest.approx(lo[1], abs=1e-6)
    # a tampa: faces no plano do corte com a normal para fora (+y, o lado tirado)
    tampa = 0
    for m in cortado:
        p = np.asarray(m.vertices)[np.asarray(m.triangulos)]
        no_plano = np.all(np.abs(p[:, :, 1] - meio[1]) < 1e-6, axis=1)
        nrm = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        tampa += int((no_plano & (nrm[:, 1] > 0)).sum())
    assert tampa > 0
    # cor própria da face cortada (Eng. Rodrigo, 01/12/2026: «sim, quero cor própria»): as tampas do concreto viram
    # uma malha só, fosca, com a cor escolhida; sem cor, ficam com a peça
    from PySide6.QtWidgets import QDoubleSpinBox, QPushButton

    from estructo_ui.vista3d.renderizar import COR_CORTE_PADRAO, _linear
    alvo = tuple(_linear(COR_CORTE_PADRAO))
    faces = [m for m in cortado if m.material is not None and tuple(m.material.cor) == alvo]
    assert len(faces) == 1
    pf = np.asarray(faces[0].vertices)[np.asarray(faces[0].triangulos)]
    assert np.all(np.abs(pf[:, :, 1] - meio[1]) < 1e-6)
    sem_cor = malhas_dos_prismas(d.prismas, d.corte, None)
    assert not [m for m in sem_cor if m.material is not None and tuple(m.material.cor) == alvo]
    assert d.findChild(QPushButton, "renderCorCorte") is not None
    d.escolher_cor_corte((1.0, 0.0, 0.0))
    assert d.cor_corte == (1.0, 0.0, 0.0)
    # espessura das arestas por peça: a face cortada grossa, o concreto normal (os ferros finos, no teste dos ferros)
    from estructo_ui.vista3d.renderizar import ARESTAS_PADRAO
    assert faces[0].aresta == ARESTAS_PADRAO["corte"] and ARESTAS_PADRAO["corte"] > 1.0
    assert all(m.aresta == ARESTAS_PADRAO["concreto"] for m in cortado if m is not faces[0])
    assert d.findChild(QDoubleSpinBox, "render_aresta_corte") is not None
    d.arestas["corte"].setValue(4.5)
    finas = malhas_dos_prismas(d.prismas, d.corte, d.cor_corte, {k: c.value() for k, c in d.arestas.items()})
    assert max(m.aresta for m in finas) == 4.5
    janela.vista.renderer.definir_corte(None)
    d2 = janela.renderizar()
    assert d2.findChild(QDoubleSpinBox, "render_aresta_corte") is None
    assert d2.findChild(QDoubleSpinBox, "render_aresta_ferro") is not None
    assert d2.corte is None and d2.findChild(QPushButton, "renderCorCorte") is None


def test_render_sem_cubetas_e_com_enchimento():
    # Eng. Rodrigo, 05/12/2026: «o renderizador não reconheceu os vazios de cubetas». A cubeta (fôrma recuperável) é
    # vazio e fica fora do render, como na vista estilo Trimble; o enchimento (EPS, cerâmica, bloco da treliçada) é
    # material e entra com a cor dele, separado do concreto
    from estructo.estilo3d import CORES_EXTRA
    from estructo.geometria.solidos import Prisma
    from estructo_ui.vista3d.renderizar import _linear, malhas_dos_prismas
    q = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))
    capa = Prisma("L1:a:0", "L1", "Laje", "a", 0, q, z0=2.9, z1=3.0)
    cubeta = Prisma("L1:a:0:c", "L1", "Cubeta", "a", 0, q, z0=2.6, z1=2.9)
    bloco = Prisma("L2:a:0:e", "L2", "Enchimento", "a", 0, q, z0=2.6, z1=2.9)
    so_cubeta = malhas_dos_prismas([capa, cubeta])
    assert min(float(np.min(np.asarray(m.vertices)[:, 2])) for m in so_cubeta) == pytest.approx(2.9)
    com_bloco = malhas_dos_prismas([capa, bloco])
    cores = [tuple(m.material.cor) for m in com_bloco if m.material is not None]
    assert tuple(_linear(CORES_EXTRA["Enchimento"])) in cores


def test_sonda_do_optix_fora_da_linha_da_tela(janela, monkeypatch):
    """IU.F11b (05/12/2026): no 1.º Renderizar com placa NVIDIA, a sonda (um processo à parte) roda fora da linha da
    tela; a `variante` (Dr.Jit) continua na linha da tela e acha a sonda guardada."""
    import threading

    from estructo.render import raytracing as rt
    d = janela.renderizar()
    linhas = []
    monkeypatch.setattr(rt, "sonda_pendente", lambda motor, preset: True)
    monkeypatch.setattr(rt, "optix_funciona", lambda preset: linhas.append(threading.current_thread().name) or True)

    def variante(motor, preset):
        linhas.append(threading.current_thread().name)
        raise RuntimeError("parar aqui")
    monkeypatch.setattr(rt, "variante", variante)
    avisos = []
    monkeypatch.setattr("estructo_ui.vista3d.renderizar.QMessageBox.warning", lambda *a: avisos.append(a[2]))
    d.iniciar()
    assert avisos and "parar aqui" in avisos[0]
    assert len(linhas) == 2
    assert linhas[0] != threading.main_thread().name and linhas[1] == threading.main_thread().name
    assert d.trabalho is None


def test_sonda_pendente(monkeypatch):
    from estructo.render import raytracing as rt
    monkeypatch.setattr(rt, "_SONDAS", {"externo_branco": True})
    monkeypatch.setattr(rt, "_backend_existe", lambda v: True)
    assert rt.sonda_pendente("auto", "interno") and rt.sonda_pendente("gpu", "interno")
    assert not rt.sonda_pendente("auto", "externo_branco")      # já testado nesta sessão
    assert not rt.sonda_pendente("cpu", "interno") and not rt.sonda_pendente("auto", None)
    monkeypatch.setattr(rt, "_backend_existe", lambda v: False)  # sem placa NVIDIA
    assert not rt.sonda_pendente("auto", "interno")


def test_esc_com_render_em_curso_para_a_linha(janela, qtbot, monkeypatch):
    """13/12/2026 (queda 0xC0000409 «QThread: Destroyed while thread is still running»): a janela Renderizar apaga a
    si mesma ao fechar (WA_DeleteOnClose); Esc ou reject não passam pelo closeEvent, que era o único lugar que parava
    a linha do render, e o render seguia solto até o programa fechar. Oráculo: depois do reject a linha terminou."""
    import threading
    import time

    from estructo.render import raytracing as rt
    from estructo_ui.vista3d import renderizar as rz
    comecou = threading.Event()

    def lento(*_a, cancelado=lambda: False, **_k):
        comecou.set()
        while not cancelado():
            time.sleep(0.01)
        return None

    monkeypatch.setattr(rz.rt, "renderizar", lento)
    d = janela.renderizar()
    monkeypatch.setattr(d, "opcoes", lambda: rt.OpcoesRender(largura=32, altura=32, amostras=4, passadas=4))
    d.iniciar()
    assert comecou.wait(10)
    linha = d.trabalho
    d.reject()
    assert linha.isFinished()
    novo = janela.renderizar()
    assert novo is not d
