## 19/12/2026 — VI.11z34: negativo do apoio interno com o aℓ de cada lado (D-2362)

- **Item:** obra-padrão × TQS, fila da frente A, item 4 (negativo por lado, desenho: encurtar o lado menor, D-2313).
- **O que mudou:** `vigas/armacao.py`: as pontas do negativo de apoio saem com o aℓ do vão de cada lado (18.3.2.3.1),
  não com o maior dos dois; a memória mostra os dois aℓ.
- **Testes:** `tests/test_vigas_negativo_al_por_lado_d2362.py`; as 227 dos testes de armação das vigas seguem passando.
- **Medido:** obra-padrão, só a Transição V5 muda (−2,0 kg; negativos do P7 e do P8 14 cm mais curtos de um lado).
- **Pendências:** ok visual do Eng. Rodrigo (muda prancha).
