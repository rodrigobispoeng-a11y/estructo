## 28/11/2026 — Flechas da grelha: alinhamentos de alvenaria

Pedido do Eng. Rodrigo (thread «TQS vs ESTRUCTO»): «Habilite a opção de indicar os alinhamentos de alvenaria».

O que mudou:
- `estructo/analitico/flechas_grelha.py`: `Alinhamento`, `TrechoAlvenaria`, `alinhamentos_do_pavimento` (paredes
  lançadas como carga nas lajes e nas vigas, D-463) e `verificar_alinhamentos` (flecha relativa à corda ≤ min(ℓ/500,
  10 mm) e distorção ≤ 0,0017 rad, Tabela 13.3, no campo das alvenarias); `linha_entre_pontos` aceita a verificação.
- Visualizador, grupo «Flechas»: «Alvenarias» (mostra as paredes em azul, atende, ou magenta, com o valor e o limite;
  linhas «parede» na tabela e a contagem no título), «Indicar parede» (dois cliques, exclusivo com «Reta») e «Limpar
  paredes». Ícones novos `alvenarias_flechas`, `indicar_alvenaria`, `limpar_alvenarias`.
- D-721 item 5 (hipóteses). Captura `docs/capturas/flechas-grelha-alvenarias.png`.

Testes: `tests/test_flechas_grelha.py` (oráculo à mão da parábola: 10 mm no limite de 6 m, 11 mm não passa, trecho de
3 m com distorção 1/300; paredes do modelo com o trecho da viga), `test_visualizador_esforcos`, `test_aparencia_controles`.

Pendências: as paredes indicadas não vão ao arquivo do projeto (confirmar com o Eng. Rodrigo).
