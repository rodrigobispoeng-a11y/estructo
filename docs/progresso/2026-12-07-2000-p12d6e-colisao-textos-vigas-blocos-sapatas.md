## 07/12/2026 — P.12d6e Teste de colisão de textos em vigas, blocos e sapatas

- Item: P.12d6e (fila do P.12d6c/P.12d6d): estender aos detalhes de vigas, blocos e sapatas o teste de colisão de
  textos dos pilares (texto × texto e texto × linha, com a largura real da Romans). Regra do Eng. Rodrigo de
  22/11/2026: textos afastados das linhas de ferro e de cota em todos os detalhes.
- O que mudou:
  - `estructo/desenho/colisao_textos.py` (novo, sem Qt): o oráculo geométrico que estava em
    `tests/test_pilar_l_u_chamadas.py`, agora com o formato de ferros do documento (`formato_dos_ferros`, como o DXF),
    os níveis a ignorar como parâmetro (o pilar ignora `N_VISTAS`) e as palavras de uma chamada (mesmo conjunto e
    nível, mesma linha de base) juntas num texto só: uma linha que passava no vão entre «ø 10» e «C=278» não acusava;
  - vigas (`viga_desenho`): a cota da ponta solta escolhe a posição pela geometria real da cota (`em_tracos`: o valor
    com a largura da Romans, a linha e as chamadas inteiras) e com pesos (valor sobre qualquer coisa ou chamada da cota
    cortando um texto = 10; chamada cortando só uma linha = 1); a chamada da barra rebatida sai do meio quando uma
    chamada vertical de cota a atravessaria (`_meio_da_chamada`: as da própria barra pesam mais); a chamada vertical da
    cota é interrompida onde passaria por um texto, como as faces (`_sem_textos`);
  - Det. Fk do furo: estribos, linha de chamada, linha do símbolo do corte e a da distância ao pilar param antes das
    chamadas das barras do furo e do valor da largura do furo;
  - seção da calculadora com 4 ramos fechados (torção): a largura do estribo embaixo da última forma (a perna da
    segunda forma cortava o «13»);
  - bloco de 1 estaca: o «2 N1 C/25» do corte B-B a 1 mm das setas da faixa (estava a 0,6 t, sobre as setas);
  - sapata com vários pilares e plataforma: o nome do pilar («P10») passa para baixo da face da plataforma quando
    cairia sobre ela.
- Testes: `tests/test_colisao_textos_detalhes.py`: oráculo à mão (retângulo do texto × linha a 1:50), todos os detalhes
  do edifício-modelo (vigas dos pavimentos, B1–B3, S1–S8) e as calculadoras de viga (5 seções), sapata (2) e bloco,
  com a letra média e com a Romans. No código antigo falham vigas (até 11 choques por viga), blocos, sapatas e a
  seção de 4 ramos. `test_pilar_l_u_chamadas.py` passa a usar o módulo (mesmo resultado).
- Capturas antes/depois em /mnt/project-files/estructo/colisao-textos/ (render do DXF; os retângulos vermelhos são os
  textos que o teste acusa).
  - de passagem: a cadeia lateral da S3 mostrava trechos «0» (faces dos dois pilares iguais a menos do arredondamento,
    contadas duas vezes); as faces são comparadas a 1e-6 m.
- Pendências: nenhuma.
