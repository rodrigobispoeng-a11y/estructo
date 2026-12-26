## 06/12/2026 — PB.4: a volta do TQS atualiza o edifício original

Fila da ponte completa e sem perda (T.13). Perda B7 do levantamento: o edifício que saía do Estructo e voltava do TQS
virava outro edifício.

O que mudou:
- `estructo/tqs/ida.py`: o pacote leva o «id» do Estructo do edifício, das plantas, dos pilares, das vigas (e vigas
  alavanca), das lajes, das sapatas e dos blocos. O TQS não os guarda; o `ida.json` da pasta da ida é a base da volta.
- `estructo/tqs/atualizar_original.py` (novo, sem Qt): fusão de três vias (ida.json × TQS × original atual), pareamento
  pelo nome e, se não casar, pela posição; pilares (seção, ângulo, posição pela inserção), vigas (b, h, DFS, eixo, carga
  da viga inteira), lajes (espessura, rebaixo, carga da laje inteira), elementos novos e apagados numa `Diferenca` só
  (um Ctrl+Z); critérios do edifício com o volta.json. Conflitos e o que fica à mão saem listados. D-1119.
- `estructo/geometria/solidos.py`: `deslocar_polilinha` separada do `eixo_no_centroide` (mesmo resultado), para voltar
  do eixo do centroide do TQS para a linha lançada.
- Aba TQS, grupo novo «Volta do TQS», botão «Atualizar o original»: acha a última ida, lê a pasta do TQS e o volta.json,
  mostra o que muda e aplica com confirmação; recusa da validação → tenta sem os apagados.
- `tools/tqs_ponte/ler_do_tqs.py`: docstring como texto cru (aviso de escape inválido no `\D`).
- Testes: `tests/test_tqs_atualizar_original_pb4.py` (oráculos à mão no cabeçalho, volta pela pasta LDF, três vias,
  criados/apagados, renomeada, eixo pela face, D-1110, critérios, comando com Ctrl+Z).

Pendências: rodada no TQS (edifício EST-…, mudar no Modelador e trazer); PB.4b fundações e viga alavanca na volta;
pé-direito e repetições só listados; ida.json antigo (sem ids) é recusado com o pedido de enviar de novo.
