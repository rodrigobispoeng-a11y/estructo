## 24/12/2026 — PRE.3: dados do edifício pré-moldado

**O que mudou**
- Dados do edifício › Gerais ganhou «Tipo de estrutura»: moldado no local (padrão) ou pré-moldado. O pré-moldado liga a funcionalidade
  «Pré-moldados» do projeto (o desfazer desliga) e abre a aba «Pré-moldados».
- Na aba, por vigas, pilares e lajes: fck final, de saque e transporte e de levantamento, fabricação e cobrimento. Em branco vale o
  automático, em cinza no campo.
- Cobrimento mínimo da NBR 9062:2017 9.2.1.1 em `estructo/normas/pre_moldados_9062.py`; dados e regras em `estructo/modelo/pre_moldado.py`.
- Critérios novos (categoria «Pré-moldados»): fração do fck no saque (0,30) e no levantamento (0,70) e «nunca abaixo de 15 MPa» (desligado).
- Avisos na Central e na janela: fck transitório abaixo de 15 MPa, levantamento menor que saque, fck final abaixo do mínimo da CAA e
  cobrimento abaixo do mínimo. Com C40 e os critérios iniciais o saque dá 12 MPa e o aviso aparece (D-2781).
- Arquivo e template gravam os dados; arquivo anterior abre como moldado no local, com a mesma assinatura e o mesmo hash.

**Testes:** `tests/test_pre_moldado_dados_pre3.py`, com o cobrimento conferido à mão nas quatro classes de agressividade.

**Pendências**
- Nenhum cálculo ou prancha usa estes dados ainda; a PRE.4 é a primeira.
- Conferir na PRE.2 os valores iniciais do TQS para vigas e lajes (D-2785).
