## 10/12/2026 — VI.10d5h Perfil automático pelo diagrama (OBRA-4)

- Item: ponto baixo do cabo no pico do M+ e apoios do perfil conferidos pelo momento negativo. D-1610 (hipótese;
  faixa nova D-1610..1619).
- O que mudou: `perfil_cabo._pico_positivo`/`_baixo_no_pico` e `CriteriosDetalhamento.baixo_no_pico`/
  `conferir_apoios` (padrão False = TQS no motor); `elevacao_rpu.apoios_conferidos`; critérios
  `lajes_prot_baixo_no_pico` e `lajes_prot_conferir_apoios` («Sim» na Central). Testes com oráculo à mão (viga
  contínua de dois vãos, Süssekind) em `tests/test_lajes_protendidas_perfil_diagrama.py`.
- Medido (privado/OBRA4/vi10d5f): tração QP acima de fctm em 118 RPUs 22 → 15 (perfil do projetista 8).
- Pendências: ok visual do Eng. Rodrigo; restantes (LAZER RPU 47, TIPO_01 RPU 24, COBERTURA RPU 1) têm apoios da
  planta que o projetista não usou ou seção de viga-faixa (h 115).
