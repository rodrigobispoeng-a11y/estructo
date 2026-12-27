## 27/12/2026 — MET.29u: vigas U dos dois lados do apoio na mesma conta

- As duas vigas U, ou uma U e uma I rotulada, que chegam de lados opostos ao mesmo apoio entram na mesma ligação do projeto, com a posição das costas de cada uma (D-4422). Antes cada U ficava na sua, com aviso.
- Calculadora: com duas vigas U aparece «Costas das duas U do mesmo lado». Na ligação do projeto o campo vem do modelo.
- Virar uma das vigas depois do cálculo desatualiza a ligação.
- Chapas de nós de treliça vizinhos que se sobrepõem: a conferência do modelo de aço já as acusa como choque, e na Central; ganhou teste.
- Ligação antiga com nós de posições misturadas: ligar a outra viga ou reler os esforços do pórtico pede uma ligação para cada caso; use «Separar».
- Testes em `test_vigas_u_dos_dois_lados_met29u.py`: equilíbrio com os seis esforços, simetria e posição das chapas no 3D.
- Pendências: as já criadas uma a uma continuam assim, com o aviso; use «Juntar» para uni-las.
