## 22/12/2026 — G14V.14: relatórios no Viewer 3D

**Item:** G14V.14 (docs/roadmap/22-g.md), thread «Criar plano de corte no Viewer 3D», empilhado no G.2c1 e no R.8 (#1975).

**O que mudou.**
- Viewer: aba «Relatórios» com a lista, o PDF na tela, «Abrir em outra aba» e «Baixar PDF». Sem relatório, a aba não
  aparece. Publicado com senha, os PDF vão com as pranchas e só saem com a senha da obra (o site não mudou).
- «Gerar viewer»: grupo «Relatórios» com o resumo estrutural e o relatório geral de vigas (todos os pavimentos num PDF),
  marcados quando há processamento nesta sessão. A estabilidade e as flechas que faltam são calculadas antes.
- `estructo_ui/relatorios_viewer.py` grava os PDF em «Relatorios», ao lado do viewer. O cliente sai só pelo nome.

**Prova.** `tests/test_viewer_relatorios_22_12.py`. Do global ao HTML com o edifício-exemplo
(`tools/bench/capturar_viewer_relatorios.py`): global 43 s, viewer com os dois relatórios 44 s, 1,1 MB. Aba, download e
senha (certa e errada) conferidos no Chromium contra um servidor de teste.

**Pendências.** Alguns celulares não mostram PDF dentro da página: ali valem os dois botões. Ok visual do Eng. Rodrigo.
