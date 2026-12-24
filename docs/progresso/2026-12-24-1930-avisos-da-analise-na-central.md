## 24/12/2026 — Revisão linha a linha do código (4): avisos da análise na Central

Os avisos da grelha e do pórtico ficavam só dentro do resultado e o usuário não via que uma carga lançada tinha ficado fora da análise. A
PRE.6b levou à Central o aviso da laje no pilar da peça; aqui entram os que apontam resultado contra a segurança:

- carga que não entra: pontual, cobertura, reservatório, escada, empuxo e pilar que nasce sem viga ou laje que o receba;
- apoio, articulação, mola ou junta do lançamento que o modelo não tem.

O aviso leva ao elemento e à planta, sai uma vez quando a grelha e o pórtico acusam o mesmo e continua aviso, sem bloquear o Processar. As
hipóteses do modelo e as medidas aproximadas seguem só no resultado, para não encher a lista: o edifício-exemplo completo passa a mostrar
um aviso, o do pé da escada E1 sem planta na cota dele.

Testes: `test_central_analise.py` e `test_central_avisos_p13c.py`.
