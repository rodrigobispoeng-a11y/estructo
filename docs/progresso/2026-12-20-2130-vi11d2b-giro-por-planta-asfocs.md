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
- Pendências: rodada do placar do EST-OP-TRANS-5 com esta versão (notebook); V7 do Piso 2 (Vk no P8); reação
  negativa da V4 no P8 do TQS nas protendidas (laje lisa); P6 e P7 com «CON» no último Tipo do TQS.
