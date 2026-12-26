## 26/12/2026 — MET.22b11 Chapas de nó do contraventamento menores

- Pedido do Eng. Rodrigo: as chapas de contraventamento estavam muito grandes. No galpão de exemplo com tubos de 88,9 mm: sob a viga da cobertura, de 594 × 160 para 220 × 145 mm; sob a do pavimento, de 472 × 164
  para 190 × 150; sobre a viga, de 268 × 142 para 220 × 145; no pé, de 352 × 155 para 250 × 185; nos cruzamentos, de 450 e 500 × 119 para 360 e 410 × 120.
- A causa era o ponto de trabalho no eixo da viga, com a diagonal rasa. Agora ele desce até junto da face de baixo dela, e o pilar é verificado para essa excentricidade (D-3751). No pé, sobe ao topo da
  chapa de base (D-3752). Critério novo: «ponto de trabalho do contraventamento sob a viga».
- Solda do tubo de 1,0 vez o diâmetro, folga de 10 mm e cantos de 5 em 5 mm, com `medidas_redondas` da MET.29o, também na chapa presa em dois perfis. O rasgo da ponta acompanha a chapa redonda.
- A lista de chapas mostra o retângulo de medidas múltiplas de 5 mm, com todos os cantos neles, quando ele tem até o dobro da área do menor.
- Testes antigos com medidas da chapa anterior: a conta à mão foi refeita com as regras novas em cada um. O do tubo grosso perto dos chumbadores passou a medir a distância ao cilindro, e não só ao eixo.
- Maior aproveitamento nas chapas de tubo: 27 % na solda; o pilar com a excentricidade fica em 55 %.

Testes: `tests/test_chapas_menores_met22b11.py` e os vizinhos da metálica. A suíte completa fica para a fila.
Capturas: `docs/capturas/met22b11-1-antes-e-depois.png` e `met22b11-2-detalhes.png`, com `tools/bench/capturar_met22b.py <pasta> tubo` nos dois ramos.

Revisão independente: a chapa redonda do pé passava da borda da placa de base com tubos de 120 mm para cima; o ponto de trabalho dependia do sentido em que a barra foi lançada; o pilar em cantoneira
derrubava a verificação. Os três corrigidos, com teste.

Pendências: duas chapas vizinhas no mesmo pilar, em planos diferentes, podem ter um canto fora dos 5 mm; a excentricidade entra na verificação da chapa, não no pórtico nem na página do pilar.
