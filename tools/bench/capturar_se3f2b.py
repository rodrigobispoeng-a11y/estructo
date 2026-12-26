"""SE.3f2b: a prancha das vigas de rigidez da S3 do edifício de exemplo, em PDF e PNG, e o consumo da sapata.

python tools/bench/capturar_se3f2b.py <pasta de saída> [sem]

Sapatas flexíveis e fundação agregada ao pórtico, com as sondagens de `capturar_se3f`; «sem»: sapata rígida, com a armadura mínima."""
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tools" / "bench")]


def projeto(flexivel: bool = True):
    from capturar_se3f import FUROS
    from capturar_se7 import CAMADAS
    from estructo.modelo import Criterio
    from estructo.modelo import arquivo as arq
    from estructo.modelo import comandos as cm
    from estructo.modelo import comandos_modelador as cmd
    from estructo.modelo import sapatas as sm
    from estructo.modelo.elementos import VigaRigidez
    from estructo.modelo.sondagens import CamadaSolo, Sondagem
    proj = arq.abrir(str(RAIZ / "exemplos" / "Edificio-exemplo-completo.estr"))
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.blocos)
    for nome, x, y, golpes in FUROS:
        pav.sondagens.append(Sondagem(nome, x=x, y=y, cota_boca=0.0, nivel_agua=6.0, nspt=[(float(i + 1), float(n)) for i, n in enumerate(golpes)],
                                      camadas=[CamadaSolo(a, b, s, s) for a, b, s in CAMADAS]))
    proj.criterios.append(Criterio("portico_sapatas_no_solo", "flexível" if flexivel else "rígida", "edifício", ed.id))
    if flexivel:
        proj.criterios.append(Criterio("portico_molas_dos_blocos", 3.0, "edifício", ed.id))
    s3 = next(s for s in pav.sapatas if s.nome == "S3")
    s3.altura = s3.altura_borda = 0.40
    _p, secoes = sm.secoes_no_sistema_da_sapata(ed, pav.id, s3)
    centros = [[sum(v) / len(v) for v in zip(*s)] for s in secoes]
    vigas = [VigaRigidez("VR1", "x", centros[0][1], 0.20, 0.80)] + [VigaRigidez(f"VR{k}", "y", c[0], 0.20, 0.80) for k, c in enumerate(centros, 2)]
    cm.aplicar(ed, cmd.definir_vigas_rigidez(ed, s3.id, vigas))
    return proj, ed, pav


def main(saida: Path, flexivel: bool = True) -> None:
    from estructo import consumo
    from estructo.aplicacoes import detalhar as dt
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import quantitativos_planta as qp
    from estructo.desenho import saida_folha as sf
    from estructo.modelo import comandos as cm
    saida.mkdir(parents=True, exist_ok=True)
    proj, ed, pav = projeto(flexivel)
    inicio = time.perf_counter()
    res = dt.detalhar(proj, ed, ("sapatas",))
    print(f"detalhes em {time.perf_counter() - inicio:.1f} s")
    cm.aplicar(ed, res.diferenca)
    print(*res.avisos, *(d.nome for d in ed.documentos), sep="\n")
    folhas = gf.gerar(ed, ("fundacoes",), [pav.id], proj.criterios_pranchas)
    cm.aplicar(ed, folhas.diferenca)
    ed.folhas.extend(folhas.novas)
    print(*folhas.resumo, *(f"{g}: fôrma {f:.2f} m², concreto {c:.2f} m³" for g, f, c in qp.quantitativos_do_pavimento(ed, pav.id).linhas), sep="\n")
    for k, folha in enumerate(ed.folhas, 1):
        pdf = saida / f"folha-{k}.pdf"
        sf.exportar_pdf(proj, ed, folha, pdf)
        subprocess.run(["pdftoppm", "-png", "-r", "130", "-singlefile", str(pdf), str(pdf.with_suffix(""))], check=True)
    for e in consumo.consumo_por_elemento(ed):
        if e.grupo == "Fundações":
            print(f"{e.nome}: {e.concreto:.2f} m³, {e.aco:.0f} kg")


if __name__ == "__main__":
    main(Path(sys.argv[1]), "sem" not in sys.argv[2:])
