@echo off
rem Atalho do Estructo: atualiza, prepara o ambiente e abre o app com a tela de carregamento do programa.
rem A janela do atalho fica minimizada; avisos e erros aparecem numa caixa de mensagem.
rem Para rodar os testes antes de abrir, use "Testar Estructo.cmd".
start "Estructo" /min powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0iniciar.ps1" %*
