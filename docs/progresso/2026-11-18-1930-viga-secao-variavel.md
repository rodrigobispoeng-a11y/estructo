## 18/11/2026 — Viga com variação de seção (casos de vigas)

- Modelo: `Viga.secoes_trecho` (seção por trecho do eixo, como o «Alterar trecho» do TQS), validação e
  `secoes_ao_longo` / `secao_em` em `modelo.elementos`.
- Grelha com a seção de cada trecho e nó na mudança; pórtico com a seção do meio da barra (aviso fora de apoio).
- `VigaEntrada.secoes`, `secao`, `secao_vao`, `secao_apoio`; dimensionamento por vão e por apoio; armação, flecha e
  fissuração com a seção do trecho ou a menor (D-411).
- Desenho: face de baixo por vão, pilares até a face de cada lado, título com as seções e um corte por seção.
- Teste `test_vigas_secao_variavel.py` (oráculo à mão: seções, barras da grelha, d por vão e no apoio, estribos 14 × 44
  e 9 × 34, título e cortes, mudança no meio do vão).
- Captura: `/mnt/project-files/estructo/fatia-viga-continua/secao-variavel/V1-20x50-15x40.png`.

Pendências: D-411 aguarda o Eng. Rodrigo; a tela de dados da viga ainda não edita as seções por trecho (só o
modelo e o cálculo); variação não linear (mísula) fica para depois.
- Seção do corte («20/50», «15/40») sobre o símbolo de corte de cima, só na viga com variação (pedido de 18/11/2026). Captura `secao-variavel/V1-20x50-15x40-2.png`.
- Linha contínua na mudança de seção, do topo até a face de baixo da seção mais baixa (pedido de 18/11/2026). Captura `secao-variavel/V1-20x50-15x40-3.png`.
