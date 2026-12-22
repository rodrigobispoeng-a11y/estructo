# ADR-0015 — Análise P-Δ global (2ª ordem geométrica do pórtico, S.11e)

Estado: Aprovado pelo Eng. Rodrigo em 28/11/2026 11h06 Cuiabá (cartão: «Dois passos, rigidez geométrica») | Data: 28/11/2026 | Gate: G09 (estabilidade e P-Delta, CT-11). Revisa a
condição do ADR-0009 («análise não linear geométrica G09»).

## Contexto

O γz (15.5.3) com a majoração 0,95·γz (15.7.2) só vale até γz = 1,3. Acima disso, e como alternativa abaixo dele, a NBR
6118 aceita a análise de 2ª ordem global pelo processo P-Δ. O PLANEJAMENTO (6.5) pede P-Δ global com cobertura
declarada, sem aplicar γz sobre esforços já tratados por P-Δ, e superposição só onde a formulação deixa (6.4).

O TQS (texto público «P-Delta com consideração de rigidez axial», tqs.com.br/v13/Pdf/PdeltaTQS.pdf): análise linear das
cargas verticais; os esforços normais delas atualizam a rigidez do modelo (rigidez geométrica); as cargas laterais
são resolvidas não linearmente a partir dessa rigidez; o resultado é a soma das duas partes. O TQS lista RM2M1
(relação entre os momentos de 2ª e de 1ª ordem) por combinação.

## Opções

A. **P-Δ em dois passos com matriz de rigidez geométrica (recomendada)**. Passo 1: os casos verticais da combinação,
   lineares, dão o N de cada barra. Passo 2: K + KG(N) com a matriz geométrica de barra (só o termo P-Δ, «corda»:
   N/L nas translações transversais, Przemieniecki, Theory of Matrix Structural Analysis; McGuire, Gallagher e Ziemian,
   Matrix Structural Analysis, 2ª ed., cap. 9) e as cargas horizontais da combinação; resultado = passo 1 + passo 2.
   Mesmo esquema do TQS. Um sistema linear a mais por caso horizontal da combinação (o N só das verticais é fixo,
   sem iteração).
B. Cargas horizontais fictícias iterativas por piso (Lai e MacGregor; Wight e MacGregor, Reinforced Concrete, cap. 12):
   ΔHi = ΣPi·(ui − ui−1)/hi, resolvido no solver linear atual até convergir. Não mexe no núcleo, mas exige pisos bem
   definidos (diafragma), falha em pilares sem piso comum e em níveis intermediários, e não é o que o TQS faz.
C. Análise não linear geométrica completa (corrotacional, Newton-Raphson). Mais geral, muito mais cara, fora do
   escopo do G09 (fica para a 2ª ordem local e casos especiais).

## Decisão proposta

Opção A no núcleo do solver (`analitico/solver/nucleo.py` recebe KG opcional; `snapshot.resolver_snapshot` ganha a
análise P-Δ por combinação), com:
- rigidez de ELU da combinação (conjuntos e redutores de 15.7.3, os mesmos do γz);
- RM2M1 por combinação = 1 + ΔM/M1 com os deslocamentos finais do P-Δ (D-372), na janela «Estabilidade global»;
- quando a combinação usa P-Δ, os horizontais não recebem 0,95·γz (PLANEJAMENTO 6.5);
- critério para ligar o P-Δ: «γz > 1,3», «sempre» ou «nunca» (padrão «γz > 1,3», só onde o γz não vale).

Oráculos:
1. Balanço com P e H no topo (à mão): rigidez lateral condensada 3EI/L³ − P/L, então u = u1/(1 − P·L²/(3EI)).
2. Pórtico de livro com P-Δ resolvido (McGuire, Gallagher e Ziemian, exemplo do cap. 9, ou IBRACON vol. 2, B12,
   se houver exemplo com P-Δ), a escolher na implementação.
3. Consistência: RM2M1 = 1 + ΔM/M1 (D-372) coincide com o γz no balanço com as cargas no topo (série geométrica
   exata) e fica perto dele nos edifícios regulares.

## Consequências

- Mexe no núcleo do solver (G04 aprovado): os testes do G04 continuam valendo com KG = 0.
- Combinações com P-Δ não se superpõem: cada uma é resolvida inteira (custo: um sistema por combinação de ELU com
  vento acima do limite).
- Comparação com o TQS no Mod-Padrão (CT-11) antes de declarar paridade.

## Implementação (S.11e, 28/11/2026)

- `nucleo.rigidez_geometrica` e `Elemento.n_geo`; `snapshot.resolver_snapshot(..., normais=)` põe o N da barra em
  todos os trechos dela.
- `analitico/p_delta.py`: `resolver_combinacao` (passo 1, passo 2, soma, RM2M1, `Instavel`).
- `estabilidade.com_p_delta` e o critério `p_delta_aplicar` («γz > 1,3», «sempre», «nunca»); coluna RM2M1 na janela.
- S.11e2: `p_delta.segunda_ordem` dá ao dimensionamento dos pilares o mapa da 2ª ordem global com as combinações do
  P-Δ (casos horizontais resolvidos com K + KG, chave própria por combinação) pelo mesmo critério; o 0,95·γz não se
  aplica a elas. D-373: o deslocamento das verticais fica de 1ª ordem (como o TQS).
- Fica para a S.11e3: a comparação com o RM2M1 do PORALF no Mod-Padrão (CT-11).

## Alteração (S.11e3f, 30/11/2026, D-1053, aprovada pelo Eng. Rodrigo no cartão «Consistente, como o TQS»)

- A matriz geométrica padrão passa a ser a consistente da barra (funções de forma cúbicas, McGuire, Gallagher e Ziemian,
  cap. 9; Przemieniecki, cap. 15), como o TQS usa no P-Δ. A «corda» N/L do texto acima continua disponível pelo critério
  `p_delta_matriz_consistente` = 0. O oráculo 1 continua valendo para a «corda»; a consistente tem o seu (balanço com a
  matriz condensada à mão, conferido pela solução exata da viga-coluna) em `tests/test_p_delta.py`.

## Alteração (VI.10d8d, 11/12/2026, D-1961, aprovada pelo Eng. Rodrigo no cartão «Sim, N/γf3 com critério»)

NBR 6118, 15.3.1: a rigidez geométrica usa N/γf3 (critério `p_delta_gama_f3`, padrão 1,1) e o ΔM do RM2M1 é
Σ (P/γf3)·u; os efeitos do passo 2 já saem × γf3 porque o caso horizontal é linear com o N fixo. Como o TQS (1,4/1,1).
