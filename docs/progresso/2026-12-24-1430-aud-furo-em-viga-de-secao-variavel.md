## 24/12/2026 — AUD: furo em viga de seção variável com a seção do trecho

Leitura linha a linha dos módulos de cálculo (pedido do Eng. Rodrigo de 24/12). O furo da viga com seção ou desnível por
trecho (D-411, D-798) era tratado com a altura da viga, e não com a do trecho em que cai (a ida ao TQS já usava a certa):

- furo pela Base ou pelo Eixo: a profundidade saía errada. Num trecho 20/30 de uma viga 20/50, o furo a 10 cm do fundo
  ficava fora do concreto («banzo» de −10 cm no corte);
- a verificação de 13.2.5.1 e a armadura do furo usavam o b e o h da viga;
- a conferência do modelo aceitava o furo que não cabe no trecho;
- no trecho rebaixado, a elevação e o furo inserido no editor mediam do topo mais alto.

Agora todos usam a seção e o topo do trecho. Vigas de seção única não mudam.

**Testes:** `tests/test_vigas_furo_secao_variavel_aud.py` (4: conta à mão e igualdade com a viga inteira de 20/30).

**Pendência:** ok visual do Eng. Rodrigo (muda o desenho do furo nessas vigas).
