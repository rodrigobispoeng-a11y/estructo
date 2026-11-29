## 29/11/2026 — S.13a Carga do pilar que nasce em viga na grelha

Pedido (coordenador, 29/11/2026, achado da rodada FRONTEIRA da ponte TQS × Estructo): a carga do P7, que nasce na V2 do
Piso 1, não chegava à viga na grelha.

- `estructo/analitico/pilares_nascendo.py`: pilares que nascem em viga na planta, carga dos pisos de cima (reações das
  grelhas de cima + peso dos lances) e a concentrada na barra da viga da grelha, com o momento do transporte (D-995).
- `vigas.processamento.grelha_carregada`: a grelha com as cargas e a dos pilares nascendo; `resolver_grelha` (vigas,
  lajes, punção e flechas) passa por ela. A transferência ao pórtico continua com `cargas.carregar_grelha` (sem a carga do
  pilar, que no pórtico é barra).
- Teste `tests/test_pilar_nascendo_carga.py` (oráculo à mão: VB simétrica entre P3 e P4, 10 kN/m × 4 m / 2 = 20,0 kN no
  P3; peso do lance 25 × 0,2 × 0,2 × 3 = 3,0 kN; equilíbrio da grelha de baixo; pórtico sem carga dobrada, Σ = 40,0 kN).
- FRONTEIRA (.estr da PONTE, números do TQS em `tqs-rodadas/R-fronteira/`): V2 do Piso 1 vão 1 Mk+ 66,2 → 180,8 kN·m
  pela grelha (TQS 180,1 pórtico, 164,6 grelha).

Pendências: S.13b (pórtico com a transição enrijecida, D-996; números do TQS com MULETR 10 e 1 já na D-996) e S.13c
(carga do pilar pela normal do pórtico enrijecido, como o TQS: 7,97 tf; a descida pelas grelhas dá 10,2 tf, e as
reações do P7 nas grelhas de cima batem com as do TQS). Achado ao lado, avisado à frente «Igualar grelha»: no #786 as vigas pelo pórtico caem
com vento (combinações não ELU somam casos de conjuntos diferentes).
