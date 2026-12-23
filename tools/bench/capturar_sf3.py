"""SF.3: capturas e medida da folha de cortes do edifício atualizada pelo modelo (23/12/2026).

capturar_sf3.py <raiz do repo> <projeto .estr> <pasta de saída> [nome do pavimento]

Gera só as folhas de cortes (sem o processamento global: o corte só lê o modelo), lança um texto na planta (não marca a
folha de cortes), aumenta em 40 cm a altura das vigas do pavimento que o primeiro corte atravessa, grava a folha antes e
depois do «Atualizar folha» e o mesmo trecho do PDF nas duas (o resto do desenho não pode mudar). Rodar com xvfb-run e
QT_QPA_PLATFORM=xcb."""
import os
import sys
import time

if __name__ == "__main__":
    raiz, estr, saida = sys.argv[1:4]
    nome_pav = sys.argv[4] if len(sys.argv) > 4 else "Cobertura"
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    os.makedirs(saida, exist_ok=True)
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    import pypdfium2 as pdfium

    from estructo.desenho import cortes_edificio as ce
    from estructo.desenho import saida_folha as sf
    from estructo.modelo import arquivo as arq
    from estructo.modelo import comandos as cm
    from estructo.modelo import elementos as el
    from estructo.modelo.invalidacao import folhas_desatualizadas
    from estructo_ui.janelas.gerar_detalhamento import JanelaGerarDetalhamento
    from estructo_ui.tema.qt import aplicar_tema
    from tools import emitir_obra as eo
    aplicar_tema(app)
    projeto = arq.abrir(estr)
    e = projeto.edificios[0]
    j = eo.janela_sem_dialogos(projeto, e)

    def so_cortes(self):
        self.marcar({"cortes"})
        return True
    JanelaGerarDetalhamento.exec = so_cortes
    j.gerar_detalhamento()
    folha = next(f for f in e.folhas if f.conteudo == ce.CONTEUDO)
    titulos = {f.id: f.titulo for f in e.folhas}
    pav = next(p for p in e.pavimentos if p.nome == nome_pav)
    vista = next(v for v in e.vistas_folha if v.folha_id == folha.id)
    docs = {d.id: d for d in e.documentos}
    corte = next(c for c in e.cortes if c.id == docs[vista.documento_id].aplicacao["corte_id"])
    g = ce.geometria(e, corte)
    vigas = {v.id: v for v in pav.vigas}
    cortadas = [r for r in g.cortados if r.elemento_id in vigas]
    print("folha", folha.titulo, "corte", corte.titulo, "vigas cortadas", [vigas[r.elemento_id].nome for r in cortadas])

    def esperar(s):
        fim = time.perf_counter() + s
        while time.perf_counter() < fim:
            app.processEvents()
            time.sleep(0.02)

    def trecho(nome):
        """O PDF da folha a 200 dpi, só em volta das vigas mudadas (mm de papel: posição + (ponto − origem) · 1000/N)."""
        caminho = os.path.join(saida, "folha.pdf")
        sf.exportar_pdf(projeto, e, folha, caminho, projeto.criterios_pranchas)
        pagina = pdfium.PdfDocument(caminho)[0]
        pagina.render(scale=200 / 72).to_pil().save(os.path.join(saida, nome.replace("trecho", "folha")))
        imagem = pagina.render(scale=400 / 72).to_pil()
        k = 400 / 25.4
        n = 1000.0 / vista.escala
        us = [r.u0 for r in cortadas] + [r.u1 for r in cortadas]
        zs = [r.z0 for r in cortadas] + [r.z1 for r in cortadas]
        x0, x1 = (vista.posicao[0] + (u - vista.origem[0]) * n for u in (min(us) - 1.0, max(us) + 1.0))
        y0, y1 = (vista.posicao[1] + (z - vista.origem[1]) * n for z in (min(zs) - 1.6, max(zs) + 1.0))
        imagem.crop((int(x0 * k), int(imagem.height - y1 * k), int(x1 * k), int(imagem.height - y0 * k))).save(
            os.path.join(saida, nome))
        print("gravou", nome, flush=True)
    j.resize(1600, 950)
    j.show()
    j._executar_dominio(cm.criar(e, el.DesenhoPlanta(tipo="Texto", pontos=[(1.0, 1.0)], texto="OBS"), pav.id))
    print("depois do texto na planta:", [titulos[i] for i in folhas_desatualizadas(e)], flush=True)
    for i in dict.fromkeys(r.elemento_id for r in cortadas):
        t = time.perf_counter()
        j._executar_dominio(cm.alterar(e, i, h=round(vigas[i].h + 0.40, 3)))
        print("alterar", vigas[i].nome, "h", vigas[i].h, "ms", round(1000 * (time.perf_counter() - t)), flush=True)
    print("depois das vigas:", [titulos[i] for i in folhas_desatualizadas(e)], flush=True)
    aba = j.abrir_folha(e.id, folha.id)
    esperar(2.0)
    j.grab().save(os.path.join(saida, "SF3-tela-antes.png"))
    trecho("SF3-trecho-antes.png")
    t = time.perf_counter()
    aba.botao_atualizar_folha.click()
    print("atualizar folha s", round(time.perf_counter() - t, 2), "ainda desatualizada:",
          folha.id in folhas_desatualizadas(e), flush=True)
    esperar(2.0)
    j.grab().save(os.path.join(saida, "SF3-tela-depois.png"))
    trecho("SF3-trecho-depois.png")
    app.quit()
