## 26/12/2026 — MET.36: ligar peças por cliques e Enter, e mudar a ligação no próprio desenho

Pedido do Eng. Rodrigo: «ligação viga-viga: clica na viga 1 e depois na viga 2 e então enter», e puxar a chapa pelas alças, com as linhas de parafusos
se atualizando, e editar a cota clicando nela, como num vídeo do Advance Steel que ele mandou.

- «Ligar peças», primeiro botão da barra das ligações e o que abre pelo ribbon: numera as peças clicadas, propõe a ligação pelo encontro delas, diz na linha de
  instrução o que falta e cria no Enter. As dez macros seguem os mesmos passos (`aplicacoes/ligar_pecas.py`, `vista_trabalho/ligar.py`).
- Clicada a chapa ou o parafuso, no plano ou no 3D: alças nos lados que se puxam, cotas com caixa para digitar e «Linhas − 3 +   Colunas − 2 +». O arraste mostra a
  chapa e os parafusos novos, com o painel junto, e só ao soltar o modelo muda, num Ctrl+Z (`aplicacoes/puxar_ligacao.py`, `vista_trabalho/alcas.py`).
- As alças saem de gerar a ligação outra vez com o parâmetro 10 mm maior e ver que lado andou: nenhuma macro foi reescrita.
- A sobra da chapa de topo ganha mais de uma linha (D-3840). Corrigido: com 4 colunas e largura automática o gabarito saía negativo e a macro recusava.
- No 3D, o clique no meio da chapa ou no corpo do perfil passa a escolher; antes só na aresta ou no eixo.
- A conta dos eixos de uma área ficou sem o `np.cross` (mesmo resultado): o joelho se refaz em 50 ms, e levava 100 ms.

Testes: `test_ligar_por_cliques_met36.py` e `test_puxar_ligacao_met36.py`, com as contas das linhas e das sobras feitas à mão; os das telas e das ligações vizinhas.
Dúvidas D-3840 a D-3842. Fila: MET.36b.

- Ligação calculada e depois mudada no desenho: o painel diz «Diferente do calculado em LG…» e a lista «No 3D, diferente do calculado em n de m».
  A prancha já voltava a «A CONFERIR» e a Central já avisava do joelho e da cumeeira. Teste em `test_mudada_no_desenho_met36.py`.

AGUARDA VALIDAÇÃO: ok visual do Eng. Rodrigo nas telas.
