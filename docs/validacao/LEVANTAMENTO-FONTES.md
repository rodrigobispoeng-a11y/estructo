# Levantamento de fontes e programas para a validação independente

**27/11/2026 • item VI.1 • pedido na validação do VI.0** («ficam como informação a levantar no VI.1: livros e programas
disponíveis no escritório e os três edifícios executados para o C10»).

Onde se procurou: a pasta de normas do computador do escritório (`.NORMAS`), a pasta do projeto (arquivos do
projeto e `privado/`) e as referências citadas nos testes do Estructo e dos apps da família.

## Normas (classe A, aplicadas à mão)

Disponíveis em PDF no escritório: NBR 6118 (2014, 2023 e Emenda 1:2026; também a versão consolidada em texto em
`privado/`), NBR 6120:2019, NBR 6122:2019 e 2022, NBR 6123:2023, NBR 8681:2025, NBR 11682:2009, NBR 5629 (1996 e
2018), NBR 6484:2020, NBR 8953:2015, NBR 9062:2017, NBR 14432:2001, NBR 15200:2012, NBR 16055 (2012 e 2022), NBR
7187:2003, NBR 7188:2013, NBR 8800:2024, NBR 14762, NBR 16239:2013, NBR 12131:1992, NBR 12007:1990.

**NBR 8681: vale a de 2025** (decisão do Eng. Rodrigo em 27/11/2026, «utilize a mais atual»). Conferido na 2025
(27/11): os itens que o código cita da 2003 têm o mesmo número e o mesmo assunto na 2025 (4.2.1 classificação das
ações; 5.1.3, 5.1.3.1 e 5.1.3.3 combinações últimas; 5.1.4 coeficientes de ponderação; 5.1.5 combinações de serviço;
Tabelas 1 a 6 com a mesma numeração). O fator ψ0j,ef (ψ2 para ação especial de atuação muito curta) é definido no
5.1.3.2 e usado no 5.1.3.3. As fichas da NBR 8681 usam a 2025; os valores das tabelas são conferidos em cada ficha. As
citações «NBR 8681:2003» do código passam a «NBR 8681:2025» num PR à parte, só de comentários.

Faltam no escritório: NBR 7480 (citada 80 vezes no código, bitolas e massas), NBR 7191, NBR 14931 e NBR 6120 com a
tabela de impacto, se a 2019 não bastar.

## Livros (classe A) e teses (classe B)

Nenhum dos livros da camada C3 do plano foi achado em arquivo nas pastas acessíveis (Carvalho e Figueiredo Filho,
Carvalho e Pinheiro, Araújo, Fusco, Leonhardt e Mönnig, IBRACON, Calavera, Montoya, Bowles, Das, Moliterno, Marchetti,
Velloso e Lopes, Cintra e Aoki, McGuire, Timoshenko, Chopra). Os testes dos apps da família citam Das, Bowles,
Moliterno, Velloso e Lopes, Cintra e Aoki, Blévot e Frémy e CEB-70 com edição e página, o que mostra que o escritório
os teve em mãos, mas o arquivo não está nas pastas lidas.

Na pasta do projeto: a tese de blocos com pilares de geometria complexa (classe B), o Manual de boas práticas de
montagem de armaduras e o volume único de boas práticas (conferência de detalhamento, classe C).

**Pedido ao Eng. Rodrigo (sem travar o VI.2):** dizer quais desses livros existem em papel ou PDF e, se em PDF, pôr na
pasta do projeto. Prioridade para o VI.2 (pilares, a maior lacuna): Araújo v. 3, Carvalho e Pinheiro v. 2 e IBRACON
*Comentários e exemplos*. Sem eles, o VI.2 faz as fichas C1 e as fronteiras (norma à mão) e as soluções fechadas da C2,
e deixa os exemplos de livro como pendência.

## Programas (camada C4)

- TQS V26 instalado (`C:\TQSW`): baseline de aceite, não fonte independente.
- Nenhum outro programa de análise foi achado nas pastas acessíveis. Adotada a recomendação do plano (seção 7, item 4):
  **FTOOL** (PUC-Rio, gratuito) nos pórticos planos, **OpenSees** (licença própria, permissiva, roda à parte) na
  análise espacial e **CAST** (UIUC, gratuito) nos blocos em grade. Se houver SAP2000 ou Robot licenciado, entra no
  lugar do OpenSees.

## Edifícios executados (camada C10)

Escolha do Eng. Rodrigo: três edifícios do escritório já executados, para anonimizar no repositório privado
`estructo-baselines`. Recomendação: tipologias diferentes entre si (um sobre sapatas, um sobre blocos de estacas e um
com lajes lisas ou viga protendida), para cobrir o maior número de linhas da matriz da seção 4. Fica para o VI.9; não
trava os itens anteriores.
