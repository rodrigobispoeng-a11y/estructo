## 29/11/2026 — PG.17: detalhamento das lajes mais rápido, mesmo resultado bit a bit

Pedido do Eng. Rodrigo («reduzir o tempo de processamento»). Depois do PG.15/PG.16, o detalhamento era a etapa serial
mais longa do edifício de teste do TQS (43 s com 3 processos). Perfil por tipo: vigas 0,9 s, pilares 4,8 s, punção
2,6 s e lajes 87 s (com o perfilador ligado), divididos em:
- `lajes.esforcos.momentos` (58 s): `ponto_da_estacao` achava a barra por busca linear e refazia o mapa dos offsets a
  cada estação; `estacoes` varria todas as cargas do snapshot a cada barra; `esforcos_na_estacao` montava as cargas
  locais do caso de novo a cada estação;
- `laje_desenho._afastar_nome_das_regioes` (27 s): a grade de 41 × 41 posições inteira testada contra todas as linhas
  da planta (12 milhões de testes de segmento), para escolher a mais perto.

O que mudou:
- `combinacoes.ponto_da_estacao` usa o índice do snapshot (barra e offsets); `estacoes` usa as cargas da barra;
  `esforcos_nas_estacoes` faz as estações de uma barra num caso com o comprimento e as cargas locais montados uma vez;
  `lajes.esforcos.momentos` usa essa função;
- `laje_desenho._posicao_livre_mais_perto`: as posições em ordem de distância (empate na ordem da varredura), parando
  na primeira livre, só com as caixas e linhas que tocam a janela de busca. Escolhe a mesma posição da varredura.

Conferência: impressão digital do ResultadoGlobal (floats em hex) do edifício de teste com 3 processos igual à de
antes, inclusive os documentos do detalhamento. Tempo: total 126 para 73 s; detalhamento 43,5 para 7,7 s.
Testes novos em `tests/test_global_rapido_pg15.py` (oráculo: a função estação por estação e a varredura completa de
antes, escritas no teste); 1164 testes de lajes, combinações, estações e detalhamento passando.

Pendências: pilares sem vento no notebook (ponte: 1055 s em 1252 s, TQS 199 s) é o próximo alvo.
