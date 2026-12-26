## 30/11/2026 — K.3d5g: linha sobre a face do pilar de borda apoia nele, como o TQS (D-1074)

Frente de validação (R4 da ponte, CT-D4 parte 2), sequência da K.3d5e.

- Leitura do .GRE do Piso 1 do EST-CT-D4-P2 (FOR0003M, copiado pela ponte em privado/): a linha x = 10,15, sobre a face
  do P3 de borda, apoia no pilar pelo G11; no Estructo corria colada à face até a viga, sem apoio.
- `analitico/grelha.py`: a linha sobre a face de qualquer pilar para nele (borda incluída em `_intervalos`).
- Resultado (pórtico, G + Q): P3 lance 1 topo 9,60 kN·m (TQS 8,57; antes 5,54), base 4,84 (4,36); P13 topo 9,50
  (8,50; antes 3,65). P4 e P7–P9 sem mudança.
- Teste: `test_linha_sobre_a_face_do_pilar_de_borda_apoia_nele` (oráculo à mão: P5 40 × 40 em (1,9; 0), linha
  x = 2,10 para no canto (2,10; 0,20) com o apoio do pilar; falha sem a mudança).

Pendências: K.3d5h (FZ dos internos do Piso 2 6 a 10 % abaixo); rodada da ponte.
