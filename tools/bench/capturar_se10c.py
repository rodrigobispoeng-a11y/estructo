"""SE.10c: capturas da bacia de recalques com um radier e sapatas isoladas ao lado, sem e com o efeito de um no outro.

capturar_se10c.py <raiz do repo> <pasta de saída>

O radier de validação da SE.4 encurtado para quatro pilares, com os outros dois em sapatas, uma sondagem inventada e as cargas dos pisos vezes 4. Grava a aba
da bacia sem o efeito mútuo, com ele e no tema escuro, em escala 2. Rodar com xvfb-run e QT_QPA_PLATFORM=xcb."""
import os
import sys
import time

if __name__ == "__main__":
    raiz, saida = sys.argv[1:3]
    sys.path[:0] = [raiz, os.path.dirname(os.path.abspath(__file__))]
    os.chdir(raiz)
    os.makedirs(saida, exist_ok=True)
    os.environ.setdefault("QT_SCALE_FACTOR", "2")
    from PySide6.QtCore import QLocale
    QLocale.setDefault(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.fundacoes.interacao import bacia, modelo_conjunto
    from estructo.modelo import sapatas as sm
    from estructo.modelo.sondagens import CamadaSolo, Sondagem
    from estructo_ui import tema
    from estructo_ui.janelas.interacao_solo_estrutura import JanelaInteracao
    from estructo_ui.tema.qt import aplicar_tema

    from tools.obra_padrao_radier_tqs import projeto_radier
    aplicar_tema(app)
    projeto = projeto_radier(kv=8000.0)
    edificio = projeto.edificios[0]
    fund, *pisos = edificio.pavimentos
    for pav in pisos:
        for laje in pav.lajes:
            for c in laje.cargas:
                c.valor *= 4.0
    fund.lajes[0].contorno = [(0.0, 0.0), (7.5, 0.0), (7.5, 7.0), (0.0, 7.0)]
    for p in edificio.pilares[4:]:
        p.nasce_em = "Fundação"
        fund.sapatas.append(sm.sapata_sob_pilares(edificio, fund.id, [p.id], "Isolada", dimensoes=(2.4, 2.4), nome=f"S{p.nome[1:]}"))
    fund.sondagens.append(Sondagem("SP-01", x=9.0, y=3.5, cota_boca=0.0, nspt=[(float(i + 1), 10.0 + i) for i in range(30)],
                                   camadas=[CamadaSolo(0.0, 30.0, "Areia", "Areia")]))
    janela = JanelaInteracao(projeto, edificio, configurar=lambda novos: None, calcular=lambda: modelo_conjunto.calcular(projeto, edificio))
    janela.resize(1500, 900)
    janela.show()

    def capturar(arquivo):
        app.processEvents()
        janela.grab().save(os.path.join(saida, arquivo + ".png"))
        b = bacia.dos_pilares(janela.modelo)
        print(arquivo, {p.ponto.nome: round(1000.0 * p.ponto.w, 2) for p in b.pilares}, [(d.a, d.b, round(d.distorcao.um_sobre)) for d in b.distorcoes[:3]], flush=True)
    t = time.perf_counter()
    janela.processar()
    janela.abas.setCurrentWidget(janela.bacia)
    com = bacia.radier_com_vizinhas
    bacia.radier_com_vizinhas = lambda _m: False
    janela.modelo._guardados.clear()
    janela._mostrar()
    janela.abas.setCurrentWidget(janela.bacia)
    capturar("1-sem-o-efeito")
    bacia.radier_com_vizinhas = com
    janela.modelo._guardados.clear()
    janela._mostrar()
    janela.abas.setCurrentWidget(janela.bacia)
    capturar("2-com-o-efeito")
    print(f"{time.perf_counter() - t:.1f} s: {janela.avisos.text()}", flush=True)
    tema.definir_tema("escuro")
    aplicar_tema(app)
    janela._mostrar()
    janela.abas.setCurrentWidget(janela.bacia)
    capturar("3-escuro")
    os._exit(0)
