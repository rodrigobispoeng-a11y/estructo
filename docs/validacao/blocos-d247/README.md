# Roteiro CT-D de blocos: os dois casos do estudo da D-247 (Q.5k3)

Pedido na D-247 (item 5) e no estudo (`docs/blocos/ESTUDO-D-247.md`, seção 9): refazer no TQS V26 os dois blocos que
mostraram a lacuna entre «bloco rígido» (22.7.1) e «bielas dentro da faixa» (22.3.1), com h = 0,60 e 0,80 m, e
comparar. Os arquivos desta pasta saem de `python tools/validacao_blocos_d247.py`.

- `casos.json`: entrada de cada caso em kN e m (contorno, altura, fck, d', estacas, pilar, esforços de cálculo).
- `resultados.json`: o que o Estructo dá hoje (reações R1 e R2; a treliça B3 resolvida ou o motivo da recusa; As do
  B3 e do B2 por direção).

| Caso | Bloco | Esforços (ELU) | Estructo hoje (28/11/2026) |
|---|---|---|---|
| CT-B1-h60 | 4 estacas, pilar 20 × 80, h = 0,60 | N = 1000 kN, Mx = 50 kN·m | B3 recusado: mecanismo, resíduo 60,7 kN (estudo, 2.1) |
| CT-B1-h80 | idem, h = 0,80 | idem | B3 resolve: As 10,09 (x) e 7,74 (y) cm²; B2 8,33 e 13,76 |
| CT-B2-h60 | 5 estacas (uma sob o pilar), pilar 30 × 30, h = 0,60 | N = 1000 kN, My = 50 kN·m | B3 recusado: sem solução só com bielas comprimidas |
| CT-B2-h80 | idem, h = 0,80 | idem | B3 resolve: As 8,37 (x) e 7,70 (y) cm² (soma por corte com os tirantes radiais, Q.5k5; TQS 7,87 sem o 1,25); B2 7,51 e 6,80 |
| CT-B3-h80 | 2 estacas em x, pilar 50 × 30 (x × y), bloco 2,00 × 0,80, h = 0,80 | N = 2100 kN | As em x: B3 18,29; B1 (Blévot) 17,88 (com o 1,15 da eq. 14.67 e a seção «retangular», Q.5k8); Fusco A 19,03; Fusco B 19,40 cm² (leitura do TQS desde 29/11/2026; B2 fora do campo: bloco volumétrico) |

Os quatro primeiros com bloco 1,90 × 1,90 m, estacas Ø 40 cm com eixos em ±0,60 m; todos com fck 25 MPa, d' = 0,062 m,
sem peso próprio. B1 e Fusco com as opções padrão dos critérios (seção do pilar «retangular», D-702; ρ do pilar 3 %
no Fusco A). O CT-B3 entrou no Q.5j2 para conferir a leitura do Fusco A e B (D-703).

## No TQS V26 (Eng. Rodrigo)

1. Lançar os quatro blocos isolados no CAD/Fundações com os dados acima (pilar centrado, estacas Ø 40, sem
   peso próprio, ou anotar o γ usado). Pilar 20 × 80 com a dimensão de 80 cm em y.
2. Aplicar a carga de cálculo direto (N e o momento) ou a característica equivalente com γf = 1,0, para não misturar
   combinações.
3. Rodar com o método de bielas e tirantes do TQS (critério θ ≥ 34°) e, se possível, também com o Blévot (θ ≥ 45°).
   No CT-B3, rodar também o Fusco A e o Fusco B, com a forma do pilar «quadrado equivalente» (e, se der, a taxa do
   arranque de 3 % no Fusco A) e anotar a profundidade x que o TQS mostrar.
4. Ler e anotar, por caso:
   - reações nas estacas;
   - se o TQS aceita o bloco ou o que ele acusa (ângulo, tensões nas bielas, outro aviso);
   - armadura principal por direção (cm²) e a bitola adotada;
   - a altura que o TQS sugere, se sugerir.
5. Guardar os arquivos do TQS só no repositório privado `estructo-baselines` (nunca aqui) e mandar os números.

## O que a comparação responde

- Se o TQS recusa ou aceita os blocos baixos (h = 0,60), e com qual critério: é a pergunta (c) da D-247, sobre aceitar a
  redistribuição entre os quartos do pilar (Q.5k2).
- Se a armadura do TQS fica perto do B3 (bielas e tirantes) ou do B2 (CEB-70) nos blocos que fecham (h = 0,80).
- No CT-B3: se o x e o As do Fusco A e B do TQS batem com a leitura da D-703.
- Tolerâncias: as do protocolo (`docs/validacao/TOLERANCIAS.md`), aprovadas antes da primeira comparação.
