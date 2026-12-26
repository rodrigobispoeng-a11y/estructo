## 28/11/2026 — U.15c (M.2a): parte descritiva do memorial

Pedido do Eng. Rodrigo (28/11/2026): memorial descritivo e de cálculo, com a referência que ele mandou, um memorial
de pré-moldados («pode adaptar para concreto armado»). A cópia fica em `privado/REF-MEMORIAL/`, fora do repositório.
Da referência veio só a ordem das seções; nenhum texto foi copiado.

### O que mudou

- `estructo/aplicacoes/memorial_descritivo.py` (sem Qt) gera a seção «Dados de entrada e premissas» do memorial na
  ordem da referência:
  - descrição do edifício (pavimentos de cima para baixo, altura total, elementos lançados);
  - normas;
  - programa e versão;
  - materiais (fck, Eci e Ecs pela 8.2.8, aço pela NBR 7480 e Es pela 8.3.5);
  - estrutura de concreto e processo executivo;
  - controle de qualidade;
  - durabilidade;
  - ações (cargas lançadas agrupadas por pavimento e em tf, vento, empuxo quando há muro ou cortinas);
  - combinações;
  - modelo estrutural e análise (15.7.3, γz limite, flecha limite);
  - critérios alterados em relação ao padrão.
- Três critérios de emissão do tipo texto guardam os textos do escritório: introdução, processo executivo e controle
  de qualidade. A seção sem texto não entra. A introdução vazia é gerada do modelo.
- No PDF, o objeto passa a trazer a introdução. O peso específico dos materiais aparece em tf/m³, como nas ações.
- Testes: `tests/test_memorial_m2_descritivo.py`, 7 testes com oráculos à mão (altura, Eci/Ecs, fyd, tf).

### Pendências

- U.15d (M.2b): corte esquemático no memorial e resultados de estabilidade (γz, FAVt, α) do processamento global.
- Ok visual do Eng. Rodrigo (RV-720).
