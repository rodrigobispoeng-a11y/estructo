"""GD.32 (24/12/2026): monta neste processo só as folhas de fôrmas dos pavimentos pedidos, como a 1ª vez do «Gerar
detalhamento», para medir ou perfilar (py-spy) uma planta demorada em segundos, sem gerar as outras. Escreve o tempo de cada tarefa e
a impressão digital das diferenças dela (para comparar duas versões do programa: PYTHONHASHSEED=0 e a mesma obra).
Uso: SO=GARAGEM,FUND python tools/bench/montar_uma_folha_de_formas.py <raiz do repo> <arq.estr>"""
import hashlib
import os
import re
import sys
import time


def _retrato(objeto) -> str:
    """O objeto por extenso; o DXF guardado, lido de novo, pela assinatura das entidades, e sem a marca do código."""
    from estructo.desenho import planta_folha as plf
    dados = dict(vars(objeto))
    if "dxf" in (dados.get("aplicacao") or {}):
        dados["aplicacao"] = {k: v for k, v in dados["aplicacao"].items() if k not in ("dxf", "entrada")}
        dados["aplicacao"]["assinatura"] = plf._assinatura(plf.dxf_do_texto(objeto.aplicacao["dxf"]))
    return "\n  ".join(f"{k}={v!r}" for k, v in sorted(dados.items()))


def impressao(prontas) -> str:
    """O que as folhas montadas criam, apagam e mudam, sem os identificadores sorteados. TEXTO=arquivo: por extenso."""
    partes = []
    for m in prontas:
        partes.append(repr(sorted((k, repr(v)) for k, v in m.campos.items())))
        partes.append(repr((m.resumo, m.nao_couberam)))
        for d in m.diferencas:
            partes += [f"{e.tipo} {e.indice} {_retrato(e.objeto)}" for e in (*d.criados, *d.apagados)]
            partes += [f"{e.tipo} {e.antes!r} {e.depois!r}" for e in d.alterados]
    vistos: dict[str, str] = {}
    texto = re.sub(r"\b[0-9a-f]{32}\b|\b[0-9a-f]{8}-[0-9a-f-]{27}\b|\b[0-9a-f]{12}\b",
                   lambda a: vistos.setdefault(a[0], f"id{len(vistos)}"), "\n".join(partes))
    if os.environ.get("TEXTO"):
        with open(os.environ["TEXTO"], "w", encoding="utf-8") as f:
            f.write(texto)
    return hashlib.sha256(texto.encode()).hexdigest()[:16]


if __name__ == "__main__":
    raiz, entrada = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from estructo.desenho import folha as fl
    from estructo.desenho import formas_em_processos as fp
    from estructo.modelo import arquivo as arq
    from estructo_ui.janelas import gerar_detalhamento as gd
    from tools import emitir_obra as eo
    p = arq.abrir(entrada)
    e = p.edificios[0]
    folhas_fora = {f.id for f in e.folhas if f.conteudo in ("Formas", "Cortes")}
    docs_fora = {v.documento_id for v in e.vistas_folha if v.folha_id in folhas_fora}
    e.vistas_folha[:] = [v for v in e.vistas_folha if v.folha_id not in folhas_fora]
    e.documentos[:] = [d for d in e.documentos if d.id not in docs_fora]
    e.folhas[:] = [f for f in e.folhas if f.id not in folhas_fora]
    pedidos = [x.upper() for x in os.environ.get("SO", "").split(",") if x]

    def executar(edificio, tarefas, planta, corte, criterios, passo, processos) -> None:
        with fl.memoria():
            for t in tarefas:
                if t.corte is None and any(x in n.upper() for x in pedidos for n in t.nomes):
                    inicio, cpu = time.perf_counter(), time.process_time()
                    prontas = fp._montar_folhas(edificio, t.folhas, planta, corte, criterios)
                    print(f"{time.perf_counter() - inicio:6.2f} s  cpu {time.process_time() - cpu:6.2f}  "
                          f"{impressao(prontas)}  {' + '.join(t.nomes)}", flush=True)
        os._exit(0)

    fp._executar = executar
    j = eo.janela_sem_dialogos(p, e)

    def aceitar(self):
        for k, c in self.caixas.items():
            c.setChecked(k in ("formas", "cortes"))
        return True
    gd.JanelaGerarDetalhamento.exec = aceitar
    type(j)._processos_da_emissao = lambda self: 2      # montado pelo caminho dos processos, sem abrir nenhum
    j.gerar_detalhamento()
