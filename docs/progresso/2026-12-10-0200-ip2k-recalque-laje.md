## 10/12/2026 — IP.2k: recalque da laje na base do pilar que nasce em laje (D-1410) e diagnóstico do resto do momento

- `transferencia._giros_da_laje`: a carga de Thévenin na base passa a K·(uz0, θx0, θy0) (antes sem uz0, D-1373).
- Critério `portico_recalque_da_laje` (padrão 1).
- Teste novo: carga nodal = K·u0 inteiro; diferença para o critério 0 = K·(uz0, 0, 0); a base desce mais.
- OBRA-10 (pórtico, G+Q): uz da base −28 × −30 mm do TQS (antes −3,7); N do P302 0,90 × 0,88 (antes 1,04). Momentos quase
  iguais aos de antes.

Diagnóstico do resto do momento (pórtico do Estructo × FOR0001.RSX e FOR0007M.RSX do TQS):
- Decomposição do momento da base pela barra do pilar (k = 81 tf·m pela própria barra do TQS): o que falta vem do giro
  da laje na base (P303 −0,48, P304 −0,62, P307 +0,36 tf·m) e do deslocamento horizontal da base e do topo (até ±0,5,
  com sinais que se compensam); o giro do topo pesa ±0,1 a 0,2.
- Descartados: acoplamento entre os seis pilares na mesma laje (termos cruzados < 0,3 % da diagonal); seções e malha
  da laje (vigotas, faixas, 1086 nós coincidentes, inércias 0,3·Ic e pontas plastificadas iguais ao FOR0007M.GRE);
  vigas do ático (14 × 20 e seções T iguais às 36 a 39 do .POR); ligação do pilar à laje como o TQS (nós nas faces,
  quatro cantos rígidos e pontas I/40 do NERVURA.DAT), que piorou P302 e P305.
- Resto: no Modelo VI o TQS condensa a laje da cobertura e a do ático no pórtico (vigas divididas nos nós da laje,
  laje como diafragma rígido no plano). Igualar exige a laje dentro do pórtico (Modelo VI) nessas plantas: decisão do
  Eng. Rodrigo.
