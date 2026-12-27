"""PRE.10d: capturas e GIF das combinações das etapas de montagem na interação solo-estrutura e da lista «Modelo» do visualizador de esforços.

capturar_pre10d.py <pasta de saída>

Edifício de `etapas_pre_moldado.py` com um bloco de quatro estacas em cada pilar, uma sondagem inventada e duas regiões, para haver bloco ainda sem pilar.
Rodar com xvfb-run e QT_QPA_PLATFORM=xcb."""
import copy
import os
import sys

if __name__ == "__main__":
    raiz, saida = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), os.path.abspath(sys.argv[1])
    sys.path.insert(0, raiz)
    os.makedirs(saida, exist_ok=True)
    os.environ.setdefault("QT_SCALE_FACTOR", "2")
    from PIL import Image
    from PySide6.QtCore import QLocale, QPoint
    QLocale.setDefault(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter

    from estructo.fundacoes.blocos.contrato import Estaca
    from estructo.fundacoes.interacao import modelo_conjunto as mc
    from estructo.modelo import elementos as el
    from estructo.modelo import etapas_montagem as em
    from estructo.modelo.sondagens import CamadaSolo, Sondagem
    from estructo_ui.janelas import interacao_solo_estrutura as ise
    from estructo_ui.janelas.etapas_montagem import DefinirEtapas
    from estructo_ui.janelas.visualizador_esforcos import VisualizadorEsforcos
    from estructo_ui.tema.qt import aplicar_tema
    from tools.bench.capturar_se7 import CAMADAS, FUROS
    from tools.bench.etapas_pre_moldado import edificio
    aplicar_tema(app)
    projeto, e = edificio(2, 1, 3, 2)
    e.nome = "Exemplo pré-moldado"
    fund, tipo = e.pavimentos
    nome, x, y, golpes = FUROS[0]
    fund.sondagens.append(Sondagem(nome, x=x, y=y, cota_boca=0.0, nivel_agua=6.0, nspt=[(float(i + 1), float(n)) for i, n in enumerate(golpes)],
                                   camadas=[CamadaSolo(a, b, s, s) for a, b, s in CAMADAS]))
    for k, p in enumerate(e.pilares, 1):
        estacas = [Estaca(f"E{4 * k - 3 + i}", px, py, 0.40, comprimento=12.0) for i, (px, py) in enumerate(((-.6, -.6), (.6, -.6), (.6, .6), (-.6, .6)))]
        fund.blocos.append(el.BlocoEstacas(f"B{k}", origem=(p.x, p.y), altura=0.80, contorno=[(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)],
                                           estacas=estacas, pilares=[p.id]))
    a, b = em.RegiaoMontagem("A", "A"), em.RegiaoMontagem("B", "B")
    e.pre_moldado.regioes = [a, b]
    for item, _t, _pav in em.elementos(e):
        xs = [item.x] if hasattr(item, "lances") else [q[0] for q in (getattr(item, "pontos", None) or item.contorno)]
        item.regiao = "B" if max(xs) > 8.1 else "A"
    um, dois = em.EtapaMontagem("Etapa 1", montada={"A": 2, "B": -1}, solidarizada={"A": 0, "B": -1}), em.EtapaMontagem(
        "Etapa 2", montada={"A": 3, "B": 2}, solidarizada={"A": 2, "B": 1}, permanente=0.5)
    e.pre_moldado.etapas = [um, dois]
    problemas = em.validar(e)
    print("validação:", problemas, flush=True)

    quadros = []

    def salvar(nome, figura, segundos=2.0):
        caminho = os.path.join(saida, nome + ".png")
        figura.save(caminho)
        quadros.append((caminho, segundos))

    j = ise.JanelaInteracao(projeto, e, calcular=lambda: mc.calcular(projeto, e, sapatas=True))
    j.resize(1440, 900)
    j.show()
    j.processar()
    print(j.estado.text(), [n for n, _m in j.modelo.etapas], j.avisos.text(), flush=True)

    def da_janela(nome, segundos=2.0, aberta=False):
        app.processEvents()
        fig = j.grab()
        if aberta:                                             # a lista aberta é outra janela: desenhada no lugar dela
            j.combinacao.showPopup()
            j.combinacao.view().window().setFixedHeight(640)
            j.combinacao.view().scrollTo(j.combinacao.model().index(j.combinacao.findData(j.modelo.combinacoes_das_etapas()[0][0][0]) - 4, 0),
                                         j.combinacao.view().ScrollHint.PositionAtTop)
            app.processEvents()
            lista = j.combinacao.view().window()
            p = QPainter(fig)
            p.drawPixmap(j.combinacao.mapTo(j, j.combinacao.rect().topLeft()) - QPoint(0, 340), lista.grab())
            p.end()
            j.combinacao.hidePopup()
        salvar(nome, fig, segundos)
    da_janela("1-lista-resultado", 3.0, aberta=True)
    nomes = [n for etapa in j.modelo.combinacoes_das_etapas() for n, f in etapa if f == ise.cb.ELU]
    for k, etapa in ((2, "Etapa 1"), (3, "Etapa 2")):
        j.combinacao.setCurrentIndex(j.combinacao.findData(next(n for n in nomes if n.endswith(f"({etapa})"))))
        da_janela(f"{k}-{etapa.replace(' ', '-').lower()}")
    j.combinacao.setCurrentIndex(j.combinacao.findData(next(n for n in nomes if n.endswith("(Etapa 1)"))))
    fora = {b_.id for b_ in fund.blocos} - {x_.id for x_ in j.modelo.etapas[0][1].elementos}
    j.tabela_blocos.selectRow(next(i for i in range(j.tabela_blocos.rowCount()) if j.tabela_blocos.item(i, 0).data(ise.DADO).id in fora))
    da_janela("4-bloco-sem-pilar", 3.0)
    j.hide()

    v = VisualizadorEsforcos(projeto, e, "", "My", em_segundo_plano=False)
    v.resize(1440, 900)
    v.show()
    v.acao_solido.setChecked(True)
    v.vista._concluir_recorte()                                                                # noqa: SLF001

    def do_visualizador(nome, segundos=2.0, aberta=False):
        """A janela com a imagem do VTK no lugar da vista (o `grab` não pega o OpenGL)."""
        for _ in range(3):
            app.processEvents()
        v.vista.desenhar_agora()
        fig, f = v.grab(), vtkWindowToImageFilter()
        f.SetInput(v.vista.renderer.ren.GetRenderWindow())
        f.ReadFrontBufferOff()
        f.Update()
        largura, altura, _ = f.GetOutput().GetDimensions()
        dados = vtk_to_numpy(f.GetOutput().GetPointData().GetScalars()).reshape(altura, largura, -1)[::-1, :, :3].copy()
        canvas = v.vista.interator if hasattr(v.vista.interator, "mapTo") else v.vista
        p = QPainter(fig)
        p.drawImage(canvas.rect().translated(canvas.mapTo(v, canvas.rect().topLeft())),
                    QImage(dados.data, largura, altura, 3 * largura, QImage.Format.Format_RGB888))
        if aberta:
            v.modelo.showPopup()
            app.processEvents()
            lista = v.modelo.view().window()
            p.drawPixmap(v.mapFromGlobal(lista.pos()), lista.grab())
            v.modelo.hidePopup()
        p.end()
        salvar(nome, fig, segundos)

    def definir(etapas):
        DefinirEtapas(projeto, e, e.pre_moldado.regioes, etapas).redo()
        v.conferir_modelos()
        v.conferir_modelos()
    v.modelo.setCurrentIndex(next(i for i in range(v.modelo.count()) if "Etapa 1" in v.modelo.itemText(i)))
    do_visualizador("5-visualizador-etapa-1")
    nova, tres = copy.deepcopy(um), copy.deepcopy(dois)
    nova.montada, tres.nome = {"A": 3, "B": -1}, "Etapa 3"
    tres.id = "etapa-3"
    definir([nova, dois, tres])
    do_visualizador("6-etapa-mudou", 3.0, aberta=True)
    v.botao_recalcular.click()
    do_visualizador("7-recalculada")
    imagens = []
    for caminho, _s in quadros:
        with Image.open(caminho) as im:
            imagens.append(im.convert("RGB").resize((1440, 900), Image.LANCZOS).quantize(128))
    imagens[0].save(os.path.join(saida, "uso.gif"), save_all=True, append_images=imagens[1:], duration=[int(1000 * s) for _c, s in quadros], loop=0)
    os._exit(0)
