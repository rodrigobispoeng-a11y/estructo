"""SF.2: capturas do «Atualizar folhas» na lista de emissão (fila do SF.1, Eng. Rodrigo 19/12/2026).

capturar_sf2.py <raiz do repo> <pasta de saída>

Monta o edifício pequeno dos testes (`tests.test_folha_fora_do_projeto_25_11._para_gerar`), gera as folhas, muda a
escala do detalhe da V1 (a folha de vigas fica desatualizada) e grava a lista de emissão antes e depois do botão.
Rodar com janela real (xvfb-run, QT_QPA_PLATFORM=xcb) ou offscreen."""
import os
import sys
import time

if __name__ == "__main__":
    raiz, saida = sys.argv[1:3]
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    os.makedirs(saida, exist_ok=True)
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import comandos as cmd
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.emissao import JanelaListaEmissao
    from estructo_ui.janelas.gerar_detalhamento import JanelaGerarDetalhamento
    from estructo_ui.tema.qt import aplicar_tema
    from tests.test_folha_fora_do_projeto_25_11 import _para_gerar
    aplicar_tema(app)
    projeto, ed, _pav, _h = _para_gerar()
    j = JanelaPrincipal()
    j.definir_projeto(projeto)

    def escolher(self):
        self.marcar({"vigas", "fundacoes"})
        return 1
    JanelaGerarDetalhamento.exec = escolher
    j.gerar_detalhamento()
    doc = next(d for d in ed.documentos if d.nome == "V1")
    j._executar_dominio(cmd.alterar(ed, doc.id, escala=25))

    def esperar(s):
        fim = time.perf_counter() + s
        while time.perf_counter() < fim:
            app.processEvents()
            time.sleep(0.02)
    lista = JanelaListaEmissao(j.projeto, ed, j)
    lista.definir_atualizar_desenhos(lambda ids: j.atualizar_folhas(ed, ids))
    lista.resize(1280, 440)
    lista.show()
    esperar(0.8)
    lista.grab().save(os.path.join(saida, "SF2-lista-antes.png"))
    t = time.perf_counter()
    lista.botao_atualizar_desenhos.click()
    print("atualizar folhas ms", round(1000 * (time.perf_counter() - t)), flush=True)
    esperar(0.8)
    lista.grab().save(os.path.join(saida, "SF2-lista-depois.png"))
    print("gravou", saida, flush=True)
