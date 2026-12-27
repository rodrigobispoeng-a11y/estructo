"""Capturas da TK.4 sem o Tekla: a janela de envio com a opção das armaduras e o resumo do envio.

    QT_QPA_PLATFORM=xcb xvfb-run -s "-screen 0 1920x1080x24" python tools/bench/capturas_tekla_armaduras.py PASTA
"""
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

from PySide6.QtWidgets import QApplication                              # noqa: E402


def main(pasta):
    pasta.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    from estructo.modelo import arquivo
    from estructo.tekla import armaduras as arm
    from estructo.tekla.enviar import edificio_para_tekla
    from estructo_ui import comandos_tekla
    from estructo_ui.janelas.consultas import JanelaResultadoConsulta
    from estructo_ui.janelas.tekla import DialogoTekla
    from estructo_ui.tema.qt import aplicar_tema
    aplicar_tema(app, "claro")
    e = arquivo.abrir(RAIZ / "exemplos" / "Edificio-exemplo-completo.estr").edificios[0]
    dados = edificio_para_tekla(e)
    barras, avisos = arm.armaduras_do_edificio(e)
    armaduras, mais = arm.armaduras_para_tekla(barras, dados)

    def foto(w, nome):
        w.show()
        for _ in range(60):
            app.processEvents()
        w.grab().save(str(pasta / f"tk-4-{nome}.png"))

    class Ponte:
        @staticmethod
        def estado():
            return {"ligado": True, "versao": "2025", "modelo": "EST-TEKLA-01.db1", "pecas": len(dados["pecas"]), "elementos": Counter(
                p["id"].split(":")[0] for p in dados["pecas"])}
    d = DialogoTekla("enviar", Ponte, e)
    d.verificar()
    d.armaduras.setChecked(True)
    foto(d, "janela-enviar")
    feito = {"criadas": 0, "atualizadas": len(dados["pecas"]), "tekla": {"modelo": "EST-TEKLA-01.db1"}, "armaduras": {
        "pecas": len(armaduras), "iguais": 0, "grupos": sum(len(a["barras"]) for a in armaduras), "barras": arm.quantas(armaduras)}}
    linhas = comandos_tekla.resumo_envio({**dados, "avisos": [*dados["avisos"], *avisos, *mais]}, feito)
    foto(JanelaResultadoConsulta(f"Enviar ao Tekla: {e.nome}", linhas, "O modelo ainda não está salvo: salve-o no Tekla (Ctrl+S), e o projeto aqui "
                                 "também. Para desfazer, feche o modelo sem salvar."), "resumo")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
