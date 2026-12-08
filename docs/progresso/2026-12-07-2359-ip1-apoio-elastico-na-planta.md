## 07/12/2026 — IP.1 Fundação fictícia do TQS com apoio elástico na planta

- Item: IP.1 (T.10q no ROADMAP; achado da comparação de emissão em lote de duas obras reais: P309–P315 da cobertura
  de uma, P903–P910 da cobertura e do ático da outra). Hipóteses em D-1370.
- O que mudou:
  - `Pilar.apoio_na_planta` e `Pilar.mola_base_vertical` (modelo; validação aceita nascer e morrer na mesma planta
    quando é apoio na planta; `plantas_do_pilar` vazio, sem lance físico).
  - `importar_ldf._apoios_na_planta`: o FUNDACAO sem bloco com `APO 'EC' CML … ELA …` vira o apoio, com as molas em kN.
  - Pórtico: nó da planta com as 6 molas (`apoio_na_planta`), vigas apoiadas nele como num pilar que morre ali, sem
    o trecho flexível P1; `vinculo_da_base` com a mola em Z.
  - Grelha: apoio elástico contínuo com as molas do CML (sem G7/G11).
  - Consistência: o apoio apoia as vigas (C-04) e é ele mesmo apoio (C-05).
  - Ida ao TQS: o apoio fica de fora, com aviso.
- Testes: `tests/test_tqs_apoio_na_planta.py` (LDF sintético no formato do real; molas diferentes por grau para
  conferir a ordem; contraprova sem o APO).
- Pendências: ida pela API; símbolo do apoio na planta do modelador (hoje só nos avisos e no pórtico).
