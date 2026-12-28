"""VI.11l9: captura do painel da laje maciça com a marca de patamar de escada.

xvfb-run -s "-screen 0 1760x1000x24" python tools/bench/capturar_vi11l9.py <pasta de saída>"""
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    from PySide6.QtWidgets import QApplication

    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo.modelo import elementos as el
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    ed = Edificio("Exemplo", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Térreo", 3.0, 2.88, "Tipo")])
    fund, ter = ed.pavimentos
    for k, (x, y) in enumerate(((0, 0), (6, 0), (0, 4), (6, 4)), 1):
        p = el.Pilar(f"P{k}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=ter.id)
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.25, 0.25
        ed.pilares.append(p)
    ter.vigas += [el.Viga(f"V{k}", b=0.20, h=0.50, pontos=[tuple(map(float, q)) for q in r])
                  for k, r in enumerate((((0, 0), (6, 0)), ((0, 4), (6, 4)), ((0, 0), (0, 4)), ((6, 0), (6, 4))), 1)]
    ter.lajes += [el.Laje("L1", contorno=[(0.0, 0.0), (6.0, 0.0), (6.0, 4.0), (0.0, 4.0)], espessura=0.12),
                  el.Laje("L2", contorno=[(6.0, 0.0), (7.4, 0.0), (7.4, 4.0), (6.0, 4.0)], espessura=0.12, patamar=True)]
    app = QApplication([])
    aplicar_tema(app)
    j = JanelaPrincipal()
    j.resize(1760, 1000)
    j.show()
    j.definir_projeto(Projeto(obra=Obra("Exemplo", autores=["Autor"]), edificios=[ed]))
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.definir_arranjo("Só planta")
    j.barra_topo.pavimento.setCurrentIndex(j.barra_topo.pavimento.findData(ter.id))
    for _ in range(200):
        app.processEvents()
    j._ao_clicar_no_3d(ter.lajes[1].id, False)
    for _ in range(200):
        app.processEvents()
    j.grab().save(os.path.join(saida, "vi11l9-patamar.png"))
    j.inspector.grab().save(os.path.join(saida, "vi11l9-painel.png"))
    os._exit(0)
