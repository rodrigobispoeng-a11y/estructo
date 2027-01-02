"""PRE.17c: capturas das plantas de montagem dos painéis alveolares por etapa, no prédio da PRE.17b.

Uso: QT_QPA_PLATFORM=offscreen python tools/bench/capturar_pre17c.py <pasta> (precisa do pdftoppm)
A tabela do fabricante é inventada aqui.
"""
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]

from capturar_pre17b import edificio
from capturar_pre23 import png


def main(pasta: Path) -> None:
    from PySide6.QtWidgets import QApplication

    from estructo.aplicacoes import painel_alveolar_montagem_desenho as pam
    from estructo.desenho import saida_folha
    from estructo.modelo import alveolares as al
    from estructo.modelo import comandos as cm
    from estructo.modelo.elementos import Abertura, ArmacaoPainel, TabelaPainel
    _app = QApplication([])
    pasta.mkdir(parents=True, exist_ok=True)
    p, e = edificio(False)
    piso = e.pavimentos[1]
    secao = al.secao_por_medidas("PA20", 1.25, 0.20, 7, 0.14, 0.14)
    tabela = TabelaPainel("Exemplo", "PA20", 0.20, 0.05, 0.10, "inventada", [
        ArmacaoPainel("6 fios de 7 mm", False, [(7.0, 6.0), (9.0, 2.5)]), ArmacaoPainel("9 fios de 7 mm", False, [(7.0, 12.0), (9.0, 7.0), (10.0, 5.0)])])
    cm.Historico(p).executar(al.distribuir_nas_lajes(e, [x.id for x in piso.lajes], secao, 0.05, 90.0, al.CriteriosPaineis(ate=al.ENTRADA, apoio=0.12), tabela=tabela))
    docs = pam.documentos(e)
    # o piso inteiro, com uma abertura que parte um painel, painéis ao longo de x na laje ao lado, faixas no local e uma laje sem tabela
    e.pre_moldado.etapas = []
    h = cm.Historico(p)
    larga = al.secao_por_medidas("PA20", 1.20, 0.20, 6, 0.14, 0.14)
    l1, l2, l3, _l4 = piso.lajes
    h.executar(cm.criar(e, Abertura("S1", laje_id=l1.id, contorno=[(3.0, 12.0), (4.6, 12.0), (4.6, 13.5), (3.0, 13.5)]), piso.id))
    h.executar(al.distribuir_nas_lajes(e, [l2.id], larga, 0.05, 0.0, al.CriteriosPaineis(), tabela=tabela))
    h.executar(al.distribuir_nas_lajes(e, [l3.id], larga, 0.05, 90.0, al.CriteriosPaineis(ate=al.ENTRADA, apoio=0.06)))
    docs += pam.documentos(e)
    pdf = Path(tempfile.mkdtemp()) / "d.pdf"
    for k, doc in enumerate(docs, 1):
        print(k, doc.nome, f"1:{doc.escala}", {c: v for c, v in doc.aplicacao.items() if c not in ("lajes", "objetos")})
        saida_folha.exportar_pdf_documento(doc, pdf)
        png(pdf, pasta / f"pre17c-{k}.png", 130)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
