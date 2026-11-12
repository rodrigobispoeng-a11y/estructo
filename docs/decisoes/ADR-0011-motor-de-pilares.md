# ADR-0011 — Motor de pilares (seção, 2ª ordem local por vários métodos, pilar-parede e gráficos)
Estado: Aprovado por Eng. Rodrigo em 12/11/2026 (09h35, Cuiabá) | Proposto em: 12/11/2026 | Gate: G10P (Fase U). PLANEJAMENTO 11.8; proposta completa em
`docs/pilares/PROPOSTA-PILARES.md`.

## Problema
O Eng. Rodrigo pediu (12/11/2026) um solver de pilares com os métodos clássicos (curvatura aproximada, κ aproximado,
N-M-1/r e método geral), esforços do pórtico, segunda ordem global, local e localizada, dimensionamento e
detalhamento, ferramentas de lâminas de pilar-parede na edição de armadura e curvas e superfícies de interação em 2D
e 3D. Nenhum app da família dimensiona pilar (só a seção circular de estaca do FundaCalc, até C50). Falta decidir:

1. onde ficam o núcleo da seção e o motor de pilares;
2. como integrar tensões em seção qualquer (L, U, caixão, parede) com exatidão e com tangente para o Newton;
3. com que elemento se faz o método geral;
4. como vários métodos convivem;
5. como o pilar-parede é tratado (faixas da norma, malha, discretização no pórtico);
6. com o que se desenham as curvas 2D.

## Alternativas consideradas

### A. Lugar
1. **`estructo/concreto/secao/` (núcleo comum) + `estructo/pilares/` (escolhida)**: domínio e cálculo sem Qt; tela
   em `estructo_ui/pilares/`. O núcleo serve também às estacas (FundaCalc), ao arranque nos blocos (Fase Q) e, depois,
   às vigas em flexão composta. Um só motor de flexão composta no Estructo (pedido do inventário E.1).
2. Núcleo dentro de `pilares/`: obrigaria os blocos a importar pilares para ancorar o arranque. Rejeitada.

### B. Integração da seção
1. **Analítica por polígono (escolhida)**: recorte pelas retas de εc2, εcu e linha neutra, integral exata do
   polinômio de tensão pelo teorema de Green, com a matriz tangente analítica; **fibras como conferência** com teste
   de convergência.
2. Só fibras: erro de discretização e mais lento na varredura da superfície. Fica como conferência.
3. Só ábacos ou a fórmula de interação da 17.2.5: não serve a seção qualquer. Fica como método P5 de comparação.

### C. Método geral
1. **Elemento de barra próprio, não linear físico (seção do B1) e geométrico (corrotacional 3D), com Newton-Raphson e
   comprimento de arco (escolhida)**: numpy e scipy; validado por Euler, viga-coluna elástica, pilar-padrão senoidal e ensaios
   publicados (exemplos de apostila só como comparação, D-235). Mesmas regras de convergência do PLANEJAMENTO 6.6.
2. Elemento de forças (force-based) com integração ao longo da barra: menos elementos por lance, mas mais complexo de
   validar; reavaliar se o tempo do U.7 passar da meta.
3. OpenSees: licença própria com restrições; só referência de literatura, como no ADR-0009.

### D. Vários métodos
1. **Método de projeto por critério, os outros marcados como comparação (escolhida)**, igual ao ADR-0010 D: método
   fora do domínio recusa com a razão (por exemplo, κ aproximado em seção L); o quadro mostra todos.
2. "O pior de todos": mistura hipóteses e esconde a razão. Rejeitada.

### E. Pilar-parede
1. **Três níveis sobre o mesmo objeto `LaminaPilar` (escolhida)**: seção inteira; lâminas e faixas da 15.9.3; modelo
   com malha (faixas ligadas por barras transversais, método geral do C1 aplicado ao conjunto). Com `pilar_parede =
   "Discretizado"`, os esforços por lâmina vêm do pórtico (frente Análise) em vez da decomposição linear.
2. Só as faixas da norma: é o mínimo normativo, mas trata faixas como independentes (crítica conhecida). Fica como
   nível 2, não como único.

### F. Gráficos
1. **3D no VTK (ADR-0005, aprovado) e 2D com pyqtgraph (MIT, a registrar) (escolhida)**: interativo, rápido para
   milhares de pontos, exporta SVG; o memorial usa a mesma cena.
2. Desenho próprio sobre o núcleo 2D da Fase P: sem dependência nova, mais trabalho (eixos, escalas, legendas).
   Alternativa se o Eng. Rodrigo preferir não acrescentar biblioteca (D-233).
3. QtCharts: GPL ou licença comercial do Qt. Rejeitada. matplotlib: licença permissiva, mas lento e pesado na
   interação. Rejeitada para a tela.

## Evidências
- Inventário na seção 1 da proposta: FundaCalc `armadura.py`, SapataCalc (arranque), Nokkentved (`Convencao`),
  modelo `Pilar` do Estructo, perfil de pilares do TQS V22 (`SUPORTE\NORMAS`), NBR 6118:2023 com a Emenda 1:2026
  (15.8.1 λ ≤ 200, Figura 15.3, 15.7.3, 17.2.4.1).
- Kimura (2021): 28 exemplos resolvidos, inclusive modelo com malha de pilar-parede; comparação informativa, não
  oráculo (D-235).
- Kernel linear (ADR-0009) no `main`; VTK no `main`.

## Restrições
Licença proprietária de uso comercial: numpy, scipy, pyclipper e VTK já registrados; pyqtgraph (MIT) só depois do
aceite. Windows, hardware de referência. ADR-0001 (kN, m no cálculo; tf na tela). Domínio sem Qt. Mudanças do
modelo pelos comandos (10.1).

## Escolha proposta
A1 + B1 + C1 + D1 + E1 + F1.

## Consequências
- Um núcleo de seção que outras frentes consomem: mudança de convenção nele é combinada com blocos e vigas.
- A Fase U começa sem o solver do pórtico (esforços digitados), e se liga ao G04/G06/G09 quando eles existirem.
- O pilar-parede discretizado exige trabalho no gerador do pórtico (frente Análise).
- O detalhamento depende da Fase P e das pranchas do escritório.

## Condição de revisão
- Método geral lento demais (lance usual acima de 0,5 s): rever o elemento (C2) ou limitar o alcance.
- P3 e P4 discordarem dentro do domínio do P3 além da tolerância aprovada: parar e revisar o elemento.
- Paridade com o TQS que dependa de critério: ajustar o critério padrão, não o método.
