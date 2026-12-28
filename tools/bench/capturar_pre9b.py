"""PRE.9b: capturas da janela «Etapas de montagem» com o 3D em cada etapa e as regiões na planta, num edifício de duas regiões.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1440x24" python tools/bench/capturar_pre9b.py <pasta de saída>"""
import os
import sys


def edificio():
    """Pórticos de 2 × 8 m a cada 7 m, seis pavimentos de 4 m, lajes entre eles; o trecho dos dois últimos pórticos é a região B."""
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto, adicionar_edificio
    from estructo.modelo import elementos as el
    from estructo.modelo import etapas_montagem as em
    from estructo.modelo import pre_moldado as pm
    e = Edificio("Edifício comercial", tipo_estrutura=pm.PRE_MOLDADA, pavimentos=[
        Pavimento("Fundação", 0.0, 4.0, "Fundação"), Pavimento("Tipo", 4.0, 4.0, "Tipo", repeticoes=5), Pavimento("Cobertura", 24.0, 4.0, "Cobertura")])
    p = Projeto(obra=Obra("Exemplo", autores=["A"]))
    adicionar_edificio(p, e)
    fund, tipo, cob = e.pavimentos
    e.pre_moldado.regioes = [em.RegiaoMontagem("Bloco A", "A"), em.RegiaoMontagem("Bloco B", "B")]
    xs, ys = (0.0, 8.0, 16.0), (0.0, 7.0, 14.0, 21.0, 28.0)
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            q = el.Pilar(f"P{len(xs) * j + i + 1}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id,
                         insercao=el.INSERCOES_PILAR[0], altura_fundacao=1.0, regiao="A" if j < 3 else "B")
            el.sincronizar_lances(e, q)
            for lc in q.lances:
                lc.b = lc.h = 0.50
            e.pilares.append(q)
    for pav in (tipo, cob):
        for j, y in enumerate(ys):
            pav.vigas.append(el.Viga(f"V{j + 1}", b=0.40, h=0.60, pontos=[(0.0, y), (16.0, y)], capa_h=0.05, regiao="A" if j < 3 else "B"))
        for j in range(len(ys) - 1):
            for i in range(2):
                a, b, c, d = xs[i], xs[i + 1], ys[j], ys[j + 1]
                pav.lajes.append(el.Laje(f"L{2 * j + i + 1}", espessura=0.20, contorno=[(a, c), (b, c), (b, d), (a, d)], regiao="A" if j < 2 else "B",
                                         vigas_contorno=[pav.vigas[j].id, pav.vigas[j + 1].id]))
    _r, etapas = em.sugerir(e)
    for k, x in enumerate(etapas):                                           # o bloco B vai uma etapa atrás
        x.montada["B"], x.solidarizada["B"] = (etapas[k - 1].montada["A"], etapas[k - 1].solidarizada["A"]) if k else (0, 0)
        x.vento, x.desaprumo = 0.30, True
    e.pre_moldado.etapas = etapas
    return p, e


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtWidgets import QApplication

    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    j = JanelaPrincipal()
    j.resize(1760, 1000)
    j.show()
    projeto, ed = edificio()
    j.definir_projeto(projeto)

    def girar(n=40):
        for _ in range(n):
            app.processEvents()

    def foto(nome):
        girar()
        j.screen().grabWindow(0).save(os.path.join(saida, f"PRE.9b-{nome}.png"))
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    j.definir_arranjo("Planta e 3D")
    j.barra_topo.pavimento.setCurrentIndex(j.barra_topo.pavimento.findData(ed.pavimentos[1].id))
    girar(80)
    j.registro.executar("premoldado.etapas")
    w = j.janela_etapas
    from PySide6.QtWidgets import QSplitter
    for s in j.abas_centrais.currentWidget().findChildren(QSplitter):
        if s.count() == 2:
            s.setSizes([500, 900])
    w.resize(1250, 430)
    w.move(250, 1005)                                     # embaixo da principal, para as duas aparecerem inteiras
    girar()
    for k in range(len(ed.pre_moldado.etapas) + 1):
        w.passo.setValue(k)
        foto(f"etapa-{k + 1}")
    girar()
    w.grab().save(os.path.join(saida, "PRE.9b-janela.png"))
    j.close()
    os._exit(0)
