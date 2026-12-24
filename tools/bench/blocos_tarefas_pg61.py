"""PG.61 (24/12/2026): os blocos de uma obra grande sem refazer o global.

    PYTHONHASHSEED=0 python tools/bench/blocos_tarefas_pg61.py guardar <obra.estr> <pasta com volta1 e parte-*> <tarefas.pk>
    PYTHONHASHSEED=0 python tools/bench/blocos_tarefas_pg61.py calcular <raiz do código> <tarefas.pk> <processos> [textos.pk]
    python tools/bench/blocos_tarefas_pg61.py comparar <textos.pk> <textos.pk>

`guardar` junta o pórtico das etapas do `portico_em_etapas` (arquivos copiados da pasta temporária durante um global) e grava
os argumentos de `blocos.processamento.calcular_item` de cada bloco (sem os pilares: arranques sem armadura). `calcular`
roda só a conta dos blocos e escreve o tempo e o hash dos resultados, para comparar dois ramos. `comparar`: o texto dos
resultados dos dois tem de ser o mesmo fora dos números, e sai a maior diferença relativa entre os números (PG.62)."""
import glob
import hashlib
import os
import pickle
import re
import sys
import time


def guardar(obra, pasta, saida):
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.aplicacoes import portico_em_etapas as pe
    from estructo.fundacoes.blocos import processamento as pb
    from estructo.modelo import arquivo
    projeto = arquivo.abrir(obra)
    edificio = projeto.edificios[0]
    volta = pe._ler(glob.glob(os.path.join(pasta, "*_volta1*"))[0])[0]
    partes = {n: glob.glob(os.path.join(pasta, f"*_parte-{n}*"))[0] for n in ("principal", "enrijecido", "vtn")}
    portico = pm.resolver_volta(projeto, edificio, volta, True, pe._prontos(partes))

    def gravar(tarefas, _processos):
        with open(saida, "wb") as f:
            pickle.dump(tarefas, f, protocol=pickle.HIGHEST_PROTOCOL)
        print(len(tarefas), "blocos;", sum(len(t[0].combinacoes) for t in tarefas), "combinações")
        return []
    pb._calcular_itens = gravar
    pb.processar(projeto, edificio, portico=portico)


def texto(item) -> str:
    return "\n".join(repr(v) for v in (item.nome, item.resultado, item.armacao, item.erro_armacao, item.avisos,
                                       item.flexivel and item.flexivel.resultados, item.erro_flexivel,
                                       item.ancoragem_flexivel, item.fissuracao, item.necessidades, item.erro))


def calcular(tarefas, processos, saida=None):
    from estructo.fundacoes.blocos import processamento as pb
    with open(tarefas, "rb") as f:
        lista = pickle.load(f)
    t = time.perf_counter()
    itens = pb._calcular_itens(lista, processos)
    t = time.perf_counter() - t
    for i in itens:
        print(i.nome, hashlib.sha256(texto(i).encode()).hexdigest()[:12])
    print(f"{t:.1f} s; {hashlib.sha256(''.join(map(texto, itens)).encode()).hexdigest()[:12]}")
    if saida:
        with open(saida, "wb") as f:
            pickle.dump({i.nome: texto(i) for i in itens}, f)


NUMERO = re.compile(r"(?<![\w.])-?\d+\.\d+(?:e[+-]\d+)?|(?<![\w.])-?\d+e[+-]\d+")


def comparar(a, b):
    with open(a, "rb") as f, open(b, "rb") as g:
        ta, tb = pickle.load(f), pickle.load(g)
    assert list(ta) == list(tb)
    for nome in ta:
        if ta[nome] == tb[nome]:
            continue
        na, nb = NUMERO.findall(ta[nome]), NUMERO.findall(tb[nome])
        fora = "igual" if NUMERO.sub("#", ta[nome]) == NUMERO.sub("#", tb[nome]) else "DIFERENTE"
        dif = sorted(((abs(float(x) - float(y)) / max(abs(float(x)), abs(float(y)), 1e-6), x, y)
                      for x, y in zip(na, nb) if x != y), reverse=True)
        print(nome, "texto", fora, len(na), "números,", len(dif), "diferentes; as maiores:", dif[:3])
    print(sum(ta[n] == tb[n] for n in ta), "de", len(ta), "idênticos")


if __name__ == "__main__":
    if sys.argv[1] == "guardar":
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
        guardar(*sys.argv[2:5])
    elif sys.argv[1] == "comparar":
        comparar(*sys.argv[2:4])
    else:
        sys.path.insert(0, sys.argv[2])
        calcular(sys.argv[3], int(sys.argv[4]), *sys.argv[5:6])
