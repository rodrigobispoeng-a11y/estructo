"""MET.20j: capturas da interação solo-estrutura e do pórtico com a fundação sob as barras de aço, no galpão da MET.20i.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met20j.py <pasta de saída>"""
import os
import sys


def com_sapatas_e_sondagem():
    from capturar_met20i import galpao
    from capturar_se7 import CAMADAS, FUROS
    from estructo.aplicacao import catalogo as cat
    from estructo.modelo import comandos as cm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.modelo.sondagens import CamadaSolo, Sondagem
    projeto, ed = galpao()
    fund = ed.pavimentos[0]
    for p in cj.pilares_da_fundacao(ed):
        lado = 160.0 if p.y == 6.0 else 300.0
        cm.aplicar(ed, cat.criar_sapata(ed, fund.id, [p.id], b=lado, l=lado))
    for nome, x, y, golpes in FUROS:
        fund.sondagens.append(Sondagem(nome, x=x, y=y, cota_boca=0.6, nspt=[(float(i + 1), float(n) + 4) for i, n in enumerate(golpes)],
                                       camadas=[CamadaSolo(a, b, s, s) for a, b, s in CAMADAS]))
    return projeto, ed


if __name__ == "__main__":
    aqui = os.path.dirname(os.path.abspath(__file__))
    sys.path[:0] = [os.path.dirname(os.path.dirname(aqui)), aqui]
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    os.environ.setdefault("QT_SCALE_FACTOR", "2")
    from PySide6.QtCore import QLocale, QSettings
    QLocale.setDefault(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QApplication
    app = QApplication([])
    from vtkmodules.util.numpy_support import vtk_to_numpy
    from vtkmodules.vtkRenderingCore import vtkWindowToImageFilter

    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    principal = JanelaPrincipal(QSettings(os.path.join(saida, "pref.ini"), QSettings.Format.IniFormat))
    principal.projeto = com_sapatas_e_sondagem()[0]
    janela = principal.abrir_interacao_solo()
    janela.botao_processar.click()
    app.processEvents()
    print(janela.estado.text(), janela.modelo.avisos, flush=True)
    janela.grab().save(os.path.join(saida, "MET.20j-0-interacao.png"))
    janela.botao_portico.click()
    j = principal.janelas_3d[-1]
    j.resultado.setCurrentIndex(j.resultado.findData("D"))
    for _ in range(5):
        app.processEvents()
    j.vista.desenhar_agora()
    fig = j.grab()
    f = vtkWindowToImageFilter()
    f.SetInput(j.vista.renderer.ren.GetRenderWindow())
    f.ReadFrontBufferOff()
    f.Update()
    larg, alt, _ = f.GetOutput().GetDimensions()
    dados = vtk_to_numpy(f.GetOutput().GetPointData().GetScalars()).reshape(alt, larg, -1)[::-1, :, :3].copy()
    pintor = QPainter(fig)
    alvo = j.vista.interator if hasattr(j.vista.interator, "mapTo") else j.vista
    pintor.drawImage(alvo.rect().translated(alvo.mapTo(j, alvo.rect().topLeft())), QImage(dados.tobytes(), larg, alt, 3 * larg, QImage.Format.Format_RGB888))
    pintor.end()
    fig.save(os.path.join(saida, "MET.20j-1-portico-com-a-fundacao.png"))
    os._exit(0)
