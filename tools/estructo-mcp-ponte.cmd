@echo off
rem M.2c4 (ADR-0008): ponte stdio para o HTTP local do Estructo aberto (a IA precisa estar ligada no Estructo).
rem Use este arquivo como "comando" do servidor MCP nos clientes de IA que só lançam servidores por stdio.
"%~dp0..\.venv\Scripts\python.exe" -m estructo.mcp.ponte %*
