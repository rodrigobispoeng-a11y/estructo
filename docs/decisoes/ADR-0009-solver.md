# ADR-0009 — Backend do solver linear de barras espaciais
Estado: Aprovado pelo Eng. Rodrigo em 12/11/2026 11h42 ("Aprovar como proposto", com a seção D) | Data: 12/11/2026 | Gate: G04 (kernel linear de barras espaciais). PLANEJAMENTO: tabela de gates (G04, "ADR do
solver") e decisões de arquitetura pendentes (backend de solver); casos CT-01 a CT-04.

## Problema
O gerador do modelo analítico já produz o pórtico espacial e as grelhas de cada planta (`AnalysisSnapshot`, Fase K), sem
esforços. Para o G04 falta resolver K·u = F e recuperar deslocamentos, reações e esforços nas barras. Esperam por isso
a transferência grelha → pórtico (K.3d), o mecanismo por rótulas (K.2e4), as molas que hoje ficam como regra "no G04",
os esforços em cores na vista analítica (K.5b) e a primeira comparação com o TQS (K.7c).

Decidir:

1. de quem é o elemento finito e a montagem (código nosso ou biblioteca);
2. com que biblioteca se resolve o sistema e com que licença;
3. como o backend declara o que sabe fazer ("parâmetro não suportado bloqueia", PLANEJAMENTO, decisões de arquitetura).

## Alternativas consideradas

### A. Elemento e montagem
1. **Código próprio, rigidez direta (escolhida).** Elemento de pórtico espacial de Euler-Bernoulli com 12 GL, matriz
   de McGuire, Gallagher & Ziemian (*Matrix Structural Analysis*, 2.ª ed., cap. 4), transformação pelo `v_ref` do
   contrato (regra única proposta em D abaixo), offsets rígidos, liberações por condensação estática, molas e vínculos elásticos do contrato, carga
   distribuída por forças de engastamento perfeito. É pouco código. Controlamos cada convenção e sinal, como o TQS
   pede. A paridade fica testável termo a termo.
2. **PyNite (PyNiteFEA 3.2.1, licença MIT).** Biblioteca de pórtico 3D pronta, mas com convenções próprias de eixos
   locais, liberações e cargas. Puxa matplotlib e prettytable como dependências obrigatórias. Teríamos de traduzir o
   contrato para o modelo dela e o resultado de volta. Serve como **segundo cálculo independente** nos testes (MIT
   permite), não como motor. Exige também scipy e numpy ≥ 2.4.
3. **OpenSeesPy 3.8.** A licença do pacote diz que é livre "para pesquisa, ensino e uso interno" e que redistribuição
   comercial, inclusive aplicativo que faça `import openseespy`, exige licença negociada com o autor. **Rejeitada**
   para o motor; consultar só como referência de literatura.
4. **anaStruct 1.7.1.** Licença GPL-3.0-or-later. **Rejeitada** (CLAUDE.md: GPL proibida).
5. Code_Aster, CalculiX e afins: GPL e processos externos. Rejeitados.

### B. Solução do sistema
1. **scipy (1.18.1, licença BSD-3) (escolhida).** Montagem em matriz esparsa e solução direta:
   - padrão: Cholesky em banda (LAPACK `pbtrf`, via `scipy.linalg.solveh_banded`) depois de renumerar os GL por
     Cuthill-McKee reverso (`scipy.sparse.csgraph`);
   - alternativa no mesmo pacote: LU esparsa SuperLU (`scipy.sparse.linalg.spsolve`, ordenação MMD), para matriz não
     simétrica ou quando a banda ficar larga demais.
   As duas usam só BSD.
2. Só numpy (já aprovado). Serve para o protótipo e para modelos pequenos, mas uma matriz densa de 12 mil GL ocupa
   1,2 GB: não serve para edifício.
3. Cholesky esparsa supernodal (CHOLMOD, via scikit-sparse): o módulo supernodal é GPL. **Rejeitada.**
4. PARDISO do MKL (pypardiso): a licença do MKL (ISSL) permite redistribuir, mas pesa centenas de MB e é a conferir.
   Fica como **condição de revisão** se o desempenho exigir.

### C. Capacidades declaradas
O backend expõe uma tabela do que suporta: liberações, offsets, molas por GL, diafragma por restrição, cargas
distribuídas e casos. O gerador confere a tabela antes de resolver: qualquer coisa do snapshot que o backend não
suporta vira erro de diagnóstico e bloqueia a execução, nunca é ignorada em silêncio (PLANEJAMENTO, decisões de arquitetura).

### D. Convenção do `v_ref` (D-92)
Hoje o contrato tem duas leituras: viga, barra de grelha e elo horizontal gravam v_ref = Z como referência do **z
local** (MODELO-ANALITICO 2.3, plano x–z); o gerador do pilar grava a direção de `b`, que é o **y local** (D-92). Um
solver precisa de uma regra só.
1. **v_ref é sempre a referência do z local (escolhida):** z = v_ref projetado no plano normal a x, y = z × x. Segue
   o texto aprovado da 2.3 e o que já gravam vigas e grelhas. Muda só o gerador do pilar, que passa a gravar
   (−sen a, cos a, 0) no lugar de (cos a, sen a, 0); o y local continua na direção de `b`, Iy e Iz não mudam de
   significado (`geometria.secoes`: Iy em torno do y local). A vista analítica perde o caso especial do pilar.
   O elo rígido vertical (hoje v_ref = X, lido como y local) entra na mesma regra no S.2; para ele a orientação só
   muda os nomes dos eixos, não a rigidez.
2. v_ref sempre y local: muda vigas, grelhas, a vista e o texto da 2.3. Rejeitada.
3. Campo novo dizendo qual eixo o v_ref dá: mantém as duas leituras para sempre. Rejeitada.
A convenção dos eixos locais do TQS (pedido de 12/11/2026, sem documentação no projeto) continua a ser conferida na
primeira comparação; se for outra, muda só a leitura dos resultados, não esta regra.

## Evidências
- **Protótipo** em `tools/ensaio_solver/kernel.py`. Usa só numpy, não entra no app, não é o solver do Estructo. Testes
  em `tests/test_ensaio_solver.py` (4), com oráculos de livro feitos à mão:
  - balanço com axial NL/EA, flexão PL³/3EI nos dois planos, rotação PL²/2EI e torção TL/GJ;
  - balanço girado em (1, 1, 1) com a mesma flecha (invariância, CT-02);
  - viga com a seção de `geometria.secoes` e v_ref = Z: a carga vertical usa a inércia forte b·h³/12;
  - viga biengastada com carga no meio: flecha PL³/192EI, momentos PL/8 e reações P/2 (CT-03);
  - pórtico espacial de 4 pilares e 4 vigas com equilíbrio global de forças e de momentos.
  As fórmulas fecham com erro relativo de 1e-12; o equilíbrio do pórtico, com 1e-9 absoluto.
- **Licenças**, conferidas em 12/11/2026 no METADATA e nos arquivos de licença das wheels:
  - scipy 1.18.1, wheel `win_amd64`: BSD-3. Traz OpenBLAS (BSD-3), LAPACK (BSD-3-Open-MPI) e o runtime do GCC
    (GPL-3 com a GCC Runtime Library Exception 3.1, que permite programa proprietário).
  - A wheel de Linux traz ainda libquadmath (LGPL-2.1, ligação dinâmica). Não afeta a distribuição Windows, mas fica
    registrado.
  - PyNiteFEA 3.2.1: MIT.
  - OpenSeesPy 3.8.0.0: licença própria, não comercial sem contrato.
  - anaStruct 1.7.1: GPL-3.0-or-later.
- **Desempenho** (protótipo de montagem + scipy, 4 núcleos da nuvem; pórtico em malha regular, 6 GL por nó, base
  engastada):

  | Modelo | Nós | Barras | GL livres | Montagem | Cholesky em banda (RCM) | SuperLU (MMD) |
  |---|---|---|---|---|---|---|
  | 10 × 10 × 10 | 1.331 | 3.410 | 7.260 | 0,3 s | 0,2 s | 0,3 a 0,5 s |
  | 20 × 20 × 15 | 7.056 | 19.215 | 39.690 | 1,8 s | 2,5 s | 8,4 s |
  | 30 × 30 × 20 | 20.181 | 56.420 | 115.320 | 5,8 s | 15,8 s | 79 s |

  - Resíduo relativo do SuperLU abaixo de 1e-11; a solução em banda difere dela em menos de 3e-12 (relativo).
  - A banda após RCM: 1.606 GL no modelo médio e 3.190 no grande, o que dá 2,9 GB de memória no grande.
  - Um edifício como o Mod-Padrão fica muito abaixo do modelo médio. A montagem em Python puro é a parte a vetorizar
    na produção.

## Restrições
Licença proprietária de uso comercial (07/11/2026): só dependências permissivas (MIT, BSD, Apache) e LGPL apenas com
ligação dinâmica e as obrigações registradas. Windows 11, hardware de referência com 16 GB de RAM. `estructo/` sem Qt.
O TQS é a referência: convenções de eixos locais (D-92 e o pedido de 12/11/2026 de print do visualizador do TQS) e de
sinais testadas antes de mostrar qualquer esforço.

## Escolha proposta
- Elemento, montagem, condensação das liberações, offsets e molas: **código próprio** em
  `estructo/analitico/solver/`, sem Qt, alimentado só pelo `AnalysisSnapshot` (o contrato da Fase K).
- Convenção única do `v_ref` como referência do z local (D, opção 1); o gerador do pilar muda no S.2.
- Solução: **scipy (BSD)** entra no `requirements.txt`, na tabela de licenças e no `docs/inventario/LICENCAS.md`:
  - Cholesky em banda com RCM como padrão;
  - SuperLU como alternativa declarada.
- Deformação por cortante (elemento de Timoshenko) fica fora até saber se o TQS a considera (D-181).
- **PyNite (MIT) só nos testes**, como segundo cálculo independente dos CT-01 a CT-04, ao lado das soluções de livro.
  É dependência de desenvolvimento e não entra no instalador.
- Tabela de capacidades do backend. O que não for suportado bloqueia com diagnóstico.
- Nenhuma tela mostra esforço antes dos CT-01 a CT-04 aprovados e da primeira comparação com o TQS (G04).

## Consequências
- Mais código nosso para manter: elemento, liberações e offsets. Em troca, convenções sob controle e paridade com o
  TQS testável termo a termo.
- scipy acrescenta a wheel de 37 MB (compactada, `win_amd64`) ao instalador.
- Abre a sequência G04:
  1. kernel de produção com os CT-01 a CT-04;
  2. grelha resolvida e transferência das reações ao pórtico (ANA-02);
  3. primeira comparação com o TQS (K.7c);
  4. esforços na vista analítica (K.5b), depois do aceite.

## Condição de revisão
Revisar se um edifício real passar de 30 s na solução ou de 4 GB de memória no hardware de referência (avaliar
PARDISO/MKL), ou se a análise não linear física e geométrica (G08/G09) exigir um motor que o código próprio não
comporte.
