## 28/12/2026 — TK.7: template de desenho do Tekla no estilo das pranchas metálicas

- O que mudou: `estructo/tekla/template_desenho.py` lê os arquivos de desenho do Tekla instalado e gera os do estilo aprovado (conjunto, chapa, montagem, cotas, folha e
  penas); `template_listas.py` escreve as listas. Comando: `tools/template_tekla.py`. Formato e códigos: `docs/inventario/TEKLA-TEMPLATE.md`.
- Testes: `tests/test_tekla_template_tk7.py`, com ambiente sintético e oráculos à mão. Rodado também com os arquivos do Tekla 2025 do escritório: 17 arquivos, nenhuma chave
  faltando. Prévia das listas: `tools/bench/previa_tpl_tekla.py`.
- Nenhum arquivo da Trimble entra no repositório, e nada foi gravado no Tekla.
- Pendência: nada foi aberto no Tekla ainda. A conferência é a TK.7b, com o ok do Eng. Rodrigo (D-3659).
