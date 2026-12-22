## 13/12/2026 — EM.12 Emissão sem montar o carimbo a cada folha

Pedido do Eng. Rodrigo (13/12, «Pode fazer»): o item 10 do 3º ranking de desempenho (emissão: carimbo 20 %).

O que mudou:
- `template_escritorio._carimbo_guardado`: o `carimbo()` (recorte do template, logotipo em degradê, aperto dos textos,
  QR da localização) montado uma vez por template (o `_CACHE` já se limpa quando o arquivo muda) e link da
  localização; `inserir_carimbo_no_dxf` só importa dele para o bloco da folha (não o altera).
- `emitir_folhas`: a preparação das folhas em segundo plano (EM.9) para no começo da emissão, não recomeça no meio (as
  plantas refeitas pediam outra passada) e é pedida de novo no fim. As duas disputavam o interpretador.

Resultado (OBRA-3, nuvem, xvfb, 36 folhas em DXF e PDF): 63 s com a preparação rodando (52 s sem ela) → 42 s; carimbo
11,3 → 1,3 s. 30 DXF iguais entidade por entidade e 36 PDF iguais (fora a data e o ID) à main.

Testes: `tests/test_emissao_em12.py` (bloco do carimbo igual ao montado do zero, uma montagem para três folhas e outra
quando o link muda; a emissão para a linha de fundo e pede de novo no fim).

Pendências (item 10 do ranking): PDF em Python puro (reportlab sem o acelerador em C, dependência nova pede o ok);
emitir as folhas em paralelo nos processos de trabalho.
