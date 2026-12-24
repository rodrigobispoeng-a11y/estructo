"""N.7: treliças de cobertura inseridas no edifício-exemplo, planta e 3D lado a lado.

capturar_n7_3d.py <raiz do repo> <arquivo .png de saída> [reais]
Com "reais", uma treliça só, de perfis do catálogo (N.8), vista de perto junto do apoio.

Rodar com janela real: `xvfb-run -s "-screen 0 1920x1080x24" python ...` com QT_QPA_PLATFORM=xcb (o 3D é VTK)."""
import os
import sys
import time

if __name__ == "__main__":
    raiz, saida = sys.argv[1], os.path.abspath(sys.argv[2])
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    from PySide6.QtWidgets import QApplication, QSplitter
    app = QApplication.instance() or QApplication([])
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo.modelo import parametricos as pm
    from estructo.modelo import trelicas_cobertura as tc
    from estructo.modelo import volumetria as vol
    from estructo.vistas import ARRANJOS_MODELADOR
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    pav = Pavimento(nome="Cobertura", cota=0.0)
    ed = Edificio(nome="Galpão", pavimentos=[pav])
    j = JanelaPrincipal()
    j.definir_projeto(Projeto(obra=Obra("Exemplo", autores=["Autor"]), edificios=[ed]))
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
    modelos = {d.nome: pm.para_json(d) for d in tc.definicoes()}
    reais = sys.argv[-1] == "reais"
    valores = {"geometria": "Perfis reais"} if reais else {"quantidade": 4, "espacamento": 5}
    for x0, nome in ((0.0, "Treliça Pratt, duas águas"), (18.0, "Treliça Warren com montantes em arco"))[:1 if reais else 2]:
        t0 = time.perf_counter()
        j._executar_dominio(pm.inserir_parametrico(ed, pav.id, modelos[nome], (x0, 0.0), 0.0, 5.0,
                                                   valores))
        print(nome, len(pav.volumetria), "sólidos,", round(time.perf_counter() - t0, 2), "s")
        for x in (x0, x0 + 15):
            for k in range(0 if reais else 4):
                j._executar_dominio(vol.criar_volumetria(ed, pav.id, tipo="Caixa", origem=(x, 5.0 * k), largura=0.3,
                                                         profundidade=0.3, altura=5.0, material="Concreto"))
    editor = j.abas_centrais.currentWidget()
    for v in editor.vistas3d.values():
        divisoria = v.parentWidget()
        while divisoria is not None and not isinstance(divisoria, QSplitter):
            divisoria = divisoria.parentWidget()
        if divisoria is not None:
            divisoria.setSizes([500, 1300] if divisoria.count() == 2 else [1000] * divisoria.count())
        esperar(0.5)
        v.orientar((0.5, -1, 0.45))
        esperar(0.3)
        v.enquadrar(None)
        if reais:
            from dataclasses import replace
            v.cena.camera = replace(v.cena.camera, alvo=(0.8, 0.0, 5.35), posicao=(-0.5, -2.4, 6.7),
                                     ortogonal=False)
            v.renderer.definir_camera(v.cena.camera)
    for p in editor.plantas.values():
        p.enquadrar(margem=0.3)
    j.ribbon.mostrar_etapa(8)
    j.ribbon.setCurrentIndex(j.ribbon.nomes_das_abas().index("Volumetria"))
    esperar(2.0)
    j.screen().grabWindow(j.winId()).save(saida)
    os._exit(0)
