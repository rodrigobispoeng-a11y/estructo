## 14/11/2026 — Versão do programa a cada atualização (pedido do Eng. Rodrigo, 14/11/2026 16h20)

Motivo: o `Edificio-exemplo-completo.estr` não abriu num Estructo local mais antigo ("campos desconhecidos
['sapatas', 'vigas_alavanca']"), sem nada dizendo que o problema era a versão do programa.

O que mudou:
- `estructo/versao.py` (sem Qt): versão `0.1.N`, N = `git rev-list --count HEAD` (cada PR entra por squash, um
  commit). Fora da main leva `+<commit>`; clone raso (CI) ou pasta sem git dão `0.1.?`. `novidades()` lê os títulos
  da main com o número do PR; `mais_nova()` compara numericamente. `estructo.__version__` passa a vir daqui.
- `.estr`: o manifesto ganha `programa_versao` e `programa_commit` (chaves novas não quebram as versões anteriores,
  que só leem `formato` e `versao_esquema`). Ao abrir, campo desconhecido vira `ArquivoMaisNovo` (subclasse de
  `ArquivoInvalido`) com a versão que gravou, a deste programa e o pedido de atualizar pelo atalho; arquivo anterior a
  esta mudança (sem a versão) recebe a mesma explicação como "o mais provável". `Aberto.versao_programa`.
- Tela: título "ESTRUCTO 0.1.N"; botão da versão na barra superior (abre o Sobre; depois de uma atualização mostra
  "• novidades" e abre com as novidades desde a versão anterior, guardada em QSettings `versao/ultima_aberta`);
  Arquivo › Sobre o Estructo (`estructo_ui/janelas/sobre.py`, comando `programa.sobre`); aviso em janela própria
  "Projeto de uma versão mais nova".
- `tools/novidades.py`: changelog em Markdown, agrupado por dia.
- Testes `tests/test_versao.py` (10): oráculo = contagem manual dos commits num repositório git temporário; arquivo com
  versão mais nova e campo novo; arquivo antigo sem versão; arquivo mais novo sem dado novo abre; aviso e Sobre na tela.
- Capturas: `docs/capturas/VERSAO-sobre.png`, `VERSAO-janela.png`, `VERSAO-arquivo-mais-novo.png`.

Pendências: o JSON provisório não guarda a versão (formato a extinguir; chave nova quebraria as versões anteriores).
Se algum PR entrar por merge comum (não squash), N sobe mais de 1 naquela atualização (continua crescente).
