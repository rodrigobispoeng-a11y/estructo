"""Roda o ensaio do renderer (I.2, ADR-0005) e escreve o relatório.

Cada candidato × conjunto roda num processo próprio (memória medida sem sobra do anterior). Saídas:
`docs/hardware/ensaio-renderer.json` (dados brutos) e `docs/hardware/ensaio-renderer.md` (tabelas e metas).

Uso no Predator, na pasta do repositório:
    .venv\\Scripts\\python -m tools.ensaio_renderer.rodar --preferir-gpu-dedicada

`--preferir-gpu-dedicada` (só Windows): marca python.exe e QtWebEngineProcess.exe como "Alto desempenho" nas
configurações de gráficos do Windows durante o ensaio (notebook com Intel + NVIDIA) e devolve o valor
anterior no fim. Os valores anteriores ficam guardados em `~/.estructo-ensaio-gpu.json` antes de qualquer
mudança; se o ensaio for interrompido, `--restaurar-gpu` devolve tudo.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
# Revisão do código, I5 (10/12/2026): o ensaio do VTK saiu (o ADR-0005 escolheu o three.js, e o script tinha um nome
# indefinido na seleção); o resultado medido continua em docs/hardware/ensaio-renderer.md.
CANDIDATOS = {"three.js": "tools.ensaio_renderer.ensaio_three"}
CONJUNTOS = ("1k", "10k", "100k", "edificio")
METAS = {  # PLANEJAMENTO 1.2 e 14.4 (provisórias)
    "quadro_10k_ms": 1000 / 60,
    "selecao_ms": 100.0,
    "edicao_elemento_ms": 100.0,
    "edicao_pavimento_ms": 500.0,
}
CHAVE_GPU = r"Software\Microsoft\DirectX\UserGpuPreferences"
GUARDA_GPU = Path.home() / ".estructo-ensaio-gpu.json"


def _executaveis() -> list[str]:
    exes = {os.path.realpath(sys.executable), os.path.realpath(getattr(sys, "_base_executable", sys.executable))}
    try:
        import PySide6
        base = Path(PySide6.__file__).parent
        exes |= {str(p.resolve()) for p in base.rglob("QtWebEngineProcess.exe")}
    except ImportError:
        pass
    return sorted(exes)


def preferir_gpu() -> None:
    """Guarda os valores atuais no arquivo e só depois marca a NVIDIA para cada executável."""
    import winreg
    if GUARDA_GPU.exists():          # sobra de um ensaio interrompido: restaura antes de mexer de novo
        restaurar_gpu()
    chave = winreg.CreateKey(winreg.HKEY_CURRENT_USER, CHAVE_GPU)
    try:
        antigos = {}
        for exe in _executaveis():
            try:
                antigos[exe] = winreg.QueryValueEx(chave, exe)[0]
            except FileNotFoundError:
                antigos[exe] = None
        GUARDA_GPU.write_text(json.dumps(antigos, ensure_ascii=False, indent=2), encoding="utf-8")
        for exe in antigos:
            winreg.SetValueEx(chave, exe, 0, winreg.REG_SZ, "GpuPreference=2;")
    finally:
        winreg.CloseKey(chave)


def restaurar_gpu() -> None:
    import winreg
    if not GUARDA_GPU.exists():
        return
    antigos = json.loads(GUARDA_GPU.read_text(encoding="utf-8"))
    chave = winreg.CreateKey(winreg.HKEY_CURRENT_USER, CHAVE_GPU)
    try:
        for exe, valor in antigos.items():
            if valor is None:
                try:
                    winreg.DeleteValue(chave, exe)
                except FileNotFoundError:
                    pass
            else:
                winreg.SetValueEx(chave, exe, 0, winreg.REG_SZ, valor)
    finally:
        winreg.CloseKey(chave)
    GUARDA_GPU.unlink()


def _matar_arvore(proc) -> None:
    try:
        import psutil
        for filho in psutil.Process(proc.pid).children(recursive=True):
            filho.kill()
    except Exception:
        pass
    proc.kill()


def rodar_um(candidato: str, conjunto: str, pasta: Path) -> dict:
    saida = pasta / f"{candidato.replace('.', '')}-{conjunto}.json"
    saida.unlink(missing_ok=True)
    inicio = time.perf_counter()
    from tools.ensaio_renderer.medicao import AMBIENTE_SEM_ESCALA
    proc = subprocess.Popen([sys.executable, "-m", CANDIDATOS[candidato], "--conjunto", conjunto, "--saida", str(saida)],
                            cwd=RAIZ, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            env={**os.environ, **AMBIENTE_SEM_ESCALA})
    try:
        _, erro = proc.communicate(timeout=1200)
    except subprocess.TimeoutExpired:
        _matar_arvore(proc)
        proc.communicate()
        return {"candidato": candidato, "conjunto": conjunto, "falha": "passou de 20 min (travou?)"}
    if proc.returncode != 0 or not saida.exists():
        return {"candidato": candidato, "conjunto": conjunto, "falha": f"código {proc.returncode}: {(erro or '')[-600:]}"}
    r = json.loads(saida.read_text(encoding="utf-8"))
    r["candidato"] = candidato
    r["duracao_s"] = round(time.perf_counter() - inicio, 1)
    return r


def _v(r: dict, *chaves, fmt="{:.1f}"):
    x = r
    for c in chaves:
        if not isinstance(x, dict) or c not in x:
            return "—"
        x = x[c]
    if x is None:
        return "—"
    if isinstance(x, list):
        return " × ".join(str(c) for c in x)
    return fmt.format(x) if isinstance(x, (int, float)) else str(x)


def relatorio(resultados: list[dict]) -> str:
    por = {(r["candidato"], r["conjunto"]): r for r in resultados}
    colunas = [(c, k) for k in CONJUNTOS for c in CANDIDATOS]
    amb = next((r.get("ambiente") for r in resultados if r.get("ambiente")), {})
    gpus = sorted({f'{r["candidato"]}: {r.get("opengl", "?")}' for r in resultados if "opengl" in r})
    linhas = [
        "# Ensaio do renderer 3D: VTK × three.js (I.2, ADR-0005)",
        "",
        f"Gerado por `tools/ensaio_renderer/rodar.py` em {time.strftime('%d/%m/%Y %H:%M')}. "
        f"Sistema: {amb.get('sistema', '?')}, Python {amb.get('python', '?')}, processador {amb.get('processador', '?')}. "
        "Janela de 1600 × 900 px sem escala de tela (o tamanho real desenhado está na linha \"Framebuffer\"). "
        "Dados brutos em `ensaio-renderer.json`.",
        "",
        "Placa usada por candidato (texto do OpenGL/WebGL):",
        "",
        *[f"- {g}" for g in gpus],
        "",
        "Como ler: a primeira imagem conta da criação da janela (no three.js, com o Chromium, a página e a ponte) "
        "até a malha desenhada; a carga da malha é só a parte da malha. O quadro é o custo de desenhar e terminar "
        "na GPU, sem esperar a sincronia vertical. Edição, seleção e corte são medidos no Python, onde o modelador "
        "está (no three.js incluem a ida e a volta pela ponte; o tempo só do desenho fica no JSON). O VTK seleciona "
        "pelo `vtkHardwareSelector`, que redesenha a janela inteira em passes de ID; o three.js desenha só o pixel "
        "pedido (visão de 1 × 1) com a cor = elemento; as duas são a prática recomendada de cada um. A "
        "seleção é a da barra fina alvo (12,5 mm, a 8 m da câmera, com o conjunto atrás) pelo buffer de IDs, com "
        "o número de acertos em 10 (no edifício, um lance de pilar da fachada); as quatro vizinhas finas ficam a ≈ 1 px "
        "de folga, então a medida é acertar o pixel da barra no meio de outras, não separar barras distantes na tela. "
        "Conferir primeiro se os dois framebuffers têm 1600 × 900; se não, os quadros não se comparam. O corte é o primeiro quadro depois de ligar o plano.",
        "",
        "| Medida | " + " | ".join(f"{c} {k}" for c, k in colunas) + " |",
        "|---|" + "---|" * len(colunas),
    ]
    medidas = [
        ("Elementos", ("elementos",), "{:d}"),
        ("Triângulos", ("triangulos",), "{:d}"),
        ("Framebuffer (px)", ("framebuffer",), "{}"),
        ("Primeira imagem (ms)", ("primeira_imagem_ms",), "{:.0f}"),
        ("Carga da malha (ms)", ("carga_malha_ms",), "{:.0f}"),
        ("Quadro mediano (ms)", ("quadro", "mediana_ms"), "{:.1f}"),
        ("Quadro p95 (ms)", ("quadro", "p95_ms"), "{:.1f}"),
        ("Quadro p99 (ms)", ("quadro", "p99_ms"), "{:.1f}"),
        ("Edição de 1 elemento, mediana (ms)", ("edicao_elemento", "mediana_ms"), "{:.1f}"),
        ("Edição de 10 % dos elementos, mediana (ms)", ("edicao_pavimento", "mediana_ms"), "{:.1f}"),
        ("Seleção, mediana (ms)", ("selecao", "mediana_ms"), "{:.1f}"),
        ("Seleção, acertos em 10", ("selecao", "acertos"), "{:d}"),
        ("Corte, 1º quadro (ms)", ("corte_ms",), "{:.1f}"),
        ("Seleção após corte, mediana (ms)", ("selecao_apos_corte", "mediana_ms"), "{:.1f}"),
        ("Seleção após corte, acertos em 10", ("selecao_apos_corte", "acertos"), "{:d}"),
        ("RAM carregado (MB)", ("memoria_carregado", "rss_mb"), "{:.0f}"),
        ("RAM pico (MB)", ("memoria_carregado", "pico_mb"), "{:.0f}"),
        ("RAM descarregado (MB)", ("memoria_descarregado", "rss_mb"), "{:.0f}"),
        ("VRAM a mais, carregado (MB)", ("vram_mb",), "{:.0f}"),
        ("VRAM a mais, descarregado (MB)", ("vram_descarregado_mb",), "{:.0f}"),
    ]
    for rotulo, chaves, fmt in medidas:
        linhas.append(f"| {rotulo} | " + " | ".join(_v(por.get(c, {}), *chaves, fmt=fmt) for c in colunas) + " |")
    falhas = [r for r in resultados if "falha" in r]
    if falhas:
        linhas += ["", "## Falhas", ""] + [f"- {r['candidato']} {r['conjunto']}: {r['falha']}" for r in falhas]
    linhas += ["", "## Metas provisórias (PLANEJAMENTO 1.2 e 14.4)", "",
               "| Meta | " + " | ".join(CANDIDATOS) + " |", "|---|" + "---|" * len(CANDIDATOS)]

    def ok(cond):
        return "—" if cond is None else ("cumpre" if cond else "não cumpre")

    def num(r, *ch):
        x = r
        for c in ch:
            x = x.get(c) if isinstance(x, dict) else None
        return x if isinstance(x, (int, float)) else None
    for rotulo, teste in (
        ("~60 quadros/s no conjunto de 10 mil (mediana ≤ 16,7 ms)",
         lambda c: None if num(por.get((c, "10k"), {}), "quadro", "mediana_ms") is None
         else num(por[(c, "10k")], "quadro", "mediana_ms") <= METAS["quadro_10k_ms"]),
        ("Seleção ≤ 100 ms e certa, em todos os conjuntos, antes e depois do corte",
         lambda c: _todos(por, c, lambda r: all(num(r, s, "mediana_ms") is not None and num(r, s, "mediana_ms") <= 100
                                                and num(r, s, "acertos") == 10 for s in ("selecao", "selecao_apos_corte")))),
        ("Edição → 3D de 1 elemento ≤ 100 ms",
         lambda c: _todos(por, c, lambda r: (num(r, "edicao_elemento", "mediana_ms") or 1e9) <= 100)),
        ("Edição → 3D de um pavimento (10 %) ≤ 500 ms",
         lambda c: _todos(por, c, lambda r: (num(r, "edicao_pavimento", "mediana_ms") or 1e9) <= 500)),
    ):
        linhas.append(f"| {rotulo} | " + " | ".join(ok(teste(c)) for c in CANDIDATOS) + " |")
    linhas += ["", "A escolha do renderer volta ao Eng. Rodrigo com este relatório (ADR-0005).", ""]
    return "\n".join(linhas)


def _todos(por, candidato, cond):
    rs = [r for (c, _), r in por.items() if c == candidato and "falha" not in r]
    return None if not rs else all(cond(r) for r in rs)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--preferir-gpu-dedicada", action="store_true")
    p.add_argument("--restaurar-gpu", action="store_true", help="só devolve as preferências de GPU e sai")
    p.add_argument("--conjuntos", nargs="*", default=list(CONJUNTOS))
    p.add_argument("--candidatos", nargs="*", default=list(CANDIDATOS))
    p.add_argument("--destino", default=str(RAIZ / "docs" / "hardware"))
    a = p.parse_args()
    if a.restaurar_gpu:
        if sys.platform == "win32":
            restaurar_gpu()
        return
    destino = Path(a.destino)
    brutos = destino / "ensaio-renderer-brutos"
    brutos.mkdir(parents=True, exist_ok=True)
    trocar = a.preferir_gpu_dedicada and sys.platform == "win32"
    resultados = []
    try:
        if trocar:
            preferir_gpu()
        for conjunto in a.conjuntos:
            for candidato in a.candidatos:
                print(f"{candidato} {conjunto}...", flush=True)
                r = rodar_um(candidato, conjunto, brutos)
                print("   ", "falha: " + r["falha"][:200] if "falha" in r else
                      f"quadro {_v(r, 'quadro', 'mediana_ms')} ms, seleção {_v(r, 'selecao', 'acertos', fmt='{:d}')}/10",
                      flush=True)
                resultados.append(r)
    finally:
        if trocar:
            restaurar_gpu()
    (destino / "ensaio-renderer.json").write_text(json.dumps(resultados, ensure_ascii=False, indent=2), encoding="utf-8")
    (destino / "ensaio-renderer.md").write_text(relatorio(resultados), encoding="utf-8")
    print(destino / "ensaio-renderer.md")


if __name__ == "__main__":
    main()
