## 24/12/2026 — AUD: «Verificar seção» do pilar com a taxa máxima do critério

Achado na leitura a fundo dos pilares (pedido do Eng. Rodrigo de 24/12).

- O «Verificar seção» do editor de pilares usava sempre As,máx = 8 % de Ac. Com o critério `pilares_taxa_maxima` em outro valor (o TQS do
  escritório usa 9 %, D-2065), a tela podia dizer que não atende num arranjo que o dimensionamento aceita. Agora vale a taxa do critério.
- O memorial do pilar escrevia «0,08·Ac» na condição, mesmo com outra taxa na conta. Agora escreve a do critério.
- Com o critério no padrão (8 %) nada muda.

**Testes:** `tests/test_pilar_taxa_maxima_d2065.py` (à mão, 88,36 cm² entre 80 e 90) e `tests/test_grampo_editor_pilar.py` (pelo editor).
