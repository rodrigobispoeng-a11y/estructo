## 25/12/2026 — PRE.8b: painéis alveolares verificados pela tabela do fabricante

- **Tabela:** entra por arquivo CSV (`docs/inventario/TABELAS-ALVEOLARES.md`), pela janela «Laje alveolar», e vai com a laje no arquivo do projeto. A janela mostra as curvas vão × sobrecarga. Nenhuma tabela de fabricante foi para o repositório.
- **Verificação:** cada painel com o vão e a sobrecarga dele, incluindo parede, carga concentrada, faixa concretada no local, capa a mais e recorte (D-3083). A armação sai automática, a mais leve que atende, ou escolhida.
- **Onde aparece:** propriedades da laje, Central (PRE-35, PRE-37 a PRE-39), prancha do painel, relatório de peças, resumo das lajes e memória de cálculo. Sem tabela, continua NÃO VERIFICADO.
- **Testes:** `tests/test_tabela_alveolar_pre8b.py`, com tabela inventada e contas à mão, e o exemplo publicado no catálogo da Tatu.
- **Revisão independente:** doze pontos; corrigidos com teste o pé de rampa, as repetições do pavimento, o limite zero, o CSV estragado, a viga rebaixada, o vizinho do painel partido, o apoio curto e a faixa curta. Fica no repositório, citado, o exemplo da Tatu.
- **Dependências:** nenhuma nova.
- **Pendências:** NBR 14861 (repartição transversal das cargas concentradas, apoio mínimo e combinação das cargas).
