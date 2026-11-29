# Referências bibliográficas da frente de blocos (D-208)

Material enviado pelo Eng. Rodrigo em 12/11/2026. Os arquivos ficam na pasta privada do projeto
(`privado/REF-BLOCOS/literatura/` e `privado/REF-BLOCOS/visual-allblock/`), **fora do repositório**: são obras com
direitos autorais, material de curso pago ou documentos licenciados a terceiros. Aqui fica só a referência e o uso
previsto. Nos testes, cita-se autor, obra, item e página, e o cálculo é refeito no próprio teste. Nenhum trecho dessas
obras é copiado para cá.

## Regra de uso (Eng. Rodrigo, 12/11/2026 09h04)

Exemplo resolvido só vira oráculo se vier de **bibliografia técnica robusta**: norma, boletim técnico de instituição,
livro técnico consagrado ou artigo revisado por pares, inclusive com dados de ensaio. Trabalho de graduação,
monografia, dissertação, planilha e curso servem só de **conferência**. O resultado pode ser comparado e registrado,
mas o oráculo do teste é sempre o cálculo manual passo a passo no próprio teste ou uma fonte robusta.

## Bibliografia técnica robusta (pode ser oráculo)

| Obra | O que tem | Uso |
|---|---|---|
| KIMURA, A. E.; PARSEKIAN, G. A.; ALMEIDA, L. C.; HAMPSHIRE, S. (ed.). *Estruturas de Concreto Armado*, v. 2. 1. ed. São Paulo: IBRACON/ABECE, 2023. Cap. B14, 14.4. | Blévot de 2, 3 e 4 estacas (eq. 14.64 a 14.94, p. 397–402), Exemplo Numérico A (2 estacas, p. 405–408) e B (bielas e tirantes com taxa do pilar, p. 408 em diante); superposição de Schiel para as reações (fig. 14.67) sem exemplo numérico. | Oráculo do B1 (Q.5a2, `tests/test_blocos_blevot_livro.py`). As tensões impressas vêm truncadas a 2 casas. Eq. 14.79 arredonda o termo do pilar (D-701). |
| CRSI. *Design Guide for Pile Caps*. 1. ed. Concrete Reinforcing Steel Institute, 2015. | Seis exemplos completos pelo ACI 318: 16, 5, 6 e 7 estacas, com e sem simetria, alta carga e carga lateral, com bielas e tirantes 3D. | Oráculo do B3 em bloco assimétrico e com carga lateral. As unidades americanas são convertidas no teste, e o ACI 318 aparece separado da NBR. |
| SANTOS, D. M.; CARVALHO, M. L.; STUCCHI, F. R. *Design of deep pile caps by strut-and-tie models*. Rev. IBRACON Estrut. Mater., v. 12, n. 4, p. 832–857, 2019. | Modelo de bielas e tirantes que liga o método de Blévot aos conceitos atuais (NBR 6118:2014), comparado com ensaios de blocos de 4 estacas (Blévot e Frémy, Clarke, Adebar et al., Suzuki et al.). | Oráculo experimental do B1 e do B3 (carga de ruptura × previsão) e critério da área do nó. |
| CEB-FIP. *Recomendações especiais para lajes de fundação* (Bulletin 73, 1970), tradução de T. A. Macedo. | Seção de referência S1, cortante e punção. | Origem e oráculo do B2 e do bloco flexível (D-211). Antes do uso, a tradução é conferida contra o original. |
| KAUFMANN, W. et al. *Compatible Stress Field Design of Structural Concrete*. ETH Zurich e IDEA StatiCa, 2020 (Bloco 1, caps. 1–3, tradução). | CSFM e otimização de armadura por programação linear. As validações estão nos caps. 4–6, que ainda não vieram. | Origem do Q.5h. As equações vêm da obra original. |
| ARAÚJO, J. M. *Armaduras de pele para blocos de concreto armado*. Engenharia Estudo e Pesquisa, Santa Maria, v. 12, n. 2, p. 28–38, jul./dez. 2012. | Procedimento de projeto da armadura de pele contra a fissuração térmica de hidratação (seção 7), com dois exemplos. | Critério da armadura lateral e de topo (Q.6b), por decisão do Eng. Rodrigo em 12/11/2026 (D-241). O oráculo é a conta à mão no teste; os exemplos do artigo entram como conferência porque o exemplo 2 tem uma incoerência no cobrimento. |
| ALONSO, U. R. *Exercícios de fundações*. São Paulo: Edgard Blücher, 1983 (prefácio de 1981), cap. 3 (enviado pelo Eng. Rodrigo em 28/11/2026, pasta de estudo dele, fora do repositório). | Item 3.1.13 (p. 76–77): carga nas estacas pela superposição (N/n ± M·x/Σx² ± M·y/Σy²); 9.º e 10.º exercícios (p. 87–88) com 6 e 8 estacas e momentos nas duas direções. | Oráculo do R1 Nokkentved e do R2 com estacas verticais iguais (Q.3a2, `tests/test_blocos_reacoes_livro.py`). |
| FUSCO, P. B. *Técnica de armar as estruturas de concreto*. 2. ed. rev. e ampl. São Paulo: Pini, 2013, cap. 11 (enviado pelo Eng. Rodrigo em 29/11/2026, fora do repositório; o TQS cita a 1ª ed., 1994, pp. 344–346). | Geometria usual (Fig. 11.1-a a 11.1-c, pp. 345–347); segurança das bielas, tabela x/b e 0,20·fcd na área ampliada (11.2, pp. 348–352); armadura em duas camadas e z = h − x − d′ (11.3, pp. 353–355). | Oráculo do Fusco A e B (Q.5j2, `tests/test_blocos_fusco.py`), contas à mão pelo livro; leitura na D-703. |

## Referência de paridade (TQS)

- TQS Docs, "Blocos sobre Estacas" (docs.tqs.com.br, id 3870, lido em 12/11/2026). As fórmulas estão em imagem, e o
  texto dá o seguinte:
  - métodos por número de estacas: Blévot e Fusco para 1 estaca; Blévot, Fusco A, Fusco B e bielas e tirantes pelos
    Comentários do Ibracon para 2 a 7; os mesmos mais o CEB-FIP para 7 a 24;
  - critério de ângulo: θ > 45° no Blévot e θ > 34° no Fusco A e B e no modelo de bielas e tirantes;
  - seção do pilar: quadrado equivalente, retangular ou nenhuma;
  - altura útil no CEB-FIP: d = a − b − c − 1,25 cm (altura do bloco, entrada da estaca, cobrimento);
  - esforços: envoltória ELU2 de fundações.
- Livros que o TQS cita e que são bibliografia robusta (pedidos ao Eng. Rodrigo):
  - FUSCO, P. B. *Técnica de armar as estruturas de concreto*. 1994, pp. 344–346 (recebida a 2ª ed., 2013; Q.5j2);
  - IBRACON. *ABNT NBR 6118:2014: comentários e exemplos de aplicação*. 2015.

## Só conferência (não é oráculo)

| Obra | Uso |
|---|---|
| GOMES, S. M. *Análise tridimensional automática de blocos de coroamento*. Projeto de graduação, Poli/UFRJ, 2015. | Geração automática da treliça 3D (cap. 4) como ideia para o Q.5e. O item 5.1 dá a geometria do teste de 4 estacas com momento, cujo oráculo é o equilíbrio dos nós feito à mão no teste. A tabela 5.2 dele bate até 0,2 kN. |
| MACEDO, T. A. *Análise e dimensionamento de blocos de coroamento com pilares associados*. Monografia, Brasília, 2022. | Comparação de Blévot, Fusco, CEB-FIP e Santos (item 6.1). Métodos para vários pilares: pilar fictício de inércia ou de área, viga equivalente, grelha e placas (item 6.2). Serve de lista de métodos do Q.5d e de conferência. |
| BAVARESCO, D. *Análise e dimensionamento de blocos de fundação destinados ao apoio de pilares de geometria complexa*. Dissertação, UEM, 2016. | Pilares em L, U e seções compostas por MEF. Serve de referência da repartição da seção (D-204) e de conferência do R5. |
| VAN DE GRAAF, A. V. *Structural design of reinforced concrete pile caps: the strut-and-tie method extended with the stringer-panel method*. Dissertação, TU Delft, 2006. | Método de comparação candidato (Q.5i). |
| Nota sobre a seção fictícia do CAD/Fundações do TQS (retângulo equivalente pelos momentos de inércia). | Mostra como o TQS trata pilar de seção qualquer ou vários pilares. Serve de referência de paridade no Q.5d. É documento licenciado a terceiro e fica só na pasta privada. |
| Curso "Blocos de coroamento complexos" e planilha "Bloco sobre N estacas". | Conferência apenas. São material de terceiros e nunca fonte de texto. |
| AZMAN, F. M.; AHMAD, A. *Pile cap eccentricity analysis for two columns combined pile cap*. UTM, 2018. | Apoio do Q.5d. |

## Referência visual

As telas do All-Block enviadas em 12/11/2026 ficam em `privado/REF-BLOCOS/visual-allblock/`. Elas são a referência de
conteúdo da vista de resultados do Q.8 e incluem a "régua de validação" com ensaios de Delalibera, Miguel (2000) e
Ohtsuki e Suzuki (1996). A tela mostra:

- o concreto colorido por σ3, com escala lateral, a marca de fcm ou fcd e faixas que se apagam;
- as tensões principais em traços, compressão em vermelho e tração em azul;
- o botão "Barras", que deixa o concreto transparente e colore as barras pela tensão;
- o corte, a malha e a deformada;
- a leitura do valor no ponto clicado;
- o tirante no corte comparado com o Blévot.

As cores e a tipografia seguem o Conceito A, não as das capturas.
