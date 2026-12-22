## 10/12/2026 — VI.10d5f Laje rebaixada no corte da RPU (OBRA-4)

- Item: o perfil automático do cabo descia até a laje rebaixada da piscina quando o corte da RPU passava por ela.
  D-1519 (hipótese; última da faixa D-1510..1519).
- O que mudou: `elevacao_rpu.laje_da_rpu` e `na_altura_da_laje`; `secoes_da_rpu` tira do corte a laje que não cruza a
  altura da laje da RPU (aviso na elevação); `elevacao_cabos._espessura_no_ponto` e `cabos_3d._Topos` ficam na laje
  da RPU na borda com a piscina. Testes com oráculo à mão em `tests/test_lajes_protendidas_laje_rebaixada.py`.
- Medido (privado/OBRA4/vi10d5f): só 9 RPUs mudam; |Δz| ao TQS 159 → 12 cm no pior caso; tração QP acima do limite
  nessas 9: 338 → 14 pontos.
- Pendências: ok visual do Eng. Rodrigo (capturas no PR); baixo do cabo no pico do M+ (RPU 13 do TIPO_01 ainda com
  4,2 MPa de tração QP); faixa de dúvidas nova para a frente.
