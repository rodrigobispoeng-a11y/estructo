"""SE.6c: as folhas de fundações com os tubulões do edifício de exemplo, em PDF e PNG, e o resumo do concreto e do aço.

python tools/bench/capturar_se6c.py <pasta de saída> [sem]

Fundação agregada ao pórtico; «sem»: não agregada, com o fuste armado pela carga admissível."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def main(saida: Path, agregada: bool = True) -> None:
    from estructo import consumo
    from estructo.aplicacoes import detalhar as dt
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import saida_folha as sf
    from estructo.modelo import Criterio
    from estructo.modelo import comandos as cm
    from tools.bench.capturar_se6b2 import projeto_exemplo
    saida.mkdir(parents=True, exist_ok=True)
    proj = projeto_exemplo(bases=(1.6, 1.8))
    ed = proj.edificios[0]
    fund = next(p for p in ed.pavimentos if p.nome == "Fundação")
    if agregada:
        proj.criterios.append(Criterio("portico_molas_dos_blocos", 3.0, "edifício", ed.id))
    res = dt.detalhar(proj, ed, ("blocos", "tubuloes"))
    cm.aplicar(ed, res.diferenca)
    print(*res.avisos, *(d.nome for d in ed.documentos), sep="\n")
    folhas = gf.gerar(ed, ("fundacoes",), [fund.id], proj.criterios_pranchas)
    print(*folhas.resumo, sep="\n")
    cm.aplicar(ed, folhas.diferenca)
    ed.folhas.extend(folhas.novas)
    for k, folha in enumerate(ed.folhas, 1):
        sf.exportar_pdf(proj, ed, folha, saida / f"folha-{k}.pdf")
        subprocess.run(["pdftoppm", "-png", "-r", "130", "-singlefile", str(saida / f"folha-{k}.pdf"), str(saida / f"folha-{k}")], check=True)
    for e in consumo.consumo_por_elemento(ed):
        if e.grupo == "Fundações":
            print(f"{e.nome}: {e.concreto:.2f} m³, {e.aco:.0f} kg")


if __name__ == "__main__":
    main(Path(sys.argv[1]), "sem" not in sys.argv[2:])
