## 06/12/2026 — FR.5c: malha dupla na casa de máquinas e momento volvente junto a cortina (D-1240)

- `lajes/dimensionamento.py`: `ParametrosLaje.malha_dupla`; positivo com a mínima da casa de máquinas e camadas
  `MALHA_SUPERIOR` (x e y); o negativo de borda que cabe na malha sai, com aviso.
- `lajes/armacao.py`: a malha de cima corrida de viga a viga, dobrada nas vigas; `laje_desenho` cruza a faixa a 0,3/0,7;
  `memoria.py` com o item da malha.
- `lajes/volvente.py` (novo): lados e cantos junto a viga «simula cortina», muro, cortina de estacas e pilar-parede.
- `lajes/cantos.py`: `armar(apoiados=, rigidos=, fracao_rigido=, extensao_rigido=)`; o processamento liga pelos
  critérios `lajes_volvente_cortina*`.
- `laje_desenho._posicionar_faixas_dos_tocos`: a barra representativa do canto não corre sobre a linha de faixa de outro
  ferro nem colada na face da viga.
- Critérios novos: `lajes_casa_maquinas_malha_dupla`, `lajes_volvente_cortina`, `_fracao_as`, `_extensao`; as duas
  regras DESLIGADAS por padrão (D-1240, decisão do Eng. Rodrigo, «Ambas desligadas»).
- Testes: tests/test_lajes_franca_fr5c.py (oráculos à mão: ø12,5 c/10 pela mínima de 12,27, trechos da malha; canto
  de ℓx/3 com 5 ø10 e [15, 185, 0] por ℓb = 333,6 mm). Capturas em docs/capturas/FR.5c-*.png.
- Pendências: calibração (negativo de continuidade sob a malha; malha na laje lisa; poço do elevador à mão).
