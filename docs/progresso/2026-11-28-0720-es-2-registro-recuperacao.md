## 28/11/2026 — ES.2 registro de falhas e janela «Recuperar trabalho»

Pedido do Eng. Rodrigo (28/11/2026): estabilidade contra fechamentos inesperados, salvamento automático e recuperação.

**O que mudou**
- `estructo_ui/registro_falhas.py` (instalado no `app.py`, antes da janela): exceção não tratada de qualquer linha vai
  para `registro/estructo-AAAA-MM-DD.log` (nos dados do usuário, ao lado da pasta de recuperação) com versão, hora e
  rastro; `faulthandler` grava o rastro de queda nativa em `falhas-nativas.log`; mensagens críticas do Qt também.
  Registros com mais de 30 dias saem na abertura. Antes não ficava rastro nenhum (o atalho abre sem console).
- Marcador `sessao-aberta.json` (processo, início, projeto aberto, cópia de recuperação): fechamento normal o apaga;
  se na abertura ele existe e o processo morreu, a sessão anterior foi interrompida.
- `estructo_ui/principal/recuperacao.py` (mixin da janela principal): erro inesperado vira aviso sem fechar (barra,
  ocorrências e uma caixa por minuto, com «Abrir a pasta do registro»); janela «Recuperar trabalho»
  (`estructo_ui/janelas/recuperacao.py`) na abertura depois de queda ou com cópias sobrando: abrir a cópia, abrir o
  projeto salvo, apagar as cópias ou decidir depois.
- A cópia de recuperação ganha `.origem.json` com o arquivo de origem; abrir a cópia volta ao arquivo original, com as
  alterações marcadas como não salvas (Ctrl+S grava no original; a cópia não entra nos recentes).
- O processamento global grava a cópia de recuperação antes de calcular, se houver alteração não salva.
- Testes: `tests/test_registro_falhas.py` (8; inclui queda nativa real e marcador de processo morto em processo à
  parte) e `tests/test_recuperacao_apos_queda.py` (11).
- Capturas: `docs/capturas/es2-recuperar-trabalho.png`, `docs/capturas/es2-erro-inesperado.png` (aguardam o ok).

**Pendências**
- ES.3: versões anteriores na tela, salvamento automático pausado durante cálculo e nova tentativa no OneDrive.
