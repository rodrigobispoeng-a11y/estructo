## 14/12/2026 — IU.F93: hachura das lajes recortada só pelos apoios perto

Continuação do IU.F92 (Eng. Rodrigo, 14/12/2026: «trabalhe nesses cortes de tempos até atingirmos as metas de
desempenho avançada»).

Achado: no 06-LAZER da OBRA-7 cada pilar movido refazia as 9 lajes com desnível (hachura e linhas). A hachura (D-1620)
era recortada pela união das faces de TODAS as vigas e pilares do pavimento, e o redesenho por partes refazia toda laje
com hachura sempre que qualquer apoio mudava.

O que mudou:
- `_faces_dos_apoios(caixa)`: a união só das vigas e dos pilares cuja caixa toca a da hachura (1 cm de folga), pela
  ordem das figuras (`_apoios_perto`, caixas guardadas para a lista de figuras desenhada). Vale para a hachura do
  desnível e para a da rampa, na tela e na plotagem.
- `_valor_da_figura` da laje leva os contornos desses apoios: a laje fica na cena se eles saem iguais. (A rampa antes
  não entrava no valor: com uma viga mexida perto, a hachura da rampa ficava velha.)

Igualdade com a conta de antes: em OBRA-7, OBRA-2 e OBRA-3, 38 das 39 hachuras de lajes saem com o mesmo caminho
(`QPainterPath ==`). A L418 do 06-LAZER da OBRA-7 perde uma lasca de 15 cm sob o pilar P405 que a união de todas as faces
da planta deixava (o `simplified` da união grande não tirava o pilar ali; a regra D-1620 é parar na face). Na tela e na
plotagem a planta sai pixel a pixel igual (o pilar cobre a lasca): `capturas-desempenho/iu-f93-L418-antes-depois*.png`.

Medida (OBRA-7, nuvem, 12 repetições, `privado/DESEMPENHO/pt1/ui4b.py`, P50 até o quadro):

| Pavimento | Comando | IU.F92 | IU.F93 |
|---|---|---|---|
| TÉRREO | mover pilar | 196 ms | 154 ms |
| TÉRREO | mover viga | 214 | 179 |
| TÉRREO | apagar viga | 247 | 198 |
| LAZER | mover pilar | 284 | 243 |
| LAZER | lançar pilar | 309 | 244 |
| LAZER | apagar viga | 304 | 250 |

Oráculos: a planta desenhada inteira (retrato do MS.2) e o caminho de cada hachura igual ao dela; a união de todas as
faces no edifício-modelo. Teste: `tests/test_hachura_apoios_perto_iu_f93.py`. Obras: 124 comandos em 3 obras com a
conferência das vigas e a comparação dos caminhos das hachuras, 0 diferenças (`privado/DESEMPENHO/pt1/valida_f93.py`).
