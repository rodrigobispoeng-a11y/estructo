# Estructo

Aplicativo desktop para modelagem, análise, dimensionamento e detalhamento de edifícios de concreto armado e protendido. Autor: Eng. Rodrigo de Almeida Bispo.

O planejamento vigente está em [`docs/PLANEJAMENTO.md`](docs/PLANEJAMENTO.md) (documento único). As versões anteriores e a análise crítica que levou à v0.5 estão em [`docs/historico/`](docs/historico/).

Estado: planejamento concluído; implementação começando pela interface (ver `docs/ROADMAP.md`).

## Como os agentes trabalham

Os agentes de IA rodam no PC do Eng. Rodrigo com o Claude Code, uma iteração do roadmap por vez:

1. Clonar este repositório (sugestão: `D:\OneDrive\PROJETOS\.PROGRAMAÇÃO\Estructo`).
2. Abrir o PowerShell na pasta e rodar `powershell -ExecutionPolicy Bypass -File .\rodar-agente.ps1 -Max 20`.
3. Cada iteração pega o primeiro item `[ ]` do `docs/ROADMAP.md`, delega ao especialista
   (`.claude/agents/`), passa pelo revisor, registra em `docs/PROGRESSO.md` e faz commit local.
4. O script **para sozinho** quando chega a um ponto de validação humana (`AGUARDA VALIDAÇÃO`),
   depois de 3 falhas seguidas ou ao fim do limite de iterações.
5. Para liberar uma validação: registrar a decisão em `docs/PROGRESSO.md`
   (`VALIDADO por Eng. Rodrigo em <data>: ...`), marcar o item `[x]` e rodar o script de novo.
6. Os agentes não fazem push; publicar no GitHub é decisão do Eng. Rodrigo.

Licença: proprietária, uso comercial (ver `LICENSE`). Decisão de 07/11/2026; antes era GPL-3.0.
