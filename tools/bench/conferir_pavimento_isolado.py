"""G.9: o pavimento isolado contra o global, detalhe por detalhe, num projeto real (23/12/2026).

conferir_pavimento_isolado.py <raiz do repo> <projeto .estr> [processos=3] [nome do pavimento ...]

Roda o global com o detalhamento e, em cada pavimento pedido (sem nomes: todos), o processamento isolado de lajes, vigas e
pilares e o só de lajes. Imprime o tempo e quantos detalhes saem diferentes, faltam ou sobram em relação aos do global."""
import os
import sys
import time

if __name__ == "__main__":
    raiz, estr = sys.argv[1:3]
    processos = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    sys.path.insert(0, raiz)
    from estructo import execucao_global as eg
    from estructo.aplicacoes import detalhar as dt
    from estructo.modelo import arquivo as arq
    from estructo.processamento import ESFORCOS_E_ARMADURAS, SOMENTE_ESFORCOS
    projeto = arq.abrir(estr)
    e = projeto.edificios[0]

    def rodar(grupos, pavimento=""):
        t = time.perf_counter()
        r = eg.executar(projeto, e, grupos, processos=processos, detalhar=True, pavimento=pavimento)
        return r, time.perf_counter() - t
    inteiro, s = rodar(ESFORCOS_E_ARMADURAS)
    print(f"global {s:.1f} s, {len(inteiro.detalhes)} detalhes, erros {inteiro.erros} {inteiro.erros_vigas}", flush=True)
    do_global = {dt.chave(d): d for d in inteiro.detalhes}
    falhas = 0
    for p in e.pavimentos:
        if sys.argv[4:] and p.nome not in sys.argv[4:]:
            continue
        for grupos in (("lajes", "vigas", "pilares"), ("lajes",)):
            r, s = rodar((*SOMENTE_ESFORCOS, *grupos), p.id)
            tipos = eg.tipos_a_detalhar(grupos)
            kinds = set().union(*(dt.DETALHES_DO_TIPO[t] for t in tipos))
            no_escopo = dt._no_escopo(e, frozenset({p.id}), tipos)
            esperados = {k for k, d in do_global.items() if k[:2] in kinds and no_escopo(d)}
            novos = {dt.chave(d): d for d in r.detalhes}
            diferentes = [k[3] for k in esperados & set(novos) if not dt.mesmo_desenho(novos[k], do_global[k])]
            faltam, sobram = esperados - set(novos), set(novos) - esperados
            falhas += len(diferentes) + len(faltam) + len(sobram)
            print(f"{p.nome} {'+'.join(grupos)}: {s:.1f} s | {len(novos)} detalhes | diferentes {diferentes} | "
                  f"faltam {sorted(faltam)} | sobram {sorted(sobram)} | " +
                  ", ".join(f"{k} {v:.1f}" for k, v in r.duracao.items()), flush=True)
    print("IGUAIS" if not falhas else f"{falhas} DIFERENÇAS", flush=True)
    os._exit(bool(falhas))
