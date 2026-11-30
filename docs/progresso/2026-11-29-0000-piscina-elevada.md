## 28/11/2026 — Piscina: parede externa contínua e piscina elevada (PS.6a a PS.6c)

- Fôrma da prainha (17h45 a 17h50): parede externa contínua (um título por parede lançada), borda das lajes em linha
  cheia, a face da parede do degrau que não é borda de laje pontilhada (em traços, sai igual na tela e no DXF).
- Horizontais da parede externa contínuas de canto a canto no degrau (cartão das 17h52): a emenda por traspasse saiu
  (D-833 atualizada); a fileira contínua conta na parte de maior As; barra acima de 12 m gera aviso.
- PS.6a, piscina elevada (cartão das 17h19, «Cascas sobre as vigas e pilares», D-834): `Piscina.elevada`; os apoios
  são os eixos das vigas e os pilares do pavimento sob o fundo, articulados por penalidade; sem solo (casos PP e AGUA,
  combinações Vazia e Cheia); reações por apoio, conferência do equilíbrio no veredito e na memória.
- PS.6b: as reações vão ao edifício como cargas concentradas nos nós de apoio (Permanente, como a água do reservatório
  da D-470); o fundo sai da grelha e do somatório; propriedade «Elevada» na janela da piscina.
- PS.6c: as vigas de apoio aparecem em seção no corte do detalhe, com o título ao lado.

Testes com contas à mão: `test_piscina_elevada.py` (equilíbrio 200,7 + 142,56 kN; modelo 150,8 + 96,0 kN; vigas no
corte), `test_piscina_elevada_edificio.py` (somatório e balanço da grelha 253,14 kN no centro (2,00; 1,25)).

Pendências: o pórtico não tem teste próprio da carga da piscina (passa pelo mesmo caminho da carga pontual, D-461);
pilares de apoio no corte.

Ok visual do Eng. Rodrigo em 28/11/2026, 18h09 (Cuiabá): detalhe da piscina elevada aprovado.
