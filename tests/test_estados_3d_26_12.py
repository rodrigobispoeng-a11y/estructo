"""Revisão do 3D linha a linha (26/12/2026): ligar, desligar, isolar, travar e marcar deixam a janela 3D no estado certo.

Oráculo: o estado de antes (fundo e luz), a sombra calculada de novo com o que está à mostra, os tipos dos sólidos e a
câmera parada."""
from __future__ import annotations

import os
from dataclasses import replace

import numpy as np
import pytest

pytest.importorskip("PySide6")
pytest.importorskip("vtkmodules")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtWidgets import QStyle, QStyleOptionViewItem  # noqa: E402
from test_ifc_disciplinas import IFC_PAREDE_MM  # noqa: E402

from estructo.cena3d import peca_de  # noqa: E402
from estructo.modelo import comandos as cm  # noqa: E402


@pytest.fixture(params=[False])
def janela(qtbot, request):
    from estructo.modelo import arquivo
    from estructo_ui.vista3d.janela import JanelaVista3D
    projeto = arquivo.abrir("exemplos/Edificio-exemplo-3D" + arquivo.EXTENSAO)
    j = JanelaVista3D(projeto.edificios[0], None, request.param)
    j.historico = cm.Historico(projeto)
    qtbot.addWidget(j)
    j.show()
    j.vista.desenhar_agora()
    return j


def _luzes(renderer) -> list:
    colecao = renderer.ren.GetLights()
    colecao.InitTraversal()
    return [(x.GetLightType(), tuple(np.round(x.GetPosition(), 6)), x.GetIntensity())
            for x in (colecao.GetNextItem() for _ in range(colecao.GetNumberOfItems()))]


@pytest.mark.parametrize("janela", [True, False], indirect=True)
def test_desligar_o_detalhe_bim_volta_ao_fundo_e_a_luz_de_antes(janela):
    r = janela.vista.renderer
    antes = r.escuro, r.ren.GetBackground(), r.ren.GetGradientBackground(), _luzes(r)
    janela.definir_detalhe_bim(True)
    janela.definir_detalhe_bim(True)                    # abrir um detalhe salvo liga de novo
    assert not r.escuro and _luzes(r) != antes[3]
    janela.definir_detalhe_bim(False)
    assert (r.escuro, r.ren.GetBackground(), r.ren.GetGradientBackground(), _luzes(r)) == antes


def test_a_sombra_do_detalhe_bim_acompanha_o_que_esta_a_mostra(janela, qtbot, monkeypatch):
    from estructo_ui.vista3d import estilo_bim as eb
    v = janela.vista
    postas = []
    original = v.renderer.definir_sombra
    monkeypatch.setattr(v.renderer, "definir_sombra", lambda c: (postas.append(list(c)), original(c))[1])
    janela.definir_detalhe_bim(True)

    def em_dia():
        esperada = eb.camadas_da_sombra(v.cena.mostrados())
        return len(postas[-1]) == len(esperada) and all(
            np.array_equal(a[0], b[0]) for a, b in zip(postas[-1], esperada, strict=True))
    assert em_dia()
    v.selecionar(frozenset(sorted(v.cena.por_elemento)[:3]))
    v.ocultar_selecao()
    qtbot.waitUntil(em_dia, timeout=5000)
    v.definir_modo("isolado")
    v.definir_pavimento(janela.edificio.pavimentos[0].id)
    qtbot.waitUntil(em_dia, timeout=5000)
    v.definir_modo("edificio")
    janela.grupos_por_tipo()
    janela.mostrar_grupo(janela.grupos_3d[0].id, False)
    assert not em_dia()
    qtbot.waitUntil(em_dia, timeout=5000)
    n = len(postas)
    janela.definir_detalhe_bim(False)
    v.mostrar_tudo()
    qtbot.wait(600)
    assert [p for p in postas[n:] if p] == []            # sem o estilo, nenhuma conta de sombra


def test_isolar_camadas_olha_todos_os_solidos_e_acumula(janela):
    cena = janela.vista.cena
    barra = janela.barra_selecao
    por_tipo = {}
    for i, ps in cena.por_elemento.items():
        for p in ps:
            por_tipo.setdefault(p.tipo, set()).add(i)
    assert {"Pilar", "Viga", "Laje"} <= set(por_tipo)
    # uma viga com uma chapa como segundo sólido : isolar pela chapa não esconde a viga dela
    viga, outra = sorted(por_tipo["Viga"])[:2]
    solidos = cena.por_elemento[viga]
    chapa = replace(solidos[0], id="chapa", tipo="Chapa metálica", ocorrencia=99)
    cena.por_elemento[viga] = [*solidos, chapa]
    cena.selecao = frozenset({peca_de(chapa)})
    barra.isolar_camadas()
    assert viga not in cena.escondidos() and outra in cena.escondidos()
    barra.desisolar_camadas()
    cena.selecao = frozenset({outra})                    # e a camada da outra viga não puxa quem só tem uma chapa
    pilar = sorted(por_tipo["Pilar"])[0]
    do_pilar = cena.por_elemento[pilar]
    cena.por_elemento[pilar] = [*do_pilar, chapa]
    cena.por_elemento[outra] = [*cena.por_elemento[outra], chapa]
    barra.isolar_camadas()
    assert pilar in cena.escondidos()
    barra.desisolar_camadas()
    cena.por_elemento[viga], cena.por_elemento[pilar] = solidos, do_pilar
    cena.por_elemento[outra] = cena.por_elemento[outra][:-1]
    antes = cena.escondidos()
    pilar = sorted(por_tipo["Pilar"])[0]
    janela.vista.selecionar(frozenset({pilar, viga}))
    barra.isolar_camadas()
    assert not cena.escondidos() & (por_tipo["Pilar"] | por_tipo["Viga"]) and por_tipo["Laje"] <= cena.escondidos()
    janela.vista.selecionar(frozenset({pilar}))
    barra.isolar_camadas()
    assert por_tipo["Viga"] <= cena.escondidos()
    barra.desisolar_camadas()
    assert cena.escondidos() == antes                    # volta tudo o que as duas isolações esconderam


def _pontos(lista, linha: int) -> tuple[QPoint, QPoint]:
    """(meio da caixa de marcar, meio do texto) da linha."""
    item = lista.item(linha)
    op = QStyleOptionViewItem()
    lista.initViewItemOption(op)
    lista.itemDelegate().initStyleOption(op, lista.indexFromItem(item))
    op.rect = lista.visualItemRect(item)
    st = lista.style()
    return (st.subElementRect(QStyle.SubElement.SE_ItemViewItemCheckIndicator, op, lista).center(),
            st.subElementRect(QStyle.SubElement.SE_ItemViewItemText, op, lista).center())


@pytest.mark.parametrize("chave", ["caixas", "grupos"])
def test_marcar_a_linha_nao_e_clicar_nela(janela, qtbot, monkeypatch, chave):
    ligadas, marcadas, duplos = [], [], []
    if chave == "caixas":
        from estructo.modelo.caixas_corte import CaixaSalva
        janela.vista.caixa_corte.setChecked(True)
        assert janela.salvar_caixa("Caixa 1") is not None or janela.caixas_corte
        assert isinstance(janela.caixas_corte[0], CaixaSalva)
        lista = janela.findChild(object, "tc_lista_caixas")
        marcar = janela.marcar_na_prancha
        monkeypatch.setattr(janela, "ligar_caixa", ligadas.append)
        monkeypatch.setattr(janela, "marcar_na_prancha", lambda i, m: (marcadas.append(m), marcar(i, m))[1])
        monkeypatch.setattr(janela, "pedir_renomear_caixa", duplos.append)
        janela.abrir_painel("caixas")
    else:
        janela.grupos_por_tipo()
        lista = janela.findChild(object, "tc_lista_grupos")
        mostrar = janela.mostrar_grupo
        monkeypatch.setattr(janela, "selecionar_grupo", ligadas.append)
        monkeypatch.setattr(janela, "mostrar_grupo", lambda i, m: (marcadas.append(m), mostrar(i, m))[1])
        monkeypatch.setattr(janela, "pedir_editar_grupo", duplos.append)
        janela.abrir_painel("organizador")
    marca, texto = _pontos(lista, 0)
    qtbot.mouseClick(lista.viewport(), Qt.MouseButton.LeftButton, pos=marca)
    assert len(marcadas) == 1 and ligadas == []
    qtbot.mouseClick(lista.viewport(), Qt.MouseButton.LeftButton, pos=_pontos(lista, 0)[1])
    assert len(marcadas) == 1 and len(ligadas) == 1


def test_com_a_vista_travada_o_cubo_e_o_espaco_nao_mexem_na_camera(janela):
    v = janela.vista
    cubo = v.cubo_vistas

    def camera():
        c = v.renderer.ren.GetActiveCamera()
        return np.round([*c.GetPosition(), *c.GetFocalPoint(), *c.GetViewUp(), c.GetParallelScale()], 6).tolist()
    janela.editor_bim.travar(True)
    v.desenhar_agora()
    parada = camera()
    for alvo in (("cubo", (0, 0, 1)), ("seta", "direita"), ("seta", "horario"), ("seta", "oposta")):
        cubo.acionar(alvo)
        v.desenhar_agora()
        assert camera() == parada, alvo
    v.selecionar(frozenset(sorted(v.cena.por_elemento)[:1]))
    janela.enquadrar_selecao()
    v.desenhar_agora()
    assert camera() == parada
    janela.editor_bim.travar(False)
    cubo.acionar(("cubo", (0, 0, 1)))
    v.desenhar_agora()
    assert camera() != parada


@pytest.fixture
def dois_ifc(janela, tmp_path):
    ids = []
    for nome in ("Projeto-ARQ-R01", "Projeto-HID-R01"):
        c = tmp_path / f"{nome}.ifc"
        c.write_text(IFC_PAREDE_MM, encoding="ascii")
        ids.append(janela.carregar_ifc(str(c), "ARQ").id)
    return ids


def test_o_olho_de_um_ifc_nao_rele_nem_remonta_os_outros(janela, dois_ifc, monkeypatch):
    from estructo.bim import leitura_ifc as li
    a, b = dois_ifc
    camada = janela.camada_ifc
    atores = dict(camada.atores)
    lidos, ler = [], li.ler_ifc
    monkeypatch.setattr(li, "ler_ifc", lambda c, g=None: (lidos.append(c), ler(c, g))[1])
    janela.mostrar_ifc([a], False)
    assert lidos == [] and not camada.atores[a][0].GetVisibility() and camada.atores[b][0].GetVisibility()
    assert camada.escolher(1, 1) is None
    janela.mostrar_ifc([a], True)
    janela.estilo_ifc(a, opacidade=0.5)
    assert camada.atores == atores and camada.atores[a][0].GetProperty().GetOpacity() == pytest.approx(0.5)
    janela.estilo_ifc(a, cor="#FF0000")                  # a cor troca o material: só este modelo é remontado
    assert camada.atores[a] != atores[a] and camada.atores[b] == atores[b]
    assert camada.atores[a][0].GetProperty().GetColor() == pytest.approx((1.0, 0.0, 0.0))
    assert lidos == []
    janela.vista.caixa_corte.setChecked(True)
    janela.vista.desenhar_agora()
    planos = atores[b][0].GetMapper().GetClippingPlanes().GetNumberOfItems()
    assert planos
    janela.estilo_ifc(a, cor="#00FF00")                  # o ator novo já nasce com o corte da vista
    assert camada.atores[a][0].GetMapper().GetClippingPlanes().GetNumberOfItems() == planos
    janela.remover_ifc(a)
    assert set(camada.atores) == set(camada.malhas) == {b}


def test_ifc_gravado_de_novo_no_disco_e_relido(janela, dois_ifc, tmp_path):
    a, _b = dois_ifc
    m = next(x for x in janela.modelos_ifc if x.id == a)
    novo = IFC_PAREDE_MM.replace("2000.,1000.", "4000.,1000.")
    with open(janela._caminho_ifc(m), "w", encoding="ascii") as f:
        f.write(novo)
    os.utime(janela._caminho_ifc(m), ns=(10**18, 10**18))
    janela.estilo_ifc(a, opacidade=0.8)
    xs = np.concatenate([x.vertices for x in janela.camada_ifc.malhas[a]])[:, 0]
    assert float(np.ptp(xs)) == pytest.approx(4.0)       # antes, 2,0 m


def test_substituir_o_ifc_le_fora_da_linha_da_tela(janela, dois_ifc, tmp_path, monkeypatch):
    import threading

    from estructo.bim import leitura_ifc as li
    linhas, ler = [], li.ler_ifc
    monkeypatch.setattr(li, "ler_ifc", lambda c, g=None: (linhas.append(threading.current_thread()), ler(c, g))[1])
    c = tmp_path / "Projeto-ARQ-R02.ifc"
    c.write_text(IFC_PAREDE_MM.replace("2000.,1000.", "4000.,1000."), encoding="ascii")
    assert janela.substituir_ifc(dois_ifc[0], str(c))
    assert linhas and threading.main_thread() not in linhas
    assert not janela.substituir_ifc(dois_ifc[0], str(tmp_path / "nao-existe.ifc")) and janela.ultimo_erro_ifc


def test_substituir_o_ifc_com_uma_peca_escolhida(janela, dois_ifc, tmp_path):
    a = dois_ifc[0]
    parede = IFC_PAREDE_MM.replace("ENDSEC;\nEND-ISO", "#19=IFCWALL('2hSrX7Lu5BqfQq2V0Tq1aX',$,'Parede 2',$,$,#11,#20,$,$);\n"
                                   "#20=IFCPRODUCTDEFINITIONSHAPE($,$,(#16));\nENDSEC;\nEND-ISO")
    duas, uma = tmp_path / "duas.ifc", tmp_path / "uma.ifc"
    duas.write_text(parede, encoding="ascii")
    uma.write_text(IFC_PAREDE_MM, encoding="ascii")
    assert janela.substituir_ifc(a, str(duas)) and len(janela.camada_ifc.malhas[a]) == 2
    janela.selecionar_ifc((a, 1))
    gravados = []
    janela.modelosIfcAlterados.connect(gravados.append)
    assert janela.substituir_ifc(a, str(uma))
    assert len(gravados) == 1 and janela.camada_ifc.destaque is None and janela.selecao_ifc is None
