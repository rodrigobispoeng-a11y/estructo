## 30/11/2026 — S.13c Carga do pilar que nasce em viga pela normal do pórtico enrijecido

Item: S.13c (fecha o S.13; D-1055 respondida pelo Eng. Rodrigo: normal do pórtico, como o TQS).

O que mudou:
- `analitico/pilares_nascendo.normais_do_portico`: a normal na base do primeiro lance de cada pilar que nasce em viga,
  caso vertical a caso, no pórtico com a transição enrijecida (D-996) ou, sem ele, no principal.
- `pilares_nascendo.carregar`: com o critério novo `grelha_transicao_normal_portico` (padrão 1) e a normal disponível,
  a carga na grelha é a normal; sem o pórtico resolvido continua a descida (D-995), com o aviso K4-NASCENDO-DESCIDA.
- `vigas.processamento.resolver_grelha(..., portico=)` e `processar_pavimento` passam o pórtico; o global com
  processos refaz a planta com pilar nascendo depois que o pórtico fica pronto (no serial ele já vem antes).
- Teste: `tests/test_pilar_nascendo_normal_s13c.py` (caso isostático: VB em balanço só sobre o P3, normal pelo corpo
  livre 40,0 kN permanente e 20,0 kN variável; hiperestático leva a normal do enrijecido; critério 0 e sem pórtico
  mantêm a descida 20,0 kN; MULETR 1 usa o principal; global serial e com processos).

FRONTEIRA (exemplos/Edificio-fronteira-TQS.estr), carga do P7 na V2 do Piso 1: 8,38 tf pela normal (TQS 7,97;
descida 9,25).

Pendências: EXTREMOS (modelo no notebook) a refazer pela ponte com a normal.

Revisão: aprovada. Ajustes da lista: aviso K4-NASCENDO-CASO para caso da grelha sem normal no pórtico; critério lido
uma vez por planta. Fica para depois: no global com processos a planta refeita recebe o ELU do pórtico duas vezes
(custo, mesmo resultado).
