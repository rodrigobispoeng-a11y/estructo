"""SE.3c: capturas do bloco flexível, em malha, no visualizador de esforços e na janela, no edifício de exemplo.

capturar_se3c.py <raiz do repo> <projeto .estr> <pasta de saída> [dois]

«dois»: o B1 e o B2 num bloco só, de seis estacas sob o P4 e o P8 (SE.3f3).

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
    if "dois" in sys.argv[4:]:
        from estructo.fundacoes.blocos.contrato import Estaca
        b1, b2 = (next(b for b in pav.blocos if b.nome == n) for n in ("B1", "B2"))
        b1.pilares, b1.origem, b1.altura = [*b1.pilares, *b2.pilares], (14.0, 2.5), 0.60
        b1.contorno = [(-1.0, -3.6), (1.0, -3.6), (1.0, 3.6), (-1.0, 3.6)]
        e = b1.estacas[0]
        b1.estacas = [Estaca(f"E{3 * i + k + 1}", x, y, e.diametro, comprimento=e.comprimento) for i, x in enumerate((-0.6, 0.6)) for k, y in enumerate((-3.0, 0.0, 3.0))]
        pav.blocos.remove(b2)
    projeto.criterios.append(Criterio("portico_bloco_das_estacas", "flexível", "edifício", edificio.id))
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

    def enquadrar(bloco):
        """A câmera no bloco e no primeiro terço das estacas."""
        ren = j.vista.renderer.ren
        x, y = zip(*bloco.contorno, strict=True)
        nos = [n for n in j.dados[0].nos if n.id.startswith(f"BF-{bloco.id}")]
        xs, ys, zs = ([getattr(n, e) for n in nos] for e in "xyz")
        folga = 0.4 * max(max(x) - min(x), max(y) - min(y))
        ren.ResetCamera(min(xs) - folga, max(xs) + folga, min(ys) - folga, max(ys) + folga, min(zs) - 2 * folga, max(zs) + folga)

    comb = next(c.nome for c in j.dados[2] if c.finalidade == cb.ELU and any("ento" in k for k, _g in c.parcelas))
    j.combinacao.setCurrentIndex(next(i for i in range(j.combinacao.count()) if tuple(j.combinacao.itemData(i)) == ("comb", comb)))
    j.acao_so_fundacao.setChecked(True)
    mais_estacas = max((b for b in pav.blocos), key=lambda b: len(b.estacas))
    print(mais_estacas.nome, len(mais_estacas.estacas), flush=True)
    for grandeza in ("My", "D", "N"):
        j.resultado.setCurrentIndex(j.resultado.findData(grandeza))
        if grandeza == "My":
            capturar("1-fundacao-momento")
        enquadrar(mais_estacas)
        capturar({"My": "2-bloco-momento", "D": "3-bloco-deslocamentos", "N": "4-bloco-normal"}[grandeza])
