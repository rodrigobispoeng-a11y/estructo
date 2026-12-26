# ADR-0010 — Motor de blocos sobre estacas (reações, bielas e tirantes, elementos finitos próprios)
Estado: Aprovado (Eng. Rodrigo, 12/11/2026 09h03: "aceito o ADR") | Data: 12/11/2026 | Gate: G10B (Fase Q). PLANEJAMENTO 11.7; proposta completa em
`docs/blocos/PROPOSTA-BLOCOS.md`.

Nota de implementação (12/11/2026, Q.5c): a treliça B3 é resolvida pelo método das forças em `bielas.py` (barras
articuladas, 3 GL por nó, energia complementar mínima no espaço nulo do equilíbrio) e não pelo kernel do ADR-0009, que
tem 6 GL por nó e pediria travar as rotações. As barras são as mesmas, e o resultado também. O R3 continua no kernel.

## Problema
O Eng. Rodrigo pediu (12/11/2026) um solver de blocos de coroamento rígidos e flexíveis, com vários pilares de
qualquer forma, reações máximas nas estacas por Nokkentved ou método mais avançado, bielas e tirantes visíveis e
tratáveis, todas as verificações e vários métodos para comparar resultados e convergência. A família só tem as
reações do bloco rígido com estacas verticais (FundaCalc `blocos/`). Falta decidir:

1. onde fica o motor e como ele conversa com o resto do Estructo;
2. com que elementos finitos se fazem os modelos de bloco flexível e o modelo 3D de referência, sem licença
   proibida;
3. como o modelo de bielas e tirantes é gerado e resolvido para qualquer geometria;
4. como vários métodos convivem sem que um resultado "de comparação" seja confundido com o de projeto.

## Alternativas consideradas

### A. Lugar do motor
1. **Pacote novo `estructo/fundacoes/blocos/` (escolhida)**: domínio e cálculo sem Qt; tela em `estructo_ui/blocos/`.
   Os módulos da família entram como porta revisada (kN, sinais documentados, oráculo de livro), não como cópia.
2. Chamar o FundaCalc como está: tf, Streamlit na mesma árvore, sem bielas. Rejeitada.

### B. Elementos finitos para R3 a R5 e B4/B5
1. **Código próprio sobre numpy e scipy (escolhida)**, como no ADR-0009:
   - R3 grelha: barras do kernel do ADR-0009 (`analitico/solver/nucleo.py`), consumido como biblioteca, sem mudar
     o que a frente Análise mantém;
   - R4 placa: porta do elemento ACM do SapataCalc (`plate.py`, já testado na família); placa espessa MITC4
     (Bathe e Dvorkin, 1985) como passo seguinte, porque blocos são espessos;
   - R5 sólido: hexaedro de 20 nós (ou tetraedro de 10 nós para malha automática), integração de Gauss, solução
     esparsa do scipy (Cholesky em banda ou SuperLU, ADR-0009);
   - B5 otimização topológica: SIMP com filtro de densidade sobre a malha do R5 (Bendsøe e Sigmund, *Topology
     Optimization*, 2003), em código próprio.
2. CalculiX, Code_Aster (GPL, processos externos): rejeitados como no ADR-0009. O adapter de CalculiX do BlocoCalc
   não é reaproveitado (BlocoCalc desconsiderado em 08/11/2026).
3. Gmsh para malhar: GPL. Rejeitado; malha estruturada própria (bloco é prisma) e, para contornos quaisquer,
   extrusão de triangulação 2D própria ou do `scipy.spatial.Delaunay` (BSD).

### C. Modelo de bielas e tirantes
1. **Treliça espacial gerada automaticamente e editável (escolhida, B3)**: carga do pilar repartida em sub-regiões
   pela tensão linear da seção, nós sobre as estacas, bielas dentro da faixa de ângulos, tirantes inferiores entre
   estacas, superiores entre pilares e verticais nas estacas tracionadas; solução elástica no kernel do ADR-0009 e,
   em paralelo, por mínimo volume de aço com `scipy.optimize.linprog` (HiGHS, MIT). É o que o TQS faz no modelo de
   bielas e tirantes, mais a solução por otimização e a verificação dos nós.
2. Só fórmulas fechadas (Blévot, CEB-70): não tratam vários pilares nem formas quaisquer. Ficam como B1 e B2 de
   conferência.
3. Gerar a treliça só pela otimização topológica: caro e instável para projeto diário. Fica como B5, para olhar.

### D. Vários métodos
1. **Método de projeto declarado por critério + métodos de comparação marcados (escolhida)**: o resultado traz o
   método de cada número; os de comparação aparecem no quadro, nunca no dimensionamento nem no memorial como valor
   de projeto. Método fora do seu domínio recusa com a razão (por exemplo, Nokkentved com estaca inclinada).
2. Escolher automaticamente o "mais desfavorável" de todos os métodos: mistura hipóteses incompatíveis (rígido e
   flexível) e esconde a razão. Rejeitada; pode virar critério opcional depois, se o Eng. Rodrigo pedir.

## Evidências
- Inventário em `docs/blocos/PROPOSTA-BLOCOS.md`, seção 1 (FundaCalc `blocos/` 2.0.0, SapataCalc `plate.py`,
  `armacao.py`, `cad.py`, MuroCalc `bloco_estacas.py`, CalcPunc, ajuda do TQS V22 sobre os três modelos de bloco).
- NBR 6118:2023, 22.7.3: modelos tridimensionais lineares ou não lineares e biela-tirante tridimensionais são
  aceitos; 22.3.1: treliça isostática com reações obtidas antes.
- Kernel de barras já no `main` (S.2a, #252) com testes.

## Restrições
Licença proprietária de uso comercial: só numpy, scipy (BSD) e HiGHS via scipy (MIT); nada GPL. Windows, hardware de
referência (sólido de bloco com até ~200 mil GL resolve em segundos com scipy esparso; a medir no Q.3e). Unidades do
ADR-0001 (kN, m) no cálculo, tf na tela. Domínio sem Qt. Toda mudança do modelo pelos comandos (10.1).

## Escolha proposta
A1 + B1 + C1 + D1.

## Consequências
- O Estructo passa a ter três motores de elementos finitos próprios (barra, placa, sólido); cada um com patch test e
  solução analítica antes de tocar em bloco.
- O R3 depende do kernel do ADR-0009: qualquer mudança de convenção ali é combinada com a frente Análise.
- O detalhamento (Q.9) depende da Fase P (tabela e DXF) e dos DXFs do escritório.
- O memorial e o "Por quê?" precisam carregar o método de cada número.

## Condição de revisão
- Sólido 3D lento demais no hardware de referência (mais de 30 s por bloco usual): rever elemento ou solver.
- Diferenças entre métodos que não se expliquem por hipótese (por exemplo, R2 ≠ R1 nas hipóteses do R1): parar e
  revisar o elemento antes de seguir.
- Paridade com o TQS que exija o mesmo modelo de molas ou de treliça: ajustar o critério padrão, não o método.
