## 28/11/2026 — IU.4 Central de critérios legível

Thread «Melhorar interface e usabilidade» (levantamento item 6, captura U3).

O que mudou (`estructo_ui/janelas/criterios.py`):
- A coluna «Critério» fica limitada a 380 px (nome cortado com reticências, o nome inteiro na dica ⓘ); valor, padrão,
  faixa, item e sobrescritas a 140 px. O «Valor efetivo» aparece logo ao lado do nome, sem rolar.
- A árvore de categorias abre na largura dos nomes (sem «Modelagem e análise (…»).
- O quadro de sobrescritas tem altura máxima de 150 px e não estica: a lista dos critérios fica com o espaço.
  Título curto («Sobrescritas de <critério> — etapas: …»); o que o critério muda vai na dica do quadro.
- Janela abre em 1280 × 760.

Teste: `test_iu4_valor_visivel_e_nomes_da_arvore_inteiros` (tests/test_janela_criterios.py); testes da Central e dos
critérios por elemento: 117 passaram. Suíte completa não rodada (PR em rascunho, aguarda ok visual).

Captura: /mnt/project-files/estructo/usabilidade-28-11/IU4-central-criterios-depois.png (antes: U3).

Pendências: nenhuma.
