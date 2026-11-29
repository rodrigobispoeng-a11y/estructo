## 28/11/2026 — Botão «Flechas» ligado ao motor não linear do #728 e painel «Carga × flecha»

Thread TQS × Estructo, depois do aviso da frente «Flechas por grelha não linear» (#728 mesclado).

O que mudou:
- `flechas_grelha.calcular`: aço real das lajes (D-827), método do critério (`resolver_pelo_criterio`, D-821), t0 do
  critério no αf, fluência na grelha (visual = longo prazo; alvenaria = longo prazo − PP imediato,
  `diferenca_de_resultados`); guarda o processamento para a curva (D-729).
- Visualizador: botão «Carga × flecha» (ícone `carga_flecha.svg`) no grupo «Flechas»; abre a janela
  `JanelaCargaFlecha` com o gráfico (não linear × linear, ponto do início da fissuração) e a tabela das etapas.
- Testes: `tests/test_flechas_grelha_aco_real.py` (faixa 4 × 16 m à mão de `test_flechas_grelha_nl`: imediata com aço
  real, αf com t0 = 1 mês, fluência na grelha com Ec,ef; fissuração a 60 % pelo Mr à mão; eixo do gráfico).
- Captura: `docs/capturas/carga-flecha.png`.

Pendências: ρ′ por laje no αf do mapa (D-729 item 3); comparação com o TQS.
