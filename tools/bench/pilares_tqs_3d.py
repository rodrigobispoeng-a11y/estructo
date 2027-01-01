"""T.7j: quantos pilares importados do TQS abrem em 3D, com o motivo dos que não abrem e as posições com outra quantidade; e as capturas de um deles.

Placar:   python tools/bench/pilares_tqs_3d.py <raiz> <obra.estr>          (obra com a armadura dos pilares importada)
Captura:  QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1600x1000x24" python tools/bench/pilares_tqs_3d.py <raiz> <obra.estr|exemplo>
          <saida.png> [nome do detalhe] [cota z do centro, m] [distância, m]
A captura traz o corte do lance do detalhe à esquerda e o 3D à direita. «exemplo»: o pilar sintético de `tests/test_pilar_comprido_3d_t7j.py`."""
import math
import os
import sys
from collections import Counter, defaultdict

if __name__ == "__main__":
    raiz, obra = os.path.abspath(sys.argv[1]), sys.argv[2]
    sys.path[:0] = [raiz, os.path.join(raiz, "tests")]
    from estructo.aplicacoes import pilar_desenho as pdz
    from estructo.colisao import colocacao as co
    if obra == "exemplo":
        import test_pilar_comprido_3d_t7j as t7j

        from estructo.aplicacoes import pilar_detalhe as pdt
        lances, arm = t7j._importado(t7j._dados())
        docs = pdt.documentos("P1", lances, arm, nivel_base="FUND", cobrimento=0.025, modelo=pdt.MODELO_LANCE, aco_estribo="CA-50")
    else:
        from estructo.aplicacoes import pilares_do_modelo as pm
        from estructo.modelo import arquivo
        from estructo.tqs import so_tqs
        with so_tqs.coletando():
            docs = [d for e in arquivo.abrir(obra).edificios for d in pm.documentos(e)[0]]
    docs = [d for d in docs if (d.aplicacao or {}).get("tipo") == "pilar"]
    if len(sys.argv) < 4:
        motivos, abrem, fora, total = defaultdict(list), 0, [], 0
        for d in docs:
            try:
                dados = pdz.de_dados(d.aplicacao["dados"])
                no_3d = Counter(b.marca for b in co._barras_pilar_no_eixo(dados)[0])
                abrem += 1
                posicoes = [p for p in dados["armacao"].posicoes if p.tipo != "grampo_topo"]
                total += len(posicoes)
                fora += [f"{d.nome}: N{p.numero} ({p.tipo}) {p.quantidade} na tabela e {no_3d[p.numero]} no 3D"
                         for p in posicoes if no_3d[p.numero] != p.quantidade]
            except ValueError as erro:
                motivos[str(erro)].append(d.nome)
        print(f"{abrem} de {len(docs)} detalhes abrem em 3D; {total - len(fora)} de {total} posições com a quantidade da tabela")
        print(*fora, sep="\n")
        for motivo, nomes in sorted(motivos.items(), key=lambda kv: -len(kv[1])):
            print(len(nomes), motivo, nomes)
        sys.exit()
    saida = os.path.abspath(sys.argv[3])
    doc = next(d for d in docs if len(sys.argv) < 5 or d.nome == sys.argv[4])
    z, dist = (float(v) for v in (sys.argv[5:7] if len(sys.argv) > 6 else ("1.3", "2.4")))
    from PIL import Image
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.desenho2d.documento_vista import VistaDocumento
    from estructo_ui.tema.qt import aplicar_tema
    from estructo_ui.vista3d.armaduras import JanelaArmaduras3D
    aplicar_tema(app)

    def foto(w):
        q = app.primaryScreen().grabWindow(0).copy(w.frameGeometry()).toImage().convertToFormat(QImage.Format.Format_RGB888)
        return Image.frombuffer("RGB", (q.width(), q.height()), bytes(q.constBits()), "raw", "RGB", q.bytesPerLine(), 1)
    v = VistaDocumento(doc)
    app.processEvents()
    secao = doc.aplicacao["barras_secao"]
    nivel = next(b["nivel"] for b in secao.values())
    pontos = [p for o in doc.objetos if o.id in secao and secao[o.id]["nivel"] == nivel and o.primitiva for p in o.primitiva.pontos]
    (x0, y0), (x1, y1) = (min(q) for q in zip(*pontos)), (max(q) for q in zip(*pontos))
    m = 0.12 * max(x1 - x0, y1 - y0)
    r0 = QRectF(x0 - m, y0 - m, x1 - x0 + 2 * m, y1 - y0 + 2 * m)
    k = min(700 / r0.width(), 950 / r0.height())
    q = QImage(round(r0.width() * k), round(r0.height() * k), QImage.Format.Format_RGB888)
    q.fill(QColor("#111827"))
    pincel = QPainter(q)
    pincel.setRenderHint(QPainter.RenderHint.Antialiasing)
    pincel.translate(0, q.height())
    pincel.scale(1, -1)
    v.cena.render(pincel, QRectF(q.rect()), r0)
    pincel.end()
    esquerda = Image.frombuffer("RGB", (q.width(), q.height()), bytes(q.constBits()), "raw", "RGB", q.bytesPerLine(), 1)
    try:
        c = co.do_documento(doc)
    except ValueError as erro:                                     # o antes: só o corte, com o motivo na saída
        esquerda.save(saida)
        sys.exit(f"o 3D não abre: {erro}")
    j = JanelaArmaduras3D(c.barras, c.hospedeiros, titulo=doc.nome, contatos=c.contatos, pecas=c.pecas)
    j.resize(1500, 950)
    j.show()
    QTest.qWait(8000)                                         # as barras entram aos poucos no pilar alto
    cam, h, a = j.vista.renderer.ren.GetActiveCamera(), math.radians(58.0), math.radians(-60.0)
    cam.SetFocalPoint(0.0, 0.0, z)
    cam.SetPosition(dist * math.cos(h) * math.cos(a), dist * math.cos(h) * math.sin(a), z + dist * math.sin(h))
    cam.SetViewUp(0.0, 0.0, 1.0)
    j.vista.renderer.ren.ResetCameraClippingRange()
    j.vista.desenhar()
    QTest.qWait(300)
    direita = foto(j)
    direita = direita.crop((397, 30, direita.width, direita.height))                                 # sem o painel da esquerda
    im = Image.new("RGB", (esquerda.width + direita.width, 950), "#111827")
    im.paste(esquerda, (0, (950 - esquerda.height) // 2))
    im.paste(direita, (esquerda.width, 0))
    im.save(saida)
    print(saida)
    os._exit(0)
