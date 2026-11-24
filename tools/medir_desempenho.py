"""Medida de desempenho da planta, do processamento global e da emissão (revisão de otimização, item 7; 24/11/2026).

Mede, no mesmo projeto e na mesma máquina, o que o Eng. Rodrigo sente no uso:
1. abrir o arquivo .estr;
2. planta: `VistaPlanta.carregar` de cada pavimento (montagem da cena) e `aplicar` sem mudança (redesenho);
3. processamento global «Esforços e armaduras» com detalhamento (`execucao_global.executar`), a duração de cada passo,
   com os processos de trabalho de `processos_disponiveis()` (ou `--processos N`);
4. emissão de todas as folhas do edifício em DXF e PDF (`desenho.emitir.emitir`), numa pasta temporária.

Uso (no Predator, na pasta do repositório, sem QT_QPA_PLATFORM):
    .venv\\Scripts\\python tools\\medir_desempenho.py [arquivo.estr] [--processos N] [--sem-global] [--sem-emissao]
Sem arquivo, monta o edifício-modelo do `tools/exemplo_3d` (sem folhas: a emissão fica de fora). Grava o resultado em
`medidas-desempenho-<máquina>-<data>.json` ao lado do arquivo (ou na pasta atual) e imprime a tabela.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _maquina() -> dict:
    return {"nome": platform.node(), "sistema": platform.platform(), "python": platform.python_version(),
            "processadores": os.cpu_count()}


def _log(texto: str) -> None:
    """Andamento na tela durante a medida (o global leva minutos; sem isso o terminal fica mudo)."""
    print(f"[{time.strftime('%H:%M:%S')}] {texto}", flush=True)


def relator_do_global(escrever=_log, intervalo_s: float = 15.0, relogio=time.monotonic):
    """`aviso` para `execucao_global.executar`: escreve quando o passo muda, quando termina e, dentro do passo,
    no máximo a cada `intervalo_s` segundos (feitos/total)."""
    estado = {"passo": None, "ultimo": -1e9}

    def aviso(a) -> None:
        agora = relogio()
        novo = a.passo != estado["passo"]
        fim = a.estado != "rodando"
        if not (novo or fim or agora - estado["ultimo"] >= intervalo_s):
            return
        estado["passo"], estado["ultimo"] = a.passo, agora
        conta = f" {a.feitos}/{a.total}" if a.total else ""
        escrever(f"global: {a.passo}{conta} {a.texto} ({a.estado})".rstrip())
    return aviso


def medir(caminho: str | None, processos: int | None = None, com_global: bool = True,
          com_emissao: bool = True) -> dict:
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])

    from estructo import execucao_global as eg
    from estructo import processamento as prc
    from estructo.modelo import arquivo

    medidas: dict = {"maquina": _maquina(), "arquivo": caminho or "tools/exemplo_3d.projeto_exemplo()"}
    _log(f"abrindo {caminho or 'o edifício-modelo'}")
    t = time.perf_counter()
    if caminho:
        projeto = arquivo.abrir(caminho)
    else:
        from tools.exemplo_3d import projeto_exemplo
        projeto = projeto_exemplo()
    medidas["abrir_s"] = time.perf_counter() - t
    ed = projeto.edificios[0]
    medidas["edificio"] = {"pavimentos": len(ed.pavimentos), "pilares": len(ed.pilares),
                           "vigas": sum(len(p.vigas) for p in ed.pavimentos),
                           "lajes": sum(len(getattr(p, "lajes", []) or []) for p in ed.pavimentos),
                           "folhas": len(getattr(ed, "folhas", []) or [])}

    # 2. planta
    from estructo_ui.planta.vista import VistaPlanta
    vista = VistaPlanta()
    vista.resize(1600, 900)
    vista.show()
    planta = []
    for pav in ed.pavimentos:
        _log(f"planta: {pav.nome}")
        t = time.perf_counter()
        vista.carregar(ed, pav.id)
        app.processEvents()
        carregar = time.perf_counter() - t
        t = time.perf_counter()
        vista.aplicar()
        app.processEvents()
        planta.append({"pavimento": pav.nome, "carregar_s": carregar, "aplicar_s": time.perf_counter() - t,
                       "itens": len(vista.cena.items())})
    medidas["planta"] = planta

    # 3. global
    if com_global:
        n = processos or eg.processos_disponiveis()
        _log(f"processamento global com {n} processos (leva minutos)")
        t = time.perf_counter()
        r = eg.executar(projeto, ed, prc.ESFORCOS_E_ARMADURAS, aviso=relator_do_global(), processos=n, detalhar=True)
        medidas["global"] = {"processos": n, "total_s": time.perf_counter() - t,
                             "passos_s": {k: float(v) for k, v in r.duracao.items()},
                             "erros": {k: str(v)[:200] for k, v in r.erros.items()},
                             "documentos": len(r.detalhes or [])}

    # 4. emissão
    folhas = list(getattr(ed, "folhas", []) or [])
    if com_emissao and folhas:
        from estructo.desenho import config_dwg as cdw
        from estructo.desenho import emitir as emt
        from estructo.desenho import esquema_plotagem as ep
        from estructo_ui.planta import exportar_dxf as ex

        def gravar_planta(pavimento_id, caminho_dxf):
            v = VistaPlanta()
            v.carregar(ed, pavimento_id)
            try:
                config = cdw.do_edificio(ed.config_dwg, ep.do_edificio(ed.esquema_plotagem))
            except (ep.EsquemaInvalido, cdw.ConfigDwgInvalida):
                config = cdw.padrao()
            ex.exportar_planta_formas(v, caminho_dxf, config, None)
            return v.escala_vista

        with tempfile.TemporaryDirectory() as pasta:
            _log(f"emissão de {len(folhas)} folhas")
            t = time.perf_counter()
            re = emt.emitir(projeto, ed, [f.id for f in folhas], pasta, "24/11/2026", gravar_planta=gravar_planta)
            medidas["emissao"] = {"folhas": len(folhas), "total_s": time.perf_counter() - t,
                                  "arquivos": len(re.arquivos), "avisos": len(re.avisos)}
    return medidas


def tabela(m: dict) -> str:
    linhas = [f"Máquina: {m['maquina']['nome']} ({m['maquina']['processadores']} processadores lógicos)",
              f"Edifício: {m['edificio']}", f"Abrir: {m['abrir_s']:.2f} s"]
    for p in m["planta"]:
        linhas.append(f"Planta {p['pavimento']}: carregar {p['carregar_s']:.2f} s, redesenho {p['aplicar_s']:.3f} s "
                      f"({p['itens']} itens)")
    if "global" in m:
        g = m["global"]
        linhas.append(f"Global ({g['processos']} processos): {g['total_s']:.1f} s, {g['documentos']} documentos")
        for k, v in sorted(g["passos_s"].items(), key=lambda kv: -kv[1]):
            linhas.append(f"  {k}: {v:.1f} s")
        for k, v in g["erros"].items():
            linhas.append(f"  ERRO {k}: {v}")
    if "emissao" in m:
        e = m["emissao"]
        linhas.append(f"Emissão: {e['folhas']} folhas, {e['arquivos']} arquivos em {e['total_s']:.1f} s")
    return "\n".join(linhas)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("arquivo", nargs="?")
    ap.add_argument("--processos", type=int)
    ap.add_argument("--sem-global", action="store_true")
    ap.add_argument("--sem-emissao", action="store_true")
    a = ap.parse_args(argv)
    m = medir(a.arquivo, a.processos, not a.sem_global, not a.sem_emissao)
    destino = Path(a.arquivo).parent if a.arquivo else Path.cwd()
    nome = destino / f"medidas-desempenho-{m['maquina']['nome']}-{time.strftime('%Y%m%d-%H%M')}.json"
    nome.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    print(tabela(m))
    print(f"Gravado: {nome}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
