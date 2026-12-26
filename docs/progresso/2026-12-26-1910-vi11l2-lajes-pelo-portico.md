## 26/12/2026 — VI.11l2: lajes do Modelo VI com os esforços do pórtico, como o TQS (D-3944 a D-3946)

Item: VI.11l2 (`docs/roadmap/23-vi.md`).

- **Causa:** no Modelo VI o TQS arma as lajes com os esforços do pórtico espacial; o Estructo usava os da grelha do pavimento isolado. Não era o agrupamento em faixas, como supunha a D-3944.
- **Correção:** `estructo/lajes/do_portico.py` e o critério `lajes_esforcos_do_portico` (ligado). Os esforços ficam guardados no projeto depois do pórtico, junto com os da punção. Modelo IV igual.
- **C50, Tipo:** pico no P6 em x de 47,3 para 67,55 cm²/m (TQS 67,05). Placar de 2.600 linhas: as quatro do aço do Tipo na meta; 2 fora, na Cobertura nervurada lisa, porque o comparador lê o negativo da borda
  e não o do capitel (D-503).
- **EST-OP-VAOS:** placar igual ao de antes (1.143 dentro, 0 fora).
- **Obras reais:** nos 20 negativos comparáveis de uma obra em Modelo VI, a razão mediana Estructo/TQS passou de 0,73 para 0,94; 9 continuam mais de 10 % abaixo.
- **Desempenho:** Wood–Armer, picos e perfis de faixa vetorizados, com resultado idêntico ao anterior; o Tipo do C50 leva 13 a 14 s (12 s antes).
- **Roteiros:** `tools/bench/lajes_portico_x_grelha.py` compara os momentos das duas origens; `capturar_plantas_lajes.py` ganhou `--c50` e `--grelha`.
- **Processar de novo:** todo edifício no Modelo VI com lajes, e emitir de novo as plantas de laje.
- **Limite de desenho que já existia:** quando o aço não cabe em ø 20 c/10 (caso do pico no C50), a planta mostra ø 20 c/10 e o aviso «não cabe» sai nos avisos da laje.
- **Pendências:** D-3945, D-3946 e D-503 na VI.11l3.
- Testes: `tests/test_lajes_pelo_portico_d3944.py`.
