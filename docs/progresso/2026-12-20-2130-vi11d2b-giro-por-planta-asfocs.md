## 20/12/2026 — VI.11d2b (parte 1): seção girada por planta na importação e As nec. da ASFOCS

- Importação do TQS (`tqs.importar_ldf._pilares`, D-2401): retângulo girado em relação ao 1º lance de um ângulo que
  não é múltiplo de 90° vira pilar «Poligonal», cada lance com o contorno da planta (P3 a 30° do Tipo para cima e P8
  a 45° na Cobertura do EST-OP-TRANS-5). Antes ficava o ângulo do 1º lance e o P3 dos Tipos ia ao pórtico a 0°.
- `pilares.processamento._lances`: b × h do lance poligonal reconhecido como retângulo (D-2061), não o envolvente.
- ASFOCS (`resultados_pilares.ler_asfocs`, D-2402): mesma bitola com o mesmo As efetivo em duas linhas = mesmo arranjo,
  fica o maior As nec. (a 1ª linha traz o As,mín nos pilares que nascem na laje do Ático; a LISPIL confirma o 2º).
- Testes: `tests/test_importar_ldf.py` (seção girada só nas plantas de cima, oráculo dos cantos à mão) e
  `tests/test_pilares_asfocs_d1885.py` (linhas da ASFOCS do P16, oráculo na LISPIL).
- Medido na nuvem (modelo nativo de 5 tipos com P3 e P8 como a importação agora monta): momento do eixo menor do P3
  nos lances do Tipo 11,7 a 16,8 kN·m (TQS 14,0 a 22,2; antes 0,1 a 1,1).
- Placar do EST-OP-TRANS-5 no notebook (a537f41): 2853 → 2953 dentro, 368 → 268 fora; reações 95 → 96 %, esforços
  85 → 91 %, aço 94 → 95 %. O P3 saiu da lista; reações e Vk da V7 da Cobertura no P8 dentro da meta; P16 a P19 contra
  4,0–4,7 cm² do TQS (Estructo 4,7–7,6; momentos do Estructo 1,2–1,3 × os do TQS).
- Pendências (VI.11d2c): V5 da Cobertura no P8 a 45° (R 107/128 × 46/58 kN; 1º ponto do Q do vão 3 com sinal trocado
  no TQS); V7 do Piso 2 no P8 (Vk 12 × 75 kN, Mk− −85 × −117); momentos do P16 a P19; reação negativa da V4 no P8 das
  protendidas (D-2403); P6 e P7 com «CON» no Tipo 3 repetido do TQS (sem efeito: a importação termina o pilar).
