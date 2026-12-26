## 26/12/2026 — MET.22f3: fluidez das peças exatas no 3D, medida no notebook

- Medida nova: `tools/bench/medir_pecas_exatas.py` (prédio de aço gerado, ou um `.estructo`). A janela abre fora da área de trabalho; o giro sai sem a
  espera do monitor.
- `metalica_cena.aperto`: as faces do corpo numa conta só (`_Juntas`), no lugar de uma por face e por parafuso. Parafusos, sólidos e nomes iguais bit a bit
  em quatro edifícios (dois galpões, o prédio de 495 vigas e o edifício modelo).
- Nomes dos nós num desenho só (`vista3d/nomes_em_bloco.py`), com a mesma etiqueta; onde dois se encontram, fica o da frente.
- Notebook (RTX 3070), 66 pilares e 495 vigas: as peças aparecem em 51 a 56 s antes e 21 a 23 s agora (a segunda medida com o computador mais livre). Giro
  com peças e nomes: 14,7 e 18,2 ms por quadro; sem as peças, 10. Trocar o perfil de uma viga: 110 ms sem as peças e 130 ms com elas.
- Pendente: com o #2571 na main, medir de novo a troca de perfil e a espera depois de uma edição (20 s), que ainda refaz o edifício inteiro.
