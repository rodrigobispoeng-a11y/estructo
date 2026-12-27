"""Rodada no Tekla de verdade (TK.1): manda um edifício ao modelo aberto, lê de volta e compara. Só no Windows, com o Tekla aberto.

    python tools/bench/tekla_ida_volta.py exemplos/Edificio-exemplo-completo.estr [--aco]

Com `--comparar`, não envia: diz o que o «Atualizar pelo Tekla» traria e o que um reenvio faria (depois de `tekla_mudar.ps1`).
Só grava em modelo de teste (nome começado por EST-) e apaga dele as peças de rodadas anteriores que o Estructo criou.
"""
import json
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).parents[2]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]

from estructo.modelo import arquivo                                     # noqa: E402
from estructo.tekla import ponte_windows as ponte                        # noqa: E402
from estructo.tekla.atualizar import planejar                            # noqa: E402
from estructo.tekla.casar import casar                                   # noqa: E402
from estructo.tekla.enviar import edificio_para_tekla                    # noqa: E402
from estructo.tekla.receber import tekla_para_edificio                   # noqa: E402


def resumo(e):
    por_id = {p.id: p for p in e.pavimentos}
    linhas = []
    for i in e.instancias():
        p = por_id[i.pavimento_id]
        linhas.append((i.nome, round(i.cota, 3), len(p.vigas), len(p.lajes), round(sum(len(lj.furos) for lj in p.lajes)),
                       sorted((v.nome, [tuple(round(c, 3) for c in q) for q in v.pontos], round(v.b, 3), round(v.h, 3), round(v.dfs, 3), v.perfil)
                              for v in p.vigas)))
    pilares = sorted((p.nome, round(p.x, 3), round(p.y, 3), round(p.angulo, 3), [(round(q.b, 3), round(q.h, 3), q.perfil) for q in p.lances][:1])
                     for p in e.pilares)
    return linhas, pilares


def fundacoes(e):
    """Contorno, alturas e pilares das sapatas; estacas dos blocos. O tipo Divisa, o comprimento e o embutimento das estacas não vão ao Tekla."""
    from estructo.modelo.blocos import contorno_na_planta, estacas_na_planta
    nomes = {p.id: p.nome for p in e.pilares}
    return sorted((f.nome, sorted((round(x, 3) + 0.0, round(y, 3) + 0.0) for x, y in contorno_na_planta(f)), round(f.altura, 3), sorted(nomes[i] for i in f.pilares),
                   round(f.altura_borda, 3) if hasattr(f, "altura_borda") else sorted((round(q[0], 3), round(q[1], 3), s.diametro) for s, q in estacas_na_planta(f)))
                  for pav in e.pavimentos for f in (*pav.sapatas, *pav.blocos))


def main():
    if "--aco" in sys.argv:
        from tekla_de_mentira import edificio_metalico
        e = edificio_metalico()
    else:
        e = arquivo.abrir(sys.argv[1]).edificios[0]
    info = ponte.estado()
    print(info)
    if not str(info.get("modelo", "")).startswith("EST-"):
        sys.exit("abra um modelo de teste (EST-...)")
    t = time.perf_counter()
    catalogo = ponte.catalogo()
    print(f"catálogo {time.perf_counter() - t:.1f} s")
    t = time.perf_counter()
    dados = edificio_para_tekla(e, catalogo)
    if "--comparar" in sys.argv:
        lido = ponte.ler()
        for r, x in planejar(e, lido, catalogo).linhas:
            print(f"{r}: {x}")
        pronto = casar(dados, edificio_para_tekla(e), lido)
        print({k: pronto[k] if k != "manter" else len(pronto[k]) for k in ("reconhecidas", "mudadas_no_tekla", "manter", "secoes")}, len(pronto["pecas"]))
        return
    dados["apagar_sobras"] = True
    print(f"montar {len(dados['pecas'])} peças {time.perf_counter() - t:.1f} s", dados["avisos"])
    t = time.perf_counter()
    r = ponte.gravar(dados)
    print(f"gravar {time.perf_counter() - t:.1f} s", {k: r[k] for k in ("criadas", "atualizadas", "apagadas", "avisos")})
    t = time.perf_counter()
    lido = ponte.ler()
    print(f"ler {time.perf_counter() - t:.1f} s, {len(lido['pecas'])} peças")
    Path("tekla-lido.json").write_text(json.dumps(lido, ensure_ascii=False), encoding="utf-8")
    novo, avisos = tekla_para_edificio(lido)
    print("\n".join(avisos))
    (a, pa), (b, pb) = resumo(e), resumo(novo)
    for x, y in zip(a, b):
        print(x[:5], y[:5], "vigas iguais" if x[5] == y[5] else [q for q in zip(x[5], y[5]) if q[0] != q[1]][:3])
    print([(q.nome, q.perfil, q.inicio, q.fim, round(q.angulo, 4)) for q in e.barras_metalicas])
    print([(q.nome, q.perfil, q.inicio, q.fim, round(q.angulo, 4)) for q in novo.barras_metalicas])
    print("comparação:", planejar(e, lido, catalogo).linhas[:8])
    for x, y in zip(fundacoes(e), fundacoes(novo)):
        print("fundação igual" if x == y else "fundação diferente", x, "" if x == y else y)
    print("pilares iguais" if pa == pb else [q for q in zip(pa, pb) if q[0] != q[1]][:4])


if __name__ == "__main__":
    main()
