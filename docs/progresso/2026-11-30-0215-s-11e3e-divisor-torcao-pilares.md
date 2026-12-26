## 30/11/2026 — S.11e3e (divisor da torção dos pilares no pórtico)

Item: S.11e3e do ROADMAP (frente ESTABILIDADE GLOBAL). Decisão do Eng. Rodrigo no cartão da D-1052: «Dividir como o
TQS».

O que mudou:
- Critério novo `portico_divisor_torcao_pilares` (padrão 100, como o pórtico do TQS; 1 = J cheio), categorias Análise e
  Pilares.
- `portico._Gerador.pilares`: o pilar de barra única leva fJ = 1/n nos três conjuntos (ELU vertical, ELU horizontal,
  ELS). As lâminas do pilar-parede discretizado não mudam.
- R2: MZ na base dos pilares vai a cerca de zero, como no TQS; momentos e cortantes quase não mudam.
- `test_portico_espacial::test_secoes_eixos_locais_e_modificadores`: o fJ esperado do pilar passa a 1/100 pela decisão
  (critério mudado pelo Eng. Rodrigo, não oráculo ajustado).
- D-1052 respondida; S.11e3f aberto (cortante P-Δ dos pilares internos acima do TQS).

Testes: `tests/test_portico_torcao_pilares_s11e3e.py` (giro do topo por Saint-Venant com mola da base em série, à mão,
Roark e NBR 6118 8.2.8/8.2.9); `test_criterios_por_elemento` (Pilares 60). Os 81 arquivos de teste do pórtico e do
global passam.

Pendências: divisores próprios do TQS para pilar-parede e pilar discretizado (não trazidos); S.11e3f.
