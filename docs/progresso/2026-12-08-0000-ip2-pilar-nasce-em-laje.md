## 07/12/2026 — IP.2 Pilar que nasce em laje apoiado no pórtico

- Item: IP.2 (fila da IP.1; obra OBRA-10 parava no γz 4,3 porque os P302–P307 do ático nascem na laje e ficavam soltos
  no pórtico). Hipóteses em D-1371.
- O que mudou:
  - Pórtico (`vinculo_da_base`): a base do pilar que nasce em laje tem vínculo só em UZ; giros e plano livres.
  - Pórtico (`faixas_de_laje`): essa base ganha faixas da laje no plano (D-1050); o apoio só vertical não conta como
    preso no plano.
  - Grelha (`pilares_nascendo`): o pilar que nasce em laje leva a carga à barra de laje mais perto do centro (a até
    0,50 m), pela normal do pórtico no processamento das vigas e pela descida na transferência
    (`transferencia._com_pilares_em_laje`), porque a reação do apoio vertical não volta para a estrutura.
- Testes: `tests/test_pilar_nasce_laje_ip2.py` (vínculo e faixas por construção; peso do lance 3,0 kN à mão; equilíbrio
  do pórtico transferido); `test_portico_faixa_laje_s11e3d` passa a exigir o apoio no lugar do erro de mecanismo (Q5).
- Medido na OBRA-10: γz 4,3 → 1,13; N na base dos P302–P307 a 0–22 % do TQS.
- Pendências: Modelo VI (G08) para o momento na base vindo da laje; os apoios elásticos da IP.1 (P309–P315) descem
  centenas de metros no pórtico do Modelo IV (no TQS a laje do Modelo VI os apoia); não mudam o γz.
