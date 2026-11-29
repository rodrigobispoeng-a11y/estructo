## 29/11/2026 — R.6: resumo de materiais com as cordoalhas de protensão

O que mudou:
- `estructo/consumo.py`: o consumo do edifício passa a juntar as cordoalhas das tabelas de protensão gravadas nos
  detalhes das vigas protendidas (`aplicacao["protensao"]["tabela"]`, W.6), por tipo e diâmetro (`LinhaCordoalha`:
  comprimento, massa linear, peso, peso + 4 % como o resumo de protensão do TQS, ancoragens ativas e passivas), vezes as
  vigas iguais e as repetições; por pavimento, o peso das cordoalhas, o aço por bitola e o fck (vigas/lajes e pilares);
  `Consumo.concreto_por_fck()`. `Precos.cordoalha` e `custo(..., cordoalha)`: a linha «Cordoalhas» só entra com protensão.
- Critério novo `custo_cordoalha` (Custo estimado, escritório/edifício), 35 R$/kg: HIPÓTESE de partida (cordoalha
  engraxada colocada e protendida, com as ancoragens), a trocar pela cotação do escritório.
- `estructo/resumo_materiais.py`: página «Resumo de materiais» (endereço `materiais`) da janela de Relatórios: por
  pavimento (classe do concreto, área, concreto, fôrmas, aço, cordoalhas), índices, concreto por classe, aço por bitola e
  pavimento, cordoalhas por tipo e diâmetro e custo estimado. Não depende do processamento. O link do início deixou de
  ser «em construção».
- Resumo estrutural: índices «Cordoalhas de protensão (kg)» e «Taxa de cordoalhas (kg/m²)» e o custo com as cordoalhas.

Testes: `tests/test_resumo_materiais.py` (oráculo à mão no docstring: 480 m × 0,890 = 427,2 kg, + 4 % = 444,288 kg;
50 m × 1,102 = 55,1 kg, + 4 % = 57,304 kg; custo 501,592 × 35 = 17.555,72 R$; concreto C40 0,540 m³ e C30 5,39212 m³).
Capturas: `/mnt/project-files/estructo/capturas-R6/`.

Hipótese marcada na página: a viga protendida isolada (fck dos protendidos) entra no concreto com a classe da planta.

Pendências: R.7 (relatório completo em PDF).
