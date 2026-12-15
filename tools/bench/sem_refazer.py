"""Quem ainda resolve a grelha ou o pórtico de novo depois do global, sem mudança no modelo (RR.12, 15/12/2026).

Pedido do Eng. Rodrigo (15/12 04h02 UTC): «verifique os casos em que ainda seja pedido atualização de grelha,
esforços, etc, mesmo com processamento global feito e esforços atualizados, sem mudanças no modelador».

Roteiro: abre a obra, roda o global com detalhamento, consulta tudo o que as janelas de resultado pedem (pórtico do
visualizador de esforços, da planta de cargas e da estabilidade; grelha de cada pavimento), roda o «Gerar
detalhamento» (sem o render), consulta de novo, roda um 2º global, grava, reabre noutra janela (como abrir o arquivo
de novo, sem o que ficou na memória da sessão) e consulta e processa outra vez. Conta cada `resolver_grelha` e
`portico_resolvido` e anota de onde veio.

    PYTHONHASHSEED=0 QT_QPA_PLATFORM=offscreen ESTRUCTO_MEMORIA_LANCES=<vazia> ESTRUCTO_MEMORIA_GLOBAL=<vazia> \\
        python tools/bench/sem_refazer.py <raiz do repo> <obra.estr> <saída>

Grava <saída>/sem_refazer.json. As obras ficam fora do repositório."""
import json
import os
import sys
import time
import traceback

if __name__ == "__main__":
    raiz, obra, saida = sys.argv[1:4]
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    os.makedirs(saida, exist_ok=True)
    import multiprocessing
    multiprocessing.set_start_method("spawn", force=True)
    from estructo import execucao_global as eg
    from estructo import processamento as pr
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.desenho import etapas_detalhamento as ed
    from estructo.modelo import arquivo as arq
    from estructo.vigas import processamento as vp
    from estructo_ui import resultado_do_global as rg
    from tools import emitir_obra as eo

    ed.renderizar_perspectivas = lambda *a, **k: 0
    chamadas = []
    fase = ["abrir"]

    def espiao(mod, nome):
        orig = getattr(mod, nome)

        def f(*a, **k):
            pilha = [f"{q.filename.rsplit('/', 1)[-1]}:{q.lineno} {q.name}" for q in traceback.extract_stack()[-8:-1]
                     if "/estructo" in q.filename]
            t = time.perf_counter()
            try:
                return orig(*a, **k)
            finally:
                chamadas.append({"fase": fase[0], "funcao": nome, "s": round(time.perf_counter() - t, 2),
                                 "pilha": pilha})
        setattr(mod, nome, f)
    espiao(vp, "resolver_grelha")
    espiao(pm, "portico_resolvido")
    tempos = {}

    def etapa(nome, f):
        fase[0] = nome
        t = time.perf_counter()
        try:
            f()
        except Exception:                # noqa: BLE001
            tempos[nome + ".erro"] = traceback.format_exc()[-800:]
        tempos[nome] = round(time.perf_counter() - t, 2)
        n = sum(1 for c in chamadas if c["fase"] == nome)
        print(f"{nome}: {tempos[nome]} s, {n} resolução(ões)", flush=True)

    def consultas(j, projeto, edificio, rotulo):
        etapa(rotulo + ".esforcos", lambda: eg.portico_para_consulta(projeto, edificio, "visualizador"))
        etapa(rotulo + ".planta_cargas", lambda: eg.portico_completo(projeto, edificio, "planta de cargas"))
        etapa(rotulo + ".estabilidade", lambda: eg.portico_transferido(projeto, edificio))

        def grelhas():
            for pav in edificio.pavimentos:
                if rg.grelha_do_global(projeto, edificio, pav.id, j) is None and pav.vigas:
                    chamadas.append({"fase": fase[0], "funcao": "grelha_do_global=None", "s": 0, "pilha": [pav.nome]})
        etapa(rotulo + ".grelhas", grelhas)

    projeto = arq.abrir(obra)
    edificio = projeto.edificios[0]
    j = eo.janela_sem_dialogos(projeto, edificio)
    grupos = tuple(g[0] for g in pr.GRUPOS)
    etapa("global1", lambda: j.processar_global(grupos, edificio=edificio, detalhar=True))
    consultas(j, projeto, edificio, "sessao")
    etapa("gerar", lambda: j.gerar_detalhamento())
    consultas(j, projeto, edificio, "depois_gerar")
    etapa("global2", lambda: j.processar_global(grupos, edificio=edificio, detalhar=True))
    gravado = os.path.join(saida, "obra-reaberta.estr")
    arq.salvar(projeto, gravado)

    eg.esquecer_porticos()               # reabrir: nada da sessão anterior na memória
    projeto2 = arq.abrir(gravado)
    edificio2 = projeto2.edificios[0]
    j2 = eo.janela_sem_dialogos(projeto2, edificio2)
    j.hide()                             # close() pergunta se descarta as alterações
    consultas(j2, projeto2, edificio2, "reaberta")
    etapa("global3_reaberta", lambda: j2.processar_global(grupos, edificio=edificio2, detalhar=True))
    json.dump({"tempos": tempos, "chamadas": chamadas}, open(os.path.join(saida, "sem_refazer.json"), "w"),
              indent=1, ensure_ascii=False)
    os._exit(0)
