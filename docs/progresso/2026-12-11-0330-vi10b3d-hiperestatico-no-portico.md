## 11/12/2026 — VI.10b3d: hiperestático de protensão no pórtico

- Leitura do TQS (OBRA-3, só leitura): as 3 RPUs ficam SOBRE vigas (02-SUPERIOR: RPU 1 de 1,00 m na V901 e RPU 2 de
  0,30 m na V902; 03-COBERTURA: RPU de 0,19 m na V901). No FOR0004M.GRE e no FOR0001.POR o caso 5 tem o «ENGAST» (P·e
  da RPU inteira) só nas barras dessas vigas, igual na grelha e no pórtico (|My| máx 28,2 tf·m na V901 do Superior);
  as lajes chegam pela transferência («FORCAS»/«CARREG»). O C8 da Cobertura (V305, V319) vem do hiperestático das
  vigas protendidas do Superior e da Cobertura, pelos pilares.
- `lajes/hiperestatico.py`: RPU com viga dentro da faixa dá o P·e às barras da viga (`momentos_na_viga`, D-1663);
  na barra longa (uma por vão no pórtico) o par das pontas é o ajuste linear de mínimos quadrados de M1(x), que dá
  exatamente as forças de engastamento da curvatura livre; `pavimento_efetivo` calcula o hiperestático das RPUs sem o
  «Calcular hiperestático» (cópias, o modelo não muda); `portico_com_hiperestatico` põe o caso e os engastamentos no
  pórtico; `grelha_da_transferencia` leva o caso à grelha da transferência (antes, D-1159, ela ficava sem ele).
- `pilares_do_modelo.portico_resolvido`: o caso no pórtico e as combinações com γp 1,2 e, repetidas, 0,9 (as 0,86/0,64
  do TQS × 1,4). `combinacoes.combinacoes` deixa o caso do tipo «protensão» fora do gerador.
- Critério novo `lajes_prot_hiperestatico_portico` (padrão Sim). A grelha das lajes e o editor seguem como na LP.4
  (só com o «Calcular hiperestático»).
- Testes novos `test_lajes_protendidas_hiper_portico.py` (6): ajuste linear da parábola (−2P·a/3 à mão), contínua de
  2 vãos com UMA barra por vão dá P·a no apoio (com os valores dos nós daria 0), faixa da viga, gerador de combinações,
  grelha e pórtico do edifício-exemplo com a RPU sobre uma viga (autoequilíbrio, critério desligado).
- OBRA-3 (|M| máx do caso HIPER, kN·m, Estructo × TQS): V305 25,3 × 28,4; V319 25,1 × 27,3; V321 11,0 × 13,8; V304
  10,9 × 11,6; V901 Cobertura 20,0 × 22,6; V901 Superior 102,5 × 129,2; V902 23,5 × 20,7 (antes, 0 em todas). A sobra é
  a força: a P∞ do Estructo fica 9 % abaixo da do RPU-DAT; escalada pela força do TQS, V305 27,8 e V319 27,6 (D-1664,
  fatia VI.10b3e).
- Pendente: VI.10b3e (força das RPUs importadas); Modelo VI sem a ação das lajes pela grelha (as barras de laje do
  pórtico recebem o engastamento direto, não conferido no TQS).
