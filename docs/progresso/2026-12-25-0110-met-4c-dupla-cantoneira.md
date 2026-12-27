## 25/12/2026 — MET.4c: dupla cantoneira na calculadora «Perfil metálico»

- Família «Dupla cantoneira em T», com as cantoneiras do catálogo, o afastamento da chapa e as ligações intermediárias: automáticas (o menor
  número que atende a 5.3.6.1 e 5.2.8.2) ou digitadas, soldadas ou de aperto normal.
- O momento é verificado com o sinal: mesa comprimida ou abas comprimidas. A seção cotada e o 3D mostram as duas peças e as chapas.
- Cortante da dupla cantoneira pela 5.4.3.4 (duas abas, kv = 1,2): a MET.4b contava uma aba só, a favor da segurança.

**Conferência:** `tests/test_aco_dupla_cantoneira_met4c.py`, com contas à mão. Captura: `docs/capturas/met-4c-dupla-cantoneira.png`.

**Pendências:** flexão da dupla cantoneira no plano das mesas não é verificada (a calculadora recusa e diz o motivo); MetalCheck (MET.6).
