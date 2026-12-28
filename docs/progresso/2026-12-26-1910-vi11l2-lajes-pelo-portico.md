## 26/12/2026 — VI.11l2: lajes do Modelo VI com os esforços do pórtico, como o TQS (D-3944 a D-3946)

Item: VI.11l2 (`docs/roadmap/23-vi.md`).

- **Causa:** no Modelo VI o TQS arma as lajes com os esforços do pórtico espacial; o Estructo usava os da grelha do pavimento isolado. Não era o agrupamento em faixas, como supunha a D-3944.
- **Correção:** `estructo/lajes/do_portico.py` e o critério `lajes_esforcos_do_portico` (ligado). Os esforços ficam guardados no projeto depois do pórtico, junto com os da punção. Modelo IV igual.
- **C50, Tipo:** pico no P6 em x de 47,3 para 67,55 cm²/m (TQS 67,05). Placar de 2.600 linhas: as quatro do aço do Tipo na meta; 2 fora, na Cobertura nervurada lisa, porque o comparador lê o negativo da borda
  e não o do capitel (D-503).
- **EST-OP-VAOS:** placar igual ao de antes (1.143 dentro, 0 fora).
- **Obras reais:** nos 20 negativos comparáveis de uma obra em Modelo VI, a razão mediana Estructo/TQS passou de 0,73 para 0,94 (0,97 em 22 negativos com a D-3946); 9 continuam mais de 10 % abaixo.
- **Desempenho:** Wood–Armer, picos e perfis de faixa vetorizados, com resultado idêntico ao anterior; o Tipo do C50 leva 13 a 14 s (12 s antes).
- **Roteiros:** `tools/bench/lajes_portico_x_grelha.py` compara os momentos das duas origens; `capturar_plantas_lajes.py` ganhou `--c50` e `--grelha`.
- **Processar de novo:** todo edifício no Modelo VI com lajes, e emitir de novo as plantas de laje.
- **Limite de desenho que já existia:** quando o aço não cabe em ø 20 c/10 (caso do pico no C50), a planta mostra ø 20 c/10 e o aviso «não cabe» sai nos avisos da laje.
- **Punção (D-3945):** ρ pelo aço necessário na largura das faixas, critério `puncao_rho_aco_necessario`. Nos 36 pilares do EST-OP-LAJES-PUN a razão mediana com o TQS vai de 1,23 a 1,05, e o P11 volta às três
  linhas de estribo dele.
- **Divisa sem viga (D-3946):** a torção da laje grossa não entra mais na laje fina vizinha. A laje de 10 cm que passou a acusar erro volta a ser armada, com negativos de 6,17 e 6,19 cm²/m (TQS 5,93 e 5,82).
- **Pendências:** D-503 e a falta de aço mostrada na planta, na VI.11l3.
- Testes: `tests/test_lajes_pelo_portico_d3944.py`, `tests/test_puncao_altura_util_d3020.py`, `tests/test_lajes_wood_armer_d2466.py`.
