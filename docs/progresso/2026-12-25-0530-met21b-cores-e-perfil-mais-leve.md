## 25/12/2026 — MET.21b: aproveitamento dos perfis em cores e troca pelo mais leve que atende

- O mapa do aproveitamento pinta pilares e vigas de aço na planta e no 3D, e as barras no 3D; a peça selecionada mostra o resultado em Propriedades e a
  validação dos Relatórios ganhou a linha «Perfis de aço».
- Análise › Aço › «Otimizar perfis»: o perfil mais leve da família que atende, por grupo ou por peça, com o pórtico refeito a cada rodada
  (D-3076). Aplicar troca no modelo num comando só e processa de novo; `trocar_perfis` também está no catálogo do MCP.
- Testes: `tests/test_troca_perfis_met21b.py`. Capturas `docs/capturas/MET.21b-*.png`, pelo `tools/bench/capturar_met21b.py`.
- Pendências: o deslocamento lateral e as ligações não entram na escolha; a planta ainda não desenha as barras em qualquer posição.
- Corrigido: a flecha da viga de aço com momento concentrado no vão (escada, bloco de laje) parava a verificação de todos os perfis.
