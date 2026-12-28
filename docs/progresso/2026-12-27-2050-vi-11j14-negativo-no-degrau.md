## 27/12/2026 — VI.11j14: negativo do apoio com degrau pela face que pede mais

- **O que mudou (D-4452):** o apoio da viga leva a maior armadura entre a seção dele e as duas faces, cada uma com a largura e a altura reais. Antes, a mínima do lado mais alto ou mais largo ficava de fora. A barra que não cobre uma face vira ERRO na Central (VIG-14). Entre as faces, a altura útil usa o maior estribo dos vãos vizinhos.
- **V114 da OBRA-3 (D-4451):** não faltava aço. A altura muda a 3,2 m do P16; junto dele são 80 cm dos dois lados, e os 9,42 cm² cobrem os 8,45 pedidos.
- **Contra o TQS:** OBRA-14 V40 2,10 cm² (TQS 2,10); OBRA-5 V406 3,27 (3,28); OBRA-3 V310 2,84 (2,85). A comparação não muda em viga nenhuma, a não ser um lado sem negativo próprio (OBRA-13 V901, 0,81 → 0,86 cm²).
- **Oráculos à mão** em `tests/test_vigas_apoio_com_degrau_d4451.py`: 0,15 % de 14/100 = 2,10 cm²; 14/80 com 242,62 kN·m = 7,90 cm².

**Reprocessar e reemitir (faltava aço num lado):** OBRA-1 Superior V109; OBRA-2 Térreo V40; OBRA-3 Cobertura V310; OBRA-5 Ático V406; OBRA-6 Superior V501 e V503; OBRA-11 Térreo V20 e V25; OBRA-13 Ático V301 e V308; OBRA-14 Térreo V40 e Cobertura V203; OBRA-15 Platibanda V401.

**Mudam sem falta de aço antes:** OBRA-5 Térreo V209, V215, V902 e V903; OBRA-6 Superior V112; OBRA-9 Térreo V2, V17, V18 e V21 e Superior V220; OBRA-12 Superior V114 e V133 e Cobertura V204; OBRA-13 Cobertura V210 e Ático V309; OBRA-14 Ático V312; OBRA-15 Superior V900. As 30 juntas vão de 3.743 a 3.717 kg.

**Aprovado pelo Eng. Rodrigo em 27/12/2026**, com a altura junto ao pilar quando ela muda no meio do vão (D-4452). Na fila: VI.11j15 e VI.11j16.

**Capturas:** `tools/bench/negativo_no_degrau_antes_depois.py` desenha a mesma viga com o código de duas árvores.
