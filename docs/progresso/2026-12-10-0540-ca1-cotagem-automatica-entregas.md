## 10/12/2026 — CA.1 cotagem automática da fôrma no nível das entregas

- Novo `estructo/desenho/cotagem_cadeias.py`: envoltória por lado (R2/R3), painéis e cadeias internas (R7), pilar
  localizado nas duas direções (R8). `cotagem_automatica.py` usa o módulo; padrão do critério
  `formas_cotagem_cotar` com «Quatro lados», «Cadeias internas» e «Linhas além dos títulos».
- Regras e fontes em docs/desenho/REGRAS-COTAGEM-FORMAS.md; dúvidas D-1480..1485 (hipóteses adotadas).
- Testes: tests/test_cotagem_cadeias_ca1.py (pórtico sintético cotado à mão); G.17 com as espécies antigas.
- Pendências: cruzamento de textos entre cadeias internas; parâmetros nos critérios.
