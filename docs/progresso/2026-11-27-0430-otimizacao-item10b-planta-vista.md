## 27/11/2026 04h30 — Revisão de otimização, item 10b: planta em módulos

**O que mudou.** `estructo_ui/planta/vista.py` caiu de 5 545 para 566 linhas. O topo do arquivo (constantes,
auxiliares de desenho e os itens `_ItemTraco`, `_ItemFigura`, `_Canvas`) foi para `planta/comum.py`, e sete seções da
`VistaPlanta` viraram mixins, herdados pela vista antes do `VistaDesenho2D`:

| Módulo | Mixin | Seção | Linhas |
|---|---|---|---|
| `comum.py` | — | constantes, auxiliares e itens gráficos (reexportados por `vista`) | 514 |
| `desenho.py` | `DesenhoPlantaMixin` | carga e desenho da planta, hachuras | 1 355 |
| `selecao.py` | `SelecaoGripsMixin` | seleção, menu do botão direito, grips, marcadores da consistência | 777 |
| `cursor.py` | `CursorSnapsMixin` | cursor, snaps, cliques e brilho de pré-seleção | 1 072 |
| `lancamento.py` | `LancamentoDesenhosMixin` | lançamento, mover/copiar, desenhos gravados | 351 |
| `cargas.py` | `CargasPlantaMixin` | cargas na planta | 342 |
| `temporarias.py` | `LinhasTemporariasMixin` | linha temporária e espelhar | 289 |
| `enchimentos.py` | `EnchimentosMixin` | enchimentos das lajes | 525 |

Ficaram na `VistaPlanta`: os sinais Qt (precisam estar na classe QObject), o `__init__` e o início da classe,
Enquadrar, a prévia da IA, a caixa de seleção e `fundo_pintado` (usa `CORES`, que o `test_grade_tema_escuro` troca no
módulo `vista`).

A divisão é mecânica, feita por script: os 278 membros da classe e os 60 comandos do nível de módulo são idênticos
antes e depois, conferidos pela AST. Os mixins entram na ordem inversa da fonte, para que o membro repetido
(`_pavimento_ativo_obj`, definido duas vezes) continue resolvido pela definição de baixo, como no corpo da classe.

**Por que agora.** O 10b esperava o #568, que mexia na planta. O #568 ficou para trás: a linha elástica do erro até
o cursor entrou na main pelo #579 (23/11), e o ramo dele já não mescla. Recomendo fechá-lo.

**Testes.** Os 134 arquivos de teste que usam a planta ou a janela principal: 1 226 testes passam (os 4 do processamento
global rodados à parte; juntos, um processo do xdist travou no fork com linhas de execução do Qt, só no Linux da nuvem).

**Pendências.** O #624 (pilar inclinado) mexe em 32 linhas da `vista.py`: quem mesclar por último leva as linhas
para o módulo da seção.
