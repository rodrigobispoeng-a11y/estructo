## 10/12/2026 — VI.10d8 Rigidez lateral do pórtico × TQS (OBRA-4)

- Item: VI.10d8 (obras reais × TQS). Desde o BOT.1 (D-1420, correto) a 2ª ordem da OBRA-4 era recusada: γz 1,33–2,32
  contra 1,285–1,355 do TQS (PORALF, Modelo IV).
- Diagnóstico (scripts fora do repo): leitor e solver independente do FOR0001.POR, que reproduz os deslocamentos do
  FOR0001.RSX por piso a 3–8 %; o vento do TQS (casos 8 e 10) aplicado no nosso pórtico, deslocamento médio por piso.
  Pilares do andar típico iguais aos do TQS (I×0,8). A diferença estava nos núcleos: as vigas de acoplamento levavam
  1/3 do momento do TQS.
- O que mudou: `estructo/analitico/solver/snapshot.py`, o braço rígido da ligação P1 fica do lado do pilar, como o
  .POR (D-1550). Teste `test_p1_s3f.py::test_braco_rigido_do_lado_do_pilar`.
- Medido (nosso/TQS por piso, OBRA-4 com o #1202): X 1,34–1,85 → 0,81–1,29; Y 1,2–1,35 → 0,93–1,24. Momento dos
  pilares (maior |M| das pontas, verticais característicos, × CARPIL), mediana do erro: OBRA-2 21 → 16 %, OBRA-3
  52 → 46 %, OBRA-9 47 → 30 %, OBRA-12 37 → 16 %, OBRA-13 47 → 36 %.
- Pendências: D-1551 (ler o CRITPOR.DAT: LEPMOL 3,0 na OBRA-4) e D-1552 (base do pilar pela HFUN × apoio no topo do
  bloco no TQS), abertas.
