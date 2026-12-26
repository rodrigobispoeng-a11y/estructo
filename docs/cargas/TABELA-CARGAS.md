# Tabela de cargas (biblioteca de cargas da NBR 6120)

**Versão 0.2 • 05/11/2026 • Importador e janela de consulta implementados (D.2C); escolha no modelo entra com a etapa Cargas**

O Eng. Rodrigo enviou em 05/11/2026 o arquivo `NBR-6120-2018.DAT`, a tabela de cargas que o TQS usa
para escolher pesos específicos, cargas de revestimento, alvenarias e cargas variáveis por uso. O
Estructo terá uma **biblioteca de cargas** com o mesmo papel, e lê esse formato para o escritório
reaproveitar a tabela que já usa.

**O arquivo não vai para este repositório.** Ele transcreve valores e descrições das tabelas da
ABNT NBR 6120:2019 (o nome diz 2018, a edição publicada é de 2019; ver DUVIDAS D-09). Fica em
`/mnt/project-files/estructo/privado/NBR-6120-2018.DAT` e no repositório privado. Aqui entram o
formato, o comportamento e os testes com arquivo sintético.

## 1. Formato do arquivo

Texto, codificação Latin-1 (Windows-1252), fim de linha CRLF. O cabeçalho do arquivo pede até 79 colunas, mas o arquivo recebido tem linhas de até 122; o importador não impõe o limite.

```
// comentário (linhas vazias e começadas por // são ignoradas)
[<nome da tabela>],<unidade>,<var>
   {<categoria>}
      <descrição>=<valor>
```

- `unidade`: identificador do arquivo de unidades do TQS (`UNIDADESX.DAT`). No arquivo recebido
  aparecem `kN/m3`, `kN/m2`, `kN/m`, `kN` e `N/m`.
- `var`: `0` ação permanente, `1` ação variável.
- Cada tabela tem uma só unidade; tabelas de várias colunas viram tabelas separadas (`10 A`, `10 B`,
  `10 C`).
- Ponto decimal; a descrição pode conter vírgulas e o sinal `<` (`1,0 < peso próprio < 2,0`), por isso o
  separador é o **último** `=` da linha.
- A indentação não tem significado.

## 2. Conteúdo do arquivo recebido

22 tabelas, 534 cargas: 9 tabelas permanentes (pesos específicos, alvenarias, divisórias,
revestimentos, telhas, telhados, enchimentos, forros e tubos com água) e 13 variáveis (cargas por
uso distribuídas, concentradas e lineares, divisórias sem posição, guarda-corpos, garagens, impacto
em pilares, empilhadeiras, helicópteros, pisos industriais e porta-paletes).

Observações que o importador precisa respeitar:
- Nem toda linha é carga de área: há forças concentradas (kN), lineares (kN/m), horizontais
  (guarda-corpos, impacto) e cargas de veículos por classe. O tipo de aplicação vem da unidade.
- A tabela de tubos está em N/m; converter para a unidade interna na leitura (ADR-0001).
- Linhas com faixa no texto (divisórias sem posição) são regras, não só valores: a carga depende do
  peso da parede. O Estructo guarda a faixa como dado estruturado quando reconhecer o padrão; senão,
  mantém a descrição e avisa.
- O cabeçalho do arquivo cita `NBR-6118-2018.DAT` (erro de nome na origem); o nome do arquivo manda.

## 3. Comportamento no Estructo

- **Biblioteca de cargas** por norma e edição, escolhida no projeto (ENT-06), com o mesmo esquema de
  bibliotecas do escritório do item C.8 (importar, comparar antes de aplicar).
- Cada carga escolhida no modelo guarda a **origem**: arquivo, tabela, categoria, descrição e valor no
  momento da escolha. Atualizar a biblioteca não muda carga já lançada; mostra a diferença e pede
  confirmação (PLANEJAMENTO 4.4 e 7.2).
- Na entrada de cargas, busca por texto ("sacada", "porcelanato") e navegação tabela → categoria.
- Uso combinado com a camada física (PLANEJAMENTO 4.4): espessura × peso específico da Tabela 1 vira
  carga de revestimento com a conta visível.
- Permanente × variável vem do campo `var` e define o caso de carga padrão; o usuário pode mudar, e a
  mudança fica registrada.
- Apresentação em tf/m², tf/m e tf quando o projeto usar tf (decisão do Eng. Rodrigo); interno em kN.
- Exportar a biblioteca no mesmo formato, para ida e volta com o TQS.

## 4. Testes previstos

- Arquivo sintético no mesmo formato (Latin-1, CRLF, comentários, linhas vazias, descrição com `=`
  e `<`, as cinco unidades, as duas naturezas): contagem de tabelas, categorias e cargas; conversão
  de N/m; erro claro para linha sem `=`, valor não numérico, unidade desconhecida ou carga fora de
  tabela.
- Teste opcional com o arquivo real, que roda só quando ele está presente (pasta `privado/`, fora do
  Git): 22 tabelas e 534 cargas.
