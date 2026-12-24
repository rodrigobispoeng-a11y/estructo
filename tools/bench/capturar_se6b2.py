"""SE.6b2: capturas dos tubulões na janela «Interação solo-estrutura», no edifício de exemplo dos testes, e o relatório.

xvfb-run python tools/bench/capturar_se6b2.py <pasta de saída>

Os doze pilares nascem em tubulões; a sondagem é inventada."""
import os
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
GOLPES = {"SP-01": (3, 4, 6, 8, 10, 12, 14, 16, 19, 22, 25, 28, 31, 34, 37, 40), "SP-02": (2, 4, 5, 7, 9, 13, 15, 17, 20, 23, 26, 30, 33, 36, 39, 42)}
CAMADAS = ((0.0, 4.0, "Argila arenosa"), (4.0, 9.0, "Areia siltosa"), (9.0, 16.0, "Areia"))


def projeto_exemplo(bases=(1.4, 1.6, 1.8)):
    from estructo.modelo import Obra, Projeto
    from estructo.modelo.sondagens import CamadaSolo, Sondagem
    from estructo.modelo.tubuloes import tubulao_sob_pilares
    from tests.test_lancamento import edificio_exemplo
    ed = edificio_exemplo()
    ed.vento.v0 = 35.0
    fund = next(p for p in ed.pavimentos if p.nome == "Fundação")
    for n, p in enumerate(p for p in ed.pilares if p.nasce_pavimento_id == fund.id):
        if not any(p.id in f.pilares for f in (*fund.blocos, *fund.sapatas)):
            fund.tubuloes.append(tubulao_sob_pilares(ed, fund.id, [p.id], nome=f"T{n + 1}", fuste=0.90, base=bases[n % len(bases)], comprimento=7.0))
    for k, (nome, golpes) in enumerate(GOLPES.items()):
        fund.sondagens.append(Sondagem(nome, x=2.0 + 9.0 * k, y=-3.0, cota_boca=fund.cota, nivel_agua=9.0, nspt=[(float(i + 1), float(v)) for i, v in enumerate(golpes)],
                                       camadas=[CamadaSolo(a, b, s, s) for a, b, s in CAMADAS]))
    return Projeto(obra=Obra("Exemplo", autores=["A"]), edificios=[ed])


def main(saida: str) -> None:
    sys.path.insert(0, str(RAIZ))
    os.makedirs(saida, exist_ok=True)
    os.environ.setdefault("QT_SCALE_FACTOR", "2")
    os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
    from PySide6.QtCore import QLocale
    QLocale.setDefault(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app)
    projeto = projeto_exemplo()
    principal = JanelaPrincipal()
    principal.definir_projeto(projeto)
    janela = principal.abrir_interacao_solo()

    def capturar(nome):
        app.processEvents()
        janela.grab().save(os.path.join(saida, nome + ".png"))
    t = time.perf_counter()
    janela.botao_processar.click()
    print(f"processado em {time.perf_counter() - t:.1f} s: {janela.estado.text()}", flush=True)
    for aba, nome in ((0, "1-diagramas"), (3, "2-armadura"), (4, "3-tensoes")):
        janela.abas.setCurrentIndex(aba)
        capturar(nome)
    if janela.modelo is not None:
        t = time.perf_counter()
        print(f"relatório de {janela.gravar_relatorio(os.path.join(saida, 'relatorio.pdf'))} folhas em {time.perf_counter() - t:.1f} s", flush=True)
    janela.close()


if __name__ == "__main__":
    main(sys.argv[1])
