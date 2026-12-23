"""Frente EM: «Gerar detalhamento» sem a etapa Protensão (e sem otimizar os textos das lajes) sobre o processado
salvo; grava <saída>. SEM_PLANTAS=1 tira antes as folhas de fôrmas e de cortes (como na 1ª vez), para medir a 1ª emissão depois
do gerar. SO_FORMAS=1: só as fôrmas e os cortes (GD.23); UM_PROCESSO=1: as folhas de fôrmas uma de cada vez. Uso: python tools/bench/gerar_sem_protensao.py <raiz do repo> <arq.estr> <saída.estr>"""
import sys, os, time
if __name__ == "__main__":
    raiz, entrada, saida = sys.argv[1:4]
    sys.path.insert(0, raiz); os.chdir(raiz)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    import multiprocessing; multiprocessing.set_start_method("spawn", force=True)
    from tools import emitir_obra as eo
    from estructo.modelo import arquivo as arq
    from estructo_ui.janelas import gerar_detalhamento as gd
    p = arq.abrir(entrada); e = p.edificios[0]
    if os.environ.get("SEM_PLANTAS"):       # as plantas de fôrmas refeitas pelo gerar (como na 1ª vez)
        crus = list(e.documentos)
        folhas_fora = {f.id for f in e.folhas if f.conteudo in ("Formas", "Cortes")}
        fora = {v.documento_id for v in e.vistas_folha if v.folha_id in folhas_fora}
        e.vistas_folha[:] = [v for v in e.vistas_folha if v.folha_id not in folhas_fora]
        e.documentos[:] = [d for d in crus if d.id not in fora]
        e.folhas[:] = [f for f in e.folhas if f.id not in folhas_fora]
        print("plantas tiradas", len(fora), flush=True)
    j = eo.janela_sem_dialogos(p, e)
    def aceitar(self):
        for k, c in self.caixas.items():
            c.setChecked(k in ("formas", "cortes") if os.environ.get("SO_FORMAS") else "prot" not in str(k).lower())
        return True
    gd.JanelaGerarDetalhamento.exec = aceitar
    j.otimizar_textos_lajes = lambda *a, **k: None      # PG.34 fica para a emissão medir sem ele
    if os.environ.get("UM_PROCESSO"):
        type(j)._processos_da_emissao = lambda self: 1
    t = time.perf_counter(); r = j.gerar_detalhamento()
    print("gerar", round(time.perf_counter() - t), list(r.resumo) if r else None, flush=True)
    arq.salvar(p, saida); print("salvo", flush=True)
    os._exit(0)
