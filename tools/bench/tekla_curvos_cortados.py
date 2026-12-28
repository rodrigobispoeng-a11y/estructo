"""AS.4u no Tekla de verdade: envia ao modelo de teste aberto (EST-...) barras curvas ligadas aos pilares, lê de volta e compara a caixa do sólido cortado
com a do 3D do Estructo; reenvia, move, tira as ligações (as pontas voltam inteiras) e, no fim, tira do modelo só o que pôs. Não salva o modelo.

    python tools/bench/tekla_curvos_cortados.py [--deixar] [--simular]
"""
import sys
import time
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ), str(Path(__file__).parent)]

import tekla_ligacoes as tl                                              # noqa: E402

from estructo.geometria import ligacoes_metalicas as gl                  # noqa: E402
from estructo.geometria.solidos import solidos_do_elemento               # noqa: E402
from estructo.modelo import Edificio, Pavimento                          # noqa: E402
from estructo.modelo import barras_metalicas as bm                       # noqa: E402
from estructo.modelo import comandos as cmd                              # noqa: E402
from estructo.modelo import elementos as el                              # noqa: E402
from estructo.modelo import ligacoes_modelo as lm                        # noqa: E402
from estructo.modelo.pre_moldado import METALICA                         # noqa: E402
from estructo.tekla import ponte_windows as ponte                        # noqa: E402
from estructo.tekla.atualizar import planejar                            # noqa: E402
from estructo.tekla.casar import casar                                   # noqa: E402
from estructo.tekla.enviar import edificio_para_tekla                    # noqa: E402
from estructo.tekla.simular import leitura                               # noqa: E402

MEU = tl.MEU
W, U, TR = "W 310 × 38,7", 'U 6" × 12,20', "TR 100 × 50 × 3,00"
# perfil, flecha, lado da curva, ligação do começo e do fim, quanto o fim sobe
CASOS = ((W, 0.5, bm.ACIMA, lm.VIGA_SOLDADA, lm.VIGA_SOLDADA, 0.0), (W, 0.5, bm.ACIMA, lm.TOPO, lm.SIMPLES, 0.0), (W, 0.4, bm.ABAIXO, lm.TOPO, None, 0.0),
         (W, 0.5, bm.ACIMA, lm.ENCONTRO, lm.ENCONTRO, 0.8), (U, 0.5, bm.ACIMA, lm.ENCONTRO, lm.ENCONTRO, 0.0), (U, 0.4, bm.ABAIXO, lm.ENCONTRO, lm.ENCONTRO, 0.0),
         (TR, 0.6, bm.ACIMA, lm.ENCONTRO, lm.ENCONTRO, 0.0))


def edificio(x0=160.0, y0=0.0, com_ligacoes=True):
    f, m = Pavimento("Fundação", 0.0, 0.0, "Fundação", id=MEU + "F"), Pavimento("Mezanino", 7.0, 7.0, "Tipo", id=MEU + "M")
    e = Edificio(nome="OBRA-1", id=MEU + "OBRA", tipo_estrutura=METALICA, pavimentos=[f, m])
    for k, (perfil, flecha, lado, *tipos, sobe) in enumerate(CASOS, start=1):
        x, pilares = x0 + 3.0 * k, []
        for j, y in enumerate((y0, y0 + 5.0)):
            pilares.append(el.Pilar(f"P{2 * k + j - 1}", id=f"{MEU}P{2 * k + j - 1}", x=x, y=y, nasce_pavimento_id=f.id, morre_pavimento_id=m.id,
                                    lances=[el.LancePilar(m.id, perfil="HP 250 × 62,0")]))
        e.pilares += pilares
        b = bm.BarraMetalica(f"B{k}", id=f"{MEU}B{k}", inicio=(x, y0, 4.0), fim=(x, y0 + 5.0, 4.0 + sobe), perfil=perfil, funcao="Barra", flecha=flecha, curva_para=lado)
        e.barras_metalicas.append(b)
        for tipo, pilar in zip(tipos, pilares):
            if com_ligacoes and tipo is not None:
                novas = gl.candidatas(e, tipo, [b.id, pilar.id], {})
                cmd.aplicar(e, lm.lancar(e, novas))
    tl.renomear(e)
    return e


def comparar(e, lido):
    for b in e.barras_metalicas:
        s, = solidos_do_elemento(e, b.id)
        v = 1000 * np.array(s.vertices)
        p, = [p for p in lido["pecas"] if p["id"].startswith(b.id + ":")]
        fora = np.abs(np.array([p["minimo"], p["maximo"]]) - [v.min(0), v.max(0)]).max(axis=1)
        print(f"{b.nome:4} {b.perfil:20} {p['classe']}  caixa do sólido cortado {fora[0]:.1f} {fora[1]:.1f} mm  cortes {[c['classe'] for c in p['cortes']]}  "
              f"volume {p['volume'] / s.volume_exato / 1e9:.4f}")


def main():
    simular = "--simular" in sys.argv
    com, sem = edificio(), edificio(com_ligacoes=False)
    if simular:
        for e in (com, sem):
            envio = edificio_para_tekla(e)
            print(envio["avisos"], [(p["nome"], len(p.get("planos", ()))) for p in envio["pecas"] if p.get("arco")])
            comparar(e, tl.meus(leitura(envio)))
            print("atualizar:", planejar(e, tl.meus(leitura(envio))).linhas)
        return
    lido = ponte.ler()
    if not str(lido["tekla"].get("modelo", "")).startswith("EST-"):
        sys.exit("abra um modelo de teste (EST-...)")
    catalogo = ponte.catalogo()
    antes = {k: {p["guid"] for p in lido[k]} for k in ("pecas", "parafusos", "soldas")}
    try:
        for nome, e in (("com as ligações", com), ("reenvio", com), ("movidas 10 m, para além dos cortes de antes", edificio(y0=10.0)), ("sem as ligações", sem), ("com as ligações de novo", com)):
            envio, simples = edificio_para_tekla(e, catalogo), edificio_para_tekla(e)
            envio.pop("malha")                                           # a do edifício que está no modelo fica
            t = time.perf_counter()
            feito = ponte.gravar(casar(envio, simples, lido))
            print(f"\n{nome}: {time.perf_counter() - t:.1f} s", {k: feito[k] for k in ("criadas", "atualizadas", "ligacoes", "avisos")})
            lido = ponte.ler()
            comparar(e, tl.meus(lido))
            print("atualizar:", planejar(e, tl.meus(lido), catalogo).linhas)
    finally:
        if "--deixar" not in sys.argv:
            lido = ponte.ler()
            ficam = [q["id"] for q in lido["pecas"] if q["id"] and not q["id"].startswith(MEU)]
            presas = [q["id"] for k in ("parafusos", "soldas") for q in lido[k] if q["id"] and not q["id"].startswith(MEU)]
            r = ponte.gravar({"formato": "estructo-tekla", "versao": 1, "pecas": [], "manter": ficam, "ligacoes": presas, "apagar_sobras": True})
            depois = ponte.ler()
            print("tiradas:", r["apagadas"], r["ligacoes"], "o resto do modelo igual:", {k: {p["guid"] for p in depois[k]} == v for k, v in antes.items()})


if __name__ == "__main__":
    main()
