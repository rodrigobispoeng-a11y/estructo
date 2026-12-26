## 28/11/2026 — U.15h: níveis de informação do memorial (Básico, Intermediário, Completo)

Pedido do Eng. Rodrigo (28/11): «veja o que dá pra simplificar nos memoriais» e «crie uma opção que permita escolher o
nível de informações: básico, intermediário, completo».

### O que mudou

- Critério `memorial_nivel` («Memorial: nível de informação»): Básico, Intermediário (padrão) e Completo. Os valores
  antigos (Resumido, Detalhado) viram Básico e Completo em `memorial_pdf.nivel_valido`. Menu do detalhe:
  «Memorial intermediário…» e «Memorial completo…».
- Básico: sem a memória por elemento (o antigo Resumido).
- Intermediário:
  - cada passo de todos os lances do pilar (dados, esbeltez, flexão oblíqua, armadura longitudinal, cortante) numa
    tabela, uma linha por lance, com o número do item na 1ª coluna (`Secao.resumo`); flexão e flecha da viga idem;
  - o passo que não atende abre embaixo da tabela com a conta e a condição;
  - seção igual a uma anterior do mesmo elemento vira uma linha no fim do elemento («4.1.10 e 4.1.18 (…): iguais a
    4.1.2»); texto explicativo que se repete sai só na primeira vez;
  - disposições construtivas que atendem numa linha; solicitações por estação, arranjos recusados e interações de
    torção abaixo de 10 % só no Completo.
- Completo: o passo a passo inteiro (o antigo Detalhado).
- Nos três níveis: a lista de normas e a conclusão não se repetem; fck numa tabela só; o programa vai na descrição.
- O número do passo que não atende é o mesmo nos três níveis (a numeração conta as seções escondidas).
- Edifício-modelo (só pilares): Básico 8, Intermediário 34 e Completo 306 páginas.
- A linha de tabela sobre o rodapé (vista no PDF do M.1) não aparece nos PDFs atuais: conferido página a página nos três
  níveis com o pdfplumber (nenhum texto entre o fio do rodapé e a margem).
- Testes: `tests/test_memorial_niveis.py` (9).

### Pendências

- Ok visual do Rodrigo (RV-720).
