## 10/12/2026 — OBRA-3 R02: lajes da Cobertura (folhas 028 e 029)

- L301 e L314 (contorno não retangular) ficam fora do detalhamento automático, mas com a armação das duas faces
  importada do TQS (ARP/ARN) as barras delas já saem na planta, do desenho do TQS. Agora levam nome e «h=» dentro do
  contorno, longe das barras e chamadas (`laje_desenho._nomear_recusadas`), e não a tarja «NÃO DETALHADA».
- Sem a armação do TQS, a tarja da laje em «L»/«U» vai no quadrado do círculo inscrito em volta do polo de
  inacessibilidade (`_caixa_da_tarja`): a faixa da L314 passava pela caixa inteira, saía da planta e o projeto de
  fabricação das vigotas não cabia ao lado dela.
- Com as vigotas do TQS (main com o #1144), as lajes saem em 2 folhas como a entrega 027/028.
- Testes em `tests/test_lajes_cobertura_obra3_10_12.py`. Lado a lado em privado/OBRA3-EMISSAO/r02/028..029-lajes-cob-*.
