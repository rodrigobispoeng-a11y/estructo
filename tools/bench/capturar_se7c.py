"""SE.7c: capturas do pórtico com a fundação no visualizador de esforços, no edifício de exemplo.

capturar_se7c.py <raiz do repo> <projeto .estr> <pasta de saída>

As sondagens, o vento e os fatores das molas são os de `capturar_se7.py`. Rodar com xvfb-run e QT_QPA_PLATFORM=xcb."""
import os
import sys
import time

if __name__ == "__main__":
    raiz, estr, saida = sys.argv[1:4]
    sys.path.insert(0, raiz)
    sys.path.insert(0, os.path.join(raiz, "tools", "bench"))
    os.chdir(raiz)
    os.makedirs(saida, exist_ok=True)
    os.environ.setdefault("QT_SCALE_FACTOR", "2")
    from PySide6.QtCore import QLocale, QSettings
    QLocale.setDefault(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter

    from capturar_se7 import CAMADAS, FUROS
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.modelo import Criterio
    from estructo.modelo import arquivo as arq
    from estructo.modelo.sondagens import CamadaSolo, Sondagem
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    projeto = arq.abrir(estr)
    edificio = projeto.edificios[0]
    edificio.vento.v0 = 35.0
    pav = next(p for p in edificio.pavimentos if p.blocos)
    for nome, x, y, golpes in FUROS:
        pav.sondagens.append(Sondagem(nome, x=x, y=y, cota_boca=0.0, nivel_agua=6.0, nspt=[(float(i + 1), float(n)) for i, n in enumerate(golpes)],
                                      camadas=[CamadaSolo(a, b, s, s) for a, b, s in CAMADAS]))
    for lado in ("vertical", "horizontal"):
        for limite, valor in (("minimo", 0.5), ("maximo", 2.0)):
            projeto.criterios.append(Criterio(f"portico_molas_{lado}_{limite}", valor, "edifício", edificio.id))
    principal = JanelaPrincipal(QSettings(os.path.join(saida, "pref.ini"), QSettings.Format.IniFormat))
    principal.projeto = projeto
    interacao = principal.abrir_interacao_solo()
    interacao.botao_processar.click()
    app.processEvents()
    interacao.grab().save(os.path.join(saida, "0-janela.png"))
    t = time.perf_counter()
    interacao.botao_portico.click()
    j = principal.janelas_3d[-1]
    print(f"aberto em {time.perf_counter() - t:.1f} s: {j.modelo.currentText()}", flush=True)

    def capturar(nome):
        """A janela com a imagem do VTK no lugar da vista (o `grab` não pega o OpenGL)."""
        for _ in range(3):
            app.processEvents()
        j.vista.desenhar_agora()
        fig = j.grab()
        f = vtkWindowToImageFilter()
        f.SetInput(j.vista.renderer.ren.GetRenderWindow())
        f.ReadFrontBufferOff()
        f.Update()
        img = f.GetOutput()
        largura, altura, _ = img.GetDimensions()
        dados = vtk_to_numpy(img.GetPointData().GetScalars()).reshape(altura, largura, -1)[::-1, :, :3].copy()
        q = QImage(dados.data, largura, altura, 3 * largura, QImage.Format.Format_RGB888)
        canvas = j.vista.interator
        alvo = canvas if hasattr(canvas, "mapTo") else j.vista
        p = QPainter(fig)
        o = alvo.mapTo(j, alvo.rect().topLeft())
        p.drawImage(alvo.rect().translated(o), q)
        p.end()
        fig.save(os.path.join(saida, nome + ".png"))
        print(nome, flush=True)

    comb = next(c.nome for c in j.dados[2] if c.finalidade == cb.ELU and any("ento" in k for k, _g in c.parcelas))
    j.combinacao.setCurrentIndex(next(i for i in range(j.combinacao.count()) if tuple(j.combinacao.itemData(i)) == ("comb", comb)))
    capturar("1-portico-normal")
    j.resultado.setCurrentIndex(j.resultado.findData("D"))
    capturar("2-portico-deslocamentos")
    j.acao_so_fundacao.setChecked(True)
    j.resultado.setCurrentIndex(j.resultado.findData("My"))
    capturar("3-fundacao-momento")
    j.resultado.setCurrentIndex(j.resultado.findData("N"))
    j.acao_reacoes_solo.setChecked(True)
    j.escolher(next(iter(j._molas.values()))[0].origem[0].elemento_id)
    capturar("4-fundacao-reacoes")
    j.resultado.setCurrentIndex(j.resultado.findData("D"))
    j.acao_reacoes_solo.setChecked(False)
    capturar("5-fundacao-deslocamentos")
