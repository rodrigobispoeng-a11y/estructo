## 10/12/2026 — VI.10d5i Perfil automático: altura por trecho e regras de apoio e de vão (OBRA-4)

- Item: levar o perfil automático da OBRA-4 para perto do perfil do projetista pelo critério de tensões. D-1611
  (hipótese).
- O que mudou: `importar_rpus.altura_da_rpu` grava a altura por trecho (vetor 36 do RPU-DAT; RPU sobre viga toma
  as alturas do TQS); `elevacao_rpu.apoios_conferidos` com `m_max` (o negativo vence o positivo) e apoio perto da
  ponta contínua; alto do cabo pela seção mais fina a até 0,5 m; `perfil_cabo.perfil_detalhado(m_min=...)` lê o M+
  longe dos apoios e ancora a meia altura na ponta contínua sem M+ (`ponta_continua`, `_ancoragem`). Tudo com
  «lajes_prot_conferir_apoios» ligado; o motor com os padrões do TQS não muda.
- Testes: `tests/test_lajes_protendidas_perfil_vi10d5i.py` (9 casos, diagramas montados à mão).
- Medido (privado/OBRA4/vi10d5i): tração QP acima de fctm 15 → 9 RPUs (projetista 8), 98 → 20 pontos.
- Pendências: ok visual do Eng. Rodrigo; LAZER RPU 41 (seção da ponta) e ROOFTOP RPU 10 (vão extremo misto).
