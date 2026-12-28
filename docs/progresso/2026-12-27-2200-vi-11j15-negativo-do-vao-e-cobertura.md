## 27/12/2026 — VI.11j15 e VI.11j16: negativo do vão na zona do apoio e cobertura com a seção de cada trecho

- **V142 da OBRA-2 (faltava aço):** 3,14 de 4,82 cm² na V101. O negativo do vão e o do apoio, na mesma zona, viraram uma barra só: 4 ø16 até a ponta
  (8,04 cm²). 174,4 → 168,6 kg.
- **V149 da OBRA-2 (não faltava aço):** a conferência usava a má aderência da viga toda. A armadura dela não muda.
- **Cobertura:** cada ponto com a seção que resiste ali. Junto de um degrau no vão conta o concreto comum aos dois lados, abrindo 1:2 (14.6.2.3).
- **906 vigas das 11 obras:** lados de apoio em falta 2 → 0; avisos de cobertura 53 → 35; 41.469 → 41.077 kg.
- **Testes:** contas à mão em `tests/test_negativo_do_vao_no_apoio_d4453.py`. O da D-2705 foi refeito porque a seção de referência mudou; o MRd à mão é o mesmo.
- **Revisão independente:** a primeira reprovou por um degrau de altura e topo juntos no vão sem aviso (nenhuma das obras tem). A segunda, por degrau quase sem concreto comum:
  a viga saía com erro ou só com aviso. Corrigidos, com testes: ela é calculada e não atende.

**Reprocessar e reemitir (faltava aço):** OBRA-2 Cobertura V142. OBRA-12 Cobertura V212: a emenda de um negativo do vão ficava abaixo da mínima dele.

**Mudam sem falta de aço antes (quase todas com menos reforço):** OBRA-1 Superior V109 e Cobertura V206; OBRA-2 Cobertura V103, V109 e V128 e Ático V207;
OBRA-3 Cobertura V310; OBRA-5 Subsolo V16, Térreo V209, Cobertura V312 e V316 e Ático V409; OBRA-6 Superior V104, Cobertura V208 e Ático V318; OBRA-9
Térreo V11, Superior V201 e V205 e Cobertura V309, V312, V313 e V315; OBRA-11 Superior V114 e V118 e Cobertura-01 V210; OBRA-12 Térreo V27, Superior V114
e V126 e Cobertura V202; OBRA-13 Térreo V16 e Superior V110; OBRA-14 Térreo V2, Superior V116 e V128 e Cobertura V203; OBRA-15 Superior V201 e Cobertura V304.

**Ok visual:** Eng. Rodrigo, 27/12/2026. A seguir, o ponto P7 da Cobertura da OBRA-6 (V209, V208 e V202).
