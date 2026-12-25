## 24/12/2026 — AUD: nervura com estribos sem «NÃO ATENDE» falso no memorial

Achado na leitura a fundo das lajes (pedido do Eng. Rodrigo de 24/12).

- Na laje nervurada em que VSd passa de VRd1 e os estribos atendem (19.4.2), o memorial em PDF dizia «NÃO ATENDE» no cortante da
  nervura, embora o dimensionamento e a planta a aprovassem. Agora mostra a verificação dos estribos de cada trecho (Asw necessária ×
  adotada, VRd2, Vc e fywd), como já fazia na treliçada junto do shaft. Sem estribos, continua reprovando.
- Nenhum cálculo muda.

**Testes:** `tests/test_memorial_m5_lajes.py` e os 49 testes dos memoriais de lajes.

**Reemitir:** memoriais de lajes nervuradas com estribos nas nervuras.
