## 06/12/2026 — LP.7a: protensão das lajes na punção (σcp, cabos inclinados e colapso progressivo)

Frente «Lajes protendidas», fatia LP.7a (thread «Fazer a LP.7 das lajes protendidas»). Só cálculo e memória; nenhuma
tela nem prancha muda.

O que mudou:
- `puncao/protensao.py` (novo, sem Qt): os cabos do pavimento a até 2d do pilar, por direção do pilar; σcp,x e σcp,y
  (19.5.3.2, menor entre o local na largura do C′ e o da RPU espalhada, γp 0,9); Σ Pk,inf·sen α dos cabos a menos de
  d/2 da face, com α onde cruzam C′ (19.5.5); área equivalente dos cabos dentro do pilar para o colapso (20.3.2.6).
- `puncao/do_modelo.py`: o motor do CalcPunc recebe σcp, Σ P·sen α e os cabos (D57); colapso dispensado só quando os
  cabos dentro do pilar sozinhos dão a As,ccp; avisos com os valores. `PuncaoPilar.protensao` e `.as_ativa`.
- `puncao/memoria_puncao.py`: seção «Protensão da laje», τPd e τSd,ef nos contornos, colapso pelos cabos.
- Testes: `tests/test_lajes_protendidas_puncao.py` (14, oráculo à mão no cabeçalho).
- D-1236 (hipóteses); próxima dúvida D-1237.

Pendências: LP.7b (cortante ao longo da RPU com σcp e a componente vertical dos cabos); conferência com o TQS.
