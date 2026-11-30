## 22/11/2026 — P.17o Viga que cruza a laje divide a laje

Pedido do Eng. Rodrigo (19h57 Cuiabá): a viga lançada sobre a laje deixava só o lado do título como laje; no
edifício-modelo a viga invertida da cobertura cruzava uma laje única.

O que mudou:
- `ajustar_lajes` divide a laje cruzada pela viga ou pelo bordo novo ou movido: o título fica com a laje original e as
  outras partes viram lajes novas com as mesmas propriedades; abertura inteira na parte nova muda de laje; viga que
  corta furo ou abertura não divide (D-510).
- `dividir_pelas_vigas` para os modelos gerados; cobertura do edifício-modelo dividida pela V20.
- Variantes: `vigas_contorno` fora da comparação (ids).
- Testes: `tests/test_laje_sem_contorno.py` (áreas calculadas à mão no comentário).
- Capturas: `docs/capturas/p-17o-*.png`.

Pendências: confirmação da D-510; regerar o arquivo do edifício-modelo na pasta do projeto.
