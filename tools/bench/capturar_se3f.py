"""SE.3f: capturas das sapatas em malha na janela, no visualizador de esforços e no relatório, no edifício de exemplo.

capturar_se3f.py <raiz do repo> <projeto .estr> <pasta de saída>

As camadas são as de `capturar_se7.py`, com sondagens inventadas mais resistentes na cota das sapatas. Rodar com xvfb-run e QT_QPA_PLATFORM=xcb."""
import os
import sys
import time

FUROS = (("SP-01", 4.0, 2.0, (24, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44)),
         ("SP-02", 12.0, 9.0, (23, 25, 26, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44)))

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

    from capturar_se7 import CAMADAS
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
    if len(sys.argv) > 4:                                         # "flexível": todas flexíveis
        projeto.criterios.append(Criterio("portico_sapatas_no_solo", sys.argv[4], "edifício", edificio.id))
    if "vigas" in sys.argv[5:]:                                   # SE.3f2: vigas de rigidez nos eixos dos pilares da S3
        from estructo_ui.janelas.vigas_rigidez import JanelaVigasRigidez
        s3 = next(s for s in pav.sapatas if s.nome == "S3")
        s3.altura = s3.altura_borda = 0.40
        lancamento = JanelaVigasRigidez(edificio, pav, s3)
        lancamento.nos_pilares()
        lancamento.show()
        app.processEvents()
        lancamento.grab().save(os.path.join(saida, "0-lancamento.png"))
        s3.vigas_rigidez = lancamento.vigas()
        lancamento.close()
    principal = JanelaPrincipal(QSettings(os.path.join(saida, "pref.ini"), QSettings.Format.IniFormat))
    principal.projeto = projeto
    interacao = principal.abrir_interacao_solo()
    interacao.botao_processar.click()
    app.processEvents()
    interacao.fundacoes.setCurrentWidget(interacao.tabela_sapatas)
    print(interacao.estado.text(), flush=True)

    def janela(nome):
        app.processEvents()
        interacao.grab().save(os.path.join(saida, nome + ".png"))
    for i, e in enumerate(interacao.modelo.sapatas_no_solo):
        print(e.nome, e.situacao, e.rigida, e.divisoes, round(e.pior.aproveitamento, 2), flush=True)
        if e.nome in ("S1", "S3"):
            interacao.tabela_sapatas.selectRow(i)
            interacao.abas.setCurrentIndex(0)
            janela(f"1-tensoes-{e.nome}")
            if e.vigas:
                interacao.abas.setCurrentWidget(interacao.aba_vigas)
                janela("1b-vigas-de-rigidez")
    interacao.abas.setCurrentWidget(interacao.tabela_molas)
    janela("2-molas")
    interacao.abas.setCurrentWidget(interacao.aba_tensoes)
    janela("3-memoria")
    interacao.gravar_relatorio(os.path.join(saida, "relatorio.pdf"))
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

    def enquadrar(sapata):
        """A câmera na sapata e no pé do pilar."""
        ren = j.vista.renderer.ren
        nos = [n for n in j.dados[0].nos if n.id.startswith(f"SM-{sapata.id}")]
        xs, ys, zs = ([getattr(n, e) for n in nos] for e in "xyz")
        folga = 0.15 * max(max(xs) - min(xs), max(ys) - min(ys))
        ren.ResetCamera(min(xs) - folga, max(xs) + folga, min(ys) - folga, max(ys) + folga, min(zs) - 2 * folga, max(zs) + 2 * folga)

    comb = next(c.nome for c in j.dados[2] if c.finalidade == cb.ELU and any("ento" in k for k, _g in c.parcelas))
    j.combinacao.setCurrentIndex(next(i for i in range(j.combinacao.count()) if tuple(j.combinacao.itemData(i)) == ("comb", comb)))
    capturar("4-portico-com-a-fundacao")
    j.acao_so_fundacao.setChecked(True)
    maior = next(s for s in pav.sapatas if s.nome == "S3")
    for grandeza, nome in (("My", "5-momento"), ("D", "6-deslocamentos")):
        j.resultado.setCurrentIndex(j.resultado.findData(grandeza))
        enquadrar(maior)
        capturar(nome)
    j.resultado.setCurrentIndex(j.resultado.findData("My"))
    j.acao_reacoes_solo.setChecked(True)
    j.escolher(maior.id)
    enquadrar(maior)
    capturar("7-reacoes")
