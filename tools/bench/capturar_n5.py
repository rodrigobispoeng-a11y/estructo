"""N.5: capturas das operações entre sólidos de volumetria (união, diferença, interseção), planta e 3D lado a lado.

capturar_n5.py <raiz do repo> <pasta de saída>

Só o edifício-exemplo do programa. Rodar com janela real: `xvfb-run -s "-screen 0 1920x1080x24" python ...` com
QT_QPA_PLATFORM=xcb (o 3D é VTK: a captura é a da tela)."""
import os
import sys
import time

if __name__ == "__main__":
    raiz, saida = sys.argv[1:3]
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    os.makedirs(saida, exist_ok=True)
    from PySide6.QtWidgets import QApplication, QInputDialog, QSplitter
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo.modelo import volumetria as vol
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    tipo = Pavimento(nome="Térreo", cota=0.0)
    ed = Edificio(nome="Exemplo", pavimentos=[tipo])
    j = JanelaPrincipal()
    j.definir_projeto(Projeto(obra=Obra("Exemplo", autores=["Autor"]), edificios=[ed]))
    from estructo.vistas import ARRANJOS_MODELADOR
    j.definir_arranjo(next(a for a in ARRANJOS_MODELADOR if "3D" in a))
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.resize(1800, 1000)
    j.show()

    def esperar(s):
        fim = time.perf_counter() + s
        while time.perf_counter() < fim:
            app.processEvents()
            time.sleep(0.02)

    def criar(**campos):
        j._executar_dominio(vol.criar_volumetria(ed, tipo.id, **campos))
        return tipo.volumetria[-1].id

    def operar(comando, *ids):
        j._selecionar_do_3d(frozenset(ids))
        j.registro.executar(comando)
        return tipo.volumetria[-1].id

    def capturar(nome):
        editor = j.abas_centrais.currentWidget()
        for v in editor.vistas3d.values():
            divisoria = v.parentWidget()
            while divisoria is not None and not isinstance(divisoria, QSplitter):
                divisoria = divisoria.parentWidget()
            if divisoria is not None:
                divisoria.setSizes([1000] * divisoria.count())
            esperar(0.5)
            v.orientar((0.5, -1, 0.9))
            esperar(0.3)
            v.enquadrar(None)
        for p in editor.plantas.values():
            p.enquadrar(margem=0.3)
        j.ribbon.mostrar_etapa(8)
        j.ribbon.setCurrentIndex(j.ribbon.nomes_das_abas().index("Volumetria"))
        esperar(1.5)
        j.screen().grabWindow(j.winId()).save(os.path.join(saida, nome))
    esperar(1.0)
    QInputDialog.getItem = staticmethod(lambda *a: (a[3][0], True))
    pares = {}
    for k, op in enumerate(("uniao", "diferenca", "intersecao")):
        x, y = ((0.0, 0.0), (4.5, 0.0), (0.5, 4.0))[k]
        a = criar(tipo="Caixa", origem=(x, y), largura=3.0, profundidade=2.0, altura=1.5, material="Concreto")
        b = criar(tipo="Cilindro", origem=(x + 1.2, y - 0.6), raio=0.8, altura=1.2, cota_base=0.6, material="Metal")
        pares[op] = (a, b)
    capturar("n5-antes.png")
    feitos = [operar(f"volumetria.{op}", *ids) for op, ids in pares.items()]
    j._selecionar_do_3d(frozenset())
    capturar("n5-depois-livre.png")
    j._selecionar_do_3d(frozenset({feitos[1]}))
    capturar("n5-depois.png")
    os._exit(0)
