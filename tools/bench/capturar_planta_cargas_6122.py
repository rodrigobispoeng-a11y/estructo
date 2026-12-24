"""PC.4: capturas da planta de cargas NBR 6122: o diálogo, a tabela sozinha (séries na horizontal e empilhadas) e a
folha de fôrmas da fundação com ela.

Uso: python tools/bench/capturar_planta_cargas_6122.py <portico.pkl> <saída> [--els] [--empilhado (o da folha)]
`portico.pkl`: o do `placar_porlid2.py`."""
from __future__ import annotations

import pickle
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def _png(pdf: Path, dpi: int = 130) -> None:
    subprocess.run(["pdftoppm", "-r", str(dpi), "-png", "-singlefile", str(pdf), str(pdf.with_suffix(""))], check=True)


def main() -> int:
    pickle_, saida, els = sys.argv[1], Path(sys.argv[2]), "--els" in sys.argv
    saida.mkdir(parents=True, exist_ok=True)
    from estructo.analitico import combinacoes as cm
    from estructo.aplicacoes.pilares_do_modelo import PorticoResolvido
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import planta_cargas_desenho as pcd
    from estructo.desenho import saida_folha as sf
    from estructo.fundacoes import planta_cargas as pc
    from estructo.modelo import comandos as cmd
    from estructo.modelo.emissao import lista_com_novas
    from tools.emitir_obra import janela_sem_dialogos
    with open(pickle_, "rb") as arq:
        projeto, e, partes, vtn, enrijecido = pickle.load(arq)
    portico = PorticoResolvido(partes)
    portico.vtn, portico.enrijecido = vtn, enrijecido
    j = janela_sem_dialogos(projeto, e)
    from estructo_ui.janelas.planta_cargas import JanelaPlantaCargas
    coef, psi = cm.coeficientes_do_projeto(projeto, e)
    casos = pc.casos_da_planta(portico[0], portico[2], coef.gama_q, psi[2], com_vtn=vtn is not None)
    op = pc.OpcoesPlantaCargas(modelo="nbr6122", els=["quase permanente", "frequente"] if els else [])
    dlg = JanelaPlantaCargas(casos, op, None)
    dlg.show()
    dlg.grab().save(str(saida / "dialogo.png"))
    dlg.close()
    pav = pcd.pavimento_da_fundacao(e)
    ordem = ["horizontal", "empilhado"] if "--empilhado" in sys.argv else ["empilhado", "horizontal"]
    for crescimento in ordem:
        op.crescimento = crescimento
        casos6, chaves, linhas, _av = pc.processar(projeto, e, portico, op)
        doc = pcd.documento(e, pav.id, casos6, chaves, linhas, op)
        pdf = saida / f"tabela-{crescimento}.pdf"
        print(crescimento, [round(v) for v in sf.exportar_pdf_documento(doc, str(pdf), projeto.criterios_pranchas)], "mm")
        _png(pdf)
    e.documentos.append(doc)            # a tabela primeiro, a folha depois: a nova sobe de formato até ela caber
    g = gf.gerar(e, {"formas"}, [pav.id], projeto.criterios_pranchas,
                 planta=lambda p, escala=None, locacao="": j.planta_para_folha(e, p, escala, locacao),
                 corte=lambda p, escala=None: j.corte_para_folha(e, p, escala))
    e.folhas = lista_com_novas(list(e.folhas), list(g.novas), e.pavimentos)
    if not g.diferenca.vazia:
        cmd.aplicar(e, g.diferenca)
    folha = next((f for f in e.folhas for v in e.vistas_folha if v.folha_id == f.id and v.documento_id == doc.id), None)
    print("folha", folha and (folha.titulo, folha.formato))
    if folha is not None:
        pdf = saida / "folha.pdf"
        sf.exportar_pdf(projeto, e, folha, str(pdf), projeto.criterios_pranchas)
        _png(pdf, 110)
    return 0


if __name__ == "__main__":
    sys.exit(main())
