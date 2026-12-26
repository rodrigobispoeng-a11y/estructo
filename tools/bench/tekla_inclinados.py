"""TK.3c no Tekla de verdade: envia ao modelo de teste aberto (EST-...) pilares inclinados e escadas helicoidais, lê de volta e compara o volume, a
caixa e os campos com os do Estructo; reenvia, põe um pilar a prumo e, no fim, tira do modelo só o que pôs.

    python tools/bench/tekla_inclinados.py [--deixar]
"""
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ)]

from estructo.geometria.solidos import solidos_do_edificio               # noqa: E402
from estructo.modelo import Edificio, Pavimento, pilar_inclinado         # noqa: E402
from estructo.modelo import comandos as cmd                              # noqa: E402
from estructo.modelo import elementos as el                              # noqa: E402
from estructo.modelo.perfis_metalicos import perfil                      # noqa: E402
from estructo.tekla import ponte_windows as ponte                        # noqa: E402
from estructo.tekla.atualizar import planejar                            # noqa: E402
from estructo.tekla.casar import casar                                   # noqa: E402
from estructo.tekla.enviar import edificio_para_tekla                    # noqa: E402
from estructo.tekla.marca import iguais, marca                           # noqa: E402
from estructo.tekla.receber import tekla_para_edificio                   # noqa: E402

MEU = "INCL-"


def edificio(x0=80.0):
    e = Edificio(nome="OBRA-1", id=MEU + "OBRA", pavimentos=[Pavimento(n, id=MEU + n, cota=c, pe_direito=h, tipo=t) for n, c, h, t in (
        ("Fundação", 0.0, 0.0, "Fundação"), ("Térreo", 3.0, 3.0, "Térreo"), ("Cobertura", 7.0, 4.0, "Cobertura"))])
    aco = perfil("W 200 × 35,9")
    for k, (forma, b, h, giro, nome_aco, dx, dy) in enumerate((("Retangular", 0.25, 0.50, 0.0, "", 1.4, 0.0), ("Retangular", 0.25, 0.50, 0.6, "", 1.0, 0.9),
                                                              ("Circular", 0.40, 0.40, 0.0, "", -0.8, 0.9), ("Retangular", aco.b / 1000, aco.h / 1000, 0.4, aco.nome, 1.2, -0.5),
                                                              ("Retangular", 0.20, 0.60, 0.0, "", 0.9, 0.8)), start=1):
        p = el.Pilar(f"P{k}", id=f"{MEU}P{k}", forma=forma, angulo=giro, lances=[el.LancePilar(MEU + n, b, h, perfil=nome_aco) for n in ("Térreo", "Cobertura")])
        x = x0 + 4.0 * k
        cmd.aplicar(e, cmd.lancar_pilar_inclinado(e, p, MEU + "Fundação", MEU + "Cobertura", (x, 0.0), (x + dx, dy)))
    p = e.pilares[-1]
    p.eixo_por_lance = True
    (p.lances[0].dx_topo, p.lances[0].dy_topo), (p.lances[1].dx_topo, p.lances[1].dy_topo) = (0.5, 0.0), (0.9, 0.8)
    pilar_inclinado.atualizar(e, p)
    e.pavimentos[1].escadas = [
        el.Escada("E1", id=MEU + "E1", tipo="Helicoidal", pontos=[(x0 + 5.0, 6.0), (x0 + 6.0, 6.0)], desnivel_inicio=2.8),
        el.Escada("E2", id=MEU + "E2", tipo="Helicoidal", pontos=[(x0 + 12.0, 8.0), (x0 + 13.0, 9.0)], desnivel_inicio=2.8, giro="Direita", raio=1.1, espessura=0.15)]
    return e


def meus(lido):
    return {**lido, "pecas": [p for p in lido["pecas"] if p["id"].startswith(MEU)], "malhas": []}


def comparar(e, lido):
    for i, ps in solidos_do_edificio(e).items():
        pecas = [p for p in lido["pecas"] if p["id"].startswith(i + ":")]
        mudou = [(marca(p), p["base"]) for p in pecas if not iguais(marca(p), p["base"])]
        print(f"{i:8} {len(pecas):3} peça(s)  Estructo {sum(p.volume for p in ps):.4f} m³  Tekla {sum(p['volume'] for p in pecas) / 1e9:.4f} m³  z "
              f"{min(p['minimo'][2] for p in pecas):.1f} a {max(p['maximo'][2] for p in pecas):.1f}  marca diferente: {len(mudou)} {mudou[:1]}")


def campos(e):
    pilares = [(p.nome, *(round(v, 3) + 0.0 for v in (p.x, p.y, p.topo_dx, p.topo_dy, p.angulo)), p.eixo_por_lance, p.lances[0].perfil or (p.lances[0].b, p.lances[0].h))
               for p in sorted(e.pilares, key=lambda p: p.nome)]
    escadas = [(s.nome, s.giro, *(round(v, 3) for v in (*s.pontos[0], s.raio, s.largura, s.espessura, s.espelho, s.piso, s.desnivel_inicio, s.desnivel_fim)))
               for pav in e.pavimentos for s in sorted(pav.escadas, key=lambda s: s.nome)]
    return pilares + escadas


def enviar(e, catalogo, lido):
    envio, simples = edificio_para_tekla(e, catalogo), edificio_para_tekla(e)
    envio.pop("malha")                                                   # a do edifício que está no modelo fica
    t = time.perf_counter()
    feito = ponte.gravar(casar(envio, simples, lido))
    print(f"{time.perf_counter() - t:.1f} s", {k: feito[k] for k in ("criadas", "atualizadas", "avisos")})
    return ponte.ler()


def main():
    e = edificio()
    lido = ponte.ler()
    if not str(lido["tekla"].get("modelo", "")).startswith("EST-"):
        sys.exit("abra um modelo de teste (EST-...)")
    catalogo, antes = ponte.catalogo(), {p["guid"] for p in lido["pecas"]}
    try:
        for _vez in (1, 2):
            lido = enviar(e, catalogo, lido)
            comparar(e, lido)
        novo, avisos = tekla_para_edificio(meus(lido))
        for p, q in zip(campos(e), campos(novo), strict=True):
            print("igual" if p == q else f"diferente: {p} {q}")
        print(avisos)
        print("atualizar:", planejar(e, meus(lido), catalogo).linhas)
        p = e.pilares[0]                                                 # a prumo: os planos dos níveis saem
        p.inclinado, p.topo_dx, p.topo_dy = False, 0.0, 0.0
        pilar_inclinado.atualizar(e, p)
        lido = enviar(e, catalogo, lido)
        print("P1 a prumo:", [(q["perfil"], q["cortes"], round(q["volume"] / 1e9, 4)) for q in lido["pecas"] if q["id"].startswith(p.id + ":")])
    finally:
        if "--deixar" not in sys.argv:
            ficam = [q["id"] for q in lido["pecas"] if q["id"] and not q["id"].startswith(MEU)]
            r = ponte.gravar({"formato": "estructo-tekla", "versao": 1, "pecas": [], "manter": ficam, "apagar_sobras": True})
            depois = {q["guid"] for q in ponte.ler()["pecas"]}
            print("tiradas:", r["apagadas"], "o resto do modelo igual:", depois == antes)


if __name__ == "__main__":
    main()
