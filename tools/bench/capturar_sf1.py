"""SF.1: capturas e medida das folhas desatualizadas (Eng. Rodrigo, 19/12/2026).

capturar_sf1.py <raiz do repo> <projeto .estr> <pasta de saída> [nome do pavimento]

Processa o global com o detalhamento e gera as folhas (tudo). Confere que o «Gerar detalhamento» entrega todas em dia;
aumenta a altura de uma viga do pavimento (a fôrma muda) e confere quais folhas ficam desatualizadas; grava a lista de
emissão com a coluna «Desenho», a folha de fôrmas com a faixa âmbar, a pasta Plantas da árvore com o ⚠ e a janela do
«Gerar detalhamento» com a caixa nova; «Atualizar folha» e grava a folha em dia (com a viga nova). Rodar com janela
real (xvfb-run, QT_QPA_PLATFORM=xcb)."""
import os
import sys
import time

if __name__ == "__main__":
    raiz, estr, saida = sys.argv[1:4]
    nome_pav = sys.argv[4] if len(sys.argv) > 4 else ""
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    os.makedirs(saida, exist_ok=True)
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import arquivo as arq
    from estructo.modelo import comandos as cm
    from estructo.modelo.invalidacao import folhas_desatualizadas
    from estructo_ui.tema.qt import aplicar_tema
    from tools import emitir_obra as eo
    aplicar_tema(app)
    projeto = arq.abrir(estr)
    e = projeto.edificios[0]
    j = eo.janela_sem_dialogos(projeto, e)
    t = time.perf_counter()
    from estructo import processamento as pr
    j.processar_global(tuple(g[0] for g in pr.GRUPOS), edificio=e, detalhar=True)
    print("global", round(time.perf_counter() - t, 1), flush=True)
    t = time.perf_counter()
    j.gerar_detalhamento()
    print("gerar", round(time.perf_counter() - t, 1), "folhas", len(e.folhas),
          "desatualizadas depois do gerar", len(folhas_desatualizadas(e)), flush=True)
    j.resize(1600, 950)
    j.show()

    def esperar(s):
        fim = time.perf_counter() + s
        while time.perf_counter() < fim:
            app.processEvents()
            time.sleep(0.02)

    def gravar(widget, nome):
        esperar(0.6)
        widget.grab().save(os.path.join(saida, nome))
        print("gravou", nome, flush=True)
    esperar(1.0)
    pavs = sorted(e.pavimentos, key=lambda p: -p.cota)
    pav = next((p for p in pavs if p.nome == nome_pav), None) or next(p for p in pavs if p.vigas)
    viga = pav.vigas[0]
    t = time.perf_counter()
    j._executar_dominio(cm.alterar(e, viga.id, h=round(viga.h + 0.20, 3)))
    print("alterar", viga.nome, "h", viga.h, "ms", round(1000 * (time.perf_counter() - t)), flush=True)
    titulos = {f.id: f.titulo for f in e.folhas}
    print("desatualizadas:", [titulos[i] for i in folhas_desatualizadas(e)], flush=True)
    j._atualizar_no_edificios()
    # lista de emissão
    from estructo_ui.janelas.emissao import JanelaListaEmissao
    lista = JanelaListaEmissao(projeto, e, j)
    lista.resize(1500, 700)
    lista.show()
    gravar(lista, "SF1-lista-emissao.png")
    lista.close()
    # Gerar detalhamento (a janela, sem gerar)
    from estructo_ui.janelas.gerar_detalhamento import JanelaGerarDetalhamento
    g = JanelaGerarDetalhamento(e, j)
    g.marcar({"formas", "vigas"})
    g.show()
    gravar(g, "SF1-gerar-detalhamento.png")
    g.close()
    # a folha de fôrmas do pavimento, com a faixa
    formas = next(f for f in e.folhas if f.conteudo == "Formas" and f.pavimento_id == pav.id)
    aba = j.abrir_folha(e.id, formas.id)
    esperar(2.0)
    aba.vista.enquadrar() if hasattr(aba.vista, "enquadrar") else None
    gravar(j, "SF1-folha-formas-desatualizada.png")
    t = time.perf_counter()
    aba.botao_atualizar_folha.click()
    print("atualizar folha s", round(time.perf_counter() - t, 2), "ainda desatualizadas:",
          [titulos.get(i, i) for i in folhas_desatualizadas(e)], flush=True)
    esperar(2.0)
    gravar(j, "SF1-folha-formas-atualizada.png")
    # árvore: a pasta Plantas do pavimento com as folhas
    j._atualizar_no_edificios()

    def clicar_pasta(chave):
        modelo = j.modelo_arvore

        def achar(item):
            for k in range(item.rowCount()):
                filho = item.child(k)
                d = filho.data()
                if d and d[0] == "grupo" and d[2] == pav.id and d[3] == chave:
                    return filho
                r = achar(filho)
                if r is not None:
                    return r
            return None
        alvo = achar(modelo.invisibleRootItem())
        if alvo is not None:
            j.arvore.setCurrentIndex(alvo.index())
            esperar(1.0)
    j.abas_centrais.setCurrentIndex(0)
    clicar_pasta("vigas")
    gravar(j, "SF1-pasta-vigas.png")
    app.quit()
