## 26/12/2026 — LF.2 Peças metálicas de cada folha na lista de emissão

- `estructo/desenho/elementos_da_folha.py`: os desenhos «estrutura_metalica» deixam o grupo único «Desenhos da estrutura
  metálica». Conjuntos, chapas e ligações saem com quantas vezes se repetem («PL1 (4×)»); as peças do modelo, com as
  sequências encurtadas («P1 a P24»); as bases, com os pilares delas. Plantas, elevações, cortes, vistas e torres saem pelo nome.
- Vale na lista de emissão e na janela Emitir. Nenhuma prancha muda e nada entra na geração do PDF e do DXF.
- Edifício modelo da metálica (47 folhas, 227 documentos), na nuvem: abrir uma folha 14 a 26 ms, «Expandir todas» 0,12 s,
  nenhum documento montado (`tools/bench/capturar_lf1.py`).
- Captura: `docs/capturas/LF.2-lista.png`. Testes: `tests/test_elementos_da_folha_lf2.py` (um deles confere o grupo de cada
  desenho gerado contra o inventário do «Gerar detalhamento»).

Ok visual do Eng. Rodrigo em 26/12/2026. Sem dúvidas novas (D-3770 a D-3774 livres).
