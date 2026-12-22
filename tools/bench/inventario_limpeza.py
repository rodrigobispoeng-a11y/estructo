"""LE.1: inventário do que o processamento e o «Gerar detalhamento» deixam no projeto, e do que sobra depois do
«Limpar edifício» com todas as categorias marcadas.

inventario_limpeza.py <raiz do repo> <projeto .estr> <pasta de trabalho> [--emitir]

Copia o projeto para a pasta de trabalho, abre a janela sem diálogos (`tools.emitir_obra.janela_sem_dialogos`), tira o
retrato do modelo lançado (as linhas do arquivo, `arquivo._linhas`), roda o global com o detalhamento e o «Gerar
detalhamento» (todas as categorias), salva, e mostra: o que mudou no modelo, os arquivos novos ao lado do projeto e os
resultados guardados na sessão. Depois limpa o edifício com todas as categorias e mostra o que ainda difere do retrato
inicial (o que a limpeza esqueceu). Rodar com QT_QPA_PLATFORM=offscreen."""
import json
import os
import shutil
import sys
import time

SESSAO = ("resultado_global", "assinaturas_global", "processamentos_vigas", "processamentos_pilares",
          "processamentos_sapatas", "processamentos_blocos", "relatorios_estabilidade", "_calculos_muro",
          "_calculos_cortina", "_calculos_sapata", "_resultados_salvos", "janela_relatorio_global")


def retrato(projeto):
    from estructo.modelo import arquivo as arq
    linhas = arq._linhas(projeto, None)
    saida = {}
    for tabela, itens in linhas.items():
        for chave, valores in itens.items():
            texto = valores[-1]
            if tabela in ("projeto", "edificios"):
                for k, v in json.loads(texto).items():
                    saida[(tabela, chave, k)] = json.dumps(v, sort_keys=True)
            else:
                saida[(tabela, chave)] = texto
    return saida


def diferencas(antes, depois):
    linhas = []
    for k in sorted(set(antes) | set(depois), key=str):
        a, d = antes.get(k), depois.get(k)
        if a != d:
            estado = "novo" if a is None else "apagado" if d is None else "mudou"
            tamanho = len(d or "") - len(a or "")
            linhas.append(f"  {estado:8s} {k[0]}:{k[-1] if len(k) == 3 else k[1]}  ({tamanho:+d} caracteres)")
    return linhas


def arquivos(pasta):
    return {os.path.relpath(os.path.join(r, n), pasta) for r, _d, ns in os.walk(pasta) for n in ns}


def sessao(j, e):
    saida = []
    for nome in SESSAO:
        v = getattr(j, nome, None)
        if isinstance(v, dict):
            ids = {e.id} | {p.id for p in e.pavimentos}
            chaves = [k for k in v if k in ids] or ([k for k in (v.get("edificios") or {}) if k == e.id]
                                                   if nome == "_resultados_salvos" else [])
            if chaves:
                saida.append(f"  {nome}: {len(chaves)} chave(s) do edifício")
            elif v and nome in ("_calculos_muro", "_calculos_cortina", "_calculos_sapata"):
                saida.append(f"  {nome}: {len(v)} elemento(s)")
        elif isinstance(v, tuple) and v and v[0] == e.id:
            saida.append(f"  {nome}: do edifício")
        elif v is not None and not isinstance(v, (dict, tuple)):
            saida.append(f"  {nome}: {type(v).__name__}")
    return saida


if __name__ == "__main__":
    raiz, estr, trabalho = sys.argv[1:4]
    emitir = "--emitir" in sys.argv
    sys.path.insert(0, raiz)
    os.chdir(raiz)
    os.makedirs(trabalho, exist_ok=True)
    caminho = os.path.join(trabalho, "obra.estr")
    shutil.copyfile(estr, caminho)
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo import limpeza as lp
    from estructo import processamento as pr
    from estructo.modelo import arquivo as arq
    from tools import emitir_obra as eo
    projeto = arq.abrir(caminho)
    e = projeto.edificios[0]
    j = eo.janela_sem_dialogos(projeto, e)
    j.definir_projeto(projeto, caminho)
    j._edificio_de_trabalho = lambda: e
    j._edificio_selecionado = lambda: e
    inicio, disco0 = retrato(projeto), arquivos(trabalho)
    print(f"modelo: {len(e.pavimentos)} pavimento(s), {len(e.documentos)} documento(s), {len(e.folhas)} folha(s)")
    t = time.perf_counter()
    j.processar_global(tuple(g[0] for g in pr.GRUPOS), edificio=e, detalhar=True)
    print("global", round(time.perf_counter() - t, 1), "s", flush=True)
    t = time.perf_counter()
    j.gerar_detalhamento()
    print("gerar", round(time.perf_counter() - t, 1), "s", flush=True)
    if emitir:
        pasta = os.path.join(trabalho, "emitidas")
        os.makedirs(pasta, exist_ok=True)
        j.emitir_folhas(pasta, [f.id for f in e.folhas], ["pdf"], edificio=e)
    j.salvar_projeto() if hasattr(j, "salvar_projeto") else arq.salvar(projeto, caminho)
    print(f"\nDEPOIS DO PROCESSAMENTO E DO GERAR: {len(e.documentos)} documento(s), {len(e.folhas)} folha(s), "
          f"{len(e.vistas_folha)} vista(s)")
    print("tipos de documento:", sorted({(d.tipo, bool(d.aplicacao)) for d in e.documentos}))
    print("modelo mudou em:")
    print("\n".join(diferencas(inicio, retrato(projeto))))
    print("arquivos novos:", sorted(arquivos(trabalho) - disco0))
    print("sessão:")
    print("\n".join(sessao(j, e)))
    resumo = j.limpar_edificio(categorias=lp.CATEGORIAS, edificio=e)
    print("\nLIMPEZA:", resumo)
    print(f"sobrou: {len(e.documentos)} documento(s) {sorted({d.tipo for d in e.documentos})}, "
          f"{len(e.folhas)} folha(s), {len(e.vistas_folha)} vista(s)")
    print("modelo ainda difere do inicial em:")
    print("\n".join(diferencas(inicio, retrato(projeto))))
    print("arquivos que sobraram:", sorted(arquivos(trabalho) - disco0 - {"obra.estr"}))
    print("sessão que sobrou:")
    print("\n".join(sessao(j, e)))
    print("navegador processado:", j._processado(("edificio", e.id)))
