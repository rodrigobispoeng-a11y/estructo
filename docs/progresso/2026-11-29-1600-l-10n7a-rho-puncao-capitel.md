## 29/11/2026 — L.10n7a: ρ e d da punção pelas barras do capitel

O que mudou:
- `puncao/do_modelo.py`: no pilar sob capitel de laje nervurada, ρx, ρy e as alturas úteis saem das barras de cima
  armadas no capitel (as da planta negativa), contadas uma a uma na faixa do pilar + 3d de cada lado (19.5.3.2), com a
  bitola real no d (revisão da D-490). O motor do CalcPunc recebe as taxas (nada duplicado). `processar_pavimento`
  arma as nervuradas com capitel uma vez; o editor de lajes passa o processamento que já tem.
- Critério `puncao_rho_pelas_barras` (padrão «Sim»); memória de punção mostra as barras de cada taxa.
- Hipóteses na D-506. Fixture `rho_da_puncao_pela_minima` para os dois oráculos antigos com a ρ mínima.

Testes: `tests/test_puncao_rho_capitel.py` (oráculo à mão: faixa, contagem, ρ e d com bitolas reais; modelo do
L.10n4); módulos de punção, capitel, critérios e memorial passando.

Pendências: L.10n7b (laje maciça com borda livre, 20.2); ρ do negativo da laje lisa maciça e colapso com a positiva
esperam a L.7c.
