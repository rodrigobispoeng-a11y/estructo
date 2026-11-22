# Revisão das hipóteses de dimensionamento do bloco flexível do BlocoCalc

22/11/2026, frente de blocos (Q.7). Pedido do Eng. Rodrigo: «verifique o que o blococalc já faz; mas faça uma
validação e verificação das hipóteses; (ignore a parte de visualização 3D) analise apenas a parte de
dimensionamento». Revisado o repositório BlocoCalc no commit 14e8440 (PR #81): `core/flexible_cap.py`,
`standards/slab_shear.py`, `standards/flexure.py`, `standards/rigidity.py`, `analysis.py` (`_flexible_case`),
`geometry/fictitious_column.py` e `docs/02-metodos.md` §4.2 (decisões D1, D3, D9, D10). Nenhum texto de norma é
reproduzido; citam-se os itens. Os números de comparação são do motor sólido do Estructo
(`estructo/fundacoes/blocos/solido.py`, D-438), validado por patch test, viga de Timoshenko, simetria e limite de
Nokkentved (`tests/test_blocos_solido.py`).

## 1. O que o BlocoCalc faz no bloco flexível

1. Classificação: rígido quando h ≥ (a − ap)/3 em cada direção (NBR 6118 22.6.1); com vários pilares usa o pilar
   fictício (D10) nessa conta.
2. Reações: as de bloco rígido (distribuição linear, `rigid_cap_reactions`) também no bloco flexível; peso próprio
   como fração da carga somado às reações.
3. Flexão: seções S1 do CEB-70 (Boletim 73, Apêndice 4) a 0,15·ap para dentro da face do pilar, nas quatro faces;
   momento só das reações além de S1 (sem descontar o peso próprio além de S1); largura = largura total do bloco;
   d limitado a 1,5 × a distância de S1 à estaca mais afastada; As pela seção retangular (NBR 17.2.2), x/d limite,
   As,mín; regra de 1/5 entre direções.
4. Cortante de uma direção: na face do pilar, todas as estacas além da face (estaca cortada pela face com parcela
   linear), VRd1 da laje sem estribos (NBR 19.4.1) com bw = largura total do bloco.
5. Punção do pilar: contorno C (τRd2) e C′ a 2d (τRd1, K da Tabela 19.2, Wp), descontando em C′ as reações das
   estacas com eixo a até 2d do pilar; com vários pilares, sem desconto; aviso se C′ sai do bloco.
6. Vários pilares: S1 e cortante calculados para o pilar fictício de área equivalente; punção de cada pilar real.

## 2. Conferido e correto

| Item | Referência | Situação |
|---|---|---|
| VRd1 = τRd·k·(1,2 + 40ρ1)·bw·d, τRd = 0,25 fctd, k = 1,6 − d ≥ 1, ρ1 ≤ 0,02 | NBR 19.4.1 | correto (fórmula) |
| τRd1 = 0,13·(1 + √(20/d))·(100ρ·fck)^(1/3), ρ = √(ρx·ρy) | NBR 19.5.3.2 | correto |
| τRd2 = 0,27·αv·fcd, Wp e K do pilar retangular | NBR 19.5.3.1, 19.5.2.2, Tabela 19.2 | correto |
| Perímetro C′ (retângulo + arcos de raio 2d) | NBR 19.5.2.1 | correto |
| Flexão: retângulo, x/d limite, As,mín | NBR 17.2.2, 14.6.4.3, 17.3.5.2.1 | correto |
| γn = 1,2 em todos os esforços | NBR 22.2 | correto (D3) |
| Posição de S1 (0,15·ap para dentro da face) | CEB-70 Ap. 4 §3.1 | correto |
| Regra de 1/5 entre direções | CEB-70 Ap. 4 §3.2 | correto |

## 3. Hipóteses com problema

Gravidade: **A** = pode ficar contra a segurança; **B** = diferença de método, a favor da segurança ou sem efeito
claro; **C** = documentação.

### A1. Cortante de uma direção com a largura total do bloco
O BlocoCalc usa bw = largura total na NBR 19.4.1. O CEB-70 (Ap. 4 §4, seção S2) limita a largura de referência a
b2 = b + d (largura do pilar + altura útil) e a altura h2 a 1,5·d1, justamente porque a força do pilar não se
espalha pela largura toda num bloco de estacas. O modelo sólido confirma: no bloco de 6 estacas abaixo (seção 4),
na face do pilar a faixa de 50 cm sob o pilar leva 73 % da cortante (717 de 977 kN) e as duas faixas laterais de
85 cm levam só 13 % cada. Com bw = 2,20 m, VRd1 fica 2,2/1,4 = 1,57 vez o do CEB (b2 = 0,5 + 0,9 = 1,4 m).
**Recomendação:** usar b2 = b + d (CEB) como largura da verificação de uma direção, ou a cortante integrada na
faixa b + d do modelo sólido; registrar como hipótese conservadora.

### A2. Reações de bloco rígido em bloco flexível
O bloco é flexível justamente porque a sua deformação muda a distribuição. Com estacas reais (k = 1·10⁵ a 3·10⁵
kN/m) a diferença é pequena (seção 4: 488 a 523 kN contra 500 kN); com estacas muito rígidas em relação ao bloco
(estaca em rocha, estaca curta) a estaca sob o pilar chega a quase 1000 kN e as de canto a 250 kN. A distribuição
linear fica contra a segurança para a estaca central e para a punção junto a ela.
**Recomendação:** reações do modelo elástico (sólido ou placa sobre molas, R3/R4/R5 do Estructo) com a rigidez axial
de cada estaca; a linear só como envoltória.

### A3. Sem momento negativo nem armadura superior
Com vários pilares, entre eles o bloco funciona como laje contínua: aparece momento negativo (tração no topo) que o
pilar fictício esconde. O CEB-70 (Ap. 4 §3.3) pede armadura superior quando a seção tem momento negativo. Também
num só pilar com momento grande as estacas tracionadas ou pouco carregadas dão momento negativo do lado oposto.
**Recomendação:** seções entre pilares e nas faces com momento de cada sinal (modelo sólido ou de placa), armadura
superior quando houver tração no topo.

### A4. Pilar fictício no bloco flexível com vários pilares
A D10 do BlocoCalc vale para o modelo de bielas de bloco rígido (o nó sob o pilar fictício). No flexível, S1 e a
cortante devem ser tomados em cada face de cada pilar real, com as reações de cada lado; o pilar fictício junta
cargas que estão em lugares diferentes e muda os braços de alavanca. Fora do domínio do CEB-70 (que trata um pilar).
**Recomendação:** no Estructo, vários pilares pelo modelo sólido ou de placa (seções nas faces de cada pilar e entre
pilares), com o CEB-70 por pilar só como conferência.

### A5. Punção das estacas (de canto e de borda) não verificada
O CEB-70 (Ap. 4 §4.3 e §6.4) pede a verificação da cortante local junto às estacas de canto e de borda
(Rm = 12/γb·b2′·h2′·√R′bk, na leitura da D-248 já confirmada para o Tm, como no `ceb70.py` do Estructo) e a NBR manda verificar a punção
nas cargas concentradas (19.5). O BlocoCalc só avisa.
**Recomendação:** verificar a punção de cada estaca no contorno a 2d com o perímetro cortado pelas bordas do bloco
(19.5.2.1, pilar de borda/canto), e a cortante local do CEB.

### A6. Desconto em C′ pelo eixo da estaca
Desconta a reação inteira se o eixo da estaca está a até 2d do pilar e nada se está um pouco além. Uma estaca cortada
pelo contorno conta inteira (contra a segurança em até metade da reação).
**Recomendação:** descontar só a parcela da área da estaca dentro de C′ (ou não descontar estaca cortada).

### A7. Faixa de validade do CEB-70 não verificada
O método das seções S1/S2 vale para blocos com as dimensões e os afastamentos do Ap. 4 §1 (vãos até cerca de 3 vezes
a altura, estacas a até 1,5·d do pilar); fora disso o CEB manda calcular como viga ou como placa. O BlocoCalc aplica
o método em qualquer bloco classificado como flexível.
**Recomendação:** testar a faixa e, fora dela, mandar ao modelo de placa ou sólido.

### B1. d1 medido de S1
O CEB limita d1 a 1,5 vez a distância da estaca mais afastada; o BlocoCalc mede de S1 e o texto do CEB também
admite a face do pilar. Diferença de 0,15·ap; o `ceb70.py` do Estructo mede da face (leitura conservadora).

### B2. Peso próprio além de S1 não descontado
A favor da segurança (o CEB permite descontar). Sem efeito na segurança.

### B3. Cortante na face com todas as estacas além da face
Mais severo que a seção a d/2 do CEB ou a d da NBR; a favor da segurança. A redução a/2d não é usada.

### C1. Reações e flexão do flexível usam o pilar fictício, mas o aviso de rigidez só aparece no rígido
Documentar no memorial que o flexível usa reações lineares (A2) e o pilar fictício (A4).

## 4. Caso numérico usado na revisão

Bloco 3,40 × 2,20 × 1,00 m, 6 estacas ø40 em x = −1,2; 0; 1,2 e y = ±0,6; pilar 50 × 50 centrado, N = 3000 kN,
sem peso próprio, fck 30 (Ecs), malha de 10 cm (motor sólido do Estructo).

| Rigidez das estacas | Estacas centrais | Estacas de canto | V na face (x = 0,25) | M na face | M em S1 (x = 0,175) |
|---|---|---|---|---|---|
| rígidas (penalidade) | 993,9 | 253,0 | 506,1 | 480,7 | 357,0 |
| 3·10⁵ kN/m | 523,0 | 488,5 | 977,0 | 928,1 | 799,8 |
| 1·10⁵ kN/m | 507,9 | 496,0 | 992,1 | 942,4 | 814,0 |
| BlocoCalc (rígido, linear) | 500 | 500 | 1000 | 1000·0,95 = 950 | 1000·1,025 = 1025 |

Cortante na face (k = 3·10⁵) por faixa de largura: sob o pilar (−0,25 a 0,25) 716,9 kN; cada faixa lateral 130,0 kN;
na faixa b + d = 1,40 m (−0,70 a 0,70) 957,8 kN, 98 % do total: a largura b2 do CEB é a que de fato trabalha.

Leitura: com estacas reais o momento em S1 do CEB (1025) fica 28 % acima do sólido (800), porque o sólido desconta a
pressão do pilar entre S1 e a face; é a margem do método. A cortante concentra-se sob o pilar (A1). Com estacas
rígidas o bloco transfere quase tudo à estaca sob o pilar (A2).

## 5. O que entra no Estructo (Q.7)

1. Reações pelo modelo elástico com a rigidez das estacas (R3, R4, R5 sólido).
2. Flexão por seções em cada face de cada pilar e entre pilares, com momentos dos dois sinais (sólido ou placa),
   e conferência pelo CEB-70 S1 por pilar quando dentro da faixa de validade.
3. Cortante de uma direção com a largura b + d (CEB S2) e a cortante integrada na faixa.
4. Punção de cada pilar (C, C′ com desconto proporcional) e de cada estaca (borda e canto).
5. As,mín, 1/5, armadura superior quando houver tração no topo.
6. Dúvidas: D-438 (modelo sólido) e D-439 (critérios do flexível: cortante Tm e VRd1, γn, faixas, varredura); o
   coeficiente e a unidade de Tm e Rm seguem a D-248 (confirmada em 15/11/2026).
