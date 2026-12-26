## 05/12/2026 — L.7c5: armadura de canto da laje maciça apoiada

- **O que mudou**
  - Novo `estructo/lajes/cantos.py`. No canto entre duas bordas apoiadas sem continuidade, garante em cima, em cada
    direção, As ≥ 0,5 × a maior As positiva numa região de lx/5 a partir das faces das vigas (Pinheiro, Muzardo e
    Santos 2003, 11.10).
    - Conta o negativo de borda que já passa ali.
    - Acrescenta só as barras que faltam, intercaladas nos espaços, com a forma do negativo de borda e ℓb além da
      região.
  - `processamento._cantos` roda depois das faixas e antes do colapso progressivo. Fica de fora da treliçada, da
    nervurada e da lisa.
  - Critérios novos:
    - `lajes_canto_armadura`;
    - `lajes_canto_fracao_as` (0,5);
    - `lajes_canto_extensao` (0,20).
  - Planta negativa:
    - uma barra representativa por direção e por canto, sem a linha da faixa e sem as medidas;
    - a chamada em duas linhas a partir do cruzamento, com o lado escolhido por canto (`Ferro.lado_chamada_laje`,
      opcional; sem ele a saída fica igual);
    - a largura «(L)» da faixa vizinha recua para sair da chamada de canto;
    - no fim, a busca dos tocos do furo (`_posicionar_faixas_dos_tocos`) também escolhe a barra representativa, o lado
      e o recuo da chamada de canto pelo menor custo.
  - Melhoria geral: o título da viga sem lugar ao longo da face passa para o outro lado da viga, se lá couber.
- **Testes**
  - `tests/test_laje_macica_canto.py`: 6 testes, com oráculos à mão. Cobrem:
    - 2 ø 6,3 C=150 por direção nos 4 cantos da laje 4 × 5;
    - a faixa própria sem negativo de borda;
    - o CT-25a atendido só pelo negativo de borda;
    - os cantos com continuidade ou borda livre;
    - os critérios;
    - as chamadas sem tocar outros textos.
- **Dúvidas**: D-1140, com as hipóteses 1 a 6. A faixa D-1140..D-1149 fica para as lajes.
- **Pendências**
  - L.7c4b: o U nas faces do furo grande e as diagonais.
  - Canto apoiado-engastado: hoje fica sem armadura de canto, porque a continuidade já põe o negativo.
  - Com o furo do CT-25d, dois cantos ficam com chamadas encostadas, porque os negativos de borda cortados no furo
    descem para perto dos cantos. Fica para a L.7c4b.
