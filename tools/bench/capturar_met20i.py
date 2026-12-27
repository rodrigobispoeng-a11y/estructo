"""MET.20i: capturas da tabela de nós, da sapata sob a barra «Pilar» e o montante de fechamento e das reações dos nós na tabela de cargas.

QT_QPA_PLATFORM=xcb xvfb-run -a -s "-screen 0 1760x1000x24" python tools/bench/capturar_met20i.py <pasta de saída>"""
import os
import subprocess
import sys

W, MONTANTE = "W 310 × 52,0", "W 200 × 35,9"


def galpao():
    """Dois pórticos de barras a 6 m, com um montante no meio de cada vão de 12 m e uma marquise presa a um nó no alto."""
    from estructo.modelo import Edificio, Obra, Pavimento, Projeto
    from estructo.modelo import barras_metalicas as bm
    from estructo.modelo import nos_metalicos as nm
    from estructo.modelo import pre_moldado as pm
    f, c = Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Cobertura", 6.0, 6.0, "Cobertura")
    e = Edificio("Galpão", "Residencial", tipo_estrutura=pm.METALICA, pavimentos=[f, c])
    e.vento.v0 = 35.0

    def barra(a, b, perfil, funcao="Barra", **k):
        e.barras_metalicas.append(bm.BarraMetalica(bm.proximo_nome(e), inicio=a, fim=b, perfil=perfil, funcao=funcao, **k))
    for x in (0.0, 6.0):
        for y in (0.0, 12.0):
            barra((x, y, 0.0), (x, y, 6.0), W, bm.PILAR)
        barra((x, 0.0, 6.0), (x, 6.0, 7.2), "W 310 × 38,7", "Viga de cobertura")
        barra((x, 6.0, 7.2), (x, 12.0, 6.0), "W 310 × 38,7", "Viga de cobertura")
        barra((x, 6.0, 0.0), (x, 6.0, 7.2), MONTANTE, bm.MONTANTE, articulada_inicio=True, articulada_fim=True)
    for y, z in ((0.0, 6.0), (6.0, 7.2), (12.0, 6.0)):
        barra((0.0, y, z), (6.0, y, z), "W 200 × 26,6")
    barra((6.0, 0.0, 6.0), (9.0, 0.0, 6.0), "W 200 × 26,6", articulada_fim=True)
    e.nos_metalicos.append(nm.NoMetalico("N20", ponto=(9.0, 0.0, 6.0), vinculo=nm.ARTICULADO))
    e.nos_metalicos.append(nm.NoMetalico("N21", ponto=(0.0, 6.0, 7.2), cargas=[nm.CargaNoNo("Variável", fz=20.0)]))
    return Projeto(obra=Obra("Exemplo", autores=["Autor"]), edificios=[e]), e


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacao import catalogo as cat
    from estructo.aplicacoes import pilares_do_modelo as pdm
    from estructo.desenho import planta_cargas_desenho as pcd
    from estructo.desenho import saida_folha as sf
    from estructo.fundacoes import planta_cargas as pc
    from estructo.modelo import comandos as cm
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    saida = sys.argv[1]
    os.makedirs(saida, exist_ok=True)
    app = QApplication([])
    aplicar_tema(app)
    j = JanelaPrincipal()
    j.resize(1600, 900)
    j.show()
    projeto, ed = galpao()
    j.definir_projeto(projeto)

    def foto(w, nome):
        for _ in range(25):
            app.processEvents()
        w.grab().save(os.path.join(saida, nome))
        print(nome)
    w = j.abrir_nos_e_barras()
    w.resize(1500, 880)
    w.quadro_3d.enquadrar()
    foto(w, "MET.20i-0-janela.png")
    d = w.abrir_tabela()
    QGuiApplication.clipboard().setText("Nó\tX\tY\tZ\tVínculo\r\nM1\t12\t0\t0\tArticulado\r\nM2\t12\t0\t6\t\r\nM3\t12\t12\t0\tArticulado\r\nM4\t12\t12\t6\t")
    d.tabela.colar(QGuiApplication.clipboard().text())
    d.tabela.scrollToBottom()
    foto(d, "MET.20i-1-tabela-de-nos.png")
    d.close()
    fund = ed.pavimentos[0]
    for p in cj.pilares_da_fundacao(ed):
        lado = 160.0 if "B" in p.nome and p.y != 6.0 else 100.0
        cm.aplicar(ed, cat.criar_sapata(ed, fund.id, [p.id], b=lado, l=lado))
    j.definir_projeto(projeto)
    j.definir_arranjo("Só planta")
    j.selecionar_na_arvore(j.nos["Edifícios"].child(0).data())
    j.abrir_editor(j.vista_principal.alvo)
    planta = j.abas_centrais.currentWidget().plantas["Planta"]
    j.barra_topo.pavimento.setCurrentIndex(j.barra_topo.pavimento.findData(fund.id))
    planta.enquadrar()
    foto(j, "MET.20i-2-sapatas-na-planta.png")
    planta.enquadrar(caixa=(-1.0, 5.0, 3.0, 7.0))
    foto(planta, "MET.20i-3-sapata-do-montante.png")
    port = pdm.portico_resolvido(projeto, ed)
    opcoes = pc.OpcoesPlantaCargas(selecao={c: ["FX", "FY", "FZ", "MX", "MY"] for c in ("PP", "ACID")})
    casos, escolhidos, linhas, avisos = pc.processar(projeto, ed, port, opcoes)
    print([(x.elemento, {k: round(v[2], 2) for k, v in x.valores.items()}) for x in linhas], avisos[:3])
    doc = pcd.documento(ed, fund.id, casos, escolhidos, linhas, opcoes)
    pdf = os.path.join(saida, "tabela-de-cargas.pdf")
    sf.exportar_pdf_documento(doc, pdf, projeto.criterios_pranchas)
    subprocess.run(["pdftoppm", "-r", "150", "-png", "-singlefile", pdf, os.path.join(saida, "MET.20i-4-tabela-de-cargas")], check=True)
