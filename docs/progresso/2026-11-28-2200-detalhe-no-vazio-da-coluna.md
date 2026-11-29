## 28/11/2026 — Detalhes ampliados no vazio da coluna do carimbo

Melhoria de layout guardada no G.10b e pedida para agora (28/11/2026): ocupar o vazio da coluna do carimbo entre o
pavimento isolado e o QR/NOTA. Escolha: os detalhes ampliados (o pavimento isolado já usa a largura toda da
coluna; maior, ele não cresce para baixo).

O que mudou:
- `gerar_folhas._folha_de_perspectivas`: com o pavimento isolado, o vazio abaixo dele (a partir de 40 mm de altura,
  `VAZIO_MINIMO_MM`) vai como `area_extra_mm` para `perspectivas_folha.documento`.
- `detalhes_ampliados`: o mapa de ocupação cobre a área das quinas e o lugar extra; o resto fica bloqueado
  (`Ocupacao.bloquear_fora`). A moldura vai para o lugar livre mais perto da região, como antes.
- A linha de ligação não cruza mais a silhueta de outra perspectiva nem outra moldura (`Ocupacao.cruza`,
  `posicionar(..., aceita=...)`): o lugar seguinte mais perto é tentado.
- `folha.py`: conflito com o carimbo e com a relação e o aviso «sobre as notas» pelas partes da perspectiva
  (imagens e molduras dos detalhes), não pela caixa envolvente.
- Testes: `test_bloquear_fora_e_linha_que_cruza`, `test_lugar_mais_perto_que_o_filtro_aceita` (contagem de
  células à mão) e `test_detalhe_ampliado_no_vazio_da_coluna_do_carimbo` (edifício-exemplo: o detalhe do
  reservatório cai dentro da coluna, folha sem conflito).
- Captura: `docs/capturas/VIS-perspectivas-detalhe-no-vazio.png`.

Pendências: ok visual (RV na página de revisão).
