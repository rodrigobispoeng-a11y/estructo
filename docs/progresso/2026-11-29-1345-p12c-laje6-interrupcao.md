## 29/11/2026 — P.12c-laje6: linha de interrupção nos lados contínuos da calculadora de laje

- Pedido do Eng. Rodrigo (29/11 09h30 Cuiabá, captura marcada): mostrar que a laje continua nos lados contínuos.
- O que mudou: `lajes.calculadora.plantas` acrescenta, em cada lado contínuo (vizinha igual ou engaste), as faces das
  vigas perpendiculares seguindo além da viga comum e uma linha de interrupção em zigue-zague (NBR 8403, nível da
  forma), 5 mm depois do que já passa da viga (ferros, faixas, chamadas), com trecho mínimo de 12 mm. Com o lado de
  cima contínuo, título e escala sobem o necessário. Só a calculadora; a planta do pavimento não muda.
- Testes: 2 em `test_calculadora_laje_plantas.py` (interrupção só nos lados contínuos e além dos ferros; título acima).
- Pendências: ok visual (RV-791).
