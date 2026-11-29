## 29/11/2026 — T.4b a T.4d: lajes na conferência da fôrma e o comando «Conferir a fôrma»

- `tqs/formas_dxf.py`, lajes (T.4b). Cada NOMELAJE do DXF do TQS é comparado com a laje de mesmo nome no Estructo:
  - o nome deve ficar dentro do contorno;
  - a espessura vem do «h=16» e o desnível do topo do «-17», os dois do DIMLAJE (cada texto pertence ao nome mais
    próximo acima dele, até 1,50 m: no Ático o «-127» da L402 está 1,07 m abaixo);
  - uma laje do Estructo sem nome na fôrma também é apontada;
  - uma escada lançada em outra planta do edifício não conta como diferença (a E1 aparece na fôrma do Subsolo).
  O título do LDF passou a valer também nos pilares (`P901 'PB1'`, os pilaretes da fundação).
- Cotas (T.4c): não são comparadas, porque a fôrma do TQS as gera da geometria, que já é conferida.
- TQS › «Conferir a fôrma» (T.4d): `conferir_pasta` acha o `FOR<nnnn>.DXF` de cada planta e compara com o pavimento
  de mesmo nome. O resultado sai na janela de consulta, e nada é gravado na pasta do TQS. Sem o LDF, a comparação
  segue sem os títulos.
- Edifício de conferência (fora do repositório; os DXF das 6 plantas foram lidos do computador do escritório): 5
  plantas conferem. No Térreo, só a V209 difere (desnível em parte dos trechos, D-798). A primeira rodada também
  apontou PB1–PB3, E1 e o desnível da L402, que os ajustes acima resolveram.
- Testes: 5 novos em `tests/test_tqs_formas_dxf_t4a.py` (lajes, escada de outra planta, `conferir_pasta`, comando).
  Oráculo: a fôrma escrita à mão com o caso da grelha.
- Captura: `docs/capturas/T.4d-conferir-forma.png`.
- Revisão: APROVADO. Corrigido em seguida: laje sem «h=» junto do nome passa a ser apontada, docstrings e texto do
  T.4c (bordo livre e balanço sem conferência de medida). Para o lote:
  - DIMLAJE sem dono descartado sem aviso;
  - falta um teste com duas lajes empilhadas;
  - o critério de «confere» do comando depende do texto das mensagens;
  - `dxf_da_planta` não avisa quando a pasta tem mais de um FOR*.DXF.
