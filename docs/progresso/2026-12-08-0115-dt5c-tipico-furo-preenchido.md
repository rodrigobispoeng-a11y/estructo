## 08/12/2026 — DT.5c Típico de furo preenchido com os dados da viga

- Item: DT.5c da frente DET. TÍPICOS. Lugar decidido pelo Eng. Rodrigo (cartão de 08/12/2026): área de detalhes típicos
  da folha de vigas. Hipóteses em D-1381.
- O que mudou:
  - `estructo/desenho/tipico_furo_viga.py`: `Medidas` (b, h, c, furo, topo, distância ao apoio, ℓb, peças sem a
    numeração, cartão de 08/12/2026) desenha o mesmo típico em verdadeira grandeza com números; sem viga é o genérico, idêntico ao
    aprovado (conferido por hash e por teste). `medidas_do_furo(res, arm, fa)`, `distancia_ao_apoio`, `agrupar`.
  - `estructo/aplicacoes/tipico_furo_vigas.py`: os documentos (detalhe típico da pasta Vigas, `aplicacao.tipo =
    tipico_furo_viga`), gerados com as vigas (`vigas_do_modelo.documentos`) e comparados/refeitos pelo «Detalhar».
  - `gerar_folhas`: os típicos de furo entram na folha de vigas do pavimento, no pé ou onde couber (como o «Adicionar
    detalhe típico»).
  - `importar_dxf_detalhe.importar(..., juntar=False)`: o desenho do Estructo não junta palavras (as cotas coladas).
- Testes: `tests/test_tipico_furo_viga_dt5c.py` (13) com oráculo à mão (caso do V.6c4b2 e furo circular que dispensa).
- Capturas: det-tipicos/dt5c/ (aprovado × preenchido; Det. F1 da V1 do edifício-modelo × preenchido; folha de vigas).
- Cartão de 08/12/2026: furos iguais de vigas diferentes num típico só, sem as posições.
- Pendências: ok visual do Eng. Rodrigo.
