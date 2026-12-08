## 08/12/2026 — DT.5 Detalhe típico de reforço de furo em viga

- Item: DT.5 da frente DET. TÍPICOS (cartão do Eng. Rodrigo de 07/12/2026: desenhar o detalhe de furo em viga, que a
  biblioteca do escritório não tem). Hipóteses em D-1319.
- O que mudou:
  - `estructo/desenho/tipico_furo_viga.py`: o detalhe DET-REFORCO-FURO-VIGA (Vigas, 1:25): elevação junto do apoio
    (furo com o X, N1 acima e abaixo, N2 de suspensão, N3/N4, cota 2h e cadeia lb | Ø | lb), corte A-A, croquis de N3 e
    N4 e notas da NBR 6118:2023 13.2.5.1 (Emenda 1:2026) e 21.3. Desenhado em DXF nas camadas da planta de fôrmas e
    lido pela mesma importação dos típicos do escritório (níveis, textos 4/3,2/2 mm, cota 2 mm), com chamadas nativas
    (seta 1,5 mm) e `chamadas_tipicos.afastar`.
  - `importar_dxf_detalhe.importar(..., chamadas=False)`: não converte linhas do DXF em chamadas (o desenho já as traz).
  - `tools/tipico_furo_viga.py`: põe o detalhe na biblioteca padrão (fora do repositório), com o mesmo id se já existir,
    camadas que faltam pela legenda PADRÃO-PENAS e gravação compacta (23,7 MB).
- Testes: `tests/test_tipico_furo_viga.py` (7): condições de dispensa e ℓb à mão, padrão dos típicos, chamadas, zero
  texto × linha/texto, notas sem texto da norma, ida e volta na biblioteca.
- Pendências: ok visual do Eng. Rodrigo (capturas em det-tipicos/dt5/); biblioteca do PC só quando ele pedir.
