# Tabelas dos fabricantes de painel alveolar (PRE.8b)

Arquivo CSV com `;` e vírgula decimal, UTF-8 ou o «CSV» do Excel em português. Uma linha por ponto da tabela. O programa lê com
«Importar tabelas…» na janela «Laje alveolar», ou do arquivo particular `tabelas-alveolares.csv` (variável
`ESTRUCTO_TABELAS_ALVEOLARES`). As tabelas dos fabricantes não entram no repositório.

| Coluna | Conteúdo |
|---|---|
| fabricante, painel | nomes; a tabela do mesmo fabricante da seção já vem escolhida |
| altura (cm) | a do painel, sem a capa; a janela só oferece as tabelas da altura da seção |
| capa (cm) | a da tabela; capa maior na laje entra como sobrecarga, menor não se verifica |
| apoio mínimo (cm) | o do fabricante; vazio quando não informado |
| armação | nome, da mais leve para a mais pesada |
| alvéolos preenchidos | sim ou não |
| vão (m), sobrecarga | um ponto; a sobrecarga não inclui o painel nem a capa e não cresce com o vão |
| unidade | kN/m², kgf/m² ou tf/m² |
| fonte | catálogo, edição ou página |

Tabela publicada como «vão máximo por sobrecarga» entra do mesmo jeito: cada vão máximo é um ponto. A leitura não interpola (D-3083).
