## 24/11/2026 06h00 — Revisão de otimização, item 10a: janela principal em módulos

**O que mudou.** `estructo_ui/janela_principal.py` caiu de 10 328 para 5 317 linhas. Cinco seções da
`JanelaPrincipal` viraram mixins em `estructo_ui/principal/`, herdados pela janela antes do `QMainWindow`:

| Módulo | Mixin | Seção | Linhas |
|---|---|---|---|
| `referencias.py` | `ReferenciasExternasMixin` | referências externas ligadas ao DXF (P.17g) | 434 |
| `edicao.py` | `EdicaoPlantaMixin` | mover, copiar e colar (J.2d) | 1 343 |
| `detalhes_tipicos.py` | `DetalhesTipicosMixin` | detalhes típicos (J.20) | 940 |
| `tela_inicial.py` | `TelaInicialMixin` | tela inicial: pasta, vista e editores | 1 113 |
| `processamento.py` | `ProcessamentoMixin` | processamento global e o que vem depois, até «comportamento» | 1 092 |

Constantes e auxiliares usados por mais de um módulo foram para `principal/comum.py`, e `janela_principal` os
reexporta: `FORMAS_DESENHO`, `ANOTACOES_DESENHO`, `CargaInternaPlanta`, `PREFIXO_DESENHO` e outros.

A divisão é mecânica, feita por script: o texto dos 564 membros da classe é idêntico antes e depois, conferido membro
a membro pela AST. A seção «comportamento», onde o #568 mexe, ficou na janela.

**Testes.** Os 108 arquivos de teste que usam a janela principal passam. A janela abre com o edifício-modelo de
23/11 (captura `docs/capturas/otimizacao-item10-janela.png`).

**Pendências.**

- 10b: dividir `planta/vista.py` depois do #568, que mexe nela.
- As outras seções da janela (lançamento, desfazer por pavimento, tabelas, cargas) podem sair do mesmo jeito em
  PRs seguintes.
