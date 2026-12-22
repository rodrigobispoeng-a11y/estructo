## 20/12/2026 — JA.11: Central de critérios sem travar enquanto os cartões entram

Medido na main 8066625 (OBRA-7, nuvem, xvfb, `tools/bench/medir_cartoes_central.py`, com o congelamento do `app.py`):
depois de abrir, os 30 cartões que faltavam entravam um por volta da tela e cada um refazia o layout do conteúdo
inteiro: ~4,3 s com 32 voltas de 50–260 ms em que a tela não respondia (ao clicar num cartão logo depois de abrir).

- `PainelCartoes`: só monta cartão enquanto o fim do que já existe está a menos de uma altura da área visível abaixo
  dela; a rolagem (e o redimensionar) pede os seguintes, até 40 linhas por volta (o layout é refeito uma vez).
  Os que ninguém rola para ver não são montados. Ler `linhas` continua montando todos.
- Editar um critério no cartão não monta mais os que faltam (`linha_montada` no lugar de `linhas`).
- O filtro do viewport sai depois da 1ª pintura.

Medidas (3 vezes cada): aberta e parada 1,5 s, 32 voltas acima de 50 ms → nenhuma (maior 19–41 ms); rolando uma
página a cada 80 ms até o fim, 37 → 24 voltas acima de 50 ms (maior ~280 ms; com todos já montados a rolagem sozinha
tem 2). A barra de rolagem cresce enquanto se rola até o fim.
Testes: `test_criterios_cartoes_ja11.py` (novo) e `test_rr11_abrir_janelas.py` (janela alta para caber todos).
