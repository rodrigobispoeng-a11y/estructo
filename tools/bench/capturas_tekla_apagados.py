"""Capturas da TK.2b sem o Tekla: o edifício-exemplo «enviado», com peças apagadas e movidas na leitura simulada.

    QT_QPA_PLATFORM=xcb xvfb-run -s "-screen 0 1920x1080x24" python tools/bench/capturas_tekla_apagados.py PASTA
"""
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

from PySide6.QtCore import Qt                                           # noqa: E402
from PySide6.QtWidgets import QApplication                              # noqa: E402


def main(pasta):
    pasta.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    from estructo.modelo import arquivo
    from estructo.tekla.atualizar import planejar
    from estructo_ui import comandos_tekla
    from estructo_ui.janelas.consultas import JanelaResultadoConsulta
    from estructo_ui.janelas.tekla import DialogoTekla
    from estructo_ui.tema.qt import aplicar_tema
    from test_tekla_atualizar import _mover
    from test_tekla_vinculo import _enviado
    aplicar_tema(app, "claro")
    e = arquivo.abrir(RAIZ / "exemplos" / "Edificio-exemplo-completo.estr").edificios[0]
    lido = _enviado(e)
    tipo, cobertura = next(p for p in e.pavimentos if p.repeticoes > 1), next(p for p in e.pavimentos if p.nome == "Cobertura")
    fora = {tipo.lajes[0].id, cobertura.vigas[0].id, cobertura.lajes[1].id}
    lido["pecas"] = [p for p in lido["pecas"] if p["id"].split(":")[0] not in fora]
    for p in lido["pecas"]:
        if p["id"].startswith(e.pilares[5].id):
            _mover(p, 100.0, 0.0, 0.0)
    plano = planejar(e, lido)

    def foto(w, nome):
        w.show()
        for _ in range(60):
            app.processEvents()
        w.grab().save(str(pasta / f"tk-2b-{nome}.png"))
    w = JanelaResultadoConsulta(f"Atualizar pelo Tekla: {e.nome}", plano.linhas, f"{comandos_tekla.NOTA_APAGADOS}\n{comandos_tekla.NOTA_ATUALIZAR}",
                                confirmar="Aplicar", marcar=plano.apagados)
    w.tabela.item(next(iter(plano.apagados)), 1).setCheckState(Qt.CheckState.Checked)
    foto(w, "lista-apagados")

    class Ponte:
        @staticmethod
        def estado():
            return {"ligado": True, "versao": "2025", "modelo": "EST-TEKLA-01.db1", "pecas": len(lido["pecas"]), "elementos": Counter(
                p["id"].split(":")[0] for p in lido["pecas"])}
    d = DialogoTekla("enviar", Ponte, e)
    d.verificar()
    foto(d, "janela-enviar")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
