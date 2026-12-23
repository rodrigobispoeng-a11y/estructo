"""SF.5: capturas e medida da tabela geral de cargas atualizada depois do global (23/12/2026).

capturar_sf5.py <raiz do repo> <projeto .estr> <pasta de saída> [aumento da espessura das lajes, m]

Global, folhas de fôrmas e a tabela pela janela «Planta de cargas» (opções padrão); engrossa as lajes do pavimento mais
alto com lajes, processa de novo (a folha tem de ficar desatualizada) e grava a folha e o trecho da tabela antes e depois
do «Atualizar folha». Rodar com xvfb-run e QT_QPA_PLATFORM=xcb."""
import os
import sys
import time

if __name__ == "__main__":
    raiz, estr, saida = sys.argv[1:4]
    aumento = float(sys.argv[4]) if len(sys.argv) > 4 else 0.10
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    os.makedirs(saida, exist_ok=True)
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    import pypdfium2 as pdfium

    from estructo import processamento as pr
    from estructo.desenho import documento as dd
    from estructo.desenho import saida_folha as sf
    from estructo.desenho import tabela_cargas_folha as tcf
    from estructo.modelo import arquivo as arq
    from estructo.modelo import comandos as cm
    from estructo.modelo.invalidacao import folhas_desatualizadas
    from estructo_ui.janelas import planta_cargas as jpc
    from estructo_ui.janelas.gerar_detalhamento import JanelaGerarDetalhamento
    from estructo_ui.tema.qt import aplicar_tema
    from tools import emitir_obra as eo
    aplicar_tema(app)
    projeto = arq.abrir(estr)
    e = projeto.edificios[0]
    j = eo.janela_sem_dialogos(projeto, e)

    def medido(nome, f):
        t = time.perf_counter()
        r = f()
        print(nome, "s", round(time.perf_counter() - t, 2), flush=True)
        return r

    def so_formas(self):
        self.marcar({"formas"})
        return True
    JanelaGerarDetalhamento.exec = so_formas
    jpc.JanelaPlantaCargas.exec = lambda self: True
    grupos = tuple(g[0] for g in pr.GRUPOS)
    medido("global", lambda: j.processar_global(grupos, edificio=e))
    medido("gerar fôrmas", j.gerar_detalhamento)
    medido("planta de cargas", lambda: jpc.abrir(j))
    print(j.statusBar().currentMessage())
    titulos = {f.id: f.titulo for f in e.folhas}
    folha = next(f for f in e.folhas if f.id == tcf.tabelas_nas_folhas(e)[0][1])

    def estado(quando):
        print(quando, "| folha da tabela:", folha.desatualizada, "| marcadas:",
              [titulos[i] for i in folhas_desatualizadas(e)], flush=True)

    def folha_em_pdf(nome):
        doc = tcf.tabelas_nas_folhas(e)[0][0]
        vista = next(v for v in e.vistas_folha if v.documento_id == doc.id)
        caminho = os.path.join(saida, "folha.pdf")
        sf.exportar_pdf(projeto, e, folha, caminho, projeto.criterios_pranchas)
        pagina = pdfium.PdfDocument(caminho)[0]
        pagina.render(scale=130 / 72).to_pil().save(os.path.join(saida, f"SF5-folha-{nome}.png"))
        imagem = pagina.render(scale=300 / 72).to_pil()
        k, n, cx = 300 / 25.4, 1000.0 / vista.escala, dd.caixa(doc)
        x0, x1 = (vista.posicao[0] + (x - vista.origem[0]) * n for x in (cx[0], cx[2]))
        y0, y1 = (vista.posicao[1] + (y - vista.origem[1]) * n for y in (cx[1], cx[3]))
        imagem.crop((int((x0 - 3) * k), int(imagem.height - (y1 + 3) * k), int((x1 + 3) * k),
                     int(imagem.height - (y0 - 3) * k))).save(os.path.join(saida, f"SF5-tabela-{nome}.png"))
        print("tabela", nome, "posição", [round(p, 2) for p in vista.posicao], "gravada", flush=True)
    estado("com a tabela nova")
    folha_em_pdf("antes")
    medido("global sem mudança", lambda: j.processar_global(grupos, edificio=e))
    estado("global repetido")
    pav = max((p for p in e.pavimentos if p.lajes), key=lambda p: p.cota)
    for laje in list(pav.lajes):
        j._executar_dominio(cm.alterar(e, laje.id, espessura=round(laje.espessura + aumento, 3)))
    estado(f"lajes de {pav.nome} +{aumento} m, antes do global")
    j.atualizar_folhas(e, [folha.id])
    print("atualizar com o global pendente:", j.statusBar().currentMessage())
    medido("global", lambda: j.processar_global(grupos, edificio=e))
    estado("depois do global")
    medido("conferir", lambda: tcf.conferir(projeto, e))
    j.resize(1600, 950)
    j.show()
    aba = j.abrir_folha(e.id, folha.id)

    def tela(nome):
        fim = time.perf_counter() + 2.0
        while time.perf_counter() < fim:
            app.processEvents()
            time.sleep(0.02)
        j.grab().save(os.path.join(saida, nome))
    tela("SF5-tela-antes.png")
    medido("atualizar folha", aba.botao_atualizar_folha.click)
    print(j.statusBar().currentMessage())
    estado("depois de atualizar")
    tela("SF5-tela-depois.png")
    folha_em_pdf("depois")
    app.quit()
