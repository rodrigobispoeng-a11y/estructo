## 26/12/2026 — AS.9p Peso da calha cheia e torção na terça do beiral

- A calha cheia vai ao pórtico no lugar de cada suporte, com o momento em torno da terça, e aparece no somatório de cargas (D-3900).
- A terça do beiral ganhou a linha «Torção com flexão». Com a calha, o Ue comum não passa: a verificação pede tubo ou I.
- O aviso de que o peso não estava na conta saiu da folha de telhamento.
- `aco/torcao_barras.py` e `aco/quadro_da_escada.py` são cópias idênticas às do PR #2605, a conta única de torção do programa.
- Testes: `tests/test_carga_da_calha_as9p.py`.

Pendências: calha apoiada também na parede e telha como trava ao giro (AS.9q); momento da calha no suporte da terça e no banzo, com a frente do suporte.
