# Guia de textos de tela (D.4)

Pedido do Eng. Rodrigo (05/11/2026): textos objetivos, layout limpo. Explicação longa vai para o
botão de ajuda ⓘ (`estructo_ui/widgets/ajuda.py`), que abre a janela explicativa ao passar o mouse,
ao clicar ou pelo teclado (Tab + Enter/Espaço; Esc fecha).

## Regras

1. **Rótulo de 1 a 3 palavras.** Substantivo, sem artigo, sem dois-pontos: "Nome", "Norma", "Vida útil".
2. **Unidade no rótulo ou no campo, nunca numa frase.** "Abertura (cm)", "50 anos" (sufixo do campo).
3. **Faixa de aviso em uma linha:** o quê + ação. Detalhe, motivo e norma completa vão para o ⓘ da faixa.
4. **Não repetir o óbvio.** Campo cinza já diz "somente leitura"; título do grupo já diz o assunto;
   o botão já diz o que faz. Dica (tooltip) só em botão de ícone ou quando o rótulo não basta.
5. **Citação normativa curta na tela** ("NBR 6118, 7.4" ou só "5.3.5" quando a norma está clara no
   contexto); edição, tabela e explicação no ⓘ.
6. **Tom imperativo e objetivo.** "Informe a justificativa", "Confira os cobrimentos".
7. **Sem jargão interno na tela.** Id de dúvida ("D-16"), item do ROADMAP ("C.12"), nome de pessoa
   do projeto, "hipótese do agente" → no ⓘ, se o usuário precisar saber; senão, no código.
8. **Estado nunca só por cor** (PLANEJAMENTO 3.1): faixa com ícone e texto; o ⓘ não substitui o aviso.
9. **Um ⓘ por assunto**, ao lado do rótulo, do campo ou do título do grupo a que se refere. Título do
   ⓘ = o rótulo; texto em frases curtas, parágrafos separados por linha em branco.
10. **Avisos que valem para o projeto inteiro** dizem isso no título do grupo ou numa faixa curta; o
    porquê vai para o ⓘ.

## Antes e depois (janela Dados do edifício)

| Antes | Depois (tela) | Para o ⓘ |
|---|---|---|
| "Perfil normativo do projeto" + faixa "A norma vale para o projeto inteiro: todos os edifícios, critérios e cobrimentos." | Grupo "Projeto (todos os edifícios)", linha "Norma" | Vale para todos os edifícios, critérios e cobrimentos; perfil 2014 só para validar contra o TQS. |
| Faixa "O número do projeto vale para o projeto inteiro: é o mesmo em todos os edifícios." | Linha "Nº do projeto" no grupo "Projeto (todos os edifícios)" | — (o título do grupo já diz) |
| "Análise ainda não implementada: a escolha só fica registrada no edifício. Padrão Modelo IV (hipótese, DUVIDAS D-05)." | "Análise ainda não implementada: a escolha só fica registrada." | Padrão Modelo IV, hipótese até decisão (dúvida D-05). |
| "Justificativa obrigatória: registre o acordo entre projetista e contratante que dispensa a ATP (5.3.5)." | "Informe a justificativa da dispensa (5.3.5)." | Acordo formal entre projetista e contratante. |
| Parágrafo de 5 linhas com o resumo da classe de consequência + faixa "Na dúvida sobre a classe, adote CC3" | Só o campo "Classe de consequência" | Resumo da classe (do domínio) e "Na dúvida, adote CC3 (5.3.3)". |
| "O que for editado (vento) grava com o OK desta janela, junto com os demais dados do edifício (um passo de desfazer)." | (some; o resumo já diz "alterado, grava com o OK") | Grava com o OK desta janela, num passo de desfazer. |
| "Pavimentos (de cima para baixo) — selecione aqui ou no corte à esquerda" + dica longa no "Recalcular cotas" | Grupo "Pavimentos" | Ordem, significado de Cota N.O, Altura, Repetições e do "Recalcular cotas". |
| Nota de duas linhas no diálogo Definir cota | Linha "Cota absoluta (N.O)" | Deslocamento de todas as cotas e gravação com o OK. |

## Como usar no código

```python
from estructo_ui.widgets.ajuda import BotaoAjuda, com_ajuda

formulario.addRow(com_ajuda("Norma", "Norma", "Vale para todos os edifícios..."), self.norma)
grupo = com_ajuda(QGroupBox("Corpos e juntas"), "Corpos e juntas", "Partes separadas por junta...")
faixa.layout().addWidget(BotaoAjuda("Modelo estrutural", "Padrão Modelo IV..."))
```

Teste que confere texto exato de tela só muda por revisão de texto, e o teste diz isso; expectativa
de comportamento nunca muda numa revisão de texto.
