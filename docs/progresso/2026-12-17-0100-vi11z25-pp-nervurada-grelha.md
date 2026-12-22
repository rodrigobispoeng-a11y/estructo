## 17/12/2026 — VI.11z25: peso próprio da nervurada na grelha do TQS (D-2355)

- **Item:** obra-padrão × TQS, vigas do Piso 2 junto da L9 (V4 vão 1, V1 vão 4).
- **O que mudou:** roteiro `tools/tqs_ponte/sonda_faixa_nervurada.py` (monta e processa no TQS do notebook sondas de 1
  painel com laje nervurada variando fôrma, capa, altura e largura da faixa de borda, e mede a carga de PP por seção do
  .GRE, a carga lançada do GREFOR e o volume da listagem); copia o FABNER.DAT de fábrica da V26 para a pasta da sonda
  (o do modelo-padrão é antigo e não tem as fôrmas N125 nem PavPlus). Dúvida D-2355 com o achado e as medidas.
- **Resultado:** a diferença das 3 vigas é a distribuição do PP da nervurada (carga fixa por seção no TQS × por volume
  no Estructo); regra da nervura achada, a da faixa de borda ainda não. Sem mudança no cálculo nem no placar.
- **Pendências:** sonda com o tamanho da laje variando; critério «PP da nervurada como o TQS»; Transição V5 vão 1.
