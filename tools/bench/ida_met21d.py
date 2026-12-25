"""MET.21d: grava o ida.json de dois edifícios de aço de teste, para a rodada da ponte com o TQS (EST-MET-10 e EST-MET-11).

    python tools/bench/ida_met21d.py <pasta>
    (no Python do TQS) python tools/tqs_ponte/montar_no_tqs.py <pasta>/simples/ida.json --tudo --nome EST-MET-10

simples: 4 pilares W 200 × 35,9 (o P2 a 90°) e 4 vigas W 310 × 38,7 com 0,5 tf/m, 6 × 4 m, 4 m de altura.
andares: o mesmo contorno em 2 andares, pilares HP 200 × 53,0 embaixo e W 200 × 35,9 em cima, laje maciça de 12 cm com 2 kN/m² de
revestimento e 3 kN/m² de uso no piso, e terças (que ficam fora, com aviso).
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from estructo.modelo import Edificio, Obra, Pavimento, Projeto, validar
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import elementos as el
from estructo.modelo import pre_moldado as pm
from estructo.tqs import ida
from estructo.unidades import KN_POR_TF

X, Y = 6.0, 4.0
CANTOS = ((0.0, 0.0), (X, 0.0), (X, Y), (0.0, Y))


def edificio(nome, andares):
    pavs = [Pavimento("Fundação", 0.0, 1.0, "Fundação")]
    if andares > 1:
        pavs.append(Pavimento("Piso", 4.0, 4.0, "Tipo"))
    pavs.append(Pavimento("Cobertura", 4.0 * andares, 4.0, "Cobertura"))
    e = Edificio(nome, tipo_estrutura=pm.METALICA, pavimentos=pavs)
    for k, (x, y) in enumerate(CANTOS, 1):
        p = el.Pilar(nome=f"P{k}", x=x, y=y, angulo=math.pi / 2 if k == 2 else 0.0, nasce_pavimento_id=pavs[0].id,
                     morre_pavimento_id=pavs[-1].id)
        p.lances = [el.LancePilar(pv.id, perfil="W 200 × 35,9" if pv is pavs[-1] else "HP 200 × 53,0") for pv in pavs[1:]]
        e.pilares.append(p)
    for pv in pavs[1:]:
        for k in range(4):
            v = el.Viga(nome=f"V{k + 1}", pontos=[CANTOS[k], CANTOS[(k + 1) % 4]], perfil="W 310 × 38,7")
            v.cargas.append(el.CargaAplicada(natureza=el.NATUREZAS_CARGA[0], valor=0.5 * KN_POR_TF))
            pv.vigas.append(v)
    if andares > 1:
        laje = el.Laje(nome="L1", contorno=list(CANTOS), espessura=0.12)
        laje.cargas += [el.CargaAplicada(natureza=el.NATUREZAS_CARGA[0], valor=2.0), el.CargaAplicada(natureza=el.NATUREZAS_CARGA[1], valor=3.0)]
        pavs[1].lajes.append(laje)
        for y in (0.0, 2.0, 4.0):
            e.barras_metalicas.append(bm.BarraMetalica(bm.proximo_nome(e), inicio=(0.0, y, 8.3), fim=(X, y, 8.3),
                                                       perfil="Ue 150 × 60 × 20 × 2,00", funcao="Terça"))
    return e


if __name__ == "__main__":
    for nome, n in (("simples", 1), ("andares", 2)):
        e = edificio(f"MET21D {nome}", n)
        projeto = Projeto(obra=Obra("Exemplo", autores=["Autor"]), edificios=[e])
        for problema in validar(projeto):
            if problema.severidade == "ERRO":
                print(nome, problema)
        pasta = Path(sys.argv[1]) / nome
        pasta.mkdir(parents=True, exist_ok=True)
        dados = ida.gravar(e, pasta / "ida.json", projeto)
        print(pasta / "ida.json", *dados["avisos"], sep="\n  ")
